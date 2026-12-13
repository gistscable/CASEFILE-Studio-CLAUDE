"""v0.5.0 Cinematic graphics with your own words, like the motion graphics.

A cinematic graphic is normally drawn from the narration: its detector reads the words (the payload) and every reveal
lands when the narration says it (the graphic's word clock, cinematic.timeline). That stays exactly as it was for every
graphic you leave alone.

Once you type into a graphic's words, make a type the passage has nothing for, or start one from scratch, the graphic is
"typed" (`item["typed"] = {"at": {line: timeline seconds}}`):

  * `item["payload"]` holds the words as you typed them (the design's own payload, field for field: SCHEMA says which
    fields are drawn and how they are edited). Every word you type is drawn exactly as typed; an empty field or line
    is not drawn.
  * Each line (a field, or one item of a list) has its own time in `typed.at` (timeline seconds, to the millisecond).
  * The graphic is drawn from a word clock made of your words (`compile`): each line's words are "said" from its time,
    and the design's own reveal points (its `phrase` fields) are set on that line, so every line comes in at its time
    the way the design brings in a narration line. Numbers the design counts or measures (a stat's count-up, a bar's
    length, a record strip) are read from what you typed.

SCHEMA covers every design of every set (tests/test_v050.py checks all of them: blank, typed, odd input).
"""
from __future__ import annotations

import copy
import datetime as dt
import json
import math
import re

TAIL, LAST_HOLD, MIN_PAUSE = 0.25, 1.0, 0.12   # cinematic.TAIL / LAST_HOLD / MIN_PAUSE
PACE = 0.3        # seconds a typed word is "said" over (about 200 words a minute), less when the next line comes sooner
GAP = 1.2         # seconds between lines that have no time of their own
LEAD_IN = 0.4     # the first line with no time of its own comes in this long after the graphic
MAX_TEXT = 300    # characters in one field
MAX_LONG = 600    # in a long field (a quote, a definition)
MAX_LIST = 10     # items in one list
ANCHOR = re.compile(r"^(?:phrase|phrase_\w+|\w+_phrase)$")


# ====================================================================== the fields of each design

def F(k, label, kind="text", opts=None, req=False, lo=None, hi=None, hint="", prime=False, num=False):
    """One field: `k` its key (a dotted path inside the line: "fee.value", "window.0"); kind text|long|int|stat|date|clock|
    choice|check|names; `req`: the line is drawn only once this is filled (a moment needs its year to sit on the axis);
    `prime`: the field a passage's sentences go into when the design is made from a passage it has nothing for;
    `num`: it must hold a number (a bar's length, a weight on a scale) for its line to be drawn."""
    return {"k": k, "label": label, "kind": kind, "opts": opts, "req": req or num, "lo": lo, "hi": hi, "hint": hint, "prime": prime,
            "num": num}


def S(k, label, kind="text", fixed=False, anchors=(), main=False, **kw):  # kw: F's (req: the design needs it to be drawn)
    """A line of one field. `fixed`: the design shows it with the graphic itself (a heading): no time of its own."""
    return {"t": "s", "id": k, "label": label, "fields": [F(k, label, kind, **kw)], "fixed": fixed, "anchors": list(anchors), "main": main}


def G(key, label, fields, fixed=False, anchors=(), main=False):
    """A line of several fields that come in together (\"38 miles\", \"married in 1852\")."""
    return {"t": "g", "id": key, "label": label, "fields": fields, "fixed": fixed, "anchors": list(anchors), "main": main}


def LS(k, label, item, max=MAX_LIST, anchors=(), prime=False, hint="", min=2, need=1):
    """A list of single lines (steps, stops, charges). `need`: how many it must have for the design to be drawn."""
    return {"t": "ls", "id": k, "label": label, "item": item, "fields": [F("", item, "text", hint=hint, prime=prime)],
            "max": max, "anchors": list(anchors), "min": min, "need": need, "fixed": False, "main": False}


def LD(k, label, item, fields, new=None, max=MAX_LIST, anchors=(), min=2, need=1):
    """A list of items of several fields (rows, moments, cards). `new`: the design's own keys a new item starts with."""
    return {"t": "ld", "id": k, "label": label, "item": item, "fields": fields, "new": new or {}, "max": max,
            "anchors": list(anchors), "min": min, "need": need, "fixed": False, "main": False}


UPDOWN = [["up", "A rise"], ["down", "A fall"]]
ICONS = [["trophy", "Trophy"], ["star", "Star"], ["belt", "Belt"], ["disc", "Record"], ["play", "Play button"],
         ["chart", "Chart"], ["crown", "Crown"], ["ball", "Ball"], ["people", "People"]]
WLD = [["W", "Won"], ["L", "Lost"], ["D", "Drew"]]
EDGE = [[None, "Even"], [0, "Left"], [1, "Right"]]


def _points(main_list="points", rival=False):
    out = [S("subject", "Subject", fixed=True)]
    if rival:
        out.append(S("rival", "Rival", anchors=("rival_phrase",)))
    else:
        out.append(S("title", "Title", fixed=True))
    out.append(LD(main_list, "Moments", "Moment",
                  [F("year", "Year", "int", req=True, lo=1, hi=9999), F("label", "What happened", prime=True),
                   F("dir", "Rise or fall", "choice", opts=UPDOWN), F("comeback", "A comeback", "check")],
                  new={"dir": "up", "comeback": False, "year_phrase": "", "phrase": "", "sent": 0, "people": []}))
    return out


def _timeline(clock):
    f = [F("date", "Date", "date", req=True)]
    if clock:
        f.append(F("clock", "Time", "clock", hint="6:10 PM"))
    f.append(F("label", "What happened", prime=True))
    return [S("chapter", "Heading", fixed=True),
            LD("events", "Events", "Event", f, new={"sub": "", "phrase_date": "", "phrase_clause": "", "rel": None, "sent": 0,
                                                     "people": [], "tag": "", "clock": "", "ampm": ""})]


def _stats(lst="stats", icons=False, extra=(), num=False):
    f = [F("value", "Number", "stat", req=True, num=num, hint="70M, $1.2B, 40%"), F("label", "Label", prime=True)]
    if icons:
        f.append(F("kind", "Icon", "choice", opts=ICONS))
    return [*extra, LD(lst, "Figures", "Figure", f, new={"kind": "chart", "phrase": "", "icon": "trophy"})]


