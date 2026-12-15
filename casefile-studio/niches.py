"""v0.4.76 Documentary niches: what kind of documentary a project is, and everything that follows from it.

A project carries `niche` (a key below). The niche decides, as defaults the producer can still change:

* the cinematic graphics collection the editor offers first (Motion -> Cinematic, `collection`),
* the sound design's flavour: which library families stand in for the generic ones (`sound.flavour`,
  e.g. football: a stadium crowd swell where a true-crime edit has a dark atmospheric swell),
* the music direction shown in the Music panel (a brief: the producer brings the track),
* the research focus and the writing / voice direction handed to the AI drafts,
* the picture look a new project starts with.

v0.4.84 Step 2, items for every niche (all of them defaults or tools you choose to use):

* `pack`: the niche's sound pack, the library sounds that suit it (sfxlib ids, its two stingers first),
* `stingers`: an original intro and outro stinger (sfxlib category "stinger", synthesised here like every
  library sound, never placed automatically: you add them from the Sound panel),
* `caption`: the caption preset a new project of this niche starts with (web/src/captionPresets.json),
* `chapter`: the niche's chapter title card (a text template, texttemplates.py),
* `thumbnail`: the niche's thumbnail template (thumbnails.py: your own photo and your own words only),
* v0.4.85 `captions`, `chapters`, `thumbnails`: every caption preset, chapter card and thumbnail template made
  for the niche, its default first (two more caption presets, a second chapter card, two more thumbnails),
* `starter`: a script starter, a structure to write to (headings, what each part is for and the questions
  your sources must answer). It holds no facts, names, dates or numbers and never goes into the narration.

Projects made before v0.4.76 have no `niche`: they are true crime (what Casefile was made for), so nothing
about them changes. A niche never changes the narration, the timeline or anything already placed.
"""
from __future__ import annotations

DEFAULT = "truecrime"     # projects without a niche (everything made before v0.4.76)

