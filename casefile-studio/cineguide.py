"""v0.4.97 "Use my editing guide for suggestions" (off unless ticked).

When the box is ticked, suggesting cinematic graphics also reads the project's editing / production guide (the one
imported for the episode, `episode.parse_guide`: numbered placements with **At:** “anchor”, **Show:**, **Label:**,
**Care:**). The guide only says WHERE a graphic goes and WHICH type:

  * where: the cue's anchor, found in the narration (its sentence);
  * which: a graphic type named in its Show / Label / Care text ("a timeline graphic", "map", "quote card" ...);
    a type named after "no", "not", "never", "avoid", "without", "instead of" ... ("there is no need to make a fake
    message screen") is a type NOT to put there;
  * a cue that asks for an on-screen graphic without naming a type gets the best one the passage has.

The words on screen still come only from the narration: a guided graphic is the same narration-made graphic (a
cinegfx beat over the sentences the cue points at), never text from the guide. A cue that names no graphic (most
cues describe footage) changes nothing.
"""
from __future__ import annotations

import re

# words that name a graphic type, per collection category (the category's own label always counts too)
SYNONYMS = {
    "truecrime": {
        "timeline": ["timeline", "chronology", "time stamps", "timestamps", "time-stamped"],
        "findings": ["findings", "evidence board", "investigative findings"],
        "contradiction": ["contradiction", "contradictory", "conflicting accounts", "conflicting statements", "side by side",
                          "side-by-side", "split screen", "split-screen"],
        "legal": ["legal outcome", "charges card", "charge card", "court card", "docket", "verdict card", "sentencing card"],
        "digital": ["digital evidence", "phone records", "cell records", "cellphone records", "evidence list"],
        "turning": ["turning point"],
        "dossier": ["person file", "profile card", "dossier", "suspect card", "id card", "fact file"],
        "transcript": ["911 call", "transcript", "call recording", "audio waveform", "waveform"],
        "messages": ["message screen", "text messages", "text message", "messages", "call log", "texts"],
        "distance": ["distance", "drive time", "time window", "route map", "travel time"],
        "money": ["financial", "money trail", "insurance", "dollar figures", "money graphic"],
        "keyfact": ["key fact", "fact card", "stat card"],
        "steps": ["sequence of events", "step by step", "step-by-step", "steps"],
        "listing": ["numbered list", "bullet list", "list graphic", "list card"],
        "quote": ["quote card", "pull quote", "pull-quote", "statement excerpt", "quote graphic", "text quote", "on-screen quote"],
        "relations": ["relationship map", "family tree", "connections chart", "link chart"],
        "location": ["map", "locator", "location pin", "location card", "pin on"],
        "evidence": ["evidence detail", "lab result", "dna result", "forensic result"],
    },
    "documentary": {
        "timeline": ["timeline", "chronology"], "era": ["date stamp", "date card", "year card"], "route": ["route", "map"],
        "family": ["family tree"], "figures": ["key figures", "stat card"], "concept": ["definition"],
        "study": ["study citation", "citation"], "ring": ["statistic", "percentage"], "verse": ["verse"],
        "sacred": ["place card"], "revenue": ["revenue"], "stock": ["share price", "stock"], "funding": ["funding"],
        "deal": ["acquisition", "deal"], "document": ["document", "archival"],
    },
    "football": {"score": ["score card", "scoreline"], "lineup": ["line-up", "lineup", "formation"], "stats": ["stats", "statistics"],
                 "transfer": ["transfer"], "trophies": ["honours", "trophies"], "bracket": ["road to the final", "bracket"],
                 "tactics": ["tactics", "tactical"], "compare": ["comparison", "head to head", "head-to-head"]},
    "combat": {"tape": ["tale of the tape"], "scorecard": ["scorecard", "scorecards"], "record": ["fight record", "record card"],
               "weighin": ["weigh-in", "weigh in"], "result": ["result card"], "punches": ["punch stats"]},
    "entertainment": {"chart": ["chart run", "chart"], "awards": ["awards", "nominations"], "boxoffice": ["box office"],
                      "post": ["social post", "tweet", "instagram post"], "releases": ["discography", "release timeline"]},
}

# asks for an on-screen graphic without naming its type (the bare word "graphic" is not enough: "graphic material")
ANY_GRAPHIC = ["motion graphic", "animated graphic", "on-screen graphic", "onscreen graphic", "infographic", "text card",
               "graphic card", "title card", "on-screen text", "onscreen text", "text overlay", "text-only graphic",
               "graphics package", "lower third", "lower-third"]

NEGATION = r"\b(?:no|not|never|don'?t|do not|avoid|without|instead of|rather than|nor|skip|no need)\b"
# a one-word type ("location", "messages", "timeline") is often the footage itself ("location exterior", "the case
# timeline"): it asks for a graphic only with a graphic word in the same sentence; these name a graphic on their own
STRONG = {"map", "locator", "dossier", "waveform", "docket", "infographic", "scorecard", "scorecards"}
CONTEXT = (r"\b(?:graphics?(?!\s+(?:material|content|images?|footage|detail|violence|injur\w*))|card|on[- ]?screen|overlay|"
           r"animated|animation|motion|chart|map|list|board|lower[- ]third|title|text)\b")
