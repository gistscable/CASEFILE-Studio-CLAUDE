"""Guide-driven episode setup: local document parsing and bounded visual planning.

No provider calls, URL downloads, factual verification, or automatic rights clearance.
Uploaded narration remains the audio master. Links are references, not media files.
"""

from __future__ import annotations
import copy
import difflib
import hashlib
import json
import math
import re
import unicodedata
from urllib.parse import urlparse, parse_qs
import storage as store
import timing_io
import guide_rules
import basefill
import audiobreak
import soundbites
import recut

FPS = 24
WORD = re.compile(r"\b[\w’'-]+\b", re.UNICODE)
DEFAULT_BRIEF = "Keep my narration unchanged. Follow the editing guide, mute source audio, and put music underneath my voice. Use only linked, producer-reviewed source files. Keep missing visuals visibly marked."


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


def norm(word):
    return re.sub(
        r"[^\w]", "", unicodedata.normalize("NFKC", word).lower().replace("’", "'")
    )


def tokens(text):
    return [
        (m.group(), m.start(), m.end(), norm(m.group())) for m in WORD.finditer(text)
    ]


def spoken(text):
    text = re.sub(r"\\([\\`*_{}\[\]()#+.!-])", r"\1", text)
    return text.replace("**", "").strip()


def chapter_key(title):
    match = re.search(r"\bCHAPTER\s+(\d+)\b", title, re.I)
    return "chapter-" + str(int(match[1])) if match else "hook"


def parse_script(raw, filename="script.md"):
    if len(raw) > 200000:
        raise ValueError("The script exceeds 200,000 characters.")
    if re.search(r"\*\*At:\*\*", raw) and re.search(
        r"Script-by-script placement", raw, re.I
    ):
        raise ValueError(
            "This is an editing guide, not narration. Import it in the Editing guide card."
        )
    sections = []
    title = "Opening"
    key = "hook"
    lines = []

    def append():
        body = spoken("\n".join(lines)).strip()
        if body:
            sections.append({"key": key, "title": title, "text": body})

    for line in raw.splitlines():
        clean = line.strip().strip("#* ").strip()
        if re.fullmatch(
            r"(?:OPENING\s+)?HOOK|CHAPTER\s+\d+(?:\s*[—–:-].*)?", clean, re.I
        ):
            append()
            title = clean
            key = chapter_key(clean)
            lines = []
        else:
            lines.append(line)
    append()
    if not sections:
        raise ValueError("The narration script is empty.")
    if len({s["key"] for s in sections}) != len(sections):
        raise ValueError("Use a unique heading for each chapter.")
    full = ""
    cursor = 0
    for section in sections:
        if full:
            full += "\n\n"
        section["char_start"] = len(full)
        section["word_start"] = cursor
        full += section["text"]
        cursor += len(tokens(section["text"]))
        section["word_end"] = cursor
    return {
        "filename": filename[:200],
        "raw": raw,
        "text": full,
        "sections": sections,
        "word_count": cursor,
        "hash": digest(full),
    }


def safe_url(value):
    try:
        p = urlparse(value)
    except ValueError:
        raise ValueError("A source contains an invalid URL.")
    if p.scheme not in ("http", "https") or not p.netloc:
        raise ValueError("Source links must be http/https reference URLs.")
    return value


def stamp(value):
    parts = value.strip().replace(",", ".").split(":")
    if len(parts) not in (2, 3):
        raise ValueError("Use minutes:seconds or hours:minutes:seconds.")
    numbers = [float(v) for v in parts]
    result = sum(v * 60 ** (len(numbers) - i - 1) for i, v in enumerate(numbers))
    if not math.isfinite(result) or result < 0:
        raise ValueError("Timestamps must be finite and nonnegative.")
    return result


def parse_guide(raw, filename="editing-guide.md"):
    if len(raw) > 500000:
        raise ValueError("The editing guide exceeds 500,000 characters.")
    sources = []
    for match in re.finditer(
        r"^- \*\*([A-Z][A-Z_-]*\d+)\s*[—–-]\s*\[([^\]]+)\]\((https?://[^\s)]+)\)\*\*(.*?)(?=^- |^#{1,6}\s|\Z)",
        raw,
        re.M | re.S,
    ):
        sid, title, url, notes = match.groups()
        rights = re.search(r"\*\*Rights:\*\*\s*(.*)", notes, re.S)
        sources.append(
            {
                "id": sid.upper(),
                "title": title.strip(),
                "url": safe_url(url),
                "notes": notes.strip(),
                "rights_note": rights[1].strip()
                if rights
                else "Not established in the guide.",
            }
        )
    # New template: ### Y01 — Title / YouTube: https://...
    for match in re.finditer(
        r"^###\s+([A-Z][A-Z_-]*\d+)\s*[—–-]\s*([^\n]+)\n(.*?)(?=^###\s+[A-Z][A-Z_-]*\d+\s*[—–-]|^##\s+|\Z)",
        raw,
        re.M | re.S,
    ):
        sid, title, notes = match.groups()
        if sid.upper() in {s["id"] for s in sources}:
            continue
        url_m = re.search(r"YouTube:\s*(https?://[^\s)]+)", notes, re.I) or re.search(
            r"(https?://[^\s)]+)", notes
        )
        url = safe_url(url_m.group(1)) if url_m else None
        if not url:
            continue
        sources.append(
            {
                "id": sid.upper(),
                "title": title.strip(),
                "url": url,
                "notes": notes.strip(),
                "rights_note": "Not established in the guide.",
            }
        )
    cues = []
    for chapter, body in re.findall(
        r"^#{2,3}\s+(HOOK|CHAPTER\s+\d+).*?\n(.*?)(?=^#{2,3}\s+(?:HOOK|CHAPTER\s+\d+)\s*(?:[—–-].*)?\s*\n|\Z)",
        raw,
        re.M | re.S,
    ):
        placement_iter = []
        # Generic split: every numbered ### heading is a terminator, but only
        # true placement headings (Placement N or Narration beat with optional
        # BLOCKED) become cues. This keeps BLOCKED beats from being swallowed
        # and still excludes CapCut-insert cards like "Thaddeus Bullard".
        generic_places = re.findall(
            r"^###\s+(\d+)\.\s+(.*?)\n(.*?)(?=^###\s+\d+\.\s+|\Z)",
            body,
            re.M | re.S,
        )
        if generic_places:
            for num, title, block in generic_places:
                if re.match(
                    r"(?:Placement\s+\d+|(?:BLOCKED\s+[—–-]\s+)?Narration beat)",
                    title.strip(),
                    re.I,
                ):
                    placement_iter.append((num, block))
        if not placement_iter:
            new_places = re.findall(
                r"^###\s+(\d+)\.\s+(?:Placement\s+\d+|(?:BLOCKED\s+[—–-]\s+)?Narration beat).*?\n(.*?)(?=^###\s+\d+\.\s+(?:Placement|(?:BLOCKED\s+[—–-])?Narration beat)|\Z)",
                body,
                re.M | re.S,
            )
            if new_places:
                placement_iter = new_places
            else:
                placement_iter = re.findall(
                    r"^(\d+)\.\s+(\*\*At:\*\*.*?)(?=^\d+\.\s+\*\*At:|\Z)",
                    body,
                    re.M | re.S,
                )
        for number, block in placement_iter:
            fields = {}
            field_names = r"At|Show|Preview|Label|Care|Source[ _-]+ID|Your[ _-]+timing|Anchor[ _-]+check|Crop[ _-]+fill|Narration(?:[ _-]+unchanged)?|Alternatives?(?:[ _-]+(?:Label|Preview|Care))?|Fallback(?:[ _-]+(?:Label|Preview|Care))?|Alt(?:[ _-]+(?:Label|Preview|Care))?|If[ _-]+(?:unavailable|missing)|Fill(?:[ _-]+(?:hint|bucket))?|Audio[ _-]+break|Original[ _-]+audio|Sound[ _-]+break"
            for name, value in re.findall(
                r"\*\*("
                + field_names
                + r"):\*\*\s*(.*?)(?=\s*\*\*(?:"
                + field_names
                + r"):\*\*|\Z)",
                block,
                re.S | re.I,
            ):
                key = re.sub(r"[ _-]+", "_", name.lower())
                key = re.sub(
                    r"^(?:alternatives?|fallback|alt)(?=_|$)", "alternative", key
                )
                if key in ("if_unavailable", "if_missing"):
                    key = "alternative"
                fields[key] = value.strip()
            anchor = fields.get("at", "").strip('“”" ')
            if not anchor:
                raise ValueError("Every placement needs a quoted At phrase.")
            refs = list(
                dict.fromkeys(re.findall(r"`([A-Z][A-Z_-]*\d+)`", fields.get("preview", ""), re.I))
            )
            if not refs and fields.get("source_id"):
                m = re.search(r"\b([A-Z][A-Z_-]*\d+)\b", fields["source_id"], re.I)
                if m:
                    refs = [m.group(1).upper()]
            link = re.search(
                r"\[[^\]]+\]\((https?://[^\s)]+)\)", fields.get("preview", "")
            )
            fill_hint = basefill.parse_hint(fields.get("fill", ""))
            declared = re.sub(r"[`*]", "", fields.get("source_id", "")).strip().upper()
            if not refs and (
                fill_hint or declared in ("BASE", "NONE", "FILL", "BASE FILL")
            ):
                # Fill-only card: no clip exists for this stretch; the editor
                # fills it from the project's base images (see basefill.py).
                cues.append(
                    {
                        "id": "C" + str(int(number)).zfill(2),
                        "number": int(number),
                        "chapter": chapter_key(chapter),
                        "chapter_label": chapter,
                        "anchor": anchor,
                        "show": fields.get("show", ""),
                        "preview_raw": "",
                        "label": "",
                        "care": fields.get("care", ""),
                        "source_ids": [],
                        "source_id": "BASE",
                        "reference_url": None,
                        "suggested_windows": [],
                        "approximate": True,
                        "requires_stop": False,
                        "fill_only": True,
                        "fill": fill_hint,
                        "alternatives": [],
                        "alternative_instructions": "",
                        "alternative_permitted": False,
                        "alternative_visual_allowed": False,
                    }
                )
                continue
            if not refs:
                raise ValueError(f"Placement {number} has no source ID.")
            try:
                audio_break = audiobreak.parse(
                    fields.get("audio_break")
                    or fields.get("original_audio")
                    or fields.get("sound_break")
                )
            except ValueError as err:
                raise ValueError(f"Placement {number}: {err}") from None
            windows = []
            for a, b in re.findall(
                r"(\d+(?::\d+){1,2}(?:[.,]\d+)?)\s*[–—-]\s*(\d+(?::\d+){1,2}(?:[.,]\d+)?)",
                fields.get("preview", ""),
            ):
                start, end = stamp(a), stamp(b)
                if end <= start:
                    raise ValueError(
                        f"Placement {number} has a reversed preview range."
                    )
                windows.append({"start": start, "end": end})
            preview_segments = {}
            if len(refs) > 1 and re.search(
                r"\bor\b|alternatively", fields.get("preview", ""), re.I
            ):
                for fragment in re.split(
                    r"\bor\b|alternatively", fields.get("preview", ""), flags=re.I
                ):
                    ids = list(dict.fromkeys(re.findall(r"`([A-Z][A-Z_-]*\d+)`", fragment, re.I)))
                    if len(ids) == 1:
                        preview_segments[ids[0]] = fragment
                if refs[0] in preview_segments:
                    windows = []
                    for a, b in re.findall(
                        r"(\d+(?::\d+){1,2}(?:[.,]\d+)?)\s*[–—-]\s*(\d+(?::\d+){1,2}(?:[.,]\d+)?)",
                        preview_segments[refs[0]],
                    ):
                        start, end = stamp(a), stamp(b)
                        if end <= start:
                            raise ValueError(
                                f"Placement {number} has a reversed main preview range."
                            )
                        windows.append({"start": start, "end": end})
            cue = {
                "id": "C" + str(int(number)).zfill(2),
                "number": int(number),
                "chapter": chapter_key(chapter),
                "chapter_label": chapter,
                "anchor": anchor,
                "show": fields.get("show", ""),
                "preview_raw": fields.get("preview", ""),
                "label": fields.get("label", ""),
                "care": fields.get("care", ""),
                "source_ids": refs,
                "source_id": refs[0],
                "reference_url": safe_url(link[1]) if link else None,
                "suggested_windows": windows,
                "approximate": True,
                "requires_stop": bool(
                    re.search(
                        r"stop\s+(?:it\s+)?before",
                        fields.get("show", "") + " " + fields.get("care", ""),
                        re.I,
                    )
                ),
                "fill": fill_hint,
                "audio_break": audio_break,
            }
            # Explicit source-library alternatives may be inherited by its placements.
            # General research-intro mentions are deliberately NOT substitution rules.
            if not fields.get("alternative"):
                catalog = next(
                    (source for source in sources if source["id"] == refs[0]), None
                )
                if catalog:
                    inherited = {}
                    for name, value in re.findall(
                        r"\*\*("
                        + field_names
                        + r"):\*\*\s*(.*?)(?=\s*\*\*(?:"
                        + field_names
                        + r"|Rights|Checked):\*\*|\Z)",
                        catalog.get("notes", ""),
                        re.S | re.I,
                    ):
                        key = re.sub(r"[ _-]+", "_", name.lower())
                        key = re.sub(
                            r"^(?:alternatives?|fallback|alt)(?=_|$)",
                            "alternative",
                            key,
                        )
                        if key in ("if_unavailable", "if_missing"):
                            key = "alternative"
                        if key.startswith("alternative"):
                            inherited[key] = value.strip()
                    if inherited.get("alternative"):
                        fields.update(inherited)
                        cue["alternative_origin"] = "source-library"
            alt_text = fields.get("alternative", "")
            # Also recognize a positive, local conditional in Show/Care. Negative
            # prohibitions and general 'alternative case footage' are not permissions.
            if not alt_text:
                for sentence in re.split(
                    r"(?<=[.!?;])\s+|\n",
                    fields.get("show", "") + " " + fields.get("care", ""),
                ):
                    if re.search(
                        r"\bif\b.*(?:unavailable|missing|not available|cannot|can't).*(?:\buse\b|replace with|fallback)",
                        sentence,
                        re.I,
                    ):
                        use = re.search(
                            r"(?:\buse\b|replace with|fallback(?: to)?)\s+(.*)",
                            sentence,
                            re.I,
                        )
                        if use and not re.search(
                            r"(?:do not|don't|never)\s+use", sentence, re.I
                        ):
                            alt_text += " " + use[1]
            # Explicit 'S03 or S04' in Preview is a choice; multiple references
            # without 'or/alternative' are not automatically interchangeable.
            if len(refs) > 1 and re.search(
                r"\bor\b|alternative|fallback", fields.get("preview", ""), re.I
            ):
                alt_text += " " + " ".join(refs[1:])
            alt_preview = fields.get("alternative_preview", "")
            alt_ids = []
            for sentence in re.split(
                r"(?<=[.!?;])\s+|\n", alt_text + " " + alt_preview
            ):
                if re.search(
                    r"(?:do not|don't|never)\s+(?:use|substitute)|not\s+(?:an?\s+)?(?:alternative|substitute)|not permitted",
                    sentence,
                    re.I,
                ):
                    continue
                alt_ids.extend(
                    x.upper()
                    for x in re.findall(r"\b[A-Z][A-Z_-]*\d+\b", sentence, re.I)
                    if x.upper() != refs[0]
                )
            alt_ids = list(dict.fromkeys(alt_ids))
            alt_windows = []
            for a, b in re.findall(
                r"(\d+(?::\d+){1,2}(?:[.,]\d+)?)\s*[–—-]\s*(\d+(?::\d+){1,2}(?:[.,]\d+)?)",
                alt_preview or alt_text,
            ):
                start, end = stamp(a), stamp(b)
                if end <= start:
                    raise ValueError(
                        f"Placement {number} has a reversed alternative preview range."
                    )
                alt_windows.append({"start": start, "end": end})
            alt_link = re.search(
                r"\[[^\]]+\]\((https?://[^\s)]+)\)", alt_preview or alt_text
            )
            cue["alternative_instructions"] = alt_text.strip()
            cue["alternative_permitted"] = bool(alt_ids) or bool(
                alt_text.strip()
                and not re.search(
                    r"no (?:alternative|substitute)|(?:do not|don't|never)\s+(?:use|substitute)|not permitted",
                    alt_text,
                    re.I,
                )
            )
            cue["alternative_visual_allowed"] = bool(alt_ids) or bool(
                re.search(
                    r"portrait|photo|image|still|footage|video|source|clip|visual",
                    alt_text,
                    re.I,
                )
            )
            cue["alternatives"] = [
                {
                    "source_id": sid,
                    "media_kind": "image"
                    if re.search(r"portrait|photo|still|image", alt_text, re.I)
                    and not re.search(r"video|footage|clip", alt_text, re.I)
                    else "video"
                    if re.search(r"video|footage|clip", alt_text, re.I)
                    and not re.search(r"portrait|photo|still|image", alt_text, re.I)
                    else None,
                    "manual_only": bool(
                        re.search(
                            r"later chapters|only (?:for|in) chapter|not (?:for|in) chapter",
                            alt_text,
                            re.I,
                        )
                    ),
                    "label": fields.get("alternative_label", ""),
                    "care": fields.get("alternative_care", ""),
                    "instructions": alt_text.strip(),
                    "suggested_windows": alt_windows if len(alt_ids) == 1 else [],
                    "window_ambiguous": len(alt_ids) > 1 and bool(alt_windows),
                    "reference_url": safe_url(alt_link[1])
                    if alt_link and len(alt_ids) == 1
                    else None,
                }
                for sid in alt_ids
            ]
            if not alt_preview:
                for option in cue["alternatives"]:
                    fragment = preview_segments.get(option["source_id"])
                    if fragment:
                        option["suggested_windows"] = []
                        for a, b in re.findall(
                            r"(\d+(?::\d+){1,2}(?:[.,]\d+)?)\s*[–—-]\s*(\d+(?::\d+){1,2}(?:[.,]\d+)?)", fragment
                        ):
                            start, end = stamp(a), stamp(b)
                            if end <= start:
                                raise ValueError(
                                    f"Placement {number} has a reversed alternative preview range."
                                )
                            option["suggested_windows"].append(
                                {"start": start, "end": end}
                            )
                        option["window_ambiguous"] = False
                        option_link = re.search(
                            r"\[[^\]]+\]\((https?://[^\s)]+)\)", fragment
                        )
                        option["reference_url"] = (
                            safe_url(option_link[1]) if option_link else None
                        )
            cues.append(cue)
    if not cues:
        raise ValueError(
            "No placements found. Use chapter headings and numbered At / Show / Preview / Label / Care entries, as in your supplied guide."
        )
    footage_cues = [c for c in cues if not c.get("fill_only")]
    if len(footage_cues) > 300 or len(sources) > 200:
        raise ValueError("This version supports 300 guide placements and 200 sources.")
    if len(cues) - len(footage_cues) > 300:
        raise ValueError("This version supports 300 fill-only cards.")
    if len({c["id"] for c in cues}) != len(cues):
        raise ValueError("Placement numbers must be unique.")
    if len({s["id"] for s in sources}) != len(sources):
        raise ValueError("Source IDs must be unique.")
    guide_rules.complete_reference_rules(footage_cues, sources, stamp, safe_url)
    # Preserve exact IDs, including S01. Never silently turn S01 into S1.
    known = {s["id"] for s in sources}
    for cue in footage_cues:
        if cue["source_id"] not in known:
            sources.append(
                {
                    "id": cue["source_id"],
                    "title": cue["source_id"],
                    "url": cue["reference_url"],
                    "notes": "Source referenced by placement; catalog entry missing.",
                    "rights_note": "Not established.",
                }
            )
            known.add(cue["source_id"])
    for cue in footage_cues:
        for option in cue.get("alternatives", []):
            if option["source_id"] not in known:
                sources.append(
                    {
                        "id": option["source_id"],
                        "title": option["source_id"],
                        "url": option.get("reference_url"),
                        "notes": "Guide-named alternative; catalog entry missing.",
                        "rights_note": "Not established; choosing an alternative does not grant permission.",
                    }
                )
                known.add(option["source_id"])
    intro = raw.split("## Script-by-script placement")[0]
    boundaries = re.search(
        r"\*\*Standing boundaries:\*\*\s*(.*?)(?:\n\n|\Z)", intro, re.S
    )
    return {
        "filename": filename[:200],
        "raw": raw,
        "parser_version": 3,
        "sources": sources,
        "cues": cues,
        "boundaries": boundaries[1].strip()
        if boundaries
        else "Review all Care instructions before using source material.",
        "setup": basefill.parse_setup(raw, chapter_key),
        "base_files": basefill.parse_base_files(raw),
        "base_windows": basefill.parse_base_windows(raw),
        # v0.4.91 the guide's "## Soundbites" section (the re-cut tables): played in the edit
        **_guide_soundbites(raw),
        "hash": digest(raw),
    }