# key, label, icon (lucide name, the editor's), one line, graphics collection, picture look
NICHES = [
    {
        "key": "truecrime", "label": "True Crime", "icon": "Fingerprint", "collection": "truecrime", "look": "natural",
        "about": "Cases, investigations, courts and their outcomes.",
        "title_hint": "Case name or working title",
        "graphics": "Investigative findings, timelines, conflicting accounts, legal outcomes, evidence logs, turning points.",
        "sound": {"about": "Dark tension: restrained investigative clicks, low pulses and controlled impacts.",
                  "preset": "cinematic", "flavour": {}},
        "music": "Dark, tense and restrained: low drones, sparse piano, slow pulses. Keep it well under the voice and let it "
                 "drop out for family and victim passages.",
        "research": "Prioritise court documents, official case records, reliable contemporaneous reporting and clearly "
                    "attributed interviews.",
        "voice": "Read in a calm, clear, respectful documentary voice. Measured pacing, natural pauses.",
    },
    {
        "key": "football", "label": "Football", "icon": "Trophy", "collection": "football", "look": "punchy",
        "about": "Players, clubs, tournaments, tactics and careers.",
        "title_hint": "Player, club or story",
        "graphics": "Player and team stats, the road to the final, tactical boards, rise-fall-and-redemption curves.",
        "sound": {"about": "Emotional, triumphant, tension, stadium atmosphere: crowd swells instead of dark drones.",
                  "preset": "cinematic", "flavour": {"swell": "crowd"}},
        "music": "Emotional and triumphant with real tension: building strings and drums for the big matches, a "
                 "lighter piano for the early years, a stadium-sized lift for the trophy.",
        "research": "Prioritise official match reports, league and federation statistics, club announcements, "
                    "reliable sports journalism and attributed interviews. Check every score, date and number.",
        "voice": "Read in a warm, engaged sports-documentary voice. Lift for the big moments, never shouting.",
    },
    {
        "key": "boxing", "label": "Boxing & MMA", "icon": "Swords", "collection": "combat", "look": "punchy",
        "about": "Fighters, fights, title reigns and rivalries.",
        "title_hint": "Fighter, fight or story",
        "graphics": "Tale of the tape, championship journeys, superstar legacies.",
        "sound": {"about": "Hard-hitting and tense: punch impacts, the ring bell, heavy hits for the knockouts.",
                  "preset": "intense", "flavour": {"transition-impact": "punch", "thump": "punch"}},
        "music": "Heavy, driving and tense: low percussion and brass for fight night, sparse and lonely for the "
                 "training camp and the losses.",
        "research": "Prioritise official records (BoxRec, the sanctioning bodies, the promotion), fight results with the "
                    "method and round, reliable combat-sports reporting and attributed interviews.",
        "voice": "Read in a strong, focused fight-documentary voice. Punchy, steady pace.",
    },
    {
        "key": "wrestling", "label": "Wrestling", "icon": "Medal", "collection": "combat", "look": "punchy",
        "about": "Superstars, championships, rivalries, returns and betrayals.",
        "title_hint": "Superstar or storyline",
        "graphics": "Superstar legacy walls, championship journeys, tale of the tape.",
        "sound": {"about": "Big-arena energy: crowd swells, booming arena hits for the returns and the betrayals.",
                  "preset": "intense", "flavour": {"transition-impact": "arena", "bass-impact": "arena", "swell": "crowd"}},
        "music": "Big, theatrical and anthemic: rock and orchestral hits for the entrances and title wins, a dark "
                 "turn for the betrayals.",
        "research": "Prioritise the promotion's official title histories and event results, reliable wrestling "
                    "journalism and attributed interviews. Say when a storyline was scripted.",
        "voice": "Read in a big, confident storyteller's voice. Dramatic, but every fact clear.",
    },
    {
        "key": "entertainment", "label": "Entertainment", "icon": "Clapperboard", "collection": "entertainment", "look": "warm",
        "about": "Stars, careers, fame, controversy and comebacks.",
        "title_hint": "Star, show or story",
        "graphics": "Career progression (the rise and the fall), achievements and cultural impact.",
        "sound": {"about": "Glossy and dramatic: camera flashes, sparkles for the awards, warm swells for the highs.",
                  "preset": "cinematic", "flavour": {"notification": "sparkle", "swell": "warm-swell"}},
        "music": "Glossy and cinematic: bright pop-orchestral for the rise, darker synths for the controversy, "
                 "a warm swell for the comeback.",
        "research": "Prioritise official charts and box-office figures, award bodies' records, reliable entertainment "
                    "journalism and attributed interviews. Separate rumour from what was confirmed.",
        "voice": "Read in a smooth, engaging entertainment-documentary voice. Light where the story is light.",
    },
    {
        "key": "history", "label": "History", "icon": "Landmark", "collection": "documentary", "look": "archive",
        "about": "Events, eras, empires and the people who shaped them.",
        "title_hint": "Event, era or person",
        "graphics": "Era date stamps, routes and marches, archival documents, family trees, timelines of dated events, key figures.",
        "sound": {"about": "Epic and solemn: deep swells, archive-film projector texture, paper and documents.",
                  "preset": "subtle", "flavour": {"scan": "projector"}},
        "music": "Epic and solemn: orchestral strings, low choirs and period colour, never modern beats over the archive.",
        "research": "Prioritise primary sources, academic histories and reputable archives. Give dates precisely and "
                    "say where historians disagree.",
        "voice": "Read in an authoritative, unhurried history-documentary voice.",
    },
    {
        "key": "business", "label": "Business", "icon": "ChartLine", "collection": "documentary", "look": "natural",
        "about": "Companies, founders, deals, booms and collapses.",
        "title_hint": "Company, founder or deal",
        "graphics": "Revenue and valuation lines, stock moves, funding rounds, deal headlines, rise and fall, key figures.",
        "sound": {"about": "Clean and modern: digital tickers, crisp clicks, rising tension for the deals and the crash.",
                  "preset": "cinematic", "flavour": {"notification": "ticker", "scan": "ticker"}},
        "music": "Clean, modern and driving: pulsing electronics and light percussion, tension for the deals and the fall.",
        "research": "Prioritise company filings, earnings reports, regulators' records, reliable business journalism "
                    "and attributed interviews. Give every figure with its date and currency.",
        "voice": "Read in a clear, confident business-documentary voice. Say the numbers slowly.",
    },
    {
        "key": "psychology", "label": "Psychology", "icon": "Brain", "collection": "documentary", "look": "cold",
        "about": "The mind, behaviour, experiments and inner lives.",
        "title_hint": "Topic or question",
        "graphics": "Concept definitions, study citations, statistic rings, brain regions, key figures, timelines of dated events.",
        "sound": {"about": "Intimate and uneasy: heartbeats, soft pulses, quiet tension. Few effects.",
                  "preset": "subtle", "flavour": {"pulse": "heartbeat", "bass-impact": "heartbeat"}},
        "music": "Intimate and uneasy: soft pads, slow piano, sparse textures that leave room for thought.",
        "research": "Prioritise peer-reviewed studies, recognised experts and professional bodies. Say how strong the "
                    "evidence is and never diagnose real people.",
        "voice": "Read in a calm, thoughtful, intimate voice. Unhurried.",
    },
    {
        "key": "faith", "label": "Faith & Religion", "icon": "BookOpen", "collection": "documentary", "look": "warm",
        "about": "Belief, traditions, places and the people of faith.",
        "title_hint": "Tradition, figure or story",
        "graphics": "Verse cards with their reference, sacred places, timelines through the ages, key figures.",
        "sound": {"about": "Reverent and warm: soft warm swells, gentle bells, no hard hits.",
                  "preset": "subtle", "flavour": {"swell": "warm-swell", "pulse": "warm-swell",
                                                  "transition-impact": "warm-swell", "bass-impact": "warm-swell"}},
        "music": "Reverent and warm: choir, organ or strings, gentle and spacious. Respect each tradition's own music.",
        "research": "Prioritise the tradition's own texts and recognised scholars, reliable reporting and attributed "
                    "interviews. Present beliefs respectfully and attribute them.",
        "voice": "Read in a warm, respectful, reflective voice.",
    },
    {
        "key": "general", "label": "General Documentary", "icon": "Globe", "collection": "documentary", "look": "natural",
        "about": "Any other story: places, science, travel, society.",
        "title_hint": "Story or working title",
        "graphics": "Timelines of dated events, key figures, rise and fall, and every history, business, psychology and faith graphic when the narration fits.",
        "sound": {"about": "Balanced documentary sound: soft whooshes, clean clicks, gentle swells.",
                  "preset": "cinematic", "flavour": {}},
        "music": "Balanced documentary score: piano and strings with light pulses, following the story's mood.",
        "research": "Prioritise primary sources, official records, reputable reporting and attributed interviews.",
        "voice": "Read in a calm, clear documentary voice. Measured pacing, natural pauses.",
    },
]