SCHEMA = {
    # ---------------------------------------------------------------- combat
    "combat": {
        "tape": [S("left", "Left fighter", fixed=True), S("right", "Right fighter", fixed=True),
                 LD("rows", "Rows", "Row", [F("label", "Label", prime=True), F("left", "Left"), F("right", "Right"),
                                             F("edge", "Edge", "choice", opts=EDGE)],
                    new={"key": "custom", "edge": None, "phrase_l": "", "phrase_r": ""})],
        "journey": [S("subject", "Subject", fixed=True),
                    LD("moments", "Moments", "Moment",
                       [F("year", "Year", "int", req=True, lo=1, hi=9999), F("label", "What happened", prime=True),
                        F("belt", "Title or belt"),
                        F("kind", "Result", "choice", opts=[["won", "Won"], ["regained", "Won back"], ["lost", "Lost"]])],
                       new={"kind": "won", "phrase": "", "year_phrase": "", "sent": 0})],
        "legacy": [S("subject", "Subject", fixed=True), S("rival", "Rival", anchors=("rival_phrase",)),
                   LD("moments", "Moments", "Moment",
                      [F("year", "Year", "int", req=True, lo=1, hi=9999), F("label", "What happened", prime=True),
                       F("dir", "Rise or fall", "choice", opts=UPDOWN), F("comeback", "A comeback", "check")],
                      new={"dir": "up", "comeback": False, "phrase": "", "year_phrase": "", "sent": 0, "people": []}, max=5)],
        "scorecard": [LD("cards", "Judges' cards", "Card",
                         [F("judge", "Judge", prime=True), F("a", "Score A", "int", req=True, lo=0, hi=999),
                          F("b", "Score B", "int", req=True, lo=0, hi=999), F("for", "In favour of")], new={"phrase": ""}),
                      S("decision", "Decision"), S("winner", "Winner")],
        "record": [S("name", "Fighter", fixed=True),
                   LD("rows", "Record", "Figure",
                      [F("label", "What", "choice", req=True, opts=[["WINS", "Wins"], ["LOSSES", "Losses"], ["DRAWS", "Draws"],
                                                                    ["KNOCKOUTS", "Knockouts"]]),
                       F("value", "Number", "int", req=True, lo=0, hi=999)], new={"label": "WINS"}),
                   S("tag", "Tag")],
        "weighin": [S("kicker", "Heading", fixed=True),
                    LD("fighters", "Fighters", "Fighter",
                       [F("name", "Name", prime=True), F("value", "Weight", num=True, hint="224"), F("unit", "Unit"),
                        F("missed", "Missed weight", "check")], new={"unit": "LBS", "missed": False, "phrase": ""})],
        "result": [S("winner", "Winner", anchors=("phrase",)), S("verb", "How", hint="knocked out"), S("loser", "Loser"),
                   S("round", "Round", "int", lo=1, hi=99, anchors=("round_phrase",)), S("time", "Time"), S("method", "Method")],
        "punches": [S("what", "What was thrown", fixed=True),
                    LD("fighters", "Fighters", "Fighter",
                       [F("name", "Name", prime=True), F("landed", "Landed", "int", req=True, lo=0, hi=99999),
                        F("thrown", "Thrown", "int", req=True, lo=1, hi=99999)], new={"phrase": ""})],
        "reign": [S("subject", "Subject", fixed=True), S("title", "Title", fixed=True),
                  LD("reigns", "Reigns", "Reign",
                     [F("value", "Length", num=True, hint="412"), F("unit", "Unit"), F("ord", "Which reign", hint="second"),
                      F("span", "Years", hint="2011–2012", prime=True)], new={"unit": "DAYS", "phrase": "", "start": 0})],
        "matchcard": [S("event", "Event", fixed=True),
                      LD("bouts", "Bouts", "Bout", [F("a", "Fighter A", prime=True), F("b", "Fighter B"),
                                                     F("main", "Main event", "check")], new={"main": False, "phrase": ""})],
        "feud": [S("left", "Left", fixed=True), S("right", "Right", fixed=True),
                 LD("meetings", "Meetings", "Meeting",
                    [F("side", "Winner", "choice", opts=[[0, "Left"], [1, "Right"], [None, "Neither"]]), F("verb", "How", hint="beat"),
                     F("year", "Year", "int", lo=1, hi=9999), F("detail", "Detail", prime=True)],
                    new={"side": 0, "verb": "beat", "phrase": "", "x": "", "y": "", "winner": None})],
        "counter": [S("subject", "Subject", fixed=True),
                    LD("rows", "Counts", "Count", [F("num", "Number", "int", req=True, lo=0, hi=9999), F("label", "Label", prime=True)],
                       new={"time": True, "phrase": ""})],
    },
    # ---------------------------------------------------------------- entertainment
    "entertainment": {
        "career": _points(),
        "impact": _stats(icons=True, extra=(S("subject", "Subject", fixed=True), S("work", "Work", fixed=True))),
        "releases": [S("subject", "Subject", fixed=True), S("kind", "Heading", fixed=True, hint="RELEASES, FILMS"),
                     LD("works", "Works", "Work", [F("title", "Title", req=True, prime=True), F("year", "Year", "int", lo=1, hi=9999)],
                        new={"phrase": ""})],
        "chart": [S("work", "Work", fixed=True), S("chart", "Chart", fixed=True),
                  LD("points", "Positions", "Position", [F("pos", "Position", "int", req=True, lo=1, hi=999), F("verb", "Move", prime=True)],
                     new={"phrase": ""})],
        "awards": [S("subject", "Subject", fixed=True), S("award", "Award", fixed=True), S("nom_word", "Nominations word", fixed=True),
                   S("noms", "Nominations", "int", lo=1, hi=60, anchors=("noms_phrase",), req=True),
                   S("wins", "Wins", "int", lo=0, hi=60, anchors=("wins_phrase",))],
        "post": [S("who", "Who", fixed=True), S("date", "Date", fixed=True), S("head", "Heading", fixed=True),
                 S("quote", "Post", "long", anchors=("phrase",), prime=True)],
        "boxoffice": [S("film", "Film", fixed=True),
                      LD("rows", "Figures", "Figure", [F("label", "Label", prime=True), F("stat.value", "Amount", "stat", num=True, hint="$42M")],
                         new={"cur": "$", "phrase": "", "stat": {"value": ""}, "amount": 0.0})],
    },
    # ---------------------------------------------------------------- true crime
    "truecrime": {
        "findings": [S("chapter", "Heading", fixed=True), S("agency", "Agency", fixed=True), S("source", "Source", fixed=True, req=True),
                     S("role", "Role", fixed=True), S("briefing", "Briefing date", "date", fixed=True),
                     LD("items", "Findings", "Finding",
                        [F("label", "Finding", req=True, prime=True), F("status", "Status"),
                         F("kind", "Look", "choice", opts=[["possible", "Possible"], ["ruled", "Ruled out"], ["open", "Open"]]),
                         F("note", "Note")], new={"kind": "open", "source": "", "evidence": "", "phrase": ""})],
        "timeline": _timeline(clock=True),
        "contradiction": [S("chapter", "Heading", fixed=True),
                          LD("official", "One account", "Statement", [F("who", "Who"), F("text", "Says", req=True, prime=True)],
                             new={"via": "", "cite": "", "negated": False, "phrase": ""}, min=1),
                          LD("family", "The other account", "Statement", [F("who", "Who"), F("text", "Says", req=True)],
                             new={"via": "", "cite": "", "negated": False, "phrase": ""}, min=1)],
        "legal": [S("defendant", "Defendant", fixed=True), LS("charges", "Charges", "Charge", prime=True, need=0),
                  S("outcome", "Outcome"), S("judge", "Judge"), S("court", "Court"),
                  S("date", "Date", "date", anchors=("date_phrase",)), S("attrib", "Source")],
        "digital": [S("by", "By", fixed=True),
                    LD("items", "Evidence", "Item", [F("label", "Item", req=True, prime=True), F("status", "Status"), F("detail", "Detail")],
                       new={"phrase": "", "sent": 0, "status_phrase": ""})],
        "turning": [S("question", "Question", "long", prime=True), S("date", "Date", "date", anchors=("date_phrase",), req=True),
                    S("days", "Days after", "int", lo=-99999, hi=99999), S("incident", "After the…", hint="killing"),
                    S("event", "What happened", anchors=("event_phrase",)), S("charge", "Charge")],
        "dossier": [S("chapter", "Heading", fixed=True), S("name", "Name", fixed=True),
                    LD("rows", "Rows", "Row", [F("label", "Label"), F("value", "Value", req=True, prime=True)], new={"key": "custom", "phrase": ""}, need=0),
                    S("status", "Status", anchors=("status_phrase",))],
        "transcript": [S("source", "Source", fixed=True, anchors=("source_phrase",)), S("who", "Who"), S("to", "To"),
                       S("time", "Time"), S("date", "Date"), S("quote", "Words", "long", main=True, prime=True)],
        "messages": [S("me", "Phone of", fixed=True), S("other", "Other person", fixed=True),
                     LD("entries", "Messages", "Message",
                        [F("kind", "Kind", "choice", opts=[["text", "Text"], ["call", "Call"], ["missed", "Missed call"]]),
                         F("who", "From"), F("text", "Text", prime=True), F("length", "Call length"), F("time", "Time")],
                        new={"kind": "text", "to": "", "phrase": "", "side": "right"})],
        "distance": [S("a", "From", anchors=("a_phrase",)), S("b", "To", anchors=("b_phrase",)),
                     G("dist", "Distance", [F("num", "Distance", hint="38"), F("unit", "Unit")], anchors=("dist_phrase",)),
                     S("travel", "Travel time"),
                     G("window", "Time window", [F("window.0", "From"), F("window.1", "To")]), S("gap", "Gap")],
        "money": [S("who", "Who", fixed=True),
                  LD("items", "Money", "Amount",
                     [F("amount", "Amount", req=True, hint="$750,000"), F("label", "Label", prime=True),
                      F("kind", "Kind", "choice", opts=[["policy", "Policy"], ["transfer", "Transfer"], ["withdrawal", "Withdrawal"],
                                                         ["payout", "Payout"], ["debt", "Debt"], ["missing", "Missing"], ["estate", "Estate"]]),
                      F("date", "When"), F("detail", "Detail"), F("beneficiary", "Beneficiary")],
                     new={"kind": "transfer", "phrase": ""})],
        "keyfact": [S("kicker", "Lead-in"), S("fact", "Fact", main=True, prime=True), S("tail", "After the fact"), S("sub", "Follow-up")],
        "steps": [S("kicker", "Heading", fixed=True), LS("items", "Steps", "Step", prime=True)],
        "listing": [S("title", "Heading", fixed=True), LS("items", "Items", "Item", prime=True)],
        "quote": [S("quote", "Quote", "long", prime=True), S("who", "Who")],
        "relations": [S("center", "Centre"), LD("links", "People", "Person", [F("name", "Name", req=True, prime=True), F("rel", "Relation")])],
        "location": [S("event", "What happened"), S("place", "Place", prime=True), S("region", "Region")],
        "evidence": [S("label", "Label", fixed=True), S("finding", "Finding", "long", prime=True), S("mark", "Marked words", hint="words of the finding")],
    },
    # ---------------------------------------------------------------- documentary
    "documentary": {
        "timeline": _timeline(clock=False),
        "figures": _stats(icons=True, extra=(S("heading", "Heading", fixed=True), S("subject", "Subject", fixed=True),
                                             S("work", "Work", fixed=True))),
        "arc": _points(),
        "era": [S("big", "Big line", hint="1961", main=True), S("small", "Small line", hint="3 APRIL"), S("place", "Place")],
        "route": [S("who", "Who", fixed=True), LS("stops", "Stops", "Stop", prime=True, need=2), S("length", "Length")],
        "document": [S("doc", "Document", fixed=True, hint="telegram, letter"), S("from", "From"), S("date", "Date"),
                     S("quote", "Text", "long", prime=True)],
        "family": [G("couple", "Couple", [F("a", "Partner"), F("b", "Partner"), F("year", "Year")], anchors=("phrase_m",)),
                   LS("kids", "Children", "Child", anchors=("phrase_k",), prime=True), S("kids_word", "Children word", fixed=True)],
        "revenue": [S("measure", "Measure", fixed=True), S("who", "Who", fixed=True),
                    LD("points", "Amounts", "Amount", [F("value", "Amount", "stat", num=True, hint="$40M"), F("year", "Year", "int", req=True, lo=1, hi=9999)],
                       new={"phrase": "", "cur": "$", "amount": 0.0}, need=2)],
        "stock": [S("co", "Company", fixed=True), S("what", "What", fixed=True), S("verb", "Move", main=True, hint="fell"),
                  S("down", "A fall", "check"), S("pct", "Per cent", hint="38", num=True), S("when", "When"),
                  G("prices", "Prices", [F("from", "From"), F("to", "To")]), S("date", "Date")],
        "funding": [S("who", "Who", fixed=True),
                    LD("rounds", "Rounds", "Round", [F("value", "Amount", "stat", num=True, hint="$2M"), F("round", "Round", prime=True),
                                                      F("year", "Year")], new={"phrase": "", "cur": "$", "amount": 0.0})],
        "deal": [S("buyer", "Buyer", main=True), S("verb", "Deal", hint="ACQUIRED"), S("target", "Target"),
                 S("price.value", "Price", "stat", anchors=("price_phrase",), hint="$2.3B"), S("date", "Date")],
        "concept": [S("term", "Term", anchors=("phrase",), req=True), S("def", "Definition", "long", prime=True)],
        "study": [G("head", "Study", [F("kind", "Kind"), F("year", "Year"), F("inst", "Institution"), F("who", "Who")], main=True),
                  G("part", "Who took part", [F("part.n", "How many"), F("part.who", "Who")], anchors=("part.phrase",)),
                  S("dur", "How long"), S("said", "Finding", "long", prime=True)],
        "ring": [S("mode", "Kind", "choice", fixed=True, opts=[["pct", "Per cent"], ["inm", "N in M"]]),
                 G("nums", "Number", [F("n", "Number", hint="68", num=True), F("m", "In (for N in M)")], main=True),
                 S("who", "Of whom"), S("rest", "What they did", prime=True)],
        "brain": [G("region", "Region", [F("region", "Region", "choice", opts=[]), F("said", "As said")], main=True),
                  S("app", "Description"), S("pred", "What it did", prime=True)],
        "verse": [S("ref", "Reference", anchors=("phrase",)), S("quote", "Text", "long", prime=True), S("trans", "Translation")],
        "sacred": [S("name", "Name", anchors=("phrase",)),
                   G("built", "Built", [F("built.verb", "Verb", hint="built"), F("built.hedge", "Hedge", hint="in"), F("built.date", "Date")]),
                   S("where", "Where", prime=True)],
        "ages": [LD("items", "Ages", "Age", [F("date", "Date", req=True), F("hedge", "Hedge", hint="around"), F("label", "What", prime=True)],
                    new={"phrase": ""})],
    },
    # ---------------------------------------------------------------- football
    "football": {
        "stats": _stats(extra=(S("subject", "Subject", fixed=True), S("team", "Team", fixed=True), S("period", "Period", fixed=True))),
        "bracket": [S("team", "Team", fixed=True), S("competition", "Competition", fixed=True),
                    LD("rounds", "Rounds", "Round", [F("stage", "Stage"), F("opponent", "Opponent", req=True, prime=True), F("score", "Score"),
                                                      F("result", "Result", "choice", opts=WLD)],
                       new={"result": "W", "phrase": "", "stage_phrase": ""}),
                    S("outcome", "Outcome", anchors=("outcome_phrase",))],
        "tactics": [LD("formations", "Formations", "Formation", [F("text", "Formation", req=True, hint="4-3-3"), F("team", "Team")],
                       new={"phrase": "", "shape": []}, max=2, min=1),
                    LD("notes", "Notes", "Note",
                       [F("label", "Note", req=True, prime=True),
                        F("kind", "Drawn as", "choice", opts=[["press", "Pressing"], ["counter", "Counter-attack"], ["highline", "High line"],
                                                              ["lowblock", "Low block"], ["wide", "Width"], ["possession", "Possession"],
                                                              ["direct", "Direct"], ["falsenine", "False nine"]]),
                        F("side", "Side", "choice", opts=[["", "Both"], ["left", "Left"], ["right", "Right"]])],
                       new={"kind": "press", "side": "", "phrase": ""}, max=4)],
        "risefall": _points(),
        "score": [S("home", "Home", anchors=("team_phrase",)), S("away", "Away"),
                  G("scores", "Score", [F("left", "Home goals", "int", lo=0, hi=99), F("right", "Away goals", "int", lo=0, hi=99)],
                    anchors=("score_phrase",), main=True),
                  S("date", "Date"), S("venue", "Venue"), S("competition", "Competition"),
                  LD("goals", "Goals", "Goal", [F("name", "Scorer", req=True), F("minute", "Minute", "int", lo=0, hi=200)], new={"phrase": ""}, need=0)],
        "compare": [S("left", "Left", fixed=True), S("right", "Right", fixed=True),
                    LD("rows", "Rows", "Row", [F("label", "Label", prime=True), F("left.value", "Left", "stat", num=True),
                                                F("right.value", "Right", "stat", num=True)],
                       new={"edge": None, "left": {"value": "", "phrase": ""}, "right": {"value": "", "phrase": ""}})],
        "transfer": [S("subject", "Player", fixed=True),
                     LD("moves", "Moves", "Move", [F("to", "To", req=True, prime=True), F("from", "From"), F("year", "Year", "int", lo=1, hi=9999),
                                                    F("fee.value", "Fee", "stat", hint="£85M"), F("note", "Note")],
                        new={"verb": "joined", "phrase": "", "fee": {"value": "", "phrase": ""}})],
        "trophies": _stats("rows", icons=True, extra=(S("subject", "Subject", fixed=True),), num=True),
        "lineup": [S("team", "Team", fixed=True), S("formation", "Formation", anchors=("formation_phrase",), hint="4-3-3"),
                   S("occasion", "Occasion"), S("gk", "Goalkeeper", "names"),
                   LS("lines", "Lines (back to front)", "Line", hint="names, separated by commas", min=3)],
        "road": [S("subject", "Player", fixed=True),
                 LD("stops", "Clubs", "Club", [F("to", "Club", req=True, prime=True), F("year", "Year", "int", req=True, lo=1, hi=9999)],
                    new={"verb": "joined", "phrase": ""})],
    },
}