FLOOR = 0.5       # a guided type is taken from this score (the plan's own threshold is 0.6: the guide asked for it)
NEAR = 1          # the graphic's passage may start this many sentences after the cue's sentence


def _norm_words(s):
    s = (s or "").lower().replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return re.findall(r"[a-z0-9']+", s)


def _mentions(text, phrase):
    """Where `phrase` is named in `text`: [(start, negated, asks)]. Negated: a negation earlier in the same clause,
    within eight words ("there is no need to make a fake message screen", "do not use a map"). Asks: it names a
    graphic (several words, a STRONG word, or a graphic word in the same sentence)."""
    out = []
    low = (text or "").lower().replace("’", "'")
    for m in re.finditer(r"(?<![\w-])" + re.escape(phrase.lower()) + r"(?![\w-])", low):
        before = re.split(r"[.;!?\n]|\bbut\b|\bthen\b", low[: m.start()])[-1]
        before = " ".join(before.split()[-8:])
        a = max(low.rfind(x, 0, m.start()) for x in ".;!?\n") + 1
        b = min([i for i in (low.find(x, m.end()) for x in ".;!?\n") if i >= 0] or [len(low)])
        sentence = low[a:m.start()] + " " + low[m.end():b]
        asks = " " in phrase.strip() or phrase.lower() in STRONG or bool(re.search(CONTEXT, sentence))
        out.append((m.start(), bool(re.search(NEGATION, before)), asks))
    return out


def kinds(text, collection_key, categories):
    """What a cue's text asks for: (wanted category keys, avoided category keys, asks for any graphic)."""
    want, avoid = set(), set()
    syn = SYNONYMS.get(collection_key, {})
    for key, label in categories.items():
        for ph in {label.lower(), *syn.get(key, [])}:
            for _, neg, asks in _mentions(text, ph):
                if neg:
                    avoid.add(key)
                elif asks:
                    want.add(key)
    want -= avoid
    anyg = any(not neg for ph in ANY_GRAPHIC for _, neg, _ in _mentions(text, ph))
    return want, avoid, anyg


def _locate(sent_words, anchor):
    """The sentence the anchor's words start in (the first eight words of it, in order), else None."""
    aw = _norm_words(anchor)[:8]
    if not aw:
        return None
    flat, owner = [], []
    for i, ws in enumerate(sent_words):
        flat += ws
        owner += [i] * len(ws)
    n = len(aw)
    for k in range(len(flat) - n + 1):
        if flat[k:k + n] == aw:
            return owner[k]
    if n > 4:  # a guide may quote a little differently: the first four words
        return _locate(sent_words, " ".join(aw[:4]))
    return None


def guide_cues(project):
    g = ((project.get("episode") or {}).get("guide")) or {}
    return [c for c in g.get("cues") or [] if isinstance(c, dict)]


def hints(project, story, collection):
    """The guide's graphic placements found in the narration: [{cue, sentence, want, avoid, any, why}] in story order
    (only cues that name or rule out a graphic and whose anchor is in the narration)."""
    cats = {k: c.label for k, c in collection.categories.items()}
    sent_words = [_norm_words(s.text) for s in story.sentences]
    out = []
    for c in guide_cues(project):
        # each field as written for this placement (its first paragraph: the guide's last field can run on into the
        # sections after the placements)
        text = " ".join(re.split(r"\n\s*\n|\n#", str(c.get(k) or ""))[0] for k in ("show", "label", "care"))
        want, avoid, anyg = kinds(text, collection.key, cats)
        if not (want or avoid or anyg):
            continue
        i = _locate(sent_words, c.get("anchor") or "")
        if i is None:
            continue
        show = re.sub(r"\s+", " ", str(c.get("show") or c.get("label") or "")).strip()
        out.append({"cue": str(c.get("id") or ""), "sentence": i, "want": sorted(want), "avoid": sorted(avoid), "any": anyg,
                    "why": show[:150]})
    out.sort(key=lambda h: h["sentence"])
    return out


def plan(story, collection, cands, hs, allowed):
    """The guided graphics: for each cue that asks for one, the best narration-made beat of that type (or of any type)
    over the cue's sentence. Returns [(beat, hint)] in story order, never overlapping, each `allowed`."""
    picks = []
    for h in hs:
        if not (h["want"] or h["any"]):
            continue
        s = h["sentence"]
        pool = [c for c in cands
                if c.score >= FLOOR and (c.category in h["want"] if h["want"] else True) and c.category not in h["avoid"]
                and (c.a <= s < c.b or s < c.a <= s + NEAR)
                and not any(c.a < p.b and p.a < c.b for p, _ in picks) and allowed(c)]
        if pool:
            best = max(pool, key=lambda c: (c.a <= s < c.b, c.score, -abs(c.a - s)))
            picks.append((best, h))
    return sorted(picks, key=lambda x: x[0].a)


def vetoed(beat, hs, near=2):
    """A beat of a type the guide rules out around one of its cues."""
    return any(beat.category in h["avoid"] and beat.a - near <= h["sentence"] < beat.b + near for h in hs)