# v0.4.84 Step 2: each niche's sound pack, caption preset, chapter card, thumbnail template and script starter.
# A starter section is (heading, what the part is for, the questions your sources must answer): structure only.
ITEMS = {
 "truecrime": dict(caption="documentary", chapter="tt-chapter-file", thumbnail="case",
   pack=["click-muted-1", "click-muted-2", "type-strike-1", "doc-1", "paper-1", "scan-1", "pulse-low-1", "pulse-low-2",
         "bass-hit-1", "thump-deep-1", "swell-1", "swell-2", "rwhoosh-1", "impact-tr-2"],
   starter=dict(about="Chronological case structure: the people first, then what happened, the investigation, the court and what is still open.",
     sections=[
      ("HOOK", "Open on the question the case raises, in one or two sentences. Tease, never reveal the outcome.",
       ["Which confirmed moment best shows what is at stake?", "What question will the viewer carry through the episode?"]),
      ("CHAPTER 1 — Who they were", "The people at the centre, as their families and records describe them. Respectful, specific, sourced.",
       ["Who are the people, in their own families' words?", "Where and when does the story start, according to the records?"]),
      ("CHAPTER 2 — What happened", "The events in order, as the records establish them. Say where accounts differ.",
       ["What is the sourced timeline?", "Which details are confirmed, and which are disputed or unknown?"]),
      ("CHAPTER 3 — The investigation", "How investigators worked the case: leads, evidence, turning points.",
       ["What did investigators find, and when?", "Which turning point changed the direction of the case?"]),
      ("CHAPTER 4 — In court", "Charges, trial and outcome, exactly as the court records state them.",
       ["What was charged, pleaded and decided, with dates?", "What is the current legal status, and as of when?"]),
      ("CHAPTER 5 — What remains", "Appeals, open questions and the people still affected.",
       ["What is still unresolved?", "How do the people affected describe it now, on the record?"]),
     ])),
 "football": dict(caption="matchday", chapter="tt-chapter-match", thumbnail="matchday",
   pack=["crowd-swell-1", "crowd-swell-2", "crowd-cheer-1", "whistle-1", "whistle-3", "sp-glitch", "sp-scramble", "riser-1",
         "impact-tr-1", "bass-hit-3", "whoosh-mid-1", "rwhoosh-1"],
   starter=dict(about="A career or season arc: the beginning, the breakthrough, the big matches, the setback and the legacy.",
     sections=[
      ("HOOK", "Open on one defining match or moment, told from the record. Stop before the result.",
       ["Which match or moment defines this story?", "What was at stake that day, according to reports?"]),
      ("CHAPTER 1 — The beginning", "Where the player or club started, and the people who shaped them.",
       ["Where and when did it start, per official records?", "Who shaped those early years, on the record?"]),
      ("CHAPTER 2 — The breakthrough", "The first big step: a debut, a transfer, a first title.",
       ["What was the breakthrough, with date and competition?", "Which statistics back it up, and from which source?"]),
      ("CHAPTER 3 — The big stage", "The tournaments and matches that made the name. Check every score.",
       ["Which matches matter most, with scores, scorers and dates?", "How did the run unfold, round by round?"]),
      ("CHAPTER 4 — The setback", "Injury, defeat, a lost final or a fall from form, as reported.",
       ["What went wrong, and when?", "How did the player, club or coach explain it, on the record?"]),
      ("CHAPTER 5 — Legacy", "Honours, records and what the career means now.",
       ["Which honours and records are confirmed?", "How is the career seen today, by attributed voices?"]),
     ])),
 "boxing": dict(caption="fight-night", chapter="tt-chapter-round", thumbnail="fightnight",
   pack=["ring-bell-1", "ring-bell-3", "punch-1", "punch-2", "punch-3", "impact-tr-3", "thump-deep-3", "riser-2",
         "sp-glitch", "whoosh-mid-2", "bass-hit-1"],
   starter=dict(about="A fighter's journey told in rounds: the start, the rise, the defining fight, the fall and the legacy.",
     sections=[
      ("HOOK", "Open on fight night: the stakes and the moment before the first bell. Not the result.",
       ["Which fight defines this fighter?", "What was on the line, by the official records?"]),
      ("CHAPTER 1 — Round 1: Where it started", "The gym, the trainer, the amateur years.",
       ["Where and with whom did they start?", "What does the amateur or early record show?"]),
      ("CHAPTER 2 — Round 2: The rise", "Turning pro and climbing the rankings, fight by fight.",
       ["Which wins built the record, with method and round?", "When did they enter the rankings, per the sanctioning bodies?"]),
      ("CHAPTER 3 — Round 3: The title fight", "The defining fight, told from the record and attributed accounts.",
       ["What happened round by round, from official sources?", "What was the official result and method?"]),
      ("CHAPTER 4 — Round 4: The fall", "Losses, layoffs, controversy, as reported.",
       ["Which losses or setbacks matter, with dates?", "How did the fighter explain them, on the record?"]),
      ("CHAPTER 5 — Round 5: Legacy", "The final record and the place in the sport's history.",
       ["What is the final record, per the official record keepers?", "How is the career judged now, by attributed voices?"]),
     ])),
 "wrestling": dict(caption="arena", chapter="tt-chapter-arena", thumbnail="arena",
   pack=["arena-hit-1", "arena-boom-1", "crowd-swell-1", "crowd-cheer-1", "impact-tr-3", "riser-2", "bass-hit-3",
         "rwhoosh-2", "sp-glitch", "whoosh-dir-up"],
   starter=dict(about="A superstar's story: the debut, the character, the championships, the rivalries and the legacy. Say what was scripted.",
     sections=[
      ("HOOK", "Open on one iconic entrance, return or betrayal, as it aired.",
       ["Which moment defines this superstar?", "Where and when did it air?"]),
      ("CHAPTER 1 — Before the fame", "The person behind the character: training, early promotions.",
       ["Where did they train and debut, per the record?", "What did they say about those years, on the record?"]),
      ("CHAPTER 2 — The character", "How the character was built and changed. Separate storyline from real life.",
       ["How did the character evolve, by date?", "Which parts were scripted storylines, and which were real?"]),
      ("CHAPTER 3 — The championships", "Title wins and reigns from the promotion's official history.",
       ["Which titles, when, and for how long?", "Which matches won them, per the official results?"]),
      ("CHAPTER 4 — The rivalries", "The feuds that defined them, storyline and real.",
       ["Which rivalries mattered, and how did they play out?", "Where did the real story differ from the storyline?"]),
      ("CHAPTER 5 — Legacy", "Hall of fame, influence, what the career means now.",
       ["Which honours are confirmed?", "How do attributed voices describe the influence?"]),
     ])),
 "entertainment": dict(caption="red-carpet", chapter="tt-chapter-marquee", thumbnail="spotlight",
   pack=["flash-1", "flash-2", "sparkle-1", "sparkle-2", "warm-swell-1", "whoosh-short-2", "pop-soft-3", "riser-3",
         "impact-tr-2", "notify-1"],
   starter=dict(about="A star's arc: before fame, the rise, the peak, the controversy and the comeback. Confirmed facts, not rumour.",
     sections=[
      ("HOOK", "Open on a defining public moment: a premiere, a performance, a headline. Hold back the turn.",
       ["Which public moment captures this story?", "When and where did it happen, per reliable reports?"]),
      ("CHAPTER 1 — Before the fame", "Early life and first work, from attributed sources.",
       ["What do reliable sources say about the early years?", "What was the first notable work, with date?"]),
      ("CHAPTER 2 — The rise", "The breakthrough work and the numbers behind it.",
       ["What was the breakthrough, with release date?", "Which charts, box office or award records confirm it?"]),
      ("CHAPTER 3 — The peak", "The height of fame: achievements and cultural impact.",
       ["Which achievements are confirmed by the award bodies or charts?", "How did critics and audiences respond, attributed?"]),
      ("CHAPTER 4 — The controversy", "What happened, what was confirmed and what stayed rumour.",
       ["What is confirmed, and by whom?", "What did the star say, on the record?"]),
      ("CHAPTER 5 — The comeback", "What came next and where things stand now.",
       ["What is the latest confirmed work or status, with date?", "How is the career seen now, by attributed voices?"]),
     ])),
 "history": dict(caption="archive", chapter="tt-chapter-archive", thumbnail="archive",
   pack=["projector-1", "paper-1", "paper-3", "doc-3", "type-strike-2", "swell-2", "swell-3", "bass-hit-2", "bell-3",
         "warm-swell-2", "rwhoosh-2"],
   starter=dict(about="Context, causes, the event, the turning point and its legacy, with precise dates and attributed sources.",
     sections=[
      ("HOOK", "Open on one vivid, documented moment of the period, from a primary source.",
       ["Which documented moment draws the viewer in?", "What source records it?"]),
      ("CHAPTER 1 — The world before", "The setting: place, era, the forces at work.",
       ["What was the situation, by reputable histories?", "Which dates frame the period?"]),
      ("CHAPTER 2 — The people", "The key figures and what drove them.",
       ["Who were the main figures, per primary sources?", "What do their own words or records show?"]),
      ("CHAPTER 3 — The events", "What happened, in order, with precise dates.",
       ["What is the documented sequence of events?", "Where do historians disagree?"]),
      ("CHAPTER 4 — The turning point", "The moment that changed the course of events.",
       ["What changed, when, and why, according to the sources?", "What were the immediate consequences?"]),
      ("CHAPTER 5 — Legacy", "How the events shaped what came after, and how they are remembered.",
       ["What lasting effects do historians identify?", "How is it remembered or debated today?"]),
     ])),
 "business": dict(caption="boardroom", chapter="tt-chapter-ledger", thumbnail="ticker",
   pack=["ticker-1", "ticker-2", "click-mech-2", "key-soft-1", "notify-2", "scan-2", "pulse-low-3", "riser-1",
         "impact-tr-1", "sweep-up-1", "whoosh-dir-r"],
   starter=dict(about="Founding, growth, the big bet, the crisis and the outcome. Every figure with its date, currency and source.",
     sections=[
      ("HOOK", "Open on the defining deal, launch or collapse, as reported.",
       ["Which moment defines the company or founder?", "What was at stake, in sourced numbers?"]),
      ("CHAPTER 1 — The idea", "The founders and the problem they set out to solve.",
       ["Who founded it, when and where, per filings or reliable reports?", "What did they say they were building, on the record?"]),
      ("CHAPTER 2 — The growth", "How it grew: customers, funding, revenue.",
       ["Which funding rounds, revenue or user figures are confirmed, with dates?", "Which source states each figure?"]),
      ("CHAPTER 3 — The big bet", "The deal, expansion or product that changed the company.",
       ["What was the bet, and what did it cost?", "How did markets, regulators or analysts react, attributed?"]),
      ("CHAPTER 4 — The crisis", "What went wrong, from filings, regulators and reporting.",
       ["What happened, and when?", "What do the official records say?"]),
      ("CHAPTER 5 — The outcome", "Where the company and the people stand now.",
       ["What is the current status, with date?", "What lessons do attributed experts draw?"]),
     ])),
 "psychology": dict(caption="inner", chapter="tt-chapter-mind", thumbnail="mind",
   pack=["heartbeat-1", "heartbeat-2", "pulse-low-1", "pulse-low-3", "sweep-down-1", "swell-2", "notify-3", "tick-1",
         "bass-hit-2", "rwhoosh-3"],
   starter=dict(about="A question, the idea, the evidence, the human story and what it means, saying how strong the evidence is.",
     sections=[
      ("HOOK", "Open on a relatable question or an everyday moment. No diagnosis of real people.",
       ["What question will the viewer recognise in their own life?", "Which documented example raises it?"]),
      ("CHAPTER 1 — The idea", "Define the concept in plain words, as experts define it.",
       ["How do recognised experts or professional bodies define it?", "Where did the idea come from?"]),
      ("CHAPTER 2 — The research", "The key studies: who, when, what they found and their limits.",
       ["Which peer-reviewed studies matter, with authors and years?", "How strong is the evidence, and has it replicated?"]),
      ("CHAPTER 3 — The human side", "How it shows up in people's lives, with consent and care.",
       ["Which attributed accounts illustrate it?", "What do experts say about getting help?"]),
      ("CHAPTER 4 — The debate", "Where researchers disagree, and why.",
       ["What is contested, and by whom?", "What would change the picture?"]),
      ("CHAPTER 5 — What it means", "What the viewer can take away, within what the evidence supports.",
       ["What conclusions are supported?", "What remains unknown?"]),
     ])),
 "faith": dict(caption="scripture", chapter="tt-chapter-light", thumbnail="light",
   pack=["warm-swell-1", "warm-swell-2", "bell-1", "bell-3", "sparkle-2", "swell-3", "paper-3", "rwhoosh-2",
         "pulse-low-1"],
   starter=dict(about="Origins, teachings, the people, places and practice, and the tradition today. Beliefs presented respectfully and attributed.",
     sections=[
      ("HOOK", "Open on a place, practice or text central to the story, quoted with its reference.",
       ["Which place, practice or passage opens the story best?", "What is its exact reference or source?"]),
      ("CHAPTER 1 — Origins", "Where and when the tradition or story began, according to scholars and the tradition itself.",
       ["What do recognised scholars say about the origins?", "What does the tradition itself teach about them, attributed?"]),
      ("CHAPTER 2 — The teachings", "The central beliefs, in the tradition's own words.",
       ["Which texts state them, with references?", "How do recognised teachers explain them?"]),
      ("CHAPTER 3 — The people", "The key figures and communities.",
       ["Who are the central figures, per the sources?", "How do communities describe them?"]),
      ("CHAPTER 4 — Places and practice", "Sacred places, rituals and how faith is lived.",
       ["Which places and practices matter, and why?", "How do practitioners describe them, on the record?"]),
      ("CHAPTER 5 — Today", "The tradition now: its communities, questions and voices.",
       ["What is the tradition's situation today, with sources?", "Which attributed voices speak to its future?"]),
     ])),
 "general": dict(caption="documentary", chapter="tt-chapter", thumbnail="clean",
   pack=["whoosh-short-1", "whoosh-mid-1", "click-mech-1", "pop-soft-1", "notify-1", "swell-3", "riser-3", "bass-hit-2",
         "impact-tr-2", "rwhoosh-1", "sweep-up-2"],
   starter=dict(about="A classic documentary arc: the question, the background, the story, the turning point and what it means.",
     sections=[
      ("HOOK", "Open on the most striking documented moment or question of the story.",
       ["What question will the viewer carry through the film?", "Which sourced moment raises it?"]),
      ("CHAPTER 1 — The background", "The setting and the people, from reliable sources.",
       ["Where and when does the story take place?", "Who are the people at its centre?"]),
      ("CHAPTER 2 — The story", "What happened, in order.",
       ["What is the documented sequence?", "Which details are confirmed, and which are disputed?"]),
      ("CHAPTER 3 — The turning point", "The moment everything changed.",
       ["What changed, and when?", "What do attributed sources say about why?"]),
      ("CHAPTER 4 — The consequences", "What followed, for the people and the wider world.",
       ["What were the effects, by the record?", "How did the people involved respond, on the record?"]),
      ("CHAPTER 5 — What it means", "Where things stand and what remains open.",
       ["What is the situation now, with date?", "What questions remain?"]),
     ])),
}


