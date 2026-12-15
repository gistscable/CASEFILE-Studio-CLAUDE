"""v0.5.5 Colour grading: sliders and LUTs, for the whole video and for each clip.

A grade is a dict of sliders (all -100..100 unless noted; 0 = untouched):
    exposure, contrast, highlights, shadows, temperature, tint, saturation, vibrance,
    sharpness (0..100), lut (an uploaded LUT id or None), lut_strength (0..100).

The export applies a scene's colour work as ONE 3D LUT (`lut3d`): the project grade then the
clip grade, each "its LUT, then its sliders", baked into a 33-point cube with numpy. A filter
that is a table lookup costs about the same whatever is in it, so ten sliders and a LUT cost no
more than one. Sharpness is the only part that is not a colour function: `unsharp` on the luma.

A scene with no grade (and a project with none) gets no filter at all: the export is built
exactly as before v0.5.5.

The browser preview uses the same maths (web/src/grade.js): per-channel tone tables then a
saturation matrix, as an SVG filter, exact for every slider except vibrance (which depends on
each pixel's own saturation: the preview uses its average effect). A LUT is previewed through
`lut_preview` (its grey-axis curves plus a fitted 3x3 matrix); "Exact frame" renders the real
thing on the server.
"""
from __future__ import annotations

import hashlib
import math
import os
import re
import threading
from pathlib import Path

import numpy as np

SLIDERS = ("exposure", "contrast", "highlights", "shadows", "temperature", "tint", "saturation", "vibrance")
FIELDS = SLIDERS + ("sharpness", "lut", "lut_strength")
LUT_SIZE = 33  # points per side of the baked cube (35,937 colours, interpolated tetrahedrally)
MAX_CUBE_BYTES = 12_000_000
MAX_CUBE_SIZE = 65
LUMA = np.array([0.2126, 0.7152, 0.0722])  # Rec. 709, on the encoded values (as the SVG preview)


def _num(value, lo, hi, default=0):
    try:
        v = float(value)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(v):
        return default
    return int(round(min(hi, max(lo, v))))


def normalise(grade, lut_ids=None):
    """A clean grade, or None when it changes nothing (so nothing is stored or rendered)."""
    if not isinstance(grade, dict):
        return None
    out = {k: _num(grade.get(k), -100, 100) for k in SLIDERS}
    out["sharpness"] = _num(grade.get("sharpness"), 0, 100)
    lut = grade.get("lut")
    out["lut"] = lut if isinstance(lut, str) and re.fullmatch(r"[a-f0-9]{12}", lut) and (lut_ids is None or lut in lut_ids) else None
    out["lut_strength"] = _num(grade.get("lut_strength", 100), 0, 100, 100)
    return out if is_active(out) else None


def is_active(grade):
    return bool(grade) and (any(grade.get(k) for k in SLIDERS) or grade.get("sharpness")
                            or (grade.get("lut") and grade.get("lut_strength", 100)))


def colour_active(grade):
    return bool(grade) and (any(grade.get(k) for k in SLIDERS) or (grade.get("lut") and grade.get("lut_strength", 100)))


# ---------------------------------------------------------------- the maths (mirrored in grade.js)

def _eotf(x):
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def _oetf(x):
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, x * 12.92, 1.055 * np.power(x, 1 / 2.4) - 0.055)


def channel_gains(grade):
    """White balance and exposure as linear-light gains for R, G, B."""
    t = grade.get("temperature", 0) / 100
    m = grade.get("tint", 0) / 100
    ev = 2 ** (grade.get("exposure", 0) / 50)  # +-100 = +-2 stops
    return np.array([ev * (1 + 0.2 * t) * (1 + 0.06 * m), ev * (1 - 0.14 * m), ev * (1 - 0.2 * t) * (1 + 0.06 * m)])


def tone(x, grade, channel):
    """The per-channel curve: exposure and white balance in linear light, then shadows,
    highlights and contrast on the encoded value. x: array in 0..1."""
    y = _oetf(_eotf(np.asarray(x, dtype=np.float64)) * channel_gains(grade)[channel])
    s = grade.get("shadows", 0) / 100
    h = grade.get("highlights", 0) / 100
    y = y + s * 0.8 * y * (1 - y) ** 2  # lifts or crushes the darks (peak at a third)
    y = y + h * 0.8 * y ** 2 * (1 - y)  # brightens or recovers the brights (peak at two thirds)
    y = np.clip(y, 0.0, 1.0)
    k = grade.get("contrast", 0) / 100
    if k > 0:
        y = y + k * 0.9 * (y * y * (3 - 2 * y) - y)  # an S-curve
    elif k < 0:
        y = 0.5 + (y - 0.5) * (1 + 0.5 * k)  # flatter
    return np.clip(y, 0.0, 1.0)