def _brain_regions():
    try:
        from cinegfx.collections import doc_psychology as P
        return [[k, k[:1].upper() + k[1:]] for k in P.REGIONS]
    except Exception:  # pragma: no cover
        return []


SCHEMA["documentary"]["brain"][0]["fields"][0]["opts"] = _brain_regions()

# The keys a design reads that are not typed (what a blank graphic starts with)
BASE = {
    ("combat", "record"): {"w": 0, "l": 0, "d": 0, "phrase": ""},
    ("combat", "result"): {"phrase": "", "round_phrase": "", "round": None},
    ("combat", "punches"): {"what": "punches"},
    ("combat", "weighin"): {"kicker": "WEIGH-IN"},
    ("combat", "legacy"): {"rival_phrase": ""},
    ("entertainment", "career"): {"arc": "redemption"},
    ("entertainment", "awards"): {"nom_word": "nominations", "noms_phrase": "", "wins_phrase": ""},
    ("entertainment", "post"): {"head": "POSTED ON SOCIAL MEDIA", "phrase": ""},
    ("truecrime", "findings"): {"quote": None, "briefing": None, "chapter_no": None},
    ("truecrime", "timeline"): {"chapter_no": None, "incident": None, "clock": False},
    ("truecrime", "contradiction"): {"topic": [], "context": None},
    ("truecrime", "legal"): {"court": None, "hearing": None, "attrib": None, "date": None, "date_phrase": ""},
    ("truecrime", "digital"): {"route": [], "origin": None, "origin_loc": None, "time": None, "date": None, "briefing": None,
                               "place": None, "nyc": False, "incident": ""},
    ("truecrime", "turning"): {"subject": "", "age": None, "who": "", "date": None, "date_phrase": "", "event_phrase": "", "days": None},
    ("truecrime", "dossier"): {"chapter_no": None, "status_phrase": ""},
    ("truecrime", "transcript"): {"source_phrase": ""},
    ("truecrime", "messages"): {"date": ""},
    ("truecrime", "distance"): {"value": None, "window": ["", ""], "a_phrase": "", "b_phrase": "", "dist_phrase": ""},
    ("truecrime", "quote"): {"verb": "said"},
    ("documentary", "timeline"): {"chapter_no": None, "incident": None},
    ("documentary", "arc"): {"arc": "redemption"},
    ("documentary", "era"): {"kind": "day", "phrase": ""},
    ("documentary", "document"): {"kind": ""},
    ("documentary", "family"): {"kids_word": "children", "phrase_m": "", "phrase_k": ""},
    ("documentary", "stock"): {"down": True, "phrase": ""},
    ("documentary", "deal"): {"what": "", "sold": False, "price": {"value": ""}, "phrase": "", "price_phrase": ""},
    ("documentary", "concept"): {"phrase": ""},
    ("documentary", "study"): {"verb": "found", "finding": "", "phrase": "", "part": {"n": "", "who": "", "phrase": ""}},
    ("documentary", "ring"): {"mode": "pct", "phrase": ""},
    ("documentary", "brain"): {"region": "amygdala", "phrase": ""},
    ("documentary", "verse"): {"phrase": ""},
    ("documentary", "sacred"): {"built": {"verb": "built", "hedge": "in", "date": ""}, "phrase": ""},
    ("football", "risefall"): {"arc": "redemption"},
    ("football", "bracket"): {"outcome_phrase": ""},
    ("football", "score"): {"result": "D", "score_phrase": "", "team_phrase": ""},
    ("football", "lineup"): {"formation_phrase": "", "gk": [], "lines": []},
}