# v0.4.85 more items for every niche: two more caption presets, a second chapter card and two more thumbnail
# templates. The lists below follow the niche's default (`caption`, `chapter`, `thumbnail`), which stays first.
MORE = {
    "truecrime": (["case-file", "cold-case"], "tt-chapter-redacted", ["evidence", "coldcase"]),
    "football": (["pitchside", "commentary"], "tt-chapter-pitch", ["stadium", "pitch"]),
    "boxing": (["ringside", "corner"], "tt-chapter-corners", ["poster", "redcorner"]),
    "wrestling": (["title-belt", "promo"], "tt-chapter-ropes", ["titlematch", "neon"]),
    "entertainment": (["headline", "tabloid"], "tt-chapter-premiere", ["premiere", "tabloid"]),
    "history": (["chronicle", "newsreel"], "tt-chapter-stamp", ["chronicle", "museum"]),
    "business": (["ticker-tape", "keynote"], "tt-chapter-chart", ["boardroom", "cover"]),
    "psychology": (["whisper", "thought"], "tt-chapter-ripple", ["twofold", "inward"]),
    "faith": (["psalm", "candlelight"], "tt-chapter-dawn", ["dawn", "arch"]),
    "general": (["explainer", "broadcast"], "tt-chapter-focus", ["bold", "split"]),
}