def saturation_factor(grade):
    return 1 + grade.get("saturation", 0) / 100


def apply_sliders(rgb, grade):
    """rgb: (..., 3) array in 0..1 -> graded (..., 3)."""
    out = np.stack([tone(rgb[..., c], grade, c) for c in range(3)], axis=-1)
    f = saturation_factor(grade)
    v = grade.get("vibrance", 0) / 100
    if f != 1 or v:
        lum = (out @ LUMA)[..., None]
        sat = (out.max(axis=-1) - out.min(axis=-1))[..., None]
        k = f * (1 + v * (1 - sat))  # vibrance: more on the dull colours, little on the vivid ones
        out = lum + k * (out - lum)
    return np.clip(out, 0.0, 1.0)


def sample_lut(table, rgb):
    """Trilinear lookup. table: (n, n, n, 3) indexed [r][g][b]; rgb: (..., 3) in 0..1."""
    n = table.shape[0]
    p = np.clip(rgb, 0.0, 1.0) * (n - 1)
    i0 = np.minimum(np.floor(p).astype(int), n - 2)
    f = p - i0
    out = np.zeros(rgb.shape, dtype=np.float64)
    for dr in (0, 1):
        wr = f[..., 0] if dr else 1 - f[..., 0]
        for dg in (0, 1):
            wg = f[..., 1] if dg else 1 - f[..., 1]
            for db in (0, 1):
                wb = f[..., 2] if db else 1 - f[..., 2]
                out += (wr * wg * wb)[..., None] * table[i0[..., 0] + dr, i0[..., 1] + dg, i0[..., 2] + db]
    return out


def apply_grade(rgb, grade, luts):
    """One grade: its LUT (at its strength), then its sliders."""
    if not grade:
        return rgb
    if grade.get("lut") and grade.get("lut_strength", 100) and grade["lut"] in luts:
        s = grade.get("lut_strength", 100) / 100
        rgb = rgb + s * (sample_lut(luts[grade["lut"]], rgb) - rgb)
    if any(grade.get(k) for k in SLIDERS):
        rgb = apply_sliders(rgb, grade)
    return np.clip(rgb, 0.0, 1.0)


def grid(n=LUT_SIZE):
    v = np.linspace(0.0, 1.0, n)
    r, g, b = np.meshgrid(v, v, v, indexing="ij")
    return np.stack([r, g, b], axis=-1)  # [r][g][b]


def bake(grades, luts, n=LUT_SIZE):
    """The cube for a list of grades applied in order (project, then clip)."""
    rgb = grid(n)
    for g in grades:
        rgb = apply_grade(rgb, g, luts)
    return rgb


TONES = ("exposure", "contrast", "highlights", "shadows", "temperature", "tint")
LUT1D_SIZE = 4096


def fast_plan(grades):
    """v0.5.5 For video: (per-channel curves, saturation) when the grades are exactly "a curve on
    each channel, then a saturation", else None (vibrance and imported LUTs need the 3D cube).
    That form runs as lut1d + eq=saturation, about 3x faster than lut3d on a 1080p frame."""
    if any(g.get("vibrance") or (g.get("lut") and g.get("lut_strength", 100)) for g in grades):
        return None
    sat_seen, k = False, 1.0
    for g in grades:
        if sat_seen and any(g.get(x) for x in TONES):
            return None  # a curve after a saturation change: not one curve then one saturation
        if g.get("saturation"):
            sat_seen = True
            k *= saturation_factor(g)
    x = np.linspace(0.0, 1.0, LUT1D_SIZE)
    curves = []
    for c in range(3):
        y = x
        for g in grades:
            if any(g.get(t) for t in TONES):
                y = tone(y, g, c)
        curves.append(y)
    return np.stack(curves, axis=-1), k


def cube1d_text(curves, title="CASEFILE grade"):
    lines = [f'TITLE "{title}"', f"LUT_1D_SIZE {len(curves)}"]
    lines += [f"{r:.6f} {g:.6f} {b:.6f}" for r, g, b in curves]
    return "\n".join(lines) + "\n"