# v0.5.1 how many items a design has room for (its detector never makes more): a list cannot grow past it
FITS = {("combat", "punches", "fighters"): 2, ("combat", "counter", "rows"): 3, ("entertainment", "impact", "stats"): 6,
        ("documentary", "figures", "stats"): 6, ("football", "stats", "stats"): 6, ("truecrime", "digital", "items"): 8,
        ("truecrime", "findings", "items"): 6}
for (_c, _k, _l), _n in FITS.items():
    for _ln in SCHEMA[_c][_k]:
        if _ln["id"] == _l:
            _ln["max"] = min(_ln["max"], _n)


def spec(collection, category):
    return (SCHEMA.get(collection) or {}).get(category)


def designs():
    return [(c, k) for c, cats in SCHEMA.items() for k in cats]


# ====================================================================== paths

def _get(d, path, default=None):
    cur = d
    for part in path.split(".") if path else []:
        if isinstance(cur, list):
            try:
                cur = cur[int(part)]
            except (ValueError, IndexError):
                return default
        elif isinstance(cur, dict):
            if part not in cur:
                return default
            cur = cur[part]
        else:
            return default
    return cur


def _set(d, path, v):
    parts = path.split(".")
    cur = d
    for i, part in enumerate(parts[:-1]):
        nxt_is_index = parts[i + 1].isdigit()
        if isinstance(cur, list):
            k = int(part)
            while len(cur) <= k:
                cur.append([] if nxt_is_index else {})
            cur = cur[k]
        else:
            if not isinstance(cur.get(part), (dict, list)):
                cur[part] = [] if nxt_is_index else {}
            cur = cur[part]
    last = parts[-1]
    if isinstance(cur, list):
        k = int(last)
        while len(cur) <= k:
            cur.append("")
        cur[k] = v
    else:
        cur[last] = v


# ====================================================================== cleaning what you typed

def _text(v, n=MAX_TEXT):
    if v is None or isinstance(v, bool):
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return re.sub(r"\s+", " ", str(v)).strip()[:n]


def _int(v, lo, hi):
    if v is None or isinstance(v, bool) or (isinstance(v, str) and not v.strip()):
        return None
    try:
        x = float(str(v).replace(",", "").strip())
    except (TypeError, ValueError):
        return None
    if not math.isfinite(x):
        return None
    x = int(round(x))
    return max(lo if lo is not None else -10 ** 9, min(hi if hi is not None else 10 ** 9, x))