def _starter(raw):
    return {"about": raw["about"], "sections": [{"heading": h, "purpose": p, "prompts": list(q)} for h, p, q in raw["sections"]]}


for _n in NICHES:
    _x = ITEMS[_n["key"]]
    _n["stingers"] = {"intro": f"stinger-{_n['key']}-in", "outro": f"stinger-{_n['key']}-out"}
    _n["pack"] = [_n["stingers"]["intro"], _n["stingers"]["outro"], *_x["pack"]]
    _n["caption"] = _x["caption"]
    _n["chapter"] = _x["chapter"]
    _n["thumbnail"] = _x["thumbnail"]
    _more = MORE[_n["key"]]
    _n["captions"] = [_n["caption"], *_more[0]]
    _n["chapters"] = [_n["chapter"], _more[1]]
    _n["thumbnails"] = [_n["thumbnail"], *_more[2]]
    _n["starter"] = _starter(_x["starter"])
BY_KEY = {n["key"]: n for n in NICHES}


def key_of(project) -> str:
    """The project's niche (true crime for projects made before niches existed)."""
    k = (project or {}).get("niche")
    return k if k in BY_KEY else DEFAULT


def get(project_or_key):
    if isinstance(project_or_key, str):
        return BY_KEY.get(project_or_key) or BY_KEY[DEFAULT]
    return BY_KEY[key_of(project_or_key)]


