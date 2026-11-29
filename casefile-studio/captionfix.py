"""Captions after recording (v0.4.87): correct CapCut's SRT and JSON against
the locked script, and check a chat's corrected copies.

This is "6 SRT/JSON, Prompt 1" done in code. CapCut hears the recording and
writes the captions; it gets names, figures and some words wrong. The timing
is right and must not move. Casefile shows the caption TEXT exactly as the SRT
holds it (burned-in captions and the captions.srt export), so a misspelled
name reaches the finished video unless it is fixed here.

Rules (the same as the prompt):
- every SRT cue number, cue order, division into cues and timestamp stays as
  it is; in the JSON every timing value, word-timing array, ID, track and
  unrelated field stays as it is; no cue or timed word slot is added, removed,
  split or merged;
- only clear transcription mistakes are corrected, with the script as the
  reference: a misspelled word or name (similar spelling), a wrong figure
  (14 for 40) and capital letters on names;
- anything uncertain is left unchanged and reported: words the narrator may
  really have said differently, extra or missing words, and any correction
  that would need a different number of words in a cue or word slot;
- a figure written another way is not a mistake ("three thirty" for 3:30,
  "17th" for 17).

No web-framework imports here; app.py wires it to the Case desk.
"""
from __future__ import annotations

import copy
import difflib
import json
import re

# --------------------------------------------------------------------------
# Words and figures
# --------------------------------------------------------------------------

_ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
_TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()
_ORD = {"one": "first", "two": "second", "three": "third", "five": "fifth", "eight": "eighth", "nine": "ninth", "twelve": "twelfth"}
NUMBER_WORDS = set(_ONES) | set(_TENS[2:]) | {"hundred", "thousand", "million", "billion", "and", "oh", "o'clock", "oclock",
                                             "first", "second", "third", "fifth", "eighth", "ninth", "twelfth", "half", "quarter",
                                             "percent", "per", "cent", "dollars", "dollar"}


ABBREVIATIONS = {
    "sr": ["senior"], "jr": ["junior"], "dr": ["doctor", "drive"], "st": ["saint", "street"], "mr": ["mister"],
    "mrs": ["missus", "misses"], "ms": ["miz"], "lt": ["lieutenant"], "sgt": ["sergeant"], "det": ["detective"],
    "capt": ["captain"], "cpl": ["corporal"], "ofc": ["officer"], "gov": ["governor"], "sen": ["senator"], "rep": ["representative"],
    "ave": ["avenue"], "blvd": ["boulevard"], "rd": ["road"], "hwy": ["highway"], "mt": ["mount"], "ft": ["fort", "feet"],
    "no": ["number"], "vs": ["versus"], "v": ["versus"], "etc": ["etcetera"], "approx": ["approximately"],
    "us": ["united states"], "usa": ["united states of america", "united states"], "uk": ["united kingdom"],
    "am": ["a m"], "pm": ["p m"], "&": ["and"], "%": ["percent", "per cent"],
}