def _guide_soundbites(raw):
    section = recut.soundbite_section(raw)
    if not section.strip():
        return {}
    try:
        found = recut.parse(section)
    except (ValueError, TypeError, KeyError, IndexError):
        found = []
    keep = ("at", "until", "source_id", "video_id", "start", "end", "who", "words", "optional", "approximate", "rc", "cutaways")
    return {"soundbite_section": True, "soundbites": [{k: x.get(k) for k in keep} for x in found]}


def parse_timings(raw, filename):
    if len(raw) > 32000000:
        raise ValueError("Timing exports are limited to 32 million characters.")
    raw = raw.lstrip("\ufeff")
    entries = []
    source_kind = "json"
    if filename.lower().endswith(".json"):
        data = json.loads(raw)
        if timing_io.is_capcut(data):
            return timing_io.parse_capcut(data, filename, digest(raw))
        entries = (
            data.get("words", data.get("segments", []))
            if isinstance(data, dict)
            else data
        )
        if not isinstance(entries, list):
            raise ValueError("Timing JSON needs a words or segments list.")
    else:
        source_kind = "srt"
        for a, b, text in re.findall(
            r"(\d{1,2}:\d{2}:\d{2}[,.]\d{3})\s*-->\s*(\d{1,2}:\d{2}:\d{2}[,.]\d{3})[^\n]*\n(.*?)(?=\n\s*\n|\Z)",
            raw,
            re.S,
        ):
            entries.append(
                {
                    "start": stamp(a),
                    "end": stamp(b),
                    "text": re.sub(r"<[^>]+>", "", text).strip(),
                }
            )
    if not entries or len(entries) > 20000:
        raise ValueError("No usable timing entries, or more than 20,000 entries.")
    words = []
    last = 0
    for entry in entries:
        start, end = float(entry["start"]), float(entry["end"])
        if (
            not all(math.isfinite(v) for v in (start, end))
            or start < last - 0.01
            or end <= start
            or end > 21600
        ):
            raise ValueError(
                "Timing entries must be ordered, finite, and within six hours."
            )
        ts = tokens(str(entry.get("word", entry.get("text", ""))))
        n = len(ts)
        for i, t in enumerate(ts):
            words.append(
                {
                    "word": t[0],
                    "normalized": t[3],
                    "start": start + (end - start) * i / max(1, n),
                    "end": start + (end - start) * (i + 1) / max(1, n),
                }
            )
        last = end
    if not words:
        raise ValueError("The timing file contains no words.")
    return {
        "filename": timing_io.basename(filename),
        "words": words,
        "source_kind": source_kind,
        "duration": max(w["end"] for w in words),
        "captions": [
            {
                "start": float(e["start"]),
                "end": float(e["end"]),
                "text": str(e.get("text", e.get("word", ""))).strip(),
            }
            for e in entries
        ]
        if source_kind == "srt"
        else [],
        "captions_source": "srt" if source_kind == "srt" else None,
        "sources": [
            {
                "kind": source_kind,
                "filename": timing_io.basename(filename),
                "hash": digest(raw),
            }
        ],
        "hash": digest(raw),
        "precision": "word"
        if all("word" in e and len(tokens(str(e["word"]))) == 1 for e in entries)
        else "segment-interpolated",
    }


def state(project):
    return project.get("episode") or {
        "brief": DEFAULT_BRIEF,
        "bindings": {},
        "reviews": {},
    }


def import_document(project, role, raw, filename):
    if project.get("is_demo"):
        raise ValueError(
            "Create a new project; do not replace the fictional sample with a real case."
        )
    e = copy.deepcopy(state(project))
    if role == "script":
        parsed = parse_script(raw, filename)
        if e.get("script") and e["script"]["hash"] != parsed["hash"]:
            e["reviews"] = {}
        e["script"] = parsed
        project["script"] = parsed["text"]
        project["script_origin"] = "user"
        project["script_dirty"] = True
        project["script_approved_hash"] = None
    elif role == "guide":
        parsed = parse_guide(raw, filename)
        if parsed["hash"] != (e.get("guide") or {}).get("hash"):
            e["reviews"] = {}
            e["choices"] = {}
        e["guide"] = parsed
        # v0.4.91 the guide's soundbites join the Edit page's (your ticks and changes are kept)
        e["soundbites"] = soundbites.merge(
            e.get("soundbites") or [], parsed.get("soundbites") or [], "guide",
            soundbites.sources_map(project), {a["id"] for a in project.get("assets", [])},
        )
        if not e["soundbites"]:
            e.pop("soundbites", None)
        # Import as unreviewed reference records, not independently checked facts or licenses.
        existing = {s["id"]: s for s in project.get("sources", [])}
        for source in parsed["sources"]:
            if source["id"] not in existing:
                project["sources"].append(
                    {
                        "id": source["id"],
                        "title": source["title"],
                        "url": source["url"] or "",
                        "notes": "Imported from your editing guide; not independently verified by CASEFILE.\n"
                        + source["notes"],
                        "reviewed": False,
                        "origin": "editing-guide",
                    }
                )
            elif existing[source["id"]].get("url") != source.get("url"):
                raise ValueError(
                    "Source ID "
                    + source["id"]
                    + " already means a different source. Import this production pack into a new project."
                )
    elif role == "timings":
        e["timings"] = timing_io.combine(e.get("timings"), parse_timings(raw, filename))
    else:
        raise ValueError("Choose script, guide, or timings explicitly.")
    e.pop("timing_reviewed_digest", None)
    project["episode"] = e
    project["review"] = {**project["review"], "facts": False, "picture": False}
    return project


def _base_inputs(project):
    """Base-image inputs that change the plan; empty (digest-neutral) when unused."""
    e = state(project)
    items = basefill.pool(project)
    if not items and e.get("base_fill") is None and not e.get("base_seed"):
        return {}
    return {
        "base": {
            "on": e.get("base_fill") is not False,
            "seed": int(e.get("base_seed") or 1),
            "hold": e.get("base_hold"),
            "label": e.get("base_label") is not False,
            "pool": [
                [i["id"], i["name"], i["kind"], round(i["duration"], 2)] for i in items
            ],
        }
    }