_MONTHS = {m: i + 1 for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"])}


def parse_date(v):
    """An ISO date (YYYY-MM-DD) from "1961-04-03", "April 3, 1961", "3 April 1961"; None when it is not a date."""
    s = _text(v, 40)
    if not s:
        return None
    try:
        return dt.date.fromisoformat(s[:10]).isoformat()
    except ValueError:
        pass
    m = re.fullmatch(r"(?i)([a-z]{3,})\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{3,4})", s) or None
    if m and m.group(1)[:3].lower() in _MONTHS:
        mo, d, y = _MONTHS[m.group(1)[:3].lower()], int(m.group(2)), int(m.group(3))
    else:
        m = re.fullmatch(r"(?i)(\d{1,2})(?:st|nd|rd|th)?\s+([a-z]{3,})\.?,?\s+(\d{3,4})", s)
        if not (m and m.group(2)[:3].lower() in _MONTHS):
            return None
        d, mo, y = int(m.group(1)), _MONTHS[m.group(2)[:3].lower()], int(m.group(3))
    try:
        return dt.date(y, mo, d).isoformat()
    except ValueError:
        return None


def _clock(v):
    """("6:10", "PM") from "6:10 pm", "18:10", "6 PM"; ("", "") when empty; the text as typed when it is not a time."""
    s = _text(v, 20)
    if not s:
        return "", ""
    m = re.fullmatch(r"(?i)(\d{1,2})(?::(\d{2}))?\s*([ap])\.?\s*m\.?", s)
    if m:
        return f"{int(m.group(1))}:{m.group(2) or '00'}", m.group(3).upper() + "M"
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", s)
    if m:
        h = int(m.group(1))
        if h < 24:
            return f"{(h % 12) or 12}:{m.group(2)}", "PM" if h >= 12 else "AM"
    return s, ""


def _clean_field(f, v, base=None):
    """The stored value of one field as typed (still what you typed: derived numbers are worked out when drawn)."""
    kind = f["kind"]
    if kind == "int":
        return _int(v, f["lo"], f["hi"])
    if kind == "check":
        return v is True
    if kind == "choice":
        ok = [o[0] for o in f["opts"] or []]
        return v if v in ok else (ok[0] if ok else None)
    if kind == "date":
        return parse_date(v) or None
    if kind == "names":
        if isinstance(v, list):
            return [_text(x, 60) for x in v if _text(x, 60)][:12]
        return [x for x in (_text(p, 60) for p in str(v or "").split(",")) if x][:12]
    if kind == "long":
        return _text(v, MAX_LONG)
    return _text(v)


def _fields_of(line):
    return line["fields"]


def clean(collection, category, payload):
    """The payload as kept: every field the design draws cleaned (text trimmed, numbers numbers, choices from their list),
    the design's other keys kept as they were. A list keeps its empty items (they are there to be typed into)."""
    sp = spec(collection, category)
    p = json.loads(json.dumps(payload if isinstance(payload, dict) else {}, default=str))
    if not sp:
        return p
    for k, v in (BASE.get((collection, category)) or {}).items():
        p.setdefault(k, copy.deepcopy(v))
    for line in sp:
        if line["t"] in ("s", "g"):
            for f in line["fields"]:
                if f["kind"] == "clock":
                    continue
                _set(p, f["k"], _clean_field(f, _get(p, f["k"])))
        elif line["t"] == "ls":
            raw = p.get(line["id"]) if isinstance(p.get(line["id"]), list) else []
            f = line["fields"][0]
            if line["id"] == "lines" and (collection, category) == ("football", "lineup"):
                p["lines"] = [_clean_field(F("", "", "names"), x) for x in raw][:line["max"]]
            else:
                p[line["id"]] = [_clean_field(f, x) for x in raw][:line["max"]]
        else:
            raw = p.get(line["id"]) if isinstance(p.get(line["id"]), list) else []
            out = []
            for el in raw[:line["max"]]:
                el = dict(el) if isinstance(el, dict) else {}
                for k, v in line["new"].items():
                    el.setdefault(k, copy.deepcopy(v))
                for f in line["fields"]:
                    if f["kind"] == "clock":
                        c, ap = _clock(f"{_text(el.get('clock'))} {_text(el.get('ampm'))}".strip())
                        el["clock"], el["ampm"] = c, ap
                        continue
                    _set(el, f["k"], _clean_field(f, _get(el, f["k"])))
                out.append(el)
            p[line["id"]] = out
    return p


def blank(collection, category, n=None):
    """A design with nothing typed yet: every field empty, each list with a few empty items to type into."""
    sp = spec(collection, category)
    if not sp:
        return None
    p = copy.deepcopy(BASE.get((collection, category)) or {})
    for line in sp:
        if line["t"] in ("s", "g"):
            for f in line["fields"]:
                if _get(p, f["k"]) is None or f["kind"] in ("text", "long", "stat"):
                    _set(p, f["k"], _empty(f))
        elif line["t"] == "ls":
            p[line["id"]] = [[] if (collection, category) == ("football", "lineup") else ""
                             for _ in range(line["min"] if n is None else n)]
        else:
            k = line["min"] if n is None else n
            p[line["id"]] = [_blank_el(line) for _ in range(k)]
    return clean(collection, category, p)


def _empty(f):
    return {"int": None, "check": False, "date": None, "names": [], "choice": (f["opts"] or [[None]])[0][0]}.get(f["kind"], "")


def _blank_el(line):
    el = copy.deepcopy(line["new"])
    for f in line["fields"]:
        if f["kind"] == "clock":
            el["clock"], el["ampm"] = "", ""
        elif f["kind"] == "choice" and _get(el, f["k"]) is not None:
            continue
        else:
            _set(el, f["k"], _empty(f))
    return el


# ====================================================================== the lines and their times

def lines_of(collection, category, payload):
    """[(line key, spec line, element index or None, label)] in the design's reading order."""
    sp = spec(collection, category) or []
    out = []
    for line in sp:
        if line["t"] in ("s", "g"):
            out.append((line["id"], line, None, line["label"]))
        else:
            for i, _ in enumerate(payload.get(line["id"]) or []):
                out.append((f"{line['id']}.{i}", line, i, f"{line['item']} {i + 1}"))
    return out


def _filled(line, el_or_payload, i=None):
    """Whether a line has something to draw (and every field it needs)."""
    if line["t"] == "ls":
        v = el_or_payload
        return bool(v) if isinstance(v, list) else bool(_text(v))
    src = el_or_payload
    any_ = False
    for f in line["fields"]:
        v = _get(src, f["k"])
        empty = v is None or v == "" or v == [] or (f["kind"] == "check") or (f["kind"] == "choice")
        if f["req"] and (v is None or v == "" or v == []):
            return False
        if f.get("num") and (parse_stat(v)["num"] if f["kind"] == "stat" else _num(v)) is None:
            return False
        if not empty:
            any_ = True
        if f["kind"] == "clock" and _text(src.get("clock")):
            any_ = True
    return any_


def clean_at(collection, category, payload, at, start):
    """Every line's time (timeline seconds, to the millisecond): the one you set, else after the line before it (a new
    item of a list after the item before it). A heading has no time of its own (it comes up with the graphic)."""
    at = at if isinstance(at, dict) else {}
    out, prev, last_in = {}, None, {}
    for key, line, i, _ in lines_of(collection, category, payload):
        if line["fixed"]:
            continue
        try:
            x = float(at.get(key))
            x = x if math.isfinite(x) else None
        except (TypeError, ValueError):
            x = None
        if x is None:
            ref = last_in.get(line["id"], prev)
            x = (ref + GAP) if ref is not None else start + LEAD_IN
        x = round(max(0.0, min(86400.0, x)), 3)
        out[key] = x
        last_in[line["id"]] = x
        prev = x if prev is None else max(prev, x)
    return out


# ====================================================================== drawing: derived numbers and the word clock

def parse_stat(raw):
    """{value, num, digits, decimals, prefix, suffix} of a figure as typed ("70M", "$1.2B", "40%", "£85 million", "412"):
    the number counts up to the digits typed, the rest stays as typed. num None when there is no number in it."""
    s = _text(raw, 40)
    m = re.match(r"^(\D*?)(\d[\d,]*(?:\.\d+)?)(.*)$", s)
    if not m:
        return {"value": s, "num": None, "digits": s, "decimals": 0, "prefix": "", "suffix": ""}
    pre, digits, suf = m.group(1), m.group(2), m.group(3)
    try:
        num = float(digits.replace(",", ""))
    except ValueError:
        return {"value": s, "num": None, "digits": s, "decimals": 0, "prefix": "", "suffix": ""}
    word = suf.strip().lower()
    scale = {"million": "M", "m": "M", "billion": "B", "bn": "B", "b": "B", "trillion": "T", "thousand": "K", "k": "K"}
    if word in scale:
        suf = scale[word]
    elif re.fullmatch(r"(?:per ?cent|percent)", word):
        suf = "%"
    dec = len(digits.split(".")[1]) if "." in digits else 0
    return {"value": f"{pre}{digits}{suf}", "num": num, "digits": digits, "decimals": dec, "prefix": pre, "suffix": suf}


_SCALE = {"K": 1e3, "M": 1e6, "B": 1e9, "T": 1e12}


def _apply_stat(parent):
    st = parse_stat(parent.get("value"))
    parent.update(st)
    if "amount" in parent or "cur" in parent:
        parent["amount"] = (st["num"] or 0.0) * _SCALE.get(st["suffix"], 1)
        parent["cur"] = st["prefix"] or parent.get("cur") or ""


def _num(v):
    try:
        x = float(str(v).replace(",", "").strip())
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def _derive(collection, category, p):
    """The numbers and keys a design works out from its words (as its detector would from the narration)."""
    key = (collection, category)
    if key == ("football", "bracket") and p.get("outcome") not in (None, "", "won", "lost"):
        # v0.5.1 the words you type under the trophy are drawn as typed (outcome_phrase is only their time on the
        # narration); won or lost is read from them, as the detector reads the narration's
        p["outcome_words"] = p["outcome"]
        p["outcome"] = "lost" if re.search(r"\b(?:lost|lose|losing|runners?-up|beaten|defeat(?:ed)?)\b", p["outcome"], re.I) else "won"
    if key == ("combat", "record"):
        vals = {r["label"]: r["value"] for r in p.get("rows") or []}
        p["w"], p["l"], p["d"] = (int(vals.get(k) or 0) for k in ("WINS", "LOSSES", "DRAWS"))
    elif key in (("combat", "weighin"),):
        for r in p.get("fighters") or []:
            r["num"] = _num(r.get("value"))
    elif key == ("combat", "reign"):
        for r in p.get("reigns") or []:
            r["num"] = _num(r.get("value"))
    elif key == ("combat", "punches"):
        for r in p.get("fighters") or []:
            r["what"] = p.get("what") or "punches"
    elif key == ("combat", "feud"):
        names = (p.get("left") or "", p.get("right") or "")
        for m in p.get("meetings") or []:
            s = m.get("side")
            m["winner"] = names[s] if s in (0, 1) else None
            m["x"], m["y"] = (names[s], names[1 - s]) if s in (0, 1) else names
    elif key == ("entertainment", "awards"):
        p["wins"] = min(p.get("wins") or 0, p.get("noms") or 0)
    elif key == ("combat", "counter"):
        for r in p.get("rows") or []:
            r.setdefault("time", True)
    elif key[1] == "timeline" and collection == "truecrime":
        evs = p.get("events") or []
        p["clock"] = bool(evs) and all(e.get("clock") for e in evs) and len({e.get("date") for e in evs}) == 1
    elif key == ("truecrime", "distance"):
        p["value"] = _num(p.get("num"))
        w = p.get("window") if isinstance(p.get("window"), list) else []
        p["window"] = [x for x in w if x] if any(w) else []
    elif key == ("truecrime", "messages"):
        me = (p.get("me") or "").lower()
        for e in p.get("entries") or []:
            e["side"] = "right" if (e.get("who") or "").lower() == me else "left"
    elif key == ("truecrime", "findings"):
        for it in p.get("items") or []:
            it["source"] = p.get("source") or ""
    elif key == ("documentary", "document"):
        p["kind"] = (p.get("doc") or "").lower()
    elif key == ("documentary", "brain"):
        p["said"] = p.get("said") or p.get("region") or ""
    elif key == ("documentary", "ring"):
        n, m = _num(p.get("n")), _num(p.get("m"))
        p["n"] = (p.get("n") or "").replace(",", "")
        if p.get("mode") == "inm":
            if n is None or m is None or m <= 0:
                p["mode"] = "pct"
            else:
                p["n"], p["m"] = int(n), int(m)
                p["n_word"], p["m_word"] = str(int(n)), str(int(m))
        if p.get("mode") == "pct" and n is None:
            p["n"] = ""
    elif key == ("documentary", "study"):
        p["finding"] = p.get("said") or ""
    elif key == ("football", "tactics"):
        forms = []
        for f in p.get("formations") or []:
            shape = [int(x) for x in re.findall(r"\d", f.get("text") or "")]
            if 3 <= len(shape) <= 5 and sum(shape) == 10 and all(1 <= x <= 6 for x in shape):
                forms.append(dict(f, shape=shape, text="-".join(map(str, shape))))
        p["formations"] = forms
    elif key == ("football", "score"):
        a, b = p.get("left"), p.get("right")
        p["result"] = "D" if a is None or b is None or a == b else ("W" if a > b else "L")
    elif key == ("football", "compare"):
        for r in p.get("rows") or []:
            for side in ("left", "right"):
                if isinstance(r.get(side), dict):
                    r[side]["label"] = r.get("label") or ""
            ln, rn = (r.get("left") or {}).get("num"), (r.get("right") or {}).get("num")
            r["edge"] = None if ln is None or rn is None else (0 if ln > rn else 1 if rn > ln else None)


def _strings(line, src):
    """The words a line shows (what its word clock 'says'), in order."""
    if line["t"] == "ls":
        return [", ".join(src)] if isinstance(src, list) else [_text(src)]
    out = []
    for f in line["fields"]:
        if f["kind"] in ("choice", "check"):
            continue
        if f["kind"] == "clock":
            v = f"{_text(src.get('clock'))} {_text(src.get('ampm'))}".strip()
        else:
            v = _get(src, f["k"])
        if isinstance(v, list):
            v = ", ".join(_text(x) for x in v if _text(x))
        v = _text(v, MAX_LONG)
        if v:
            out.append(v)
    return out


def _anchor_paths(d, prefix=""):
    """The reveal points (`phrase` keys) inside one item of a list, nested ones too ("fee.phrase")."""
    out = []
    for k, v in d.items():
        if isinstance(v, dict):
            out += _anchor_paths(v, f"{prefix}{k}.")
        elif ANCHOR.match(k) and (v is None or isinstance(v, str)):
            out.append(f"{prefix}{k}")
    return out


def _top_anchors(collection, category, p):
    """Which line each top-level reveal point belongs to: {path: line id}."""
    sp = spec(collection, category) or []
    owner = {}
    for line in sp:
        for a in line["anchors"]:
            owner[a] = line["id"]
    keys = {line["id"] for line in sp}
    timed = [line for line in sp if not line["fixed"]]
    main = next((line["id"] for line in sp if line["main"]), timed[0]["id"] if timed else (sp[0]["id"] if sp else None))
    for k, v in p.items():
        if k in owner or not ANCHOR.match(k) or not (v is None or isinstance(v, str)):
            continue
        stem = re.sub(r"^phrase_|_phrase$", "", k)
        owner[k] = stem if stem in keys and stem != k else main
    return owner


def _marker(n):
    return f"⟦{n}⟧"


def compile(collection, category, payload, at, start):
    """(payload to draw, text, words, pauses, need) for a typed graphic: the lines with something in them, the design's
    numbers worked out, and a word clock on which each line is said from its time (its words, then the design's reveal
    points for it). `need`: how long the graphic must last for its last line to be read."""
    p = clean(collection, category, payload)
    sp = spec(collection, category) or []
    at = clean_at(collection, category, p, at, start)
    segs = []   # (t, order, strings, [(container, key)])
    keep = {}
    order = 0
    owner = _top_anchors(collection, category, p)
    by_line = {}
    for path, lid in owner.items():
        by_line.setdefault(lid, []).append(path)
    for line in sp:
        lid = line["id"]
        if line["t"] in ("s", "g"):
            t = 0.0 if line["fixed"] else max(0.0, at.get(lid, start) - start)
            segs.append((t, order, _strings(line, p) if _filled(line, p) else [], [(p, a) for a in by_line.get(lid, [])]))
            order += 1
            continue
        items = p.get(lid) or []
        kept = []
        for i, el in enumerate(items):
            if not _filled(line, el):
                continue
            t = max(0.0, at.get(f"{lid}.{i}", start) - start)
            if line["t"] == "ld":
                for path in ("sent",):
                    if path in el and isinstance(el[path], int):
                        el[path] = len(kept)
            anchors = [(el, a) for a in _anchor_paths(el)] if line["t"] == "ld" else []
            if not kept:
                anchors += [(p, a) for a in by_line.get(lid, [])]
            segs.append((t, order, _strings(line, el), anchors))
            order += 1
            kept.append(el)
        keep[lid] = kept
    for lid, kept in keep.items():
        p[lid] = kept
    for line in sp:
        for f in line["fields"]:
            if f["kind"] != "stat":
                continue
            parent = f["k"].rsplit(".", 1)[0] if "." in f["k"] else ""
            if line["t"] == "ld":
                for el in p.get(line["id"]) or []:
                    tgt = _get(el, parent) if parent else el
                    if not isinstance(tgt, dict):
                        tgt = {}
                        _set(el, parent, tgt)
                    _apply_stat(tgt)
                    if parent and ("amount" in el or "cur" in el):  # the amount the design measures is the item's own
                        el["amount"] = (tgt["num"] or 0.0) * _SCALE.get(tgt["suffix"], 1)
                        el["cur"] = tgt["prefix"] or el.get("cur") or ""
            else:
                tgt = _get(p, parent) if parent else p
                if not isinstance(tgt, dict):
                    tgt = {}
                    _set(p, parent, tgt)
                _apply_stat(tgt)
    _derive(collection, category, p)
    # the word clock: the lines in the design's reading order (a design finds a list's items one after another), each
    # said at its own time
    text, words, n = "", [], 0
    from cinegfx import text as TX
    real = []
    starts = sorted(s[0] for s in segs if s[2])
    ends = []   # (time, its last word's end) of each line with words
    for j, (t, _, strings, anchors) in enumerate(segs):
        nxt = next((x for x in starts if x > t + 1e-9), None)
        body = ", ".join(strings)
        toks = [(x, a, b) for x, a, b in TX.token_spans(body)] if body else []
        room = (nxt - t) if nxt is not None else PACE * max(1, len(toks))
        pace = max(0.02, min(PACE, room / (len(toks) + 0.5))) if toks else PACE
        if body:
            if text:
                text += " " if text.endswith((".", "?", "!")) else ". "
            base = len(text)
            text += body
            for k, (x, a, b) in enumerate(toks):
                w = [x, round(t + k * pace, 3), round(t + (k + 0.9) * pace, 3), base + a, base + b]
                words.append(w)
                real.append(w)
            if toks:
                ends.append((t, words[-1][2]))
        # the design's reveal points for this line, each its own word said when the line comes in; repeated so a design
        # that looks for one after another (a date after its clause) finds each wherever it starts
        ms = []
        for container, path in anchors:
            n += 1
            ms.append(_marker(n))
            _set(container, path, ms[-1])
        for _ in range(max(1, len(ms)) if len(ms) > 1 else 1):
            for m in ms:
                text += " "
                words.append([m, round(t, 3), round(t + 0.01, 3), len(text), len(text) + len(m)])
                text += m
    if not words:
        text = _marker(0)
        words = [[text, 0.0, 0.01, 0, len(text)]]
    real.sort(key=lambda w: w[1])
    pauses = [[real[i][2], real[i + 1][1]] for i in range(len(real) - 1) if real[i + 1][1] - real[i][2] >= MIN_PAUSE]
    need = LAST_HOLD
    for t, last in ends:
        need = max(need, t + LAST_HOLD, last + TAIL)
    return p, text, words, pauses, round(min(600.0, need), 3)


def ready(collection, category, p):
    """Whether a drawn payload has what the design needs to be drawn at all (each list its first items, each field the
    design cannot do without). Not yet: the graphic shows its background only until you type them."""
    for line in spec(collection, category) or []:
        if line["t"] in ("ls", "ld"):
            if len(p.get(line["id"]) or []) < line.get("need", 1):
                return False
        elif any(f["req"] for f in line["fields"]) and not _filled(line, p):
            return False
    return True


def missing(collection, category, payload):
    """What still has to be typed for the design to be drawn (for the editor): ["Moments", "Date"]."""
    p = compile_payload(collection, category, payload)
    out = []
    for line in spec(collection, category) or []:
        if line["t"] in ("ls", "ld"):
            n = line.get("need", 1)
            if len(p.get(line["id"]) or []) < n:
                req = [f["label"].lower() for f in line["fields"] if f["req"]]
                out.append(f"{line['label']}: at least {n} {line['item'].lower()}{'s' if n > 1 else ''}"
                           + (f" with {' and '.join(req)}" if req else ""))
        elif any(f["req"] for f in line["fields"]) and not _filled(line, p):
            out.append(line["label"])
    return out


def compile_payload(collection, category, payload):
    """The lines a design draws from a payload (no word clock): for `missing` and the tests."""
    sp = spec(collection, category) or []
    p = clean(collection, category, payload)
    for line in sp:
        if line["t"] in ("ls", "ld"):
            p[line["id"]] = [el for el in p.get(line["id"]) or [] if _filled(line, el)]
    return p


# ====================================================================== the editor's view

def public(collection, category):
    """What the editor shows: each line with its fields (key, label, kind, options, hint) — no values (they are the payload's)."""
    sp = spec(collection, category)
    if not sp:
        return None
    out = []
    for line in sp:
        out.append({"t": line["t"], "id": line["id"], "label": line["label"], "item": line.get("item"), "fixed": line["fixed"],
                    "max": line.get("max"), "names": (collection, category) == ("football", "lineup") and line["id"] in ("lines",),
                    "fields": [{"k": f["k"], "label": f["label"], "kind": f["kind"], "hint": f["hint"], "req": f["req"],
                                "opts": f["opts"], "lo": f["lo"], "hi": f["hi"]} for f in line["fields"]],
                    "new": _blank_el(line) if line["t"] == "ld" else ([] if (collection, category) == ("football", "lineup") else "")})
    return out


def all_public():
    return {f"{c}/{k}": public(c, k) for c, k in designs()}


# ====================================================================== from a passage the design has nothing for

# v0.5.1 how long a sentence of the passage may be in a design's main field when it is made from a passage it has
# nothing for: a label on a map, a name in a tree or a card's caption takes a short headline cut from the sentence
# (the narration's own words, K.headline); 0 or absent: the whole sentence (a row, a message, a quote).
PRIME_LIMIT = {
    "combat": {"tape": 40, "journey": 48, "legacy": 48, "scorecard": 24, "weighin": 24, "punches": 24, "reign": 16,
               "matchcard": 24, "feud": 48, "counter": 40},
    "entertainment": {"career": 48, "impact": 40, "releases": 28, "chart": 28, "boxoffice": 40},
    "truecrime": {"timeline": 60, "legal": 48, "dossier": 48, "money": 40, "relations": 24, "location": 40},
    "documentary": {"timeline": 60, "figures": 40, "arc": 48, "route": 24, "family": 24, "funding": 24, "ring": 60,
                    "brain": 60, "sacred": 40, "ages": 30},
    "football": {"stats": 40, "bracket": 24, "tactics": 40, "risefall": 48, "compare": 40, "transfer": 24,
                 "trophies": 40, "road": 24},
}


NAMED = {("documentary", "route"), ("truecrime", "relations"), ("combat", "matchcard"), ("documentary", "family"),
         ("truecrime", "location"), ("football", "bracket"), ("football", "transfer"), ("football", "road"),
         ("combat", "weighin"), ("combat", "punches"), ("combat", "scorecard"), ("documentary", "sacred")}
_LEAD = re.compile(r"^(?:in|at|on|after|before|during|by|from|within|over|when|while|as|since|until|later|then|but|and|so)\b[^,]{0,70},\s*", re.I)
_SMALL = re.compile(r"[\s,;:—–-]+(?:the|a|an|of|for|to|in|on|at|with|and|or|but|by|his|her|their|its|from|as|into|after|"
                    r"over|that|which|who|was|were|is|had|has|have|be|been|would|could|she|he|they)$", re.I)


def _cut(s, limit):
    """A sentence cut to `limit` characters: its leading time or place phrase dropped, cut at a word, never on a small word."""
    s = re.sub(r"\s+", " ", s).strip().rstrip(".!?")
    rest = _LEAD.sub("", s, count=1)
    if len(rest.split()) >= 3:
        s = rest[:1].upper() + rest[1:]
    if len(s) > limit:
        s = s[:limit + 1].rsplit(" ", 1)[0] if " " in s[:limit + 1] else s[:limit]
        while True:
            t = _SMALL.sub("", s).rstrip(" ,;:—–-")
            if t == s or not t:
                break
            s = t
    return s


def _prime_text(collection, category, s, kind="text"):
    """A sentence of the passage as the design's main field holds it (see PRIME_LIMIT): a name it says for a design
    of names (a stop, a person), else the sentence cut short."""
    limit = PRIME_LIMIT.get(collection, {}).get(category, 0)
    if not limit or kind == "long" or len(s) <= limit:
        return _text(s)
    if (collection, category) in NAMED:
        for m in re.finditer(r"\b[A-Z][\w’'.-]+(?:\s+(?:of\s+|de\s+|van\s+)?[A-Z][\w’'.-]+)*", s):
            if m.start() == 0 and " " not in m.group(0):
                continue  # the capital that starts the sentence
            if len(m.group(0)) <= limit and m.group(0).lower() not in ("i", "the"):
                return _text(m.group(0).rstrip(".’'"))
    return _text(_cut(s, limit))


def prefill(collection, category, sentences):
    """A blank design with the passage's sentences in its main field ([(text, timeline seconds)]): each sentence an item
    of its main list at the time it is said, or the passage in its main field. Returns (payload, at)."""
    p = blank(collection, category)
    sp = spec(collection, category)
    at = {}
    if not sp or not sentences:
        return p, at
    lst = next((ln for ln in sp if ln["t"] in ("ls", "ld") and any(f["prime"] for f in ln["fields"])), None)
    if lst:
        f = next(f for f in lst["fields"] if f["prime"])
        items = []
        for i, (s, t) in enumerate(sentences[:min(lst["max"], 6)]):
            if lst["t"] == "ls":
                items.append(_prime_text(collection, category, s))
            else:
                el = _blank_el(lst)
                _set(el, f["k"], _prime_text(collection, category, s, f["kind"]))
                items.append(el)
            at[f"{lst['id']}.{i}"] = round(float(t), 3)
        p[lst["id"]] = items
        return clean(collection, category, p), at
    sc = next((ln for ln in sp if ln["t"] in ("s", "g") and any(f["prime"] for f in ln["fields"])), None)
    if sc:
        f = next(f for f in sc["fields"] if f["prime"])
        whole = " ".join(s for s, _ in sentences)
        if PRIME_LIMIT.get(collection, {}).get(category) and f["kind"] != "long":
            whole = _prime_text(collection, category, sentences[0][0])  # a place, a name: from the first sentence
        _set(p, f["k"], _text(whole, MAX_LONG if f["kind"] == "long" else MAX_TEXT))
        at[sc["id"]] = round(float(sentences[0][1]), 3)
    return clean(collection, category, p), at


def narration_at(collection, category, payload, tl, start):
    """Each line's time on the narration (a graphic you start typing into keeps its lines where they were): where the
    narration says the line's reveal point, else its words; lines the narration does not say get the default."""
    p = payload if isinstance(payload, dict) else {}
    owner = _top_anchors(collection, category, p)
    by_line = {}
    for path, lid in owner.items():
        by_line.setdefault(lid, []).append(path)
    out = {}
    for key, line, i, _ in lines_of(collection, category, p):
        if line["fixed"]:
            continue
        src = p if i is None else (p.get(line["id"]) or [])[i]
        needles = []
        if i is None or (line["t"] == "ls" and i == 0) or (line["t"] == "ld" and i == 0):
            needles += [_get(p, a) for a in by_line.get(line["id"], [])]
        if line["t"] == "ld" and isinstance(src, dict):
            needles += [_get(src, a) for a in _anchor_paths(src)]
        hits = [h[0] for h in (tl.phrase(nd.strip()[:60]) for nd in needles if isinstance(nd, str) and len(nd.strip()) > 1) if h]
        if not hits:
            hits = [h[0] for h in (tl.phrase(nd[:60]) for nd in _strings(line, src) if len(nd) > 1) if h][:1]
        if hits:
            out[key] = round(start + min(hits), 3)  # the line comes in with the first of its words the narration says
    # a line the narration does not say comes in with the line before it (so the graphic keeps its length)
    prev = None
    for key, line, _, _ in lines_of(collection, category, p):
        if line["fixed"]:
            continue
        if key in out:
            prev = out[key]
        else:
            out[key] = prev if prev is not None else round(start + min([v - start for v in out.values()] or [LEAD_IN]), 3)
    return out


# ====================================================================== another layout

ALTS = [
    # designs that show the same words another way (key renames between them)
    (("truecrime", "steps"), ("truecrime", "listing"), {"kicker": "title"}),
    (("truecrime", "quote"), ("truecrime", "transcript"), {}),
    (("football", "stats"), ("football", "trophies"), {"stats": "rows"}),
    (("combat", "journey"), ("combat", "legacy"), {}),
    (("documentary", "revenue"), ("documentary", "funding"), {"points": "rounds"}),
]


def alternatives(collection, category):
    """[(collection, category, renames)] another layout of the same words can be drawn with."""
    out = []
    for a, b, ren in ALTS:
        if a == (collection, category):
            out.append((*b, ren))
        elif b == (collection, category):
            out.append((*a, {v: k for k, v in ren.items()}))
    return out


def convert(collection, category, payload, to_collection, to_category, at=None):
    """The words of one design in another (ALTS): the same keys carried over (renamed where the designs differ)."""
    ren = next((r for c, k, r in alternatives(collection, category) if (c, k) == (to_collection, to_category)), None)
    if ren is None:
        return None, None
    p = clean(collection, category, payload)
    out = blank(to_collection, to_category, n=0)
    sp = spec(to_collection, to_category)
    new_at = {}
    for line in sp:
        src_id = next((k for k, v in ren.items() if v == line["id"]), line["id"])
        if line["t"] in ("ls", "ld"):
            items = p.get(src_id) if isinstance(p.get(src_id), list) else []
            conv = []
            for i, el in enumerate(items):
                if line["t"] == "ls":
                    conv.append(el if isinstance(el, str) else _text(el.get("label") if isinstance(el, dict) else el))
                else:
                    ne = _blank_el(line)
                    for f in line["fields"]:
                        v = _get(el, f["k"]) if isinstance(el, dict) else None
                        if v is not None:
                            _set(ne, f["k"], v)
                    if line["id"] == "moments" and isinstance(el, dict):  # journey <-> legacy: lost is a fall
                        if "kind" in el and "dir" in ne:
                            ne["dir"] = "down" if el.get("kind") == "lost" else "up"
                            ne["comeback"] = el.get("kind") == "regained"
                        if "dir" in el and "kind" in ne:
                            ne["kind"] = "lost" if el.get("dir") == "down" else ("regained" if el.get("comeback") else "won")
                    conv.append(ne)
                if at and f"{src_id}.{i}" in at:
                    new_at[f"{line['id']}.{i}"] = at[f"{src_id}.{i}"]
            out[line["id"]] = conv
        else:
            for f in line["fields"]:
                src_k = next((k for k, v in ren.items() if v == f["k"]), f["k"])
                v = _get(p, src_k)
                if v not in (None, ""):
                    _set(out, f["k"], v)
            if at and src_id in at:
                new_at[line["id"]] = at[src_id]
    return clean(to_collection, to_category, out), new_at