def _cardinal(n, and_word=False):
    if n < 20:
        return _ONES[n]
    if n < 100:
        return _TENS[n // 10] + ("" if n % 10 == 0 else " " + _ONES[n % 10])
    for size, name in ((10 ** 9, "billion"), (10 ** 6, "million"), (1000, "thousand"), (100, "hundred")):
        if n >= size:
            head, rest = divmod(n, size)
            tail = "" if rest == 0 else (" and " if and_word and rest < 100 else " ") + _cardinal(rest, and_word)
            return _cardinal(head, and_word) + " " + name + tail
    return str(n)


def _ordinal(words):
    *head, last = words.split(" ")
    if last in _ORD:
        last = _ORD[last]
    elif last.endswith("y"):
        last = last[:-1] + "ieth"
    else:
        last += "th"
    return " ".join(head + [last])


def _int_forms(n):
    forms = {_cardinal(n), _cardinal(n, True)}
    if 1100 <= n <= 2099 and n % 100:
        hi, lo = divmod(n, 100)
        forms.add(_cardinal(hi) + " " + ("oh " + _ONES[lo] if lo < 10 else _cardinal(lo)))
    if 1100 <= n <= 1999 and n % 100 == 0:
        forms.add(_cardinal(n // 100) + " hundred")
    return forms


def letters(s):
    return re.sub(r"[^a-z0-9]", "", s.lower().replace("’", "'"))


def forms(token):
    """Every way a written token can be spoken, as letters only."""
    core = token.strip().lower().replace("’", "'")
    core = re.sub(r"^[^\w$£]+|[^\w%]+$", "", core)
    out = set()
    m = re.fullmatch(r"([$£])?(\d{1,3}(?:,\d{3})+|\d+)(st|nd|rd|th|s|%)?", core)
    if m and len(m.group(2).replace(",", "")) <= 12:
        n = int(m.group(2).replace(",", ""))
        base = _int_forms(n)
        if m.group(3) in ("st", "nd", "rd", "th"):
            base = {_ordinal(f) for f in base}
        elif not m.group(3) and not m.group(1) and n < 10000:
            base |= {_ordinal(f) for f in base}  # "April 17" read as "April seventeenth"
        elif m.group(3) == "s":  # the 1990s
            base = {f + "s" for f in base} | {f[:-1] + "ies" for f in base if f.endswith("y")}
        elif m.group(3) == "%":
            base = {f + suffix for f in base for suffix in (" percent", " per cent")}
        if m.group(1):
            unit = "dollar" if m.group(1) == "$" else "pound"
            base = {f + " " + unit + plural for f in base | {str(n)} for plural in ("", "s")}
            return {letters(f) for f in base}
        out |= base
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", core)
    if m:
        h, mi = int(m.group(1)), int(m.group(2))
        hw = _cardinal(h)
        if mi == 0:
            out |= {hw, hw + " o'clock", hw + " hundred"}
        else:
            out |= {hw + " " + ("oh " + _ONES[mi] if mi < 10 else _cardinal(mi))}
    out.add(core)
    out |= set(ABBREVIATIONS.get(letters(core), []))
    return {letters(f) for f in out if letters(f)}


def is_figure(token):
    return bool(re.search(r"\d", token))


def is_number_word(token):
    return letters(token) in {letters(w) for w in NUMBER_WORDS} or bool(re.fullmatch(r"[a-z]+-[a-z]+", token.lower()) and all(p in NUMBER_WORDS for p in token.lower().split("-")))


def same_speech(caption_tokens, script_tokens):
    """True when two runs of tokens are the same words written differently."""
    if len(caption_tokens) > 6 or len(script_tokens) > 6:
        return False

    def joined(tokens):
        out = {""}
        for t in tokens:
            out = {a + b for a in out for b in forms(t)}
            if len(out) > 200:
                out = set(list(out)[:200])
        return out

    return bool(joined(caption_tokens) & joined(script_tokens))


def split_token(tok):
    """(lead punctuation, core, trail punctuation)."""
    m = re.fullmatch(r"([^\w$£]*)(.*?)([^\w%]*)", tok, re.S)
    return m.group(1), m.group(2), m.group(3)


def key(tok):
    f = sorted(forms(tok))
    core = letters(split_token(tok)[1])
    return core if core in f or not f else f[0]


# --------------------------------------------------------------------------
# The script
# --------------------------------------------------------------------------


def script_tokens(text):
    """The narration's words, with the start of each sentence marked."""
    words = []
    for line in (text or "").splitlines():
        s = line.strip()
        if not s or s.startswith(("#", "|")):
            continue
        for m in re.finditer(r"\S+", s):
            words.append(m.group(0))
    return [w for w in words if letters(w)]


# --------------------------------------------------------------------------
# Alignment: which caption words to change
# --------------------------------------------------------------------------


def _similar(a, b):
    a, b = letters(a), letters(b)
    if len(a) < 3 or len(b) < 3:
        return False  # "u" for "you", "an" for "and": too short to call a mistake
    if a.isdigit() != b.isdigit():
        return False
    return difflib.SequenceMatcher(None, a, b).ratio() >= 0.5


def plan_fixes(caption, script):
    """caption, script: lists of tokens. Returns (fixes {caption index: new
    token}, unresolved [{at, captions, script}], reasons {index: why})."""
    a = [key(t) for t in caption]
    b = [key(t) for t in script]
    fixes, why, unresolved = {}, {}, []
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            for k in range(i2 - i1):
                c, s = caption[i1 + k], script[j1 + k]
                lead, core, trail = split_token(c)
                s_core = split_token(s)[1]
                starts = j1 + k == 0 or re.search(r"[.?!:;—–-]['\"”’)]*$", script[j1 + k - 1]) or split_token(s)[0]
                if core != s_core and core.lower() == s_core.lower() and core[:1].islower() and s_core[:1].isupper() and not starts:
                    fixes[i1 + k], why[i1 + k] = lead + s_core + trail, "capital letter"
            continue
        cap, scr = caption[i1:i2], script[j1:j2]
        if cap and scr and same_speech(cap, scr):
            continue
        if op == "replace" and len(cap) == len(scr):
            for k, (c, s) in enumerate(zip(cap, scr)):
                if key(c) == key(s) or same_speech([c], [s]):
                    continue
                lead, core, trail = split_token(c)
                s_core = split_token(s)[1]
                if is_figure(c) and is_figure(s):
                    fixes[i1 + k], why[i1 + k] = lead + s_core + trail, "figure"
                elif (is_figure(c) and is_number_word(s)) or (is_figure(s) and is_number_word(c)):
                    fixes[i1 + k], why[i1 + k] = lead + s_core + trail, "figure"
                elif _similar(core, s_core):
                    fixes[i1 + k], why[i1 + k] = lead + s_core + trail, "spelling"
                else:
                    unresolved.append({"at": i1 + k, "captions": c, "script": s})
            continue
        unresolved.append({"at": i1, "captions": " ".join(cap) or "(nothing)", "script": " ".join(scr) or "(nothing)"})
    return fixes, unresolved, why


# --------------------------------------------------------------------------
# SRT
# --------------------------------------------------------------------------


def parse_srt(text):
    """[{index_line, time_line, text: [line numbers]}] over the raw lines."""
    nl = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(nl)
    cues, i = [], 0
    while i < len(lines):
        if not lines[i].strip():
            i += 1
            continue
        start = i
        idx = lines[i].strip().lstrip("\ufeff")
        if i + 1 < len(lines) and "-->" in lines[i + 1] and re.fullmatch(r"\d+", idx):
            cue = {"index_line": i, "time_line": i + 1, "text": []}
            i += 2
            while i < len(lines) and lines[i].strip():
                cue["text"].append(i)
                i += 1
            cues.append(cue)
        else:
            i = start + 1
    return nl, lines, cues


def srt_time(line):
    m = re.match(r"\s*(\d+):(\d{2}):(\d{2})[,.](\d{1,3})", line or "")
    if not m:
        return ""
    return f"{int(m.group(1)) * 60 + int(m.group(2))}:{m.group(3)}"


def srt_tokens(lines, cues):
    out = []
    for n, cue in enumerate(cues):
        for li in cue["text"]:
            for m in re.finditer(r"\S+", lines[li]):
                if letters(m.group(0)):
                    out.append({"cue": n, "line": li, "start": m.start(), "end": m.end(), "text": m.group(0)})
    return out


def correct_srt(srt_text, script):
    nl, lines, cues = parse_srt(srt_text)
    if not cues:
        raise ValueError("No SRT cues found (number, a time line with -->, then the caption text).")
    toks = srt_tokens(lines, cues)
    fixes, unresolved, why = plan_fixes([t["text"] for t in toks], script)
    new = list(lines)
    by_line = {}
    for i, value in fixes.items():
        by_line.setdefault(toks[i]["line"], []).append((toks[i]["start"], toks[i]["end"], value))
    for li, edits in by_line.items():
        s = new[li]
        for start, end, value in sorted(edits, reverse=True):
            s = s[:start] + value + s[end:]
        new[li] = s

    def where(i):
        cue = cues[toks[i]["cue"]] if i < len(toks) else cues[-1]
        return f"SRT cue {lines[cue['index_line']].strip()} ({srt_time(lines[cue['time_line']])})"

    return {
        "text": nl.join(new),
        "cues": len(cues),
        "fixes": [{"where": where(i), "was": toks[i]["text"], "now": v, "why": why[i]} for i, v in sorted(fixes.items())],
        "unresolved": [{"where": where(u["at"]), "captions": u["captions"], "script": u["script"]} for u in unresolved],
        "words": [fixes.get(i, t["text"]) for i, t in enumerate(toks)],
    }


# --------------------------------------------------------------------------
# CapCut JSON (draft_info.json / draft_content.json)
# --------------------------------------------------------------------------


def u16(s):
    return len(s.encode("utf-16-le")) // 2


def _caption_materials(data):
    if not (isinstance(data, dict) and isinstance(data.get("tracks"), list) and isinstance(data.get("materials"), dict)):
        raise ValueError("This is not a CapCut draft JSON (it needs tracks and materials).")
    texts = {m.get("id"): m for m in data["materials"].get("texts", []) if isinstance(m, dict)}
    segs = sorted(
        (s for t in data["tracks"] if isinstance(t, dict) and t.get("type") == "text" for s in t.get("segments", []) if isinstance(s, dict)),
        key=lambda s: (s.get("target_timerange") or {}).get("start", 0),
    )
    out, seen = [], set()
    for s in segs:
        m = texts.get(s.get("material_id"))
        if m is None or id(m) in seen or not isinstance(m.get("words"), dict) or not m["words"].get("text"):
            continue
        seen.add(id(m))
        out.append((s, m))
    if not out:
        raise ValueError("No CapCut caption words in this JSON.")
    return out


def _replace_in(text, edits):
    """Replace each (old, new) word in order inside text. Returns the new text and
    the edits as (utf-16 position, old length, new length)."""
    pos, spans = 0, []
    for old, new in edits:
        at = text.find(old, pos)
        if at < 0:
            at = text.lower().find(old.lower(), pos)
        if at < 0:
            continue
        spans.append((at, old, new))
        pos = at + len(old)
    for at, old, new in reversed(spans):
        text = text[:at] + new + text[at + len(old):]
    return text, spans


def _shift_ranges(styles, original, spans):
    """Move CapCut style ranges [a, b] (UTF-16 units) across the replacements."""
    edits = []
    for at, old, new in spans:
        p = u16(original[:at])
        edits.append((p, u16(old), u16(new) - u16(old)))
    for st in styles or []:
        r = st.get("range") if isinstance(st, dict) else None
        if not (isinstance(r, list) and len(r) == 2 and all(isinstance(x, int) for x in r)):
            continue
        a, b = r
        na, nb = a, b
        for p, length, d in edits:
            if a >= p + length:
                na += d
            if b >= p + length:
                nb += d
            elif b > p:
                nb += d
        st["range"] = [na, max(na, nb)]


def _fix_content(raw, word_edits):
    if not isinstance(raw, str) or not raw.strip() or not word_edits:
        return raw
    try:
        c = json.loads(raw)
    except ValueError:
        return raw
    if not isinstance(c, dict) or not isinstance(c.get("text"), str):
        return raw
    original = c["text"]
    c["text"], spans = _replace_in(original, word_edits)
    _shift_ranges(c.get("styles"), original, spans)
    return json.dumps(c, ensure_ascii=False, separators=(",", ":"))


def correct_json(json_text, script):
    try:
        data = json.loads(json_text)
    except ValueError as e:
        raise ValueError(f"The JSON file cannot be read: {e}.")
    mats = _caption_materials(data)
    # One timed slot can hold several words ("April 17th, 2024"): match word by
    # word, then rebuild the slot. The slot itself is never split or merged.
    slots = []  # (material, index in words.text, caption start seconds, word n in the slot, word)
    for seg, m in mats:
        start = ((seg.get("target_timerange") or {}).get("start") or 0) / 1e6
        for k, w in enumerate(m["words"]["text"]):
            if isinstance(w, str) and letters(w):
                st = (m["words"].get("start_time") or [0] * (k + 1))
                sec = start + (st[k] if k < len(st) and isinstance(st[k], (int, float)) else 0) / 1000
                for n, part in enumerate(re.findall(r"\S+", w)):
                    if letters(part):
                        slots.append((m, k, sec, n, part))
    fixes, unresolved, why = plan_fixes([s[4] for s in slots], script)
    out = copy.deepcopy(data)
    out_mats = {id(m): om for (_, m), (_, om) in zip(mats, _caption_materials(out))}
    per_slot = {}
    for i, value in sorted(fixes.items()):
        m, k, _, n, part = slots[i]
        per_slot.setdefault((id(m), k), []).append((n, part, value))
    per_mat = {}
    for (mid, k), edits in per_slot.items():
        per_mat.setdefault(mid, []).append((k, edits))
    for mid, slot_edits in per_mat.items():
        om = out_mats[mid]
        old_words = list(om["words"]["text"])
        pairs = []
        for k, edits in slot_edits:
            parts = {n: value for n, _, value in edits}
            seen = iter(range(10 ** 6))
            om["words"]["text"][k] = re.sub(r"\S+", lambda mm: parts.get(next(seen), mm.group(0)) if letters(mm.group(0)) else mm.group(0), old_words[k])
            pairs += [(split_token(part)[1], split_token(value)[1]) for _, part, value in edits]
        cw = om.get("current_words")
        if isinstance(cw, dict) and cw.get("text") == old_words:
            cw["text"] = list(om["words"]["text"])
        for field in ("content", "base_content"):
            if field in om:
                om[field] = _fix_content(om[field], pairs)
        if isinstance(om.get("recognize_text"), str) and om["recognize_text"]:
            om["recognize_text"] = _replace_in(om["recognize_text"], pairs)[0]

    def where(i):
        sec = slots[min(i, len(slots) - 1)][2]
        return f"JSON word at {int(sec // 60)}:{int(sec % 60):02d}"

    words = [fixes.get(i, s[4]) for i, s in enumerate(slots)]
    return {
        "text": json.dumps(out, ensure_ascii=False, separators=(",", ":")),
        "captions": len(mats),
        "fixes": [{"where": where(i), "was": slots[i][4], "now": v, "why": why[i]} for i, v in sorted(fixes.items())],
        "unresolved": [{"where": where(u["at"]), "captions": u["captions"], "script": u["script"]} for u in unresolved],
        "words": words,
    }


# --------------------------------------------------------------------------
# Checking corrected copies (a chat's, or our own)
# --------------------------------------------------------------------------

TEXT_FIELDS = {"content", "base_content", "recognize_text"}


def _compare(a, b, path, problems, text_changes):
    if len(problems) > 20:
        return
    if isinstance(a, dict) and isinstance(b, dict):
        if set(a) != set(b):
            gone, added = sorted(set(a) - set(b)), sorted(set(b) - set(a))
            problems.append(f"{path or 'the file'}: fields {'removed ' + ', '.join(gone[:4]) if gone else ''}{' ' if gone and added else ''}{'added ' + ', '.join(added[:4]) if added else ''}".strip())
        for k in a:
            if k in b:
                _compare(a[k], b[k], f"{path}.{k}" if path else k, problems, text_changes)
        return
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            problems.append(f"{path}: {len(a)} entries became {len(b)}")
            return
        words_text = path.endswith("words.text")
        for i, (x, y) in enumerate(zip(a, b)):
            if words_text and isinstance(x, str) and isinstance(y, str):
                if x != y:
                    if not x.strip() or not y.strip():
                        problems.append(f"{path}[{i}]: a spacer or a word slot was emptied or filled")
                    else:
                        text_changes.append(path)
                continue
            _compare(x, y, f"{path}[{i}]", problems, text_changes)
        return
    last = path.rsplit(".", 1)[-1]
    if last in TEXT_FIELDS and isinstance(a, str) and isinstance(b, str):
        if a != b:
            if last in ("content", "base_content"):
                try:
                    ca, cb = json.loads(a), json.loads(b)
                except ValueError:
                    problems.append(f"{path}: no longer valid caption content")
                    return
                if isinstance(ca, dict) and isinstance(cb, dict):
                    sa = [{k: v for k, v in s.items() if k != "range"} for s in ca.get("styles") or [] if isinstance(s, dict)]
                    sb = [{k: v for k, v in s.items() if k != "range"} for s in cb.get("styles") or [] if isinstance(s, dict)]
                    if sa != sb or {k for k in ca if k not in ("text", "styles")} != {k for k in cb if k not in ("text", "styles")}:
                        problems.append(f"{path}: the caption's look changed, not only its text")
            text_changes.append(path)
        return
    if a != b or type(a) is not type(b) and not (isinstance(a, (int, float)) and isinstance(b, (int, float)) and a == b):
        problems.append(f"{path}: {str(a)[:40]} became {str(b)[:40]}")


def check(script, srt_old=None, srt_new=None, json_old=None, json_new=None):
    """Compare corrected copies with the originals. Returns findings
    [{level, detail}] and ok (no fail)."""
    out = []

    def F(level, detail):
        out.append({"level": level, "detail": detail})

    srt_words = json_words = None
    if srt_old is not None and srt_new is not None:
        _, la, ca = parse_srt(srt_old)
        _, lb, cb = parse_srt(srt_new)
        if not ca or not cb:
            F("fail", "SRT: no cues found in " + ("the original" if not ca else "the corrected file") + ".")
        elif len(ca) != len(cb):
            F("fail", f"SRT: {len(ca)} cues became {len(cb)}. No cue may be added, removed, split or merged.")
        else:
            moved = [lb[y["index_line"]].strip() for x, y in zip(ca, cb)
                     if la[x["index_line"]].strip() != lb[y["index_line"]].strip() or la[x["time_line"]].strip() != lb[y["time_line"]].strip()]
            if moved:
                F("fail", f"SRT: cue numbers or timestamps changed in {len(moved)} cues (first: cue {moved[0]}). Timing must not change.")
            else:
                F("ok", f"SRT: all {len(ca)} cue numbers and timestamps are unchanged.")
            changed = sum(1 for x, y in zip(ca, cb) if [la[i] for i in x["text"]] != [lb[i] for i in y["text"]])
            F("info", f"SRT: caption text changed in {changed} cues.")
        if cb:
            srt_words = [t["text"] for t in srt_tokens(lb, cb)]
    if json_old is not None and json_new is not None:
        try:
            a, b = json.loads(json_old), json.loads(json_new)
        except ValueError as e:
            F("fail", f"JSON: the corrected file is not valid JSON ({e}).")
            a = b = None
        if a is not None:
            problems, changes = [], []
            _compare(a, b, "", problems, changes)
            if problems:
                F("fail", f"JSON: {len(problems)} changes outside the caption text, for example {problems[0]}. Timing, IDs and tracks must not change.")
            else:
                F("ok", "JSON: every timing value, word-timing array, ID and track is unchanged.")
            F("info", f"JSON: caption text changed in {len(changes)} places.")
            try:
                json_words = [part for _, m in _caption_materials(b) for w in m["words"]["text"] if isinstance(w, str)
                              for part in re.findall(r"\S+", w) if letters(part)]
            except ValueError as e:
                F("fail", f"JSON: {e}")
    tokens = script_tokens(script)
    for name, words in (("SRT", srt_words), ("JSON", json_words)):
        if words is None:
            continue
        fixes, unresolved, _ = plan_fixes(words, tokens)
        if fixes:
            F("warn", f"{name}: {len(fixes)} {'word still differs' if len(fixes) == 1 else 'words still differ'} from the script and look like mistakes, for example "
                      f"\"{words[min(fixes)]}\" for \"{fixes[min(fixes)]}\".")
        else:
            F("ok", f"{name}: no clear mistake left against the script.")
        if unresolved:
            n = len(unresolved)
            F("info", f"{name}: {n} {'place differs' if n == 1 else 'places differ'} from the script and {'was' if n == 1 else 'were'} left alone (check by ear).")
    if srt_words is not None and json_words is not None:
        sm = difflib.SequenceMatcher(None, [letters(w) for w in srt_words], [letters(w) for w in json_words], autojunk=False)
        differ = sum(1 for op in sm.get_opcodes() if op[0] != "equal")
        if differ:
            F("warn", f"The SRT and the JSON disagree in {differ} places.")
        else:
            F("ok", "The SRT and the JSON say the same words.")
    return {"ok": not any(f["level"] == "fail" for f in out), "findings": out}


def correct(script, srt_text=None, json_text=None):
    """Correct whichever files are given and check the result."""
    if not (srt_text or json_text):
        raise ValueError("Load the SRT, the JSON, or both.")
    tokens = script_tokens(script)
    if len(tokens) < 5:
        raise ValueError("The locked script is empty. Lock the script at gate 8 (or load it in Episode setup) first.")
    out = {"srt": None, "json": None, "fixes": [], "unresolved": []}
    if srt_text:
        s = correct_srt(srt_text, tokens)
        out["srt"] = s["text"]
        out["fixes"] += s["fixes"]
        out["unresolved"] += s["unresolved"]
        out["srt_cues"] = s["cues"]
    if json_text:
        j = correct_json(json_text, tokens)
        out["json"] = j["text"]
        out["fixes"] += j["fixes"]
        out["unresolved"] += j["unresolved"]
        out["json_captions"] = j["captions"]
    out["check"] = check(script, srt_text, out["srt"], json_text, out["json"])
    return out