def input_digest(project):
    e = state(project)
    voice = next(
        (
            a
            for a in project.get("assets", [])
            if a["id"] == project.get("narration_id")
        ),
        None,
    )
    return digest(
        {
            **({"choices": e["choices"]} if e.get("choices") else {}),
            **(
                {"guide_parser": e["guide"]["parser_version"]}
                if (e.get("guide") or {}).get("parser_version")
                else {}
            ),
            "script": (e.get("script") or {}).get("hash"),
            "guide": (e.get("guide") or {}).get("hash"),
            "timings": (e.get("timings") or {}).get("hash"),
            "voice": (voice or {}).get("id"),
            "duration": (voice or {}).get("duration"),
            "bindings": e.get("bindings", {}),
            "reviews": e.get("reviews", {}),
            **({"soundbites": e["soundbites"]} if e.get("soundbites") else {}),
            **_base_inputs(project),
            "linked_files": [
                {
                    "id": a["id"],
                    "kind": a.get("kind"),
                    "duration": a.get("duration"),
                    "video_duration": a.get("video_duration"),
                    "license": a.get("license", ""),
                }
                for a in project.get("assets", [])
                if a["id"]
                in {b.get("asset_id") for b in e.get("bindings", {}).values()}
            ],
        }
    )


def suggestions(project):
    e = state(project)
    assets = [a for a in project.get("assets", []) if a["kind"] in ("image", "video")]
    result = {}
    for source in (e.get("guide") or {}).get("sources", []):
        sid = source["id"]
        url = urlparse(source.get("url") or "")
        video_id = parse_qs(url.query).get("v", [None])[0]
        basename = url.path.rsplit("/", 1)[-1]
        candidates = [
            a["id"]
            for a in assets
            if re.search(
                r"(?<![A-Za-z0-9])" + re.escape(sid) + r"(?![A-Za-z0-9])",
                a["name"],
                re.I,
            )
            or (video_id and video_id in a["name"])
            or (basename and basename.lower() == a["name"].lower())
        ]
        if len(candidates) == 1:
            result[sid] = candidates[0]
    return result


def _source_ready(project, cue):
    if cue.get("fill_only"):
        return True, None, "Base-image fill; no source file needed."
    e = state(project)
    binding = e.get("bindings", {}).get(cue["source_id"], {})
    review = e.get("reviews", {}).get(cue["id"], {})
    asset = next(
        (a for a in project.get("assets", []) if a["id"] == binding.get("asset_id")),
        None,
    )
    if not asset or asset["kind"] not in ("image", "video"):
        return False, asset, "Upload and link the actual source file."
    if (
        cue.get("alternative_media_kind")
        and asset["kind"] != cue["alternative_media_kind"]
    ):
        return (
            False,
            asset,
            "The guide's alternative requires a different media type; do not replace a permitted portrait with arbitrary video.",
        )
    if asset["id"] in (project.get("narration_id"), project.get("music_id")):
        return (
            False,
            asset,
            "Keep source footage audio muted. Assign separate finished narration/music files.",
        )
    if not binding.get("rights_confirmed") or not str(asset.get("license", "")).strip():
        return (
            False,
            asset,
            "Record your reuse basis and confirm it for the linked file.",
        )
    if binding.get("rights_notes_hash") != digest(
        str(asset.get("license", "")).strip()
    ):
        return (
            False,
            asset,
            "The reuse notes changed. Reconfirm the recorded basis for this file.",
        )
    if (
        review.get("source_id") not in (None, cue["source_id"])
        or review.get("asset_id") not in (None, asset["id"])
        or (cue.get("using_alternative") and not review.get("source_id"))
    ):
        return (
            False,
            asset,
            "Review this alternative's own source window, label and Care; primary-source approval cannot be reused.",
        )
    if not review.get("reviewed"):
        return (
            False,
            asset,
            "Review this placement, its label, and all Care instructions.",
        )
    if cue.get("requires_stop") and review.get("narration_end") is None:
        return (
            False,
            asset,
            "This placement needs an explicit stop time in your narration.",
        )
    restriction = guide_rules.restriction_reason(e.get("guide") or {}, cue, binding)
    if restriction:
        return False, asset, restriction
    if asset["kind"] == "video":
        start, end = review.get("in"), review.get("out")
        if start is None or end is None:
            return (
                False,
                asset,
                "Approve exact in/out points in the uploaded file, not approximate web preview times.",
            )
        if (
            end - start < 0.5
            or start < 0
            or end
            > float(asset.get("video_duration") or asset.get("duration", 0)) + 0.001
        ):
            return (
                False,
                asset,
                "The approved window is outside this uploaded video or shorter than half a second.",
            )
    return (
        True,
        asset,
        "Producer-reviewed file and placement; not independently verified.",
    )


def _inspection_candidate(project, cue):
    """An explicitly unapproved source sample for inspection, never publication.

    Known guide/role restrictions and manually entered bounds still apply. We
    do not assert identity, factual context, licensing, privacy, or shot quality.
    """
    if cue.get("fill_only"):
        return {
            "usable": True,
            "asset_id": None,
            "window": None,
            "basis": "base-image fill",
            "status": "Base-image fill; no source file needed.",
            "reviewed": True,
        }
    e = state(project)
    binding = e.get("bindings", {}).get(cue["source_id"], {})
    review = e.get("reviews", {}).get(cue["id"], {})
    ready, asset, reason = _source_ready(project, cue)
    result = {
        "usable": False,
        "asset_id": (asset or {}).get("id"),
        "window": None,
        "basis": "",
        "status": reason,
        "reviewed": ready,
    }
    if not asset or asset.get("kind") not in ("image", "video"):
        return result
    if asset.get("available_on_server") is False:
        result["status"] = (
            "The uploaded copy is unavailable on this server. A linked name is not file bytes; choose the original again."
        )
        return result
    if (
        cue.get("alternative_media_kind")
        and asset["kind"] != cue["alternative_media_kind"]
    ):
        result["status"] = (
            "This linked media type does not match the guide's alternative instruction."
        )
        return result
    if asset["id"] in (project.get("narration_id"), project.get("music_id")):
        result["status"] = "Keep narration/music separate from muted source footage."
        return result
    restriction = guide_rules.restriction_reason(e.get("guide") or {}, cue, binding)
    if restriction:
        result["status"] = restriction
        return result
    if cue.get("requires_stop") and review.get("narration_end") is None:
        result["status"] = (
            "The guide requires an explicit narration stop before this source can appear, including in inspection."
        )
        return result
    if asset["kind"] == "image":
        result.update(
            usable=True,
            basis="reviewed photo" if ready else "unreviewed linked photo",
            status="Inspectable only; placement and reuse remain unapproved."
            if not ready
            else reason,
        )
        return result
    duration = float(asset.get("video_duration") or asset.get("duration", 0))
    if (
        review.get("source_id") not in (None, cue["source_id"])
        or review.get("asset_id") not in (None, asset["id"])
        or (cue.get("using_alternative") and not review.get("source_id"))
    ):
        review = {
            k: v for k, v in review.items() if k in ("narration_start", "narration_end")
        }
    if cue.get("window_ambiguous") and not ("in" in review and "out" in review):
        result["status"] = (
            "The alternative has ambiguous source ranges. Select its own local in/out window."
        )
        return result
    if "in" in review or "out" in review:
        start, end = review.get("in"), review.get("out")
        basis = (
            "reviewed source window"
            if ready
            else "manually entered, unapproved source window"
        )
        if start is None or end is None:
            result["status"] = (
                "Complete both local source in/out values; partial manual bounds will not be guessed."
            )
            return result
    elif cue.get("suggested_windows"):
        fit = next(
            (
                w
                for w in cue["suggested_windows"]
                if 0 <= w["start"] < w["end"] <= duration + 0.001
                and w["end"] - w["start"] >= 0.5
            ),
            None,
        )
        if not fit:
            result["status"] = (
                "Guide preview times do not fit this uploaded file. Set its local source in/out; no excerpt offset was guessed."
            )
            return result
        start, end = fit["start"], fit["end"]
        basis = "approximate guide preview window; unapproved"
    else:
        start, end = 0.0, min(duration, 5.0)
        basis = "opening source sample only; not a guide-selected or approved shot"
    if (
        not all(math.isfinite(float(t)) for t in (start, end))
        or start < 0
        or end - start < 0.5
        or end > duration + 0.001
    ):
        result["status"] = (
            "Source window is outside this file or shorter than half a second."
        )
        return result
    result.update(
        usable=True,
        window={"in": float(start), "out": float(end)},
        basis=basis,
        status="Inspectable only; identity, source window, Care, and reuse still need human review."
        if not ready
        else reason,
    )
    return result


def source_options(project, cue):
    options = [
        {
            "source_id": cue.get("primary_source_id", cue["source_id"]),
            "kind": "primary",
            "label": cue.get("primary_label", cue.get("label", "")),
            "suggested_windows": cue.get(
                "primary_windows", cue.get("suggested_windows", [])
            ),
            "care": "",
            "instructions": "Main source specified by guide.",
            "reference_url": cue.get("primary_reference_url", cue.get("reference_url")),
        }
    ]
    for alt in cue.get("alternatives", []):
        options.append({**alt, "kind": "alternative"})
    if (
        cue.get("alternative_permitted")
        and cue.get("alternative_visual_allowed")
        and not cue.get("alternatives")
    ):
        # A textual portrait/footage rule does not authorize an automatic random
        # source. Only an explicit user choice from the guide catalog may resolve it.
        for source in (state(project).get("guide") or {}).get("sources", []):
            if source["id"] != options[0]["source_id"]:
                options.append(
                    {
                        "source_id": source["id"],
                        "kind": "alternative",
                        "manual_only": True,
                        "media_kind": "image"
                        if re.search(
                            r"portrait|photo|still|image",
                            cue["alternative_instructions"],
                            re.I,
                        )
                        and not re.search(
                            r"video|footage|clip", cue["alternative_instructions"], re.I
                        )
                        else None,
                        "label": "",
                        "suggested_windows": [],
                        "care": "",
                        "reference_url": source.get("url"),
                        "instructions": cue["alternative_instructions"],
                    }
                )
    return options


def resolve_cue(project, cue):
    if cue.get("_resolved"):
        return cue
    if cue.get("fill_only"):
        return {
            **cue,
            "_resolved": True,
            "primary_source_id": "BASE",
            "primary_label": "",
            "primary_windows": [],
            "primary_reference_url": None,
            "using_alternative": False,
            "selection_mode": "auto",
            "source_choices": [],
            "window_ambiguous": False,
            "alternative_media_kind": None,
            "selection_reason": "Base-image fill: no source file is needed.",
        }
    options = source_options(project, cue)
    choice = state(project).get("choices", {}).get(cue["id"], {})
    mode = choice.get("mode", "auto")
    candidates = (
        options[:1]
        if mode == "primary"
        else [
            o
            for o in options
            if o["source_id"] == choice.get("source_id") and o["kind"] == "alternative"
        ]
        if mode == "alternative"
        else [o for o in options if not o.get("manual_only")]
    )
    if not candidates:
        candidates = options[:1]
    resolved = []
    for option in candidates:
        item = copy.deepcopy(cue)
        alternate = option["kind"] == "alternative"
        item.update(
            _resolved=True,
            primary_source_id=cue["source_id"],
            primary_label=cue.get("label", ""),
            primary_windows=cue.get("suggested_windows", []),
            primary_reference_url=cue.get("reference_url"),
            source_id=option["source_id"],
            using_alternative=alternate,
            selection_mode=mode,
            source_choices=options,
            suggested_windows=option.get("suggested_windows", []),
            window_ambiguous=option.get("window_ambiguous", False),
            reference_url=option.get("reference_url"),
            alternative_media_kind=option.get("media_kind") if alternate else None,
        )
        if alternate:
            item["requires_stop"] = cue.get("requires_stop", False) or bool(
                re.search(
                    r"stop\s+(?:it\s+)?before",
                    option.get("care", "") + " " + option.get("instructions", ""),
                    re.I,
                )
            )
            item["label"] = (
                choice.get("label")
                or option.get("label")
                or f"GUIDE ALTERNATIVE {option['source_id']} — NOT PRIMARY EVENT FOOTAGE"
            )
            item["care"] = (
                cue.get("care", "")
                + "\nAlternative instruction: "
                + option.get("instructions", "")
                + " "
                + option.get("care", "")
            )
        preview = _inspection_candidate(project, item)
        item["selection_reason"] = (
            "Main source available for inspection."
            if not alternate
            else "Guide-permitted alternative selected by user."
            if mode == "alternative"
            else "Main source missing/unusable; using a linked guide-permitted alternative."
        )
        resolved.append(item)
        if mode != "auto" or preview["usable"]:
            return item
    result = resolved[0]
    if len(options) > 1:
        result["selection_reason"] = (
            "No usable linked main or permitted automatic alternative; link a file or choose a guide-permitted option."
        )
    return result


def source_ready(project, cue):
    return _source_ready(project, resolve_cue(project, cue))


def inspection_candidate(project, cue):
    return _inspection_candidate(project, resolve_cue(project, cue))