def normalise(value) -> str:
    """A niche key from the editor; anything unknown is refused (ValueError)."""
    if value not in BY_KEY:
        raise ValueError("Unknown documentary niche.")
    return value


def collection(project) -> str:
    """The cinematic collection the niche's graphics come from (true crime's when that collection is not installed)."""
    key = get(project)["collection"]
    try:
        from cinegfx import core
        return key if key in core.load_collections() else get(DEFAULT)["collection"]
    except ImportError:
        return key


def flavour(project) -> dict:
    """Library families that stand in for generic ones in this niche's automatic sound plan."""
    return dict(get(project)["sound"]["flavour"])


def catalog():
    """For the editor: every niche, in the order of the picker."""
    return {"default": DEFAULT, "niches": [
        {k: n[k] for k in ("key", "label", "icon", "about", "title_hint", "collection", "look", "graphics", "music",
                           "caption", "chapter", "thumbnail")}
        | {"captions": list(n["captions"]), "chapters": list(n["chapters"]), "thumbnails": list(n["thumbnails"])}
        | {"sound": {"about": n["sound"]["about"], "preset": n["sound"]["preset"], "flavour": dict(n["sound"]["flavour"]),
                     "pack": list(n["pack"]), "stingers": dict(n["stingers"])},
           "starter": {"about": n["starter"]["about"],
                       "sections": [dict(x, prompts=list(x["prompts"])) for x in n["starter"]["sections"]]}}
        for n in NICHES]}


def caption_preset(key) -> str:
    """v0.4.84 The caption preset a new project of this niche starts with."""
    return get(key)["caption"]


def starter_markdown(key) -> str:
    """v0.4.84 The niche's script starter as a Markdown outline for your writing (or your WRITER chat).

    Only structure and questions: every heading is to be replaced by your own sourced narration. The
    guidance lines are quoted (>) so they are easy to tell apart and delete; they are not narration.
    """
    n = get(key)
    out = []
    for i, x in enumerate(n["starter"]["sections"]):
        out += [f"## {x['heading']}", ""]
        if i == 0:  # the notes go under the first heading: text above HOOK would be a second opening
            out += [f"> {n['label'].upper()} SCRIPT STARTER. {n['starter']['about']}",
                    "> Structure only: write every part from your own reviewed sources. Delete every > note before you record.",
                    "> Keep the HOOK and CHAPTER headings (Episode setup reads them); retitle the chapters to suit your story.", ">"]
        out += [f"> {x['purpose']}"]
        out += [f"> - {q}" for q in x["prompts"]]
        out += [""]
    return "\n".join(out).rstrip() + "\n"