def cube_text(table, title="CASEFILE grade"):
    n = table.shape[0]
    lines = [f'TITLE "{title}"', f"LUT_3D_SIZE {n}", "DOMAIN_MIN 0 0 0", "DOMAIN_MAX 1 1 1"]
    # .cube order: red changes fastest, then green, then blue
    flat = table.transpose(2, 1, 0, 3).reshape(-1, 3)
    lines += [f"{r:.6f} {g:.6f} {b:.6f}" for r, g, b in flat]
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------- LUT files

def parse_cube(text):
    """A .cube file (3D, or 1D applied to each channel) -> (n, n, n, 3) table on 0..1.
    Raises ValueError with a sentence a person can act on."""
    if len(text) > MAX_CUBE_BYTES:
        raise ValueError("This LUT file is too large (12 MB at most).")
    size3 = size1 = None
    lo, hi = np.zeros(3), np.ones(3)
    values = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        head = line.split()[0].upper()
        if head == "TITLE":
            continue
        if head == "LUT_3D_SIZE":
            size3 = int(line.split()[1])
            continue
        if head == "LUT_1D_SIZE":
            size1 = int(line.split()[1])
            continue
        if head == "DOMAIN_MIN":
            lo = np.array([float(x) for x in line.split()[1:4]])
            continue
        if head == "DOMAIN_MAX":
            hi = np.array([float(x) for x in line.split()[1:4]])
            continue
        if head in ("LUT_1D_INPUT_RANGE", "LUT_3D_INPUT_RANGE"):
            a, b = (float(x) for x in line.split()[1:3])
            lo, hi = np.full(3, a), np.full(3, b)
            continue
        parts = line.split()
        if len(parts) != 3:
            raise ValueError(f"This does not look like a .cube LUT (unexpected line: {line[:60]!r}).")
        try:
            values.append([float(x) for x in parts])
        except ValueError:
            raise ValueError(f"This does not look like a .cube LUT (unexpected line: {line[:60]!r}).")
    data = np.array(values, dtype=np.float64)
    if size3:
        if not 2 <= size3 <= MAX_CUBE_SIZE:
            raise ValueError(f"LUT_3D_SIZE {size3} is not supported (2 to {MAX_CUBE_SIZE}).")
        if len(data) != size3 ** 3:
            raise ValueError(f"The LUT says LUT_3D_SIZE {size3} but has {len(data)} colours instead of {size3 ** 3}.")
        table = data.reshape(size3, size3, size3, 3).transpose(2, 1, 0, 3)  # file is blue-major -> [r][g][b]
    elif size1:
        if not 2 <= size1 <= 65536 or len(data) != size1:
            raise ValueError(f"The LUT says LUT_1D_SIZE {size1} but has {len(data)} rows.")
        x = np.linspace(0, 1, LUT_SIZE)
        src = np.linspace(0, 1, size1)
        curves = [np.interp(x, src, data[:, c]) for c in range(3)]
        r, g, b = np.meshgrid(*curves, indexing="ij")
        table = np.stack([r, g, b], axis=-1)
    else:
        raise ValueError("This file has no LUT_3D_SIZE or LUT_1D_SIZE line, so it is not a .cube LUT.")
    if not np.all(np.isfinite(table)):
        raise ValueError("The LUT contains values that are not numbers.")
    span = np.where(hi - lo == 0, 1, hi - lo)
    return np.clip((table - lo) / span, 0.0, 1.0)


def load_cube(path):
    return parse_cube(Path(path).read_text(encoding="utf-8", errors="replace"))


def lut_preview(table, points=17):
    """What the browser preview uses for a LUT: per-channel grey-axis curves, then a 3x3 matrix
    (least squares over the cube) for how it moves colours apart from the greys."""
    x = np.linspace(0, 1, points)
    greys = sample_lut(table, np.stack([x, x, x], axis=-1))
    curves = [np.clip(greys[:, c], 0, 1) for c in range(3)]
    g = grid(9).reshape(-1, 3)
    after_curves = np.stack([np.interp(g[:, c], x, curves[c]) for c in range(3)], axis=-1)
    target = sample_lut(table, g)
    m, *_ = np.linalg.lstsq(after_curves, target, rcond=None)  # target ~ after_curves @ m
    return {"r": [round(float(v), 4) for v in curves[0]], "g": [round(float(v), 4) for v in curves[1]],
            "b": [round(float(v), 4) for v in curves[2]], "matrix": [round(float(v), 4) for v in m.T.reshape(-1)]}


# ---------------------------------------------------------------- the export's filters

def scene_grades(project, scene):
    lut_ids = {l["id"] for l in project.get("luts") or [] if isinstance(l, dict)}
    out = []
    for g in (project.get("grade"), (scene or {}).get("grade")):
        g = normalise(g, lut_ids)
        if g:
            out.append(g)
    return out