def choose_source(project, cue_id, fields):
    if set(fields) - {"mode", "source_id", "label"}:
        raise ValueError("Unsupported source-choice field.")
    e = copy.deepcopy(state(project))
    raw = next(
        (c for c in (e.get("guide") or {}).get("cues", []) if c["id"] == cue_id), None
    )
    if not raw:
        raise ValueError("Unknown guide placement.")
    old = resolve_cue(project, raw)
    choice = e.setdefault("choices", {}).get(cue_id, {"mode": "auto"}).copy()
    choice.update(fields)
    if choice["mode"] not in ("auto", "primary", "alternative"):
        raise ValueError("Choose automatic, main or a guide-permitted alternative.")
    if choice["mode"] == "alternative":
        permitted = {
            o["source_id"]
            for o in source_options(project, raw)
            if o["kind"] == "alternative"
        }
        if choice.get("source_id") not in permitted:
            raise ValueError(
                "This source is not an alternative permitted by this placement's guide."
            )
    else:
        choice.pop("source_id", None)
    if "label" in choice:
        choice["label"] = str(choice["label"]).strip()[:240]
    e["choices"][cue_id] = choice
    project["episode"] = e
    new = resolve_cue(project, raw)
    review = e.setdefault("reviews", {}).get(cue_id, {})
    if old["source_id"] != new["source_id"]:
        e["reviews"][cue_id] = {
            k: v for k, v in review.items() if k in ("narration_start", "narration_end")
        }
    elif old["label"] != new["label"]:
        review["reviewed"] = False
    e.pop("timing_reviewed_digest", None)
    project["review"]["picture"] = False
    project["review"]["rights"] = False
    return project


def analyze(project):
    e = state(project)
    script, guide, timing = e.get("script"), e.get("guide"), e.get("timings")
    voice = next(
        (
            a
            for a in project.get("assets", [])
            if a["id"] == project.get("narration_id")
            and a.get("has_audio", a["kind"] == "audio")
            and float(a.get("duration", 0)) > 0
        ),
        None,
    )
    music = next(
        (a for a in project.get("assets", []) if a["id"] == project.get("music_id")),
        None,
    )
    total_words = (script or {}).get("word_count", 0)
    duration = float(
        (voice or {}).get("duration")
        or (timing or {}).get("duration")
        or total_words / 145 * 60
    )
    duration_basis = (
        "recording" if voice else "timing-export" if timing else "script-estimate"
    )
    ts = tokens(script["text"]) if script else []
    reference = [t[3] for t in ts]
    errors, placements = [], []
    points = {0: 0.0, len(ts): duration}
    timed = set()
    alignment = None
    candidates = {}
    word_match_percent = 0.0
    if timing and ts and timing.get("source_kind") == "capcut":
        alignment = timing_io.align(script["text"], ts, timing)
        for i, anchor in alignment["anchors"].items():
            points[i] = anchor["start"]
            timed.add(i)
            if anchor["review_required"]:
                candidates[i] = anchor
        word_match_percent = alignment["match_percent"]
    elif timing and ts:
        for block in difflib.SequenceMatcher(
            None,
            reference,
            [w["normalized"] for w in timing["words"]],
            autojunk=len(ts) > 1000,
        ).get_matching_blocks():
            for j in range(block.size):
                points[block.a + j] = timing["words"][block.b + j]["start"]
                timed.add(block.a + j)
        word_match_percent = round(len(timed) / max(1, len(ts)) * 100, 1)
    if timing and ts and word_match_percent < 70:
        errors.append(
            "The timing file matches less than 70% of the script. Replace it with timings for this recording or remove it and use reviewed estimates."
        )
    sections = {
        section["key"]: section for section in (script or {}).get("sections", [])
    }
    last_word = {}
    for original in (guide or {}).get("cues", []):
        cue = resolve_cue(project, original)
        item = copy.deepcopy(cue)
        section = sections.get(cue["chapter"])
        needles = [t[3] for t in tokens(cue["anchor"])]
        matches = []
        if section:
            lo, hi = section["word_start"], section["word_end"]
            for i in range(
                max(lo, last_word.get(cue["chapter"], lo)), hi - len(needles) + 1
            ):
                if reference[i : i + len(needles)] == needles:
                    matches.append(i)
        else:
            # Fallback for single-section scripts: search across the whole narration
            # while still respecting order to avoid reusing earlier words.
            fallback_lo = last_word.get("_global", 0)
            for i in range(fallback_lo, len(reference) - len(needles) + 1):
                if reference[i : i + len(needles)] == needles:
                    matches.append(i)
        idx = matches[0] if len(matches) == 1 else None
        if idx is not None and not section:
            last_word["_global"] = idx + len(needles)
        review = e.get("reviews", {}).get(cue["id"], {})
        item.update(
            matched=idx is not None,
            ambiguous=len(matches) > 1,
            word_index=idx,
            review=review,
        )
        if idx is not None:
            last_word[cue["chapter"]] = idx + 1
            if "narration_start" in review:
                points[idx] = review["narration_start"]
            item["timing_review_required"] = (
                idx in candidates and "narration_start" not in review
            )
            item["timing_source"] = (
                "manual"
                if "narration_start" in review
                else "word boundary; text review"
                if idx in candidates
                else "provided word boundary"
                if alignment and idx in timed
                else "timing file (segment estimate)"
                if idx in timed and timing.get("precision") == "segment-interpolated"
                else "timing file"
                if idx in timed
                else "estimated"
            )
        ready, asset, message = source_ready(project, cue)
        item.update(
            ready=ready, asset_id=(asset or {}).get("id"), status_detail=message
        )
        if cue.get("audio_break"):
            item["audio_break"] = cue["audio_break"]
            item["audio_cleared"] = (
                (state(project).get("bindings") or {})
                .get(cue["source_id"], {})
                .get("audio_cleared")
                is True
            )
        candidate = inspection_candidate(project, cue)
        item.update(
            inspection_ready=candidate["usable"],
            inspection_status=candidate["status"],
            inspection_window=candidate["window"],
            inspection_basis=candidate["basis"],
        )
        placements.append(item)
    ordered = sorted(points.items())
    if any(not math.isfinite(t) or t < 0 or t > duration for _, t in ordered) or any(
        b[1] <= a[1] for a, b in zip(ordered, ordered[1:])
    ):
        errors.append(
            "Narration timing anchors are out of order or outside the audio duration. Correct the manual positions or the supplied timing file."
        )
    clock = [0.0] * len(ts)
    for (a, ta), (b, tb) in zip(ordered, ordered[1:]):
        for i in range(a, b):
            clock[i] = ta + (tb - ta) * (i - a) / max(1, b - a)
    for item in placements:
        idx = item["word_index"]
        item["narration_start"] = clock[idx] if idx is not None else None
        stop = item["review"].get("narration_end")
        if (
            stop is not None
            and idx is not None
            and (stop < clock[idx] + 0.5 or stop > duration + 1 / FPS)
        ):
            errors.append(
                f"{item['id']}: the visual stop must be after its cue by at least half a second, and within the narration."
            )
    matched = sum(c["matched"] for c in placements)
    if script and guide and matched != len(placements):
        errors.append(
            "Some At phrases are missing or ambiguous within their chapter. Do not guess their placement."
        )
    starts = [c["narration_start"] for c in placements if c["matched"]]
    if any(v >= duration for v in starts) or starts != sorted(starts):
        errors.append(
            "Narration cue times are out of order or outside the audio duration."
        )
    if (
        timing
        and voice
        and timing.get("source_kind") == "capcut"
        and abs(timing["duration"] - duration) > 0.05
    ):
        errors.append(
            "The recording duration differs from the CapCut narration timeline by more than 50 ms. Upload the exact matching recording or re-export its timings; no offset/stretch was guessed."
        )
    if timing and voice and max(w["end"] for w in timing["words"]) > duration + 0.05:
        errors.append("The timing file extends beyond the selected narration.")
    used = {
        c.get("primary_source_id", c["source_id"])
        for c in placements
        if not c.get("fill_only")
    }
    option_ids = {
        o["source_id"] for c in placements for o in c.get("source_choices", [])
    } | {r["source_id"] for c in placements for r in c.get("additional_previews", [])}
    assets = {
        a["id"] for a in project.get("assets", []) if a["kind"] in ("image", "video")
    }
    bindings = e.get("bindings", {})
    return {
        "has_script": bool(script),
        "has_guide": bool(guide),
        "has_voice": bool(voice),
        "voice_id": (voice or {}).get("id"),
        "has_music": bool(music),
        "word_count": total_words,
        "duration": duration,
        "duration_estimated": not bool(voice),
        "duration_basis": duration_basis,
        "timing_precision": (timing or {}).get("precision"),
        "transcript_reviewed": e.get("transcript_reviewed_digest")
        == input_digest(project),
        "imported_caption_count": len((timing or {}).get("captions", [])),
        "transcript_comparison": {
            k: v for k, v in (alignment or {}).items() if k != "anchors"
        },
        "timing_candidate_cues": [
            c["id"] for c in placements if c.get("timing_review_required")
        ],
        "sections": (script or {}).get("sections", []),
        "placements": placements,
        "cue_count": len(placements),
        "matched_cues": matched,
        "ready_cues": sum(c["ready"] for c in placements),
        "inspection_cues": sum(c["inspection_ready"] for c in placements),
        "source_count": len((guide or {}).get("sources", [])),
        "used_source_count": len(used),
        "source_option_ids": sorted(option_ids),
        "alternative_cues": sum(c.get("using_alternative", False) for c in placements),
        "placements_with_files": sum(bool(c.get("asset_id")) for c in placements),
        "linked_source_count": sum(
            bindings.get(s, {}).get("asset_id") in assets for s in used
        ),
        "suggestions": suggestions(project),
        "timing_word_match_percent": word_match_percent,
        "timing_reviewed": e.get("timing_reviewed_digest") == input_digest(project),
        "plan_current": bool(
            e.get("plan")
            and e["plan"].get("input_digest") == input_digest(project)
            and e["plan"].get("timeline_digest")
            == timeline_digest(project.get("scenes", []))
        ),
        "errors": errors,
        "boundaries": (guide or {}).get("boundaries"),
        "brief": e.get("brief", DEFAULT_BRIEF),
        "rights_disclaimer": "Source links and imported research claims are not permissions or independent verification. Source audio stays muted.",
        "word_clock": clock,
    }


def review_cue(project, cue_id, fields):
    e = copy.deepcopy(state(project))
    cue = next(
        (c for c in (e.get("guide") or {}).get("cues", []) if c["id"] == cue_id), None
    )
    if not cue:
        raise ValueError("Unknown guide placement.")
    allowed = {"reviewed", "in", "out", "narration_start", "narration_end"}
    if set(fields) - allowed:
        raise ValueError("Unsupported placement review field.")
    existing = e.setdefault("reviews", {}).get(cue_id, {})
    selected = resolve_cue(project, cue)
    selected_binding = e.get("bindings", {}).get(selected["source_id"], {})
    existing.update(
        source_id=selected["source_id"], asset_id=selected_binding.get("asset_id")
    )
    for key, value in fields.items():
        if key == "reviewed":
            existing[key] = value is True
        elif value is None:
            existing.pop(key, None)
        else:
            v = float(value)
            if not math.isfinite(v) or v < 0 or v > 21600:
                raise ValueError("Timestamps must be between zero and six hours.")
            existing[key] = v
    e["reviews"][cue_id] = existing
    project["episode"] = e
    if existing.get("reviewed"):
        okay, _, message = source_ready(project, cue)
        if not okay:
            raise ValueError(message)
    e.pop("timing_reviewed_digest", None)
    project["review"]["picture"] = False
    return project


def bind_source(project, source_id, fields):
    e = copy.deepcopy(state(project))
    if source_id not in {s["id"] for s in (e.get("guide") or {}).get("sources", [])}:
        raise ValueError("Unknown guide source.")
    if set(fields) - {
        "asset_id",
        "rights_confirmed",
        "license",
        "contains_residence",
        "audio_cleared",
    }:
        raise ValueError("Unsupported source binding field.")
    binding = e.setdefault("bindings", {}).get(source_id, {})
    if "asset_id" in fields:
        a = next(
            (
                a
                for a in project.get("assets", [])
                if a["id"] == fields["asset_id"] and a["kind"] in ("image", "video")
            ),
            None,
        )
        if fields["asset_id"] is not None and not a:
            raise ValueError("Choose an uploaded image/video file.")
        if binding.get("asset_id") != fields["asset_id"]:
            binding = {"asset_id": fields["asset_id"], "rights_confirmed": False}
            for cue in e["guide"]["cues"]:
                if source_id in {o["source_id"] for o in source_options(project, cue)}:
                    prior = e.setdefault("reviews", {}).get(cue["id"], {})
                    clock_only = {
                        k: v
                        for k, v in prior.items()
                        if k in ("narration_start", "narration_end")
                    }
                    if clock_only:
                        e["reviews"][cue["id"]] = clock_only
                    else:
                        e["reviews"].pop(cue["id"], None)
    a = next(
        (a for a in project.get("assets", []) if a["id"] == binding.get("asset_id")),
        None,
    )
    if "license" in fields:
        if not a:
            raise ValueError("Link a source file before recording its rights notes.")
        a["license"] = str(fields["license"])[:10000]
        binding["rights_confirmed"] = False
        binding.pop("audio_cleared", None)
    if "rights_confirmed" in fields:
        if fields["rights_confirmed"] and (
            not a or not str(a.get("license", "")).strip()
        ):
            raise ValueError(
                "Record the permission/license or reviewed reuse basis before confirming it."
            )
        binding["rights_confirmed"] = fields["rights_confirmed"] is True
        if binding["rights_confirmed"]:
            binding["rights_notes_hash"] = digest(str(a.get("license", "")).strip())
        else:
            binding.pop("audio_cleared", None)
    if "audio_cleared" in fields:
        if fields["audio_cleared"] is True:
            if not a:
                raise ValueError("Link a source file before clearing its original audio.")
            if not binding.get("rights_confirmed"):
                raise ValueError(
                    "Record and confirm the file's reuse basis before clearing its original audio."
                )
            if a.get("kind") != "video" or not a.get("has_audio"):
                raise ValueError("This file has no audio track to play.")
            binding["audio_cleared"] = True
        else:
            binding.pop("audio_cleared", None)
    if "contains_residence" in fields:
        binding["contains_residence"] = fields["contains_residence"] is True
    e["bindings"][source_id] = binding
    e.pop("timing_reviewed_digest", None)
    project["episode"] = e
    project["review"]["rights"] = False
    project["review"]["picture"] = False
    return project


def resolve_automatic_source_links(project):
    """Resolve available guide choices, including files placed under the wrong main.

    Guide IDs and rules are project-local. Filenames are source-ID hints, not
    identity or rights verification. Inferred candidates remain unapproved.
    """
    guide = state(project).get("guide") or {}
    known = {source["id"] for source in guide.get("sources", [])}
    assets = {
        asset["id"]: asset
        for asset in project.get("assets", [])
        if asset.get("kind") in ("image", "video")
        and asset.get("available_on_server") is not False
    }
    # A permitted alternative that has been uploaded should not need a separate
    # matching click. Preserve an existing usable explicit binding, not a ghost.
    eligible = {**project, "assets": list(assets.values())}
    for sid, aid in suggestions(eligible).items():
        existing = state(project).get("bindings", {}).get(sid, {}).get("asset_id")
        if existing not in assets:
            bind_source(project, sid, {"asset_id": aid})
    changes = []
    handled = set()
    for cue in guide.get("cues", []):
        primary = cue["source_id"]
        if primary in handled:
            continue
        binding = state(project).get("bindings", {}).get(primary, {})
        asset = assets.get(binding.get("asset_id"))
        if not asset:
            continue
        options = [
            o
            for o in source_options(project, cue)
            if o["kind"] == "alternative" and not o.get("manual_only")
        ]
        hints = {
            x.upper()
            for x in re.findall(
                r"(?<![A-Za-z0-9])([A-Z][A-Z_-]*\d+)(?![A-Za-z0-9])", asset.get("name", ""), re.I
            )
        } & known
        candidates = [o for o in options if hints == {o["source_id"]}]
        if not candidates and not hints:
            reference = next(
                (
                    r
                    for r in cue.get("reference_previews", [])
                    if r["source_id"] == primary
                ),
                None,
            )
            if (
                reference
                and reference.get("suggested_windows")
                and asset["kind"] == "image"
            ):
                kind_options = [o for o in options if o.get("media_kind") == "image"]
                same_file = [
                    o
                    for o in kind_options
                    if state(project)
                    .get("bindings", {})
                    .get(o["source_id"], {})
                    .get("asset_id")
                    == asset["id"]
                ]
                candidates = same_file or (
                    kind_options
                    if len({o["source_id"] for o in kind_options}) == 1
                    else []
                )
        permitted = {o["source_id"] for o in candidates}
        if len(permitted) == 1:
            alternative = next(iter(permitted))
            affected = [
                c["id"]
                for c in guide["cues"]
                if c["source_id"] == primary
                and alternative
                in {
                    o["source_id"]
                    for o in source_options(project, c)
                    if o["kind"] == "alternative"
                }
            ]
            bind_source(project, alternative, {"asset_id": asset["id"]})
            bind_source(project, primary, {"asset_id": None})
            changes.append(
                {
                    "main_source": primary,
                    "alternative_source": alternative,
                    "asset_id": asset["id"],
                    "placements": affected,
                    "action": "use_guide_alternative",
                    "reason": "An uploaded guide-permitted alternative was filed as the main; its own ranges, label and Care apply. Identity/reuse remain unapproved.",
                }
            )
            handled.add(primary)
    if changes:
        e = state(project)
        e["automatic_source_resolution"] = (
            e.get("automatic_source_resolution", []) + changes
        )[-20:]
    return changes