def _escape(path):
    # FFmpeg filter-graph quoting for a file path inside a filter option
    return str(path).replace("\\", "/").replace(":", "\\:").replace("'", "\\'").replace(",", "\\,")


def filters(project, scene, work: Path, luts_on_disk, is_video):
    """(colour filters, sharpen filters) for one scene; both empty without a grade.
    `luts_on_disk`: {lut_id: Path to the uploaded .cube}. `work`: where the baked cube goes
    (named by its contents, so scenes with the same grade share one file)."""
    grades = scene_grades(project, scene)
    colour, sharpen = [], []
    if any(colour_active(g) for g in grades):
        needed = {g["lut"] for g in grades if g.get("lut") and g.get("lut_strength", 100)}
        missing = [i for i in needed if i not in luts_on_disk or not Path(luts_on_disk[i]).is_file()]
        if missing:
            raise ValueError("A LUT used in the colour grade is missing. Import it again or remove it from the grade.")
        key = hashlib.sha1(repr([(sorted(g.items())) for g in grades]).encode()
                           + b"".join(Path(luts_on_disk[i]).read_bytes()[:4096] + str(Path(luts_on_disk[i]).stat().st_size).encode()
                                      for i in sorted(needed))).hexdigest()[:16]
        plan = fast_plan(grades) if is_video else None
        cube = Path(work) / f"grade-{key}{'-1d' if plan else ''}.cube"
        if not cube.exists():
            cube.parent.mkdir(parents=True, exist_ok=True)
            tmp = cube.with_suffix(f".{os.getpid()}.{threading.get_ident()}.tmp")  # scenes render in parallel
            if plan:
                tmp.write_text(cube1d_text(plan[0]))
            else:
                luts = {i: load_cube(luts_on_disk[i]) for i in needed}
                tmp.write_text(cube_text(bake(grades, luts)))
            tmp.replace(cube)
        if plan:
            lut = f"lut1d=file='{_escape(cube)}':interp=linear"
        else:
            lut = f"lut3d=file='{_escape(cube)}':interp=tetrahedral"
        if is_video:
            # Video is Rec. 709 YUV: convert with that matrix both ways (FFmpeg's default for an
            # untagged file is Rec. 601), so the LUT sees the colours the browser shows.
            # (Measured on a smooth test picture: an identity cube changes it by 0.24/255 on average.)
            exact = "accurate_rnd+full_chroma_int+full_chroma_inp"
            colour.append(f"scale=in_color_matrix=bt709:in_range=tv:flags={exact},format=gbrp,{lut},"
                          f"scale=out_color_matrix=bt709:out_range=tv:flags={exact},format=yuv420p")
            if plan and plan[1] != 1:
                # in BT.709 YUV, scaling the colour (U, V) is exactly "luma + k x (RGB - luma)"
                colour.append(f"eq=saturation={plan[1]:.4f}")
        else:
            colour.append(f"format=rgb24,{lut}")
    amount = sum(g.get("sharpness", 0) for g in grades)
    if amount:
        sharpen.append(f"unsharp=5:5:{min(2.0, amount / 100 * 1.2):.2f}:5:5:0")
    return colour, sharpen


# ---------------------------------------------------------------- HDR footage

HDR_TRANSFERS = {"smpte2084", "arib-std-b67"}


def is_hdr(info):
    return str((info or {}).get("color_transfer") or "") in HDR_TRANSFERS


def hdr_to_sdr(width, height, transfer="smpte2084"):
    """Tone-map PQ/HLG BT.2020 footage to SDR BT.709. The footage is first scaled to cover the
    export frame (tone mapping 4K floats is slow), then the scene's own fit/crop runs as usual.
    The input's transfer is stated (phones tag it, but a stated one also survives a crop).
    Mobius keeps everything up to half of SDR white exactly and rolls off only the brightest
    highlights. Measured on footage mastered at the BT.2408 reference white (203 nits), it gives the
    picture's brightness back to within 1% (hable, a common default, came out 35% darker)."""
    return f"scale=w={width}:h={height}:force_original_aspect_ratio=increase:flags=bicubic," + tonemap(transfer)


def tonemap(transfer="smpte2084"):
    tin = "arib-std-b67" if transfer == "arib-std-b67" else "smpte2084"
    return (f"zscale=tin={tin}:pin=bt2020:min=bt2020nc:rin=limited:t=linear:npl=100,format=gbrpf32le,"
            "zscale=p=bt709,tonemap=tonemap=mobius:param=0.5:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p")