def build(project, allow_placeholders=False, inspection=False, _fill_boost=0):
    if inspection:
        resolve_automatic_source_links(project)
    report = analyze(project)
    e = state(project)
    if not report["has_script"] or not report["has_guide"]:
        raise ValueError(
            "Import the narration script and editing guide in their separate cards first."
        )
    if report["errors"]:
        raise ValueError(" ".join(report["errors"]))
    available = report["inspection_cues"] if inspection else report["ready_cues"]
    if report["cue_count"] != available and not allow_placeholders:
        raise ValueError(
            "Some source files or placement approvals are missing. Resolve them or explicitly allow marked gaps for a review-only plan."
        )
    target = math.ceil(report["duration"] * FPS - 1e-8)
    if target < 12 or target > 5400 * FPS:
        raise ValueError(
            "The episode duration must be between half a second and 90 minutes."
        )
    script = e["script"]
    ts = tokens(script["text"])
    N = len(ts)
    # Use one monotone word clock for cue and chapter positions. Chapter estimates
    # must never compete with supplied word/segment times or manual anchors.
    clock = report["word_clock"]
    events = {0: {"chapter": script["sections"][0], "cue": None}}
    for section in script["sections"]:
        frame = round(clock[section["word_start"]] * FPS)
        events[frame] = {"chapter": section, "cue": None}
    for cue in report["placements"]:
        frame = round(cue["narration_start"] * FPS)
        section = next((s for s in script["sections"] if s["key"] == cue["chapter"]), None)
        if section is None:
            section = script["sections"][0]
        if frame in events and events[frame].get("cue"):
            raise ValueError(
                "Two guide cues have the same frame. Set distinct narration start times."
            )
        events[frame] = {"chapter": section, "cue": cue}
    # v0.4.87: a lead-in shorter than a usable shot (the breath before the first
    # word, under 12 frames) is not a scene of its own: the first placement starts
    # at 0:00. It used to become a 1-11 frame base-picture scene: a flash at the
    # start of the film, and at 1-2 frames a final render that was refused. The
    # producer had to type 0 into the first placement ("step 8") by hand.
    lead = min((f for f, ev in events.items() if ev["cue"]), default=None)
    if lead is not None and 0 < lead < 12 and not events[0]["cue"]:
        events[0] = events.pop(lead)
    boundaries = sorted(set(events) | {target})
    cue_stops = {}
    scenes = []
    gap_frames = 0
    # Base-image fill (see basefill.py): relevant, seeded cover for stretches
    # with no clip. Disabled when the project has no BASE- files.
    base_items = basefill.pool(project)
    planner = None
    fill_hold = min(
        14.0,
        max(3.0, float(e.get("base_hold") or basefill.DEFAULT_MAX_HOLD)) + _fill_boost,
    )
    fill_target = min(fill_hold - 1.0, basefill.DEFAULT_TARGET + _fill_boost)
    if basefill.enabled(project, base_items):
        planner = basefill.Planner(
            base_items,
            (e.get("guide") or {}).get("setup") or {},
            seed=int(e.get("base_seed") or 1),
            label=e.get("base_label") is not False,
        )
    cut_frames = sorted(
        {
            round(c["start"] * FPS)
            for c in (e.get("timings") or {}).get("captions", [])
        }
    )
    min_fill_frames = 10
    audio_breaks = []
    audio_skipped = []
    # v0.4.91 soundbites placed on the Edit page: the narration stops at each one's
    # narration point, the clip plays, and the narration continues from its resume point
    # (skipping the narrator's version of the quote when the two differ).
    bites, bites_skipped = soundbites.plan(project, target)
    skips = soundbites.skip_ranges(bites)
    split_frames = sorted({f for b in bites for f in (b["at"], b["resume"]) if 0 < f < target})

    def scene_captions(cursor, stop):
        out = []
        for c in (e.get("timings") or {}).get("captions", []):
            if not (c["start"] < stop / FPS and c["end"] > cursor / FPS):
                continue
            text = c["text"]
            if skips and soundbites.overlaps(c, skips):
                # the narrator's skipped words leave the caption too
                text = soundbites.trim_caption(c, cursor / FPS, stop / FPS, skips)
                if not text:
                    continue
            out.append(
                {
                    "start": max(c["start"], cursor / FPS) - cursor / FPS,
                    "end": min(c["end"], stop / FPS) - cursor / FPS,
                    "text": text,
                }
            )
        return out

    def push(
        start,
        end,
        chapter,
        cue,
        asset=None,
        trim=0,
        source_label="",
        unreviewed=False,
        window_basis="",
        source_crop_end=None,
        fill=None,
    ):
        nonlocal gap_frames
        if end <= start:
            return
        cursor = start
        while cursor < end:
            stop = min(
                end,
                cursor + 30 * FPS,
                next((f for f in split_frames if f > cursor), end),
            )
            indices = [i for i, t in enumerate(clock) if cursor / FPS <= t < stop / FPS]
            if indices:
                a, b = indices[0], indices[-1]
                text = script["text"][
                    (0 if a == 0 else ts[a][1]) : (
                        ts[b + 1][1] if b + 1 < N else len(script["text"])
                    )
                ].strip()
            else:
                text = ""
            chosen = None
            if fill is not None and planner is not None and not asset:
                chosen = planner.choose(
                    text,
                    fill.get("hint"),
                    chapter["key"],
                    cursor / FPS,
                    (stop - cursor) / FPS,
                    reason=fill.get("reason", "gap"),
                    cue_id=cue["id"] if cue else None,
                )
            cur_asset, cur_trim = asset, trim
            cur_label, cur_crop_end = source_label, source_crop_end
            if chosen:
                cur_asset = {"id": chosen["asset_id"], "kind": chosen["kind"]}
                cur_trim, cur_label = chosen["trim"], chosen["label"]
                cur_crop_end = chosen["source_crop_end"]
            scene = {
                "id": store.uid(),
                "title": (
                    "Base image · " + basefill.BUCKETS[chosen["meta"]["bucket"]]
                    if chosen
                    else cue["anchor"][:75]
                    if cue
                    else "Visual needed before the next guide cue"
                ),
                "chapter": chapter["title"],
                "narration": text,
                "source_ids": [],
                "duration": (stop - cursor) / FPS,
                "audio_start": cursor / FPS,
                "audio_duration": (stop - cursor) / FPS,
                "asset_id": cur_asset["id"] if cur_asset else None,
                "trim_start": (
                    cur_trim + (cursor - start) / FPS
                    if cur_asset and cur_asset["kind"] == "video" and not chosen
                    else cur_trim
                    if chosen and cur_asset["kind"] == "video"
                    else (trim if cue and not chosen else 0)
                ),
                "motion": chosen["motion"]
                if chosen
                else "slow-zoom"
                if cur_asset and cur_asset["kind"] == "image"
                else "none",
                "transition": "cut",
                "show_title": False,
                "timing": "imported-captions"
                if (e.get("timings") or {}).get("captions")
                else "estimated",
                "captions_exact": bool((e.get("timings") or {}).get("captions")),
                "captions": scene_captions(cursor, stop),
                "guide_cue_id": cue["id"] if cue else None,
                "guide_source_id": None
                if chosen
                else cue["source_id"]
                if cue
                else None,
                "guide_gap": not bool(cur_asset),
                "source_label": cur_label if cur_asset else "",
                "source_crop_end": cur_crop_end,
            }
            if chosen:
                scene["base_fill"] = {**chosen["meta"], "reason": fill.get("reason", "gap")}
            if cue and cue.get("using_alternative") and not chosen:
                scene.update(
                    guide_primary_source_id=cue["primary_source_id"],
                    guide_alternative=True,
                )
            if inspection:
                scene.update(
                    inspection_only=True,
                    guide_unreviewed=bool(cur_asset and unreviewed and not chosen),
                    source_window_basis=window_basis if cur_asset and not chosen else "",
                )
            scenes.append(scene)
            if not cur_asset:
                gap_frames += stop - cursor
            cursor = stop

    def push_span(start, end, chapter, cue, reason, **kw):
        """Cover [start, end) from the base pool when possible, else a gap."""
        hint = (cue or {}).get("fill")
        if planner is None:
            push(start, end, chapter, cue, **kw)
            return
        prev = scenes[-1] if scenes else None
        if (
            end - start < min_fill_frames
            and prev
            and prev.get("base_fill")
            and prev.get("asset_id")
            and prev.get("source_crop_end") is None
        ):
            # A few leftover frames at a boundary continue the previous still
            # instead of flashing a different image.
            push(
                start,
                end,
                chapter,
                cue,
                {"id": prev["asset_id"], "kind": "image"},
                0,
                prev.get("source_label", ""),
            )
            scenes[-1]["base_fill"] = dict(prev["base_fill"])
            scenes[-1]["motion"] = prev["motion"]
            scenes[-1]["guide_source_id"] = None
            return
        for a, b in basefill.plan_segments(
            start, end, cut_frames, FPS, fill_target, fill_hold
        ):
            push(a, b, chapter, cue, fill={"hint": hint, "reason": reason}, **kw)

    def push_insert(start, chapter, cue, asset):
        """Mode O: the cue's clip plays with its own sound; narration waits."""
        brk = cue["audio_break"]
        frames = max(1, round((brk["out"] - brk["in"]) * FPS))
        seconds = frames / FPS
        scene = {
            "id": store.uid(),
            "title": "Original audio · " + cue["id"],
            "chapter": chapter["title"],
            "narration": "",
            "source_ids": [],
            "duration": seconds,
            "audio_start": start / FPS,
            "audio_duration": seconds,
            "asset_id": asset["id"],
            "trim_start": brk["in"],
            "motion": "none",
            "transition": "cut",
            "show_title": False,
            "timing": "imported-captions"
            if (e.get("timings") or {}).get("captions")
            else "estimated",
            "captions_exact": bool((e.get("timings") or {}).get("captions")),
            "captions": [],
            "guide_cue_id": cue["id"],
            "guide_source_id": cue["source_id"],
            "guide_gap": False,
            "source_label": cue["label"],
            "source_crop_end": brk["in"] + seconds,
            "insert_audio": True,
        }
        if inspection:
            scene.update(
                inspection_only=True,
                guide_unreviewed=not cue["ready"],
                source_window_basis="",
            )
        scenes.append(scene)
        audio_breaks.append(
            {
                "cue": cue["id"],
                "at": start / FPS,
                "in": brk["in"],
                "out": brk["in"] + seconds,
                "seconds": seconds,
            }
        )

    def place_soundbites(scenes):
        """Drop the narration each soundbite skips and put the soundbite scene in its place."""
        labels = {}
        for c in (e.get("guide") or {}).get("cues", []):
            labels.setdefault(c.get("source_id"), c.get("label", ""))
        frame = lambda s: round(float(s.get("audio_start", 0)) * FPS)
        for bite in bites:
            at, resume = bite["at"], bite["resume"]
            kept = []
            for s in scenes:
                f = frame(s)
                inside = at <= f < resume if not s.get("insert_audio") else at < f < resume
                if not inside:
                    kept.append(s)
                elif s.get("insert_audio") and not s.get("soundbite_id"):
                    # a guide audio break inside the skipped narration goes with it
                    for brk in [b for b in audio_breaks if b["cue"] == s.get("guide_cue_id") and round(b["at"] * FPS) == f]:
                        audio_breaks.remove(brk)
                        audio_skipped.append({"cue": brk["cue"], "reason": f"It falls inside the narration the soundbite {soundbites.label(bite)} skips."})
            scenes = kept
            index = next((k for k, s in enumerate(scenes) if frame(s) >= resume), len(scenes))
            before = scenes[index - 1] if index else None
            seconds = bite["frames"] / FPS
            asset = bite["asset"]
            scene = {
                "id": store.uid(),
                "title": "Soundbite · " + soundbites.label(bite),
                "chapter": before["chapter"] if before else script["sections"][0]["title"],
                "narration": "",
                "source_ids": [],
                "duration": seconds,
                "audio_start": at / FPS,
                "audio_duration": seconds,
                "asset_id": asset["id"],
                "trim_start": bite["in"],
                "motion": "none",
                "transition": "cut",
                "show_title": False,
                "timing": "imported-captions"
                if (e.get("timings") or {}).get("captions")
                else "estimated",
                "captions_exact": False,
                "captions": soundbites.own_captions(bite["words"], seconds)
                if bite["captions"] == "own"
                else [],
                "guide_cue_id": None,
                "guide_source_id": None,
                "guide_gap": False,
                "source_label": labels.get(bite["source_id"], "") if bite["source_id"] else "",
                "source_crop_end": bite["in"] + seconds,
                "insert_audio": True,
                "soundbite_id": bite["id"],
            }
            lower = soundbites.card(bite, project.get("name_cards"))
            if lower:
                scene["lower_third"] = lower
            scenes.insert(index, scene)
        return scenes

    for start, end in zip(boundaries, boundaries[1:]):
        event = events[start]
        cue = event["cue"]
        chapter = event["chapter"]
        if cue and cue.get("fill_only"):
            push_span(start, end, chapter, cue, "fill-card")
            continue
        candidate = inspection_candidate(project, cue) if cue and inspection else None
        if not cue or not (candidate["usable"] if inspection else cue["ready"]):
            if cue and cue.get("audio_break"):
                audio_skipped.append(
                    {"cue": cue["id"], "reason": "Its clip is not linked or approved yet."}
                )
            push_span(start, end, chapter, cue, "missing-clip" if cue else "gap")
            continue
        asset = next(a for a in project["assets"] if a["id"] == cue["asset_id"])
        if cue.get("audio_break"):
            reason = None
            if cue.get("using_alternative"):
                reason = "The guide's alternative file is in use, not the file the break was written for."
            else:
                reason = audiobreak.window_error(asset, cue["audio_break"])
            if reason is None and (e.get("bindings") or {}).get(
                cue["source_id"], {}
            ).get("audio_cleared") is not True:
                reason = "You have not confirmed the right to play this file's original audio."
            if reason is None:
                push_insert(start, chapter, cue, asset)
            else:
                audio_skipped.append({"cue": cue["id"], "reason": reason})
        review = cue["review"]
        window = candidate["window"] if inspection else review
        visual_end = end
        stopped = review.get("narration_end") is not None
        if stopped:
            visual_end = min(end, round(review["narration_end"] * FPS))
        trim = 0
        if asset["kind"] == "video":
            trim = window["in"]
            visual_end = min(
                visual_end, start + math.floor((window["out"] - trim) * FPS + 0.001)
            )
        if visual_end - start < 12:
            push_span(start, end, chapter, cue, "missing-clip")
            continue
        source_crop_end = window["out"] if asset and asset["kind"] == "video" else None
        cue_stops[cue["id"]] = stopped
        push(
            start,
            visual_end,
            chapter,
            cue,
            asset,
            trim,
            cue["label"],
            unreviewed=not cue["ready"],
            window_basis=candidate["basis"] if inspection else "",
            source_crop_end=source_crop_end,
        )
        if (
            planner is not None
            and end - visual_end >= min_fill_frames
            and (not stopped or cue.get("fill"))
        ):
            # The clip plays once; a relevant base image covers the rest
            # instead of looping the clip.
            push_span(
                visual_end,
                end,
                chapter,
                cue,
                "clip-tail",
                source_crop_end=source_crop_end,
            )
        else:
            push(
                visual_end,
                end,
                chapter,
                cue,
                source_crop_end=source_crop_end,
            )
    # Assign cue crops to gap scenes so the loop rule repeats the exact
    # selected crop during preview and export. Gap scenes inherit the matched
    # cue's asset_id, trim_start and source_crop_end so the renderer repeats
    # the exact selected crop; they also inherit source_label (the on-screen
    # citation the editorial preflight requires) and the inspection
    # disclosure fields. A cue with an explicit narration stop does not
    # inherit: the Care rule that demanded the stop wins over the loop fill,
    # and the span after the stop stays a marked gap.
    cue_crop_map = {}
    for s in scenes:
        if (
            not s.get("guide_gap")
            and s.get("guide_cue_id")
            and not s.get("insert_audio")
        ):
            gcid = s["guide_cue_id"]
            if gcid not in cue_crop_map:
                cue_crop_map[gcid] = {
                    "asset_id": s.get("asset_id"),
                    "trim_start": s.get("trim_start", 0),
                    "source_crop_end": s.get("source_crop_end"),
                    "source_label": s.get("source_label", ""),
                    "guide_unreviewed": bool(s.get("guide_unreviewed")),
                    "source_window_basis": s.get("source_window_basis", ""),
                }
    for s in scenes:
        if s.get("guide_gap") and s.get("guide_cue_id"):
            crop = cue_crop_map.get(s["guide_cue_id"])
            if crop and crop["asset_id"] and not cue_stops.get(s["guide_cue_id"]):
                s.update(crop)
    # Loop-filled spans are not gaps: only spans with no usable crop at all
    # count toward gap_seconds and require marked-gap consent.
    if bites:
        scenes = place_soundbites(scenes)
    gap_frames = sum(
        round(s["duration"] * FPS) for s in scenes if not s.get("asset_id")
    )
    if len(scenes) > 400:
        if planner is not None and _fill_boost < 6:
            # Longer base-image shots keep the plan inside the scene limit.
            return build(project, allow_placeholders, inspection, _fill_boost + 2)
        raise ValueError(
            "This plan exceeds 400 scenes. Shorten the material or revise the guide."
        )
    skipped_frames = sum(b - a for a, b in skips)
    assert (
        sum(round(s["duration"] * FPS) for s in scenes if not s.get("insert_audio"))
        == target - skipped_frames
    )
    if [t[3] for t in tokens(" ".join(s["narration"] for s in scenes))] != [
        t[3] for i, t in enumerate(ts) if not soundbites.is_skipped(clock[i], skips)
    ]:
        raise ValueError(
            "The planned captions do not preserve every narration word in order. Review the cue timings."
        )
    if gap_frames and not allow_placeholders:
        raise ValueError(
            "The approved clips do not cover the full timeline. Supply more coverage or explicitly allow marked gaps for a review-only plan."
        )
    apply_overrides(project, scenes)  # the producer's transitions, replacements, name cards…
    keep_scene_ids(project.get("scenes") or [], scenes)
    plan = {
        "input_digest": input_digest(project),
        "timeline_digest": timeline_digest(scenes),
        "built_at": store.now(),
        "duration": target / FPS,
        "scene_count": len(scenes),
        "gap_seconds": gap_frames / FPS,
        "visual_seconds": (target - gap_frames) / FPS,
        "preserves_narration": True,
        "source_audio": "muted",
        "timing": "provided caption timestamps; guide cue review required"
        if (e.get("timings") or {}).get("captions")
        else "guide anchors; caption timing remains estimated",
        "has_voice": report["has_voice"],
        "mode": "inspection" if inspection else "reviewed",
        "unreviewed_cues": len(
            {s["guide_cue_id"] for s in scenes if s.get("guide_unreviewed")}
        ),
    }
    if audio_breaks or audio_skipped:
        plan["audio_breaks"] = audio_breaks
        plan["audio_breaks_skipped"] = audio_skipped
        plan["insert_seconds"] = sum(b["seconds"] for b in audio_breaks)
        plan["total_duration"] = target / FPS + plan["insert_seconds"]
        plan["audio_break_notes"] = audiobreak.notes(audio_breaks)
        if audio_breaks:
            plan["source_audio"] = "muted except producer-cleared audio breaks"
    if bites or bites_skipped:
        plan.update(soundbites.summary(bites, bites_skipped))
        plan["narration_skipped_seconds"] = skipped_frames / FPS
        plan["soundbite_seconds"] = sum(b["frames"] for b in bites) / FPS
        plan["total_duration"] = (
            (target - skipped_frames) / FPS
            + plan.get("insert_seconds", 0)
            + plan["soundbite_seconds"]
        )
        if bites:
            plan["source_audio"] = "muted except producer-cleared soundbites" + (
                " and audio breaks" if audio_breaks else ""
            )
    if planner is not None:
        plan["base_fill"] = planner.summary(int(e.get("base_seed") or 1))
        plan["base_fill"]["hold"] = fill_hold
    project["episode"] = {**e, "plan": plan}
    project["scenes"] = scenes
    project["script_dirty"] = False
    project["review"]["picture"] = False
    return plan


# v0.4.33 Producer choices that survive rebuilding the edit from the guide:
# the guide decides timing and words; these are looks and picture choices.
OVERRIDE_FIELDS = (
    "transition", "transition_duration", "motion", "lower_third", "cta",
    "asset_id", "trim_start", "replaced", "source_label", "fit", "keyframes",
    "show_title",  # v0.4.51: the "Show scene title" switch was lost by the rebuild after each edit
)


def scene_key(scene):
    """Stable across rebuilds: the guide card and where the scene starts in the narration.
    v0.4.91 a soundbite scene is known by its soundbite, wherever it moves."""
    if scene.get("soundbite_id"):
        return "sb|" + str(scene["soundbite_id"])
    return "|".join((
        str(scene.get("guide_cue_id") or ""),
        str(round(float(scene.get("audio_start", 0) or 0) * FPS)),
        "i" if scene.get("insert_audio") else "n",
    ))


def record_overrides(project, old_scenes, new_scenes):
    """Remember what the producer changed on each scene (by scene_key)."""
    e = project.get("episode")
    if not e:
        return
    ov = e.setdefault("overrides", {})
    old = {s["id"]: s for s in old_scenes}
    for s in new_scenes:
        o = old.get(s.get("id"))
        if not o:
            continue
        same = lambda a, b: (a or None) == (b or None) or (
            isinstance(a, (int, float)) and isinstance(b, (int, float)) and abs(a - b) < 1e-6)
        diff = {f: s.get(f) for f in OVERRIDE_FIELDS if not same(s.get(f), o.get(f))}
        if diff:
            ov.setdefault(scene_key(o), {}).update(diff)


def keep_scene_ids(old_scenes, new_scenes):
    """v0.4.51: a rebuild (after every scene edit on a guide project) keeps the id of a scene that is
    still the same scene (same guide card, same start in the narration). Before, every scene got a
    new id each time: the editor lost the selected scene and undo saw 158 "new" scenes."""
    keys = {}
    for s in old_scenes:
        if isinstance(s, dict) and s.get("id"):
            keys.setdefault(scene_key(s), []).append(s["id"])
    used = set()
    for s in new_scenes:
        ids = keys.get(scene_key(s)) or []
        if len(ids) == 1 and ids[0] not in used:
            s["id"] = ids[0]
            used.add(ids[0])


def apply_overrides(project, scenes):
    ov = (project.get("episode") or {}).get("overrides") or {}
    if not ov:
        return
    assets = {a["id"] for a in project.get("assets", [])}
    for s in scenes:
        o = ov.get(scene_key(s)) or {}
        fill = o.get("sports_fill")
        if isinstance(fill, dict):
            # v0.4.79 a shot the sports engine put in a scene the guide left empty: the guide's own clip wins
            # once it has one; a picture you chose there since then stays yours
            if s.get("asset_id"):
                o = {k: v for k, v in o.items() if k not in ("sports_fill", "asset_id", "trim_start", "motion")}
            elif fill.get("asset_id") != o.get("asset_id"):
                o = {k: v for k, v in o.items() if k != "sports_fill"}
        for field, value in o.items():
            if field == "asset_id" and value is not None and value not in assets:
                continue  # the replacement file was deleted: keep the guide's choice
            if value is None:
                s.pop(field, None)
            else:
                s[field] = value


def timeline_digest(scenes):
    # Frame-quantized times survive the general editor's millisecond sanitation.
    # Cosmetic look changes and factual source annotations are still permitted.
    result = []
    for scene in scenes:
        item = {
            k: scene.get(k)
            for k in (
                "asset_id",
                "guide_cue_id",
                "guide_source_id",
                "source_label",
                "guide_gap",
                "chapter",
                "transition",
            )
        }
        for key in ("guide_cue_id", "guide_source_id", "source_label"):
            item[key] = str(item[key] or "")
        item["narration"] = " ".join(scene.get("narration", "").split())
        for k in ("duration", "audio_start", "audio_duration"):
            item[k] = round(float(scene.get(k, 0)) * FPS)
        item["trim_start"] = round(float(scene.get("trim_start", 0)), 4)
        for key in (
            "inspection_only",
            "guide_unreviewed",
            "source_window_basis",
            "guide_primary_source_id",
            "guide_alternative",
            "insert_audio",
            "soundbite_id",
        ):
            if key in scene:
                item[key] = scene[key]
        if scene.get("captions_exact"):
            item["captions_exact"] = True
            item["captions"] = [
                {
                    "start": round(float(c["start"]), 6),
                    "end": round(float(c["end"]), 6),
                    "text": c["text"],
                }
                for c in scene.get("captions", [])
            ]
        result.append(item)
    return digest(result)


def _finding(code, title, detail):
    return {"code": code, "title": title, "detail": detail}


def base_findings(project):
    """Every base-image finding for the current plan, as the review lists it (code, title, detail)."""
    e = project.get("episode") or {}
    if not e.get("guide"):
        return []
    found = []
    for finding in basefill.pool_warnings(basefill.pool(project)):
        found.append(_finding(
            "episode_" + finding["code"],
            "Base images: clips too short for a full shot"
            if finding["code"] == "base_clip_short"
            else "Base images: long clips without a crop window",
            finding["detail"],
        ))
    base_summary = (e.get("plan") or {}).get("base_fill")
    if base_summary:
        for finding in basefill.readiness(
            base_summary,
            (e.get("guide") or {}).get("setup"),
            (e.get("guide") or {}).get("base_files"),
            [a.get("name", "") for a in project.get("assets", [])],
        ):
            found.append(_finding(
                "episode_" + finding["code"],
                "Base images: " + finding["code"].replace("base_", "").replace("_", " "),
                finding["detail"],
            ))
    elif (e.get("guide") or {}).get("base_files"):
        names = [a.get("name", "") for a in project.get("assets", [])]
        for finding in basefill.readiness(
            {"fills": 0},
            None,
            e["guide"]["base_files"],
            names,
        ):
            found.append(_finding("episode_" + finding["code"], "Base images: files missing", finding["detail"]))
    return found


def base_signoff(project):
    """v0.4.98 The producer's sign-off on the base images.

    Signing records the exact findings shown (their digest). While the findings are the same, they stop
    blocking the final export (they stay listed, as warnings). When a rebuild, reshuffle or new upload
    changes them, the sign-off no longer covers them: the producer is asked to sign again. Nothing in the
    plan changes: the engine's rules, the suspect-image safety rule included, apply as always.
    """
    e = project.get("episode") or {}
    found = base_findings(project)
    current = digest([[f["code"], f["detail"]] for f in found])
    signed = e.get("base_signoff") if isinstance(e.get("base_signoff"), dict) else None
    return {"digest": current, "findings": found, "signed": signed,
            "valid": bool(found and signed and signed.get("digest") == current)}


# v0.4.99 What "Producer sign-off — skip the itemized review" can accept. Everything else that blocks an
# export can be signed off: it then stays listed as a warning "(signed off)". These never can, because
# a sign-off cannot make them work: no picture, no narration, a missing file, a plan that no longer
# matches the narration or the guide (the sign-off itself rebuilds the plan, which fixes those).
PRODUCER_HARD = frozenset({
    "empty_timeline", "duration_limit", "scene_limit", "no_narration", "missing_visuals", "missing_media_file",
    "episode_voice_missing", "episode_timing_error", "episode_audio_roles", "episode_source_audio_role",
    "episode_narration_continuity", "episode_plan_missing", "episode_plan_stale", "episode_timeline_changed",
    "episode_script_changed", "episode_soundbite_invalid", "episode_audio_break_invalid",
    "episode_unguided_visual", "episode_source_choice_changed", "episode_visual_gaps",
})


def producer_signoff(project):
    """v0.4.99 The producer's sign-off record ({at, items: [[code, detail], …]}) or None."""
    rec = (project.get("episode") or {}).get("producer_signoff")
    return rec if isinstance(rec, dict) and isinstance(rec.get("items"), list) else None


def producer_covers(project, item):
    """True when the producer signed off exactly this check (same code, same wording); False when they
    signed off earlier but this check is new or changed since (it blocks again: sign off again);
    None when there is no sign-off or the check can never be signed off."""
    rec = producer_signoff(project)
    if not rec or item.get("code") in PRODUCER_HARD:
        return None
    return [item.get("code"), item.get("detail")] in rec["items"]


def producer_note(project):
    rec = producer_signoff(project) or {}
    return (
        f" New or changed since your producer sign-off on {str(rec.get('at', ''))[:10]}: "
        "use Producer sign-off again to accept it."
    )


def issues(project):
    e = project.get("episode")
    if not e or not e.get("guide"):
        return []
    result = []

    def add(code, title, detail, blocks_draft=False):
        result.append(
            {
                "code": code,
                "title": title,
                "detail": detail,
                "blocks_draft": blocks_draft,
            }
        )

    report = analyze(project)
    inspection = (e.get("plan") or {}).get("mode") == "inspection"
    if inspection:
        add(
            "episode_inspection_only",
            "Inspection draft — not publication cleared",
            "This plan can preview unreviewed linked media. No reuse, identity, Care, factual, or picture approval is implied. Complete real reviews and build a reviewed plan before final export.",
        )
    if not report["has_voice"]:
        add(
            "episode_voice_missing",
            "Upload your finished narration before rendering",
            "The script can produce an estimated plan, not a silent documentary. Assign the audio in Episode setup; it will not be regenerated.",
            True,
        )
    if report["errors"]:
        add(
            "episode_timing_error",
            "Guide matching or timing needs correction",
            " ".join(report["errors"]),
            True,
        )
    if project.get("narration_id") and project.get("narration_id") == project.get(
        "music_id"
    ):
        add(
            "episode_audio_roles",
            "Voice and music must be separate files",
            "Assign each track to its own role in Episode setup.",
            True,
        )
    bound_ids = {b.get("asset_id") for b in e.get("bindings", {}).values()} - {None}
    if bound_ids & {project.get("narration_id"), project.get("music_id")}:
        add(
            "episode_source_audio_role",
            "A source file is assigned to a voice/music role",
            "Source audio must stay muted in this workflow. Assign your separate finished narration and background music.",
            True,
        )
    if e.get("plan") and e["plan"].get("timeline_digest") != timeline_digest(
        project.get("scenes", [])
    ):
        add(
            "episode_timeline_changed",
            "Guide cuts changed after planning",
            "Rebuild the episode plan. Manual shot moves/trims cannot bypass approved cue positions, care rules, or the full-narration guarantee.",
            True,
        )
    cursor = 0.0
    continuous = bool(project.get("scenes"))
    skips = soundbites.plan_skips(project)  # v0.4.91 narration a soundbite replaces
    for scene in project.get("scenes", []):
        if scene.get("insert_audio"):
            continue  # an audio break pauses the narration; it never consumes it
        # Several soundbites can be back-to-back in narration time, with no
        # narrated scene between their skips. Consume the entire chain before
        # comparing the next speech scene; applying only one skip leaves the
        # cursor behind and falsely reports that the narration is discontinuous.
        while True:
            resume = skips.get(round(cursor * FPS))
            if resume is None:
                break
            cursor = resume / FPS
        duration = round(float(scene["duration"]) * FPS) / FPS
        continuous = (
            continuous
            and abs(float(scene.get("audio_start", -1)) - cursor) < 0.003
            and abs(float(scene.get("audio_duration", 0)) - duration) < 0.003
        )
        cursor += duration
    if skips and round(cursor * FPS) in skips:
        cursor = skips[round(cursor * FPS)] / FPS  # a soundbite that skips the last words
    if report["has_voice"] and (
        not continuous
        or cursor < report["duration"] - 0.001
        or cursor > report["duration"] + 1 / FPS + 0.002
    ):
        add(
            "episode_narration_continuity",
            "The full original narration is not preserved",
            "Audio slices must start at zero, stay contiguous and in order, and cover the complete recording. Rebuild the guided plan.",
            True,
        )
    if not e.get("plan"):
        add(
            "episode_plan_missing",
            "Guide timeline not built",
            "Use Episode setup to build the source-aware timeline.",
            True,
        )
    elif e["plan"].get("input_digest") != input_digest(project):
        add(
            "episode_plan_stale",
            "Guide setup changed after the plan",
            "Rebuild the guided timeline before rendering the changes.",
            True,
        )
    from editorial import strip_references

    if e.get("script") and [
        t[3] for t in tokens(strip_references(project.get("script", "")))
    ] != [t[3] for t in tokens(e["script"]["text"])]:
        add(
            "episode_script_changed",
            "Script no longer matches the imported narration script",
            "Re-import the matching script and rebuild; CASEFILE will not silently rewrite your voice.",
            True,
        )
    if report.get("transcript_comparison", {}).get("difference_spans") and e.get(
        "transcript_reviewed_digest"
    ) != input_digest(project):
        add(
            "episode_transcript_differences",
            "Timing transcript differs from your script",
            f"{report['transcript_comparison']['difference_spans']} comparison spans need review (not confirmed spoken errors). Names, numbers and {len(report['timing_candidate_cues'])} cue-start substitution candidates must be checked against the audio. No text was automatically corrected.",
        )
    if e.get("timing_reviewed_digest") != input_digest(project):
        add(
            "episode_timing_review",
            "Narration cue positions need review",
            "Check guide cuts against your actual recording. Script-only timings are estimates; optional word/SRT timings help but still need review.",
        )
    gaps = sum(
        s["duration"] for s in project.get("scenes", []) if not s.get("asset_id")
    )
    if gaps:
        add(
            "episode_visual_gaps",
            "Guide footage still has gaps",
            f"{gaps:.1f} seconds need usable files, reviewed ranges, or an explicitly revised guide. Drafts show marked cards, not random replacement footage.",
        )
    cue_map = {c["id"]: c for c in e["guide"]["cues"]}
    asset_map = {a["id"]: a for a in project.get("assets", [])}
    bite_map = {b.get("id"): b for b in soundbites.stored(project)}
    planned = {b["id"]: b for b in (e.get("plan") or {}).get("soundbites") or []}
    for scene in project.get("scenes", []):
        if not scene.get("insert_audio"):
            continue
        if scene.get("soundbite_id"):
            bite = bite_map.get(scene["soundbite_id"])
            bad = None
            if not bite or bite.get("enabled") is False or scene["soundbite_id"] not in planned:
                bad = "this soundbite is no longer on the Edit page"
            elif bite.get("audio_cleared") is not True:
                bad = "the right to play the original audio is not ticked"
            else:
                bite = soundbites.normalise(bite)
                asset = asset_map.get(scene.get("asset_id"))
                if asset is not soundbites.resolve_asset(project, bite):
                    bad = "the file differs from the soundbite's file"
                else:
                    bad = soundbites.window_error(asset, bite)
                    if not bad and (
                        abs(float(scene.get("trim_start", 0)) - bite["in"]) > 0.01
                        or float(scene.get("source_crop_end") or 0) > bite["out"] + 0.05
                    ):
                        bad = "the clip times differ from the soundbite"
            if bad:
                add(
                    "episode_soundbite_invalid",
                    "A soundbite is not valid",
                    f"{scene.get('title', 'Soundbite')}: {bad}. Rebuild the plan.",
                    True,
                )
            continue
        cue = cue_map.get(scene.get("guide_cue_id"))
        binding = (e.get("bindings") or {}).get((cue or {}).get("source_id"), {})
        asset = asset_map.get(scene.get("asset_id"))
        bad = None
        if not cue or not cue.get("audio_break"):
            bad = "the guide has no audio break for this cue"
        elif binding.get("asset_id") != scene.get("asset_id"):
            bad = "the file differs from the one linked to the guide source"
        elif binding.get("audio_cleared") is not True:
            bad = "the right to play the original audio is not confirmed"
        else:
            bad = audiobreak.window_error(asset, cue["audio_break"])
            if not bad and (
                abs(float(scene.get("trim_start", 0)) - cue["audio_break"]["in"]) > 0.01
                or float(scene.get("source_crop_end") or 0)
                > cue["audio_break"]["out"] + 0.05
            ):
                bad = "the window differs from the guide"
        if bad:
            add(
                "episode_audio_break_invalid",
                "An audio break is not valid",
                f"{(cue or {}).get('id', scene.get('guide_cue_id'))}: {bad}. Rebuild the plan.",
                True,
            )
    for item in (e.get("plan") or {}).get("audio_breaks_skipped", []):
        add(
            "episode_audio_break_waiting",
            "Audio break left out",
            f"{item['cue']}: {item['reason']} The video plays without it until this is resolved; "
            "confirm it on the source, or remove the audio break from the guide.",
        )
    if (e.get("guide") or {}).get("soundbite_section") and not (e.get("guide") or {}).get("soundbites"):
        add(
            "episode_soundbites_unread",
            "The guide's Soundbites section could not be read",
            "It needs the two re-cut tables (RC | Chapter | Cut from | Cut to … and RC | Chapter | Who | Clip | Window | Words). "
            "Send the section to the guide writer to fix; no soundbite from it is in the video.",
        )
    for item in (e.get("plan") or {}).get("soundbites_skipped", []):
        add(
            "episode_soundbite_waiting",
            "Soundbite left out",
            f"{item['label']}: {item['reason']} The video plays without it until this is fixed; "
            "fix it in the Soundbites lane on the Edit page, or switch the soundbite off.",
        )
    # v0.4.98 base-image findings; signed off (for exactly these findings) they warn instead of block
    signoff = base_signoff(project)
    for finding in signoff["findings"]:
        add(finding["code"], finding["title"], finding["detail"])
        result[-1]["signed_off"] = signoff["valid"]
    cues = {c["id"]: c for c in e["guide"]["cues"]}
    scene_no = {sc.get("id"): str(k + 1) for k, sc in enumerate(project.get("scenes", []))}
    unapproved, unapproved_detail = [], ""
    for scene in project.get("scenes", []):
        if not scene.get("asset_id"):
            continue
        if scene.get("base_fill") or scene.get("insert_audio"):
            # Base-image fills are bound to the project's BASE- pool, and audio
            # breaks are validated separately above.
            continue
        cue = cues.get(scene.get("guide_cue_id"))
        if cue:
            cue = resolve_cue(project, cue)
        if not cue:
            add(
                "episode_unguided_visual",
                "A visual is not linked to a guide cue",
                "Return to Episode setup; no arbitrary footage substitution in this guide-driven project.",
                True,
            )
            break
        if scene.get("guide_source_id") != cue["source_id"]:
            add(
                "episode_source_choice_changed",
                "Source choice no longer matches this cut",
                "Rebuild after changing main/alternative choice.",
                True,
            )
            break
        ready, asset, message = source_ready(project, cue)
        candidate = inspection_candidate(project, cue) if inspection else None
        usable = candidate["usable"] if inspection else ready
        if inspection and not scene.get("inspection_only"):
            add(
                "episode_inspection_marking",
                "Inspection disclosure removed",
                "Rebuild the inspection plan; its unapproved status must stay visible.",
                True,
            )
            break
        if not inspection and (
            scene.get("inspection_only") or scene.get("guide_unreviewed")
        ):
            add(
                "episode_inspection_marking",
                "Inspection visuals require a reviewed rebuild",
                "Do not remove disclosures to bypass review. Build a reviewed plan after actual source sign-off.",
                True,
            )
            break
        if not usable or not asset or asset["id"] != scene.get("asset_id"):
            # v0.4.99 every such scene is named (one check), so signing it off covers exactly these scenes
            shown = asset_map.get(scene.get("asset_id")) or {}
            why = "you replaced the picture" if scene.get("replaced") else "not the guide's approved file"
            unapproved.append(f"{scene_no[scene['id']]} ({shown.get('name', 'no file')}, {why})")
            unapproved_detail = unapproved_detail or (candidate["status"] if inspection else message)
            continue
        if scene.get("source_label") != cue["label"]:
            add(
                "episode_source_label",
                "Source/date label changed",
                "Rebuild or restore the guide label before rendering this material.",
                True,
            )
            break
        if asset["kind"] == "video":
            review = candidate["window"] if inspection else e["reviews"][cue["id"]]
            start = float(scene.get("trim_start", 0))
            # Guide loop rule: a scene may repeat its selected crop to fill the
            # narration span, so the reviewed window bounds the crop actually
            # read — [trim_start, source_crop_end] — not trim_start + duration.
            crop_end = scene.get("source_crop_end")
            end = (
                max(start, float(crop_end))
                if crop_end is not None
                else start + float(scene["duration"])
            )
            if start < review["in"] - 0.025 or end > review["out"] + 0.025:
                add(
                    "episode_source_bounds",
                    "A cut exceeds its approved source window",
                    "Short clips cannot be silently looped or extended beyond the reviewed range.",
                    True,
                )
                break
    if unapproved:
        named = ", ".join(unapproved[:12]) + ("…" if len(unapproved) > 12 else "")
        add(
            "episode_unapproved_source",
            "A scene uses an unapproved guide file",
            f"{'Scene' if len(unapproved) == 1 else 'Scenes'} {named}: {unapproved_detail}",
            True,
        )
    # v0.4.99 checks the producer signed off (exactly these) stop blocking any export; they stay listed
    for item in result:
        if item.get("signed_off"):
            continue
        covered = producer_covers(project, item)
        if covered:
            item["signed_off"] = True
            item["blocks_draft"] = False
        elif covered is False:
            item["detail"] += producer_note(project)
    return result


def markdown(project):
    r = analyze(project)
    e = state(project)
    text = f"# Episode setup — {project['title']}\n\n{r['word_count']} spoken words · {r['matched_cues']}/{r['cue_count']} cue matches · {r['source_count']} reference links · {r['used_source_count']} sources used by placements\n\n"
    text += "Your original narration is the audio master. Source audio is muted. No URLs were downloaded, rights cleared, or case facts independently verified.\n\n"
    assets = {a["id"]: a for a in project.get("assets", [])}
    voice = assets.get(project.get("narration_id"), {})
    music = assets.get(project.get("music_id"), {})
    text += f"Narration: {voice.get('name', 'NOT SUPPLIED')} · {r['duration_basis']} {r['duration']:.2f}s\n\nMusic: {music.get('name', 'not assigned')} · starting mix level {project.get('music_volume', 0.12) * 100:g}%\n\n"
    timing = e.get("timings") or {}
    if timing:
        files = ", ".join(source["filename"] for source in timing.get("sources", []))
        text += f"## Imported timing pack\n\nFiles: {files or timing.get('filename')}\n\nPrecision: {timing.get('precision')} · {len(timing.get('words', []))} timing entries · {r['imported_caption_count']} supplied caption blocks. Captions remain on the same clock when hidden.\n\n"
        if timing.get("source_kind") == "capcut":
            text += f"CapCut timeline: {timing['duration']:.6f}s at {timing['fps']:g} fps. The output uses {FPS} fps; cuts are rounded to the nearest output frame. Grouped interiors have no supplied word starts; any such cue is estimated, never labeled exact.\n\nReferenced audio (not embedded): {timing.get('audio_reference_filename') or 'not named'}. Audio matching still requires the actual recording and review; matching duration alone is not acoustic verification.\n\n"
            text += f"Normalized text match: {r['timing_word_match_percent']:g}%. Comparison spans requiring review: {r['transcript_comparison'].get('difference_spans', 0)} (not confirmed spoken errors). Cue-start substitution candidates: {', '.join(r['timing_candidate_cues']) or 'none'}. No caption, script, or voice text was automatically corrected.\n\n"
            if timing.get("caption_end_hold_difference_count"):
                text += f"Continuous SRT caption ends retained: {timing['caption_end_hold_difference_count']} differ from native text-segment ends; matching starts were preserved without an offset.\n\n"
    plan = e.get("plan")
    if plan and plan.get("mode") == "inspection":
        text += "**UNREVIEWED INSPECTION ONLY — NOT FOR PUBLICATION.** Linked files may use approximate guide windows or opening samples. No source, Care, identity, reuse or factual approval is inferred. Known restricted chapters and required stop times still apply.\n\n"
    if plan:
        text += f"Plan: {plan['scene_count']} scenes · {plan['duration']:.2f}s · {plan['gap_seconds']:.2f}s marked visual gaps · {'current' if r['plan_current'] else 'STALE: rebuild required'}\n\n"
    text += (
        "## Standing boundaries\n\n"
        + str(r["boundaries"] or "Import an editing guide.")
        + "\n\n"
    )
    text += (
        "## Editing brief (recorded for the producer, not an arbitrary executable prompt)\n\n"
        + e.get("brief", DEFAULT_BRIEF)
        + "\n\n"
    )
    base = (plan or {}).get("base_fill")
    if base:
        text += "## Base-image fills\n\n"
        text += (
            f"{base['fills']} fills · {base['seconds']:.1f}s covered · seed {base['seed']} · "
            f"pool V{base['pool']['V']}/S{base['pool']['S']}/C{base['pool']['C']} · "
            f"no image used more than {base['max_uses_seen']}× (limit {base['max_uses']}) · "
            f"{base['unfilled']} unfilled\n\n"
        )
        for finding in basefill.readiness(
            base,
            (e.get("guide") or {}).get("setup"),
            (e.get("guide") or {}).get("base_files"),
            [a.get("name", "") for a in project.get("assets", [])],
        ):
            text += f"- {finding['detail']}\n"
        signoff = base_signoff(project)
        if signoff["valid"]:
            text += f"- Signed off by the producer on {signoff['signed'].get('at', '')}: these findings do not block the final export.\n"
        elif signoff["signed"]:
            text += "- An earlier sign-off no longer covers these findings (they changed): sign off again on the Base images card.\n"
        text += "\n| time | length | bucket | image | why | note |\n|---|---|---|---|---|---|\n"
        for item in base.get("log", []):
            if item.get("unfilled"):
                text += f"| {item['start']:.1f}s | {item['duration']:.1f}s | {item['want']} | UNFILLED | {item.get('reason', '')} | |\n"
                continue
            note = "; ".join(item.get("notes", []) + item.get("relaxed", []))
            text += (
                f"| {item['start']:.1f}s | {item['duration']:.1f}s | {item['bucket']} | "
                f"{item['asset_name']} ({item['motion']}) | {item.get('reason', '')}"
                f"{' · ' + item['hint'] if item.get('hint') else ''} | {note} |\n"
            )
        text += "\nBase images are archive visuals, not footage of the narrated event. Confirm you may reuse each file.\n\n"
    plan_ab = (plan or {}).get("audio_breaks") or []
    skipped_ab = (plan or {}).get("audio_breaks_skipped") or []
    if plan_ab or skipped_ab:
        text += "## Audio breaks (original sound)\n\n"
        text += (
            "Narration pauses, the clip plays with its own sound, then narration resumes at the "
            "same word. Everything after a break moves later by its length; the narration is not edited.\n\n"
        )
        starts, running = [], 0.0
        for sc in project.get("scenes", []):
            if sc.get("insert_audio"):
                starts.append(running)
            running += float(sc["duration"])
        text += "| cue | video time | narration at | window in file | length |\n|---|---|---|---|---|\n"
        for brk, out_at in zip(plan_ab, starts):
            text += (
                f"| {brk['cue']} | {out_at:.1f}s | {brk['at']:.1f}s | "
                f"{brk['in']:.1f}–{brk['out']:.1f}s | {brk['seconds']:.1f}s |\n"
            )
        text += f"\nTotal added: {plan.get('insert_seconds', 0):.1f}s (video {plan.get('total_duration', 0):.1f}s).\n\n"
        for note in (plan or {}).get("audio_break_notes", []):
            text += f"- Note: {note}\n"
        for item in skipped_ab:
            text += f"- Left out: {item['cue']}: {item['reason']}\n"
        text += "\nOriginal audio is the speaker's recorded voice. Use only audio you are cleared to play.\n\n"
    for c in r["placements"]:
        if c.get("fill_only"):
            hint = (c.get("fill") or {}).get("raw", "") or "automatic"
            t = (
                f"{c['narration_start']:.2f}s"
                if c["narration_start"] is not None
                else "UNMATCHED"
            )
            text += f"## {c['id']} · {c['chapter_label']} · base-image fill\n\nAt: {c['anchor']}\n\nNarration position: {t}\n\nFill hint: {hint}\n\n"
            continue
        t = (
            f"{c['narration_start']:.2f}s"
            if c["narration_start"] is not None
            else "UNMATCHED"
        )
        file = assets.get(c.get("asset_id"), {})
        review = c["review"]
        window = (
            f"{review['in']:.3f}s–{review['out']:.3f}s in the uploaded file"
            if file.get("kind") == "video"
            and review.get("in") is not None
            and review.get("out") is not None
            else "not applicable (image)"
            if file.get("kind") == "image"
            else "NOT APPROVED"
        )
        stop = (
            f"{review['narration_end']:.3f}s"
            if review.get("narration_end") is not None
            else "next guide/chapter boundary or clip end; see Care"
        )
        if c.get("using_alternative"):
            text += f"Guide-permitted alternative: {c['source_id']} instead of {c['primary_source_id']}. {c['selection_reason']}\n\n"
        text += f"## {c['id']} · {c['chapter_label']} · {c['source_id']}\n\nAt: {c['anchor']}\n\nNarration position: {t} ({c.get('timing_source', 'unmatched')}); visual stop: {stop}\n\nShow: {c['show']}\n\nLabel: {c['label']}\n\nCare: {c['care']}\n\nUploaded file: {file.get('name', 'NOT LINKED')}\n\nApproved local window: {window}\n\nStatus: {c['status_detail']}\n\nRecorded reuse basis (producer supplied, not app clearance): {file.get('license') or 'NOT RECORDED'}\n\nReference: {c.get('reference_url') or ''}\n\n"
    return text
