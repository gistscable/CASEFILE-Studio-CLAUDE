# Writing scripts for the CASEFILE Studio engine

A field manual for writers, producers and AI script prompts. It explains **what the engine reads in a
narration, what it builds from it, and how to write so that every graphic, card, sound and edit it can make
actually appears.**

Everything here is checked against the code. Every example in a box marked `fires:` is run through the real
detectors by `tests/test_script_guide_v085.py`: if the engine changes so that an example stops firing, the
test fails and this guide must be updated. Names in the examples (Lena Marsh, Dario Velez, Halvern Rail…) are
invented **for this guide only**. In a real script, every name, number, date and quote must come from your
research.

Contents

1. [The one rule: the narration drives everything](#1-the-one-rule-the-narration-drives-everything)
2. [How the engine reads a script](#2-how-the-engine-reads-a-script)
3. [Sentence craft: writing so the detectors see it](#3-sentence-craft-writing-so-the-detectors-see-it)
4. [Features every niche gets](#4-features-every-niche-gets)
5. [Trigger reference: every graphic and the sentence that calls it](#5-trigger-reference-every-graphic-and-the-sentence-that-calls-it)
6. [The sports edit layer (football, boxing, wrestling)](#6-the-sports-edit-layer-football-boxing-wrestling)
7. [Niche playbooks: the ten app niches](#7-niche-playbooks-the-ten-app-niches)
8. [Extended niches: every other kind of channel](#8-extended-niches-every-other-kind-of-channel)
9. [Prompt techniques for AI script writers](#9-prompt-techniques-for-ai-script-writers)
10. [What the engine does not do](#10-what-the-engine-does-not-do)
11. [Appendix: word lists the detectors use](#11-appendix-word-lists-the-detectors-use)

---

## 1. The one rule: the narration drives everything

The engine has no idea what your video is about except what the narration **says out loud**. It never
invents a picture, a number, a name or a quote:

* **Graphic text** is lifted from the narration (a stat card shows the number you said, the label you said).
* **Photos** come only from the project's own uploaded assets (a dossier card uses the person's photo only if
  you uploaded one).
* **Timing** comes from the words: a number counts up on the frame its word is spoken; a timeline point
  lands as its date is read.

So a script designed for this engine does two jobs at once: it tells the story, and it **states the
facts in the shapes the detectors recognise**. A fact implied ("he'd scored a lot that year") draws nothing;
the same fact stated ("He scored 31 goals, made 14 assists and won 3 trophies.") draws a counting stat card,
places three sound hits and gives the sports editor a cumulative-stat beat.

Consequences you must respect:

* **Never pad with invented facts to trigger a graphic.** If your research has two numbers, say two.
  A missing graphic is better than a fabricated one.
* **Visual notes are not narration.** Anything in `project.script` becomes spoken narration. Keep `[VISUAL]`
  ideas in the editing guide, a separate notes file, or lines the parser skips (see §2.2).

---

## 2. How the engine reads a script

### 2.1 The pipeline

1. **Paragraphs become scenes.** A blank line splits the script into paragraphs; each becomes a scene. A
   paragraph longer than **65 words** is split into several scenes. The scene's title is its **first eight
   words** (shown on screen only for the first scene by default).
2. **Length is estimated at 145 words per minute** until a narration recording is attached; then every
   scene is rescaled to the real audio and word timings are read from it.
   A 20–40 minute video therefore needs about **2,900–5,800 narration words** (plus any audio-break seconds).
3. **Source references** such as `[S3]` or `[S3, S7]` inside a paragraph are removed from the spoken text and
   kept as the scene's source IDs. Use them to tie a paragraph to a source in the editing guide.
4. **The story model** (`cinegfx/story.py`) reads the whole script: chapters, people and their roles,
   organisations, places, dates (relative dates like "the next morning" or "a week later" are resolved against
   the last full date), and **attributed claims**: who said what, positive or denied, and relayed claims
   ("police said the family told them…").
5. **Detectors** for the project's collection (true crime, football, combat, entertainment or documentary)
   scan windows of 1–5 consecutive sentences and score each candidate graphic.
6. **Selection** keeps only the best, by these rules (`cinegfx/core.py`):
   * a candidate must score at least **0.6**;
   * graphics never overlap and sit at least **two sentences apart** (unless two different kinds both
     score 0.85 or more), and no more than **three in a row**;
   * at most **two graphics per chapter**, never the same kind twice in a chapter;
   * each re-use of a kind across the video is scored down (×0.7), so variety wins;
   * never over a soundbite / audio break or over a graphic you chose to keep.
7. **Render and sound.** Each graphic carries its own sound cues (whooshes, clicks, hits) timed to the words.
   The niche's sound preset, stingers and music direction add the rest (§4.6).

**What this means for writers:** plan **one graphic beat per two or three paragraphs, and two strong beats per
chapter, each a different kind**. A chapter with six number-heavy sentences in a row produces one stat card,
not six. Spread the facts out and vary their *kind*.

### 2.2 The file format

The app accepts plain paragraphs. For long-form episodes, use the episode headings
(`EPISODE-WORKFLOW.md`):

```
## HOOK
...paragraphs...

## CHAPTER 1 — The Last Shift
...paragraphs...

## CHAPTER 2 — Forty-One Days
...
```

* Chapter headings must read `CHAPTER N — Title` (an em dash or a hyphen). The cinematic layer also accepts
  `# Title — Subject` and `## Chapter N — Name`.
* Lines that start with `**`, `|`, `---` or `>` are **not narration** for the graphics engine: put notes there.
  (Remember they are still text in the script box; keep production notes in the editing guide.)
* A line `**Recording date:** 2026-11-24` sets "today" for the story: it decides how far back an era is
  (§5.5 *era* needs at least 20 years) and anchors words like "last year".
* Chapter titles become **chapter cards** (§4.1). Write them as short, evocative headlines of 2–5 words.

### 2.3 Windows: where a graphic can start and end

Each graphic kind has a sentence window (for example *findings* uses 2–4 sentences, *concept* exactly 1).
The trigger must be **in the first sentence of the beat**, and the beat must close within the window. A
quote that starts in one paragraph and ends three sentences later in another will not be read as one
document. Keep a beat **together, in order, in one paragraph**.

---

## 3. Sentence craft: writing so the detectors see it

These rules apply to every niche. They also make narration clearer for viewers and for text-to-speech.

| Do | Because |
|---|---|
| Give a person's **full name on first mention**, with the **role in front**: "Detective Ana Ruiz", "Coach Marta Lind", "Judge Ellen Park". Then use the surname. | Name cards, dossiers, attributions and photo matching all need a name, and roles come from the title before it. |
| Write **full dates**: "On March 3, 2023," or "On 14 March 1848,". | Timelines need full dates. A year alone only works for career-arc and release graphics. |
| Write **clock times exactly**: "At 9:12 p.m.," with a full date earlier in the chapter. | Hedged times ("around 9:30", "shortly after") are deliberately ignored; a minute-by-minute rail needs a day. |
| One timed event **per sentence**. | "At 6:45 the signal failed, and at 7:02 they collided" is one event, not two. |
| Write **numbers as digits followed by the thing they count**: "18,000 people", "12 countries", "$310 million". | A number with no counted noun is never shown (the engine will not guess what it counts). |
| Put **commas in large numbers** ("2,000 students"). | Bare 1901–2099 values ("2000 students") read as years. |
| Use a **serial (Oxford) comma** in lists of dated things: "…in the 12th century, and the great library in 1650." | Each clause of a list is read separately; two dates in one clause cancel each other. |
| **Attribute** claims with a verb: said, told, reported, confirmed, denied, testified, announced, alleged… | Findings, contradictions and claim sounds need a source and a verb. |
| **Quote** speech, posts, letters and verses in quotation marks (straight or curly), and name the speaker or document **before** the quote. | Transcript, post, document and verse cards type the exact words as they are read. |
| Name places with **capitals**: "from Brennholt to Kassow". | Routes, eras and courts read capitalised place names. |
| Keep one beat's facts **in consecutive sentences**. | Windows are 1–5 sentences long (§2.3). |
| Prefer **past tense** for history and journeys ("marched", "moved"). | The route detector reads past-tense movement verbs. |

For text-to-speech also: spell out unusual abbreviations once, avoid parentheses in spoken lines, and break
very long sentences. Paragraphs of **25–65 words** time best (one scene each).

---

## 4. Features every niche gets

### 4.1 The niche kit (chosen when the project is created)

Each project has a niche. The niche sets a whole kit (`niches.py`), and the narration then fills it:

| Niche | Collection (graphics) | Look | Sound preset | Caption style | Chapter card | Thumbnail |
|---|---|---|---|---|---|---|
| True crime | truecrime | noir | cinematic | documentary | tt-chapter-file | case |
| Football | football | punchy | cinematic | matchday | tt-chapter-match | matchday |
| Boxing | combat | punchy | intense | fight-night | tt-chapter-round | fightnight |
| Wrestling | combat | punchy | intense | arena | tt-chapter-arena | arena |
| Entertainment | entertainment | warm | cinematic | red-carpet | tt-chapter-marquee | spotlight |
| History | documentary | archive | subtle | archive | tt-chapter-archive | archive |
| Business | documentary | natural | cinematic | boardroom | tt-chapter-ledger | ticker |
| Psychology | documentary | cold | subtle | inner | tt-chapter-mind | mind |
| Faith | documentary | warm | subtle | scripture | tt-chapter-light | light |
| General | documentary | noir | cinematic | documentary | tt-chapter | clean |

Each niche also offers **more items of its own** (listed first in their pickers and marked for the niche):

| Niche | More caption styles | Second chapter card | More thumbnails |
|---|---|---|---|
| True crime | Case file, Cold case | Redacted | Evidence print, Cold case |
| Football | Pitchside, Commentary | Pitch | Stadium, Pitch lines |
| Boxing | Ringside, Corner | Corners | Fight poster, Red corner |
| Wrestling | Title belt, Promo | Ropes | Title match, Neon |
| Entertainment | Headline, Tabloid | Premiere | Premiere, Tabloid |
| History | Chronicle, Newsreel | Stamp | Chronicle, Museum frame |
| Business | Ticker tape, Keynote | Chart (an emblem, no values) | Boardroom, Cover story |
| Psychology | Whisper, Thought | Ripple | Two sides, Inward |
| Faith | Psalm, Candlelight | Dawn | Dawn, Arch window |
| General | Explainer, Broadcast | Focus | Bold blocks, Split |

Write chapter titles and thumbnail lines so they work in **any** of the niche's cards: short, concrete, no
numbers you cannot source.

Every niche also has an **intro and outro stinger** (`stinger-<niche>-in` / `-out`), a curated **sound pack**,
a **music direction**, a **research brief** and a **voice direction** that the script prompts use. The
**Script starter** on the project page writes a niche-specific outline you can follow; it is never written
into the narration.

**The documentary collection is shared** by History, Business, Psychology, Faith and General, and every
documentary graphic is available to all of them. A business video can use a family tree; a faith video can
use a key-figures card. The niche changes the look, the sound and the kit, not which graphics are allowed.

### 4.2 Chapter cards

Every `CHAPTER N — Title` heading becomes a chapter card in the niche's style (a case-file tab, a match
board, a round card, a marquee, an archive plate…). Write titles that work as **on-screen headlines**:

* 2–5 words, concrete, intriguing: "The Last Shift", "Forty-One Days", "The Night in Cardiff".
* No spoilers of the chapter's twist, and no dates unless the date *is* the hook ("14 March 1848").
* Keep them distinct: the card sequence reads as a table of contents.

### 4.3 Captions

Captions are generated from the narration and styled by the niche preset. Short sentences produce cleaner
caption lines. Avoid parenthetical asides and slashes, which caption badly.

### 4.4 Name cards

When a real person speaks in a clip, the editing guide's re-cut table **Who** column becomes an on-screen name
card. Write it as `Name (role)`, e.g. `Carla Marsh (Lena's mother)` or `Marta Lind (Kingsport coach)`.
The narration should introduce the speaker before the clip plays ("Her mother, Carla Marsh, has never
accepted that version.").

### 4.5 The subscribe animation

A caption that contains the word **subscribe** (any form: "subscribe", "subscribed", "subscribing") triggers
the animated subscribe button at that word. A chapter whose heading contains "Subscribe", "CTA" or "call to
action" is treated as a call-to-action chapter and gets it at its start. Recommended position (from the script
prompts): **hook → content warning (if needed) → "subscribe, and comment where you're watching from" →
story**. Say it once, early, in one sentence. Don't put it inside an emotional beat.

### 4.6 Sound design

Sound is placed automatically from the words and the structure:

* **Chapter swells** and the niche stingers at the open, chapter breaks and close.
* **Graphic cues**: every graphic brings its own whooshes, clicks, counters and hits, timed to the words.
* **Story cues**: legal words (charged, convicted, sentenced), findings, contradictions and turning points get
  restrained hits; the CTA gets its own cue.
* **Protected moments**: victim and family chapters and soundbites stay clean. Writing grief plainly and
  quietly keeps them free of sound effects.
* Music follows the niche direction (for example, History: "orchestral strings, low choirs and period colour,
  never modern beats over the archive"). Only CC0 / public-domain music is used.

### 4.7 Audio breaks: real voices inside the documentary

For key moments (a family statement, a judge, a coach's press conference) the narration pauses, the clip plays
with **its own sound** for 2–30 seconds, then the narration resumes at the same word. Write for it:

* A **lead-in line** that sets up the voice: "In court, she said:" or "After the final whistle, Lind was
  asked what had changed."
* The **next line** must stand on its own: it is the `At:` phrase where narration resumes.
* About **one every 3–4 minutes, about 8 per video**.
* The break itself lives in the editing guide card: `**Audio break:** 0:20–0:32` (see `AUDIO-BREAKS.md`).
  Each source must be cleared for audio reuse in the app before it plays.

### 4.8 The editing guide: footage, base fill and cutaways

The script is only half the brief. The editing guide (written by the guide-writer prompt,
`prompts/guide_writer.md`) maps each narration beat to footage:

```
### 12. Narration beat
**At:** “exact words from the script”
**Show:** what is visible (or: no footage exists; base images cover this)
**Preview:** [Source title, ~M:SS–M:SS](link) (`S07`).
**Label:** Uploader | month year.
**Care:** why this window fits.
**Fill:** V / family
**Source ID:** S07
**Crop fill:** Window 6 s covers the 5.2 s span: no loop.
**Your timing:** `HH:MM:SS,mmm --> HH:MM:SS,mmm`
**Narration — unchanged:** the verbatim paragraph.
```

What the script can do to help:

* **Write unique `At:` phrases.** Every card is anchored on exact words that must be unique within the chapter.
  Avoid repeating the same opening words in many paragraphs.
* **Give each paragraph one visual subject.** Footage cards cover about 2–8 seconds each; a paragraph that
  jumps between three places needs three clips.
* **Base fill** (`BASE-V--portrait--01.jpg`, `BASE-C--location--01.mp4`; see `BASE-FILL.md`) covers any line with
  no footage. Lines about a victim or family use `V`; lines about a suspect use `S`; places, time and
  investigation use `C`. Never `S` under a victim or family line.
* **Mention places and objects that exist on film.** "The gas station on Route 9" can be filmed or found;
  "a sense of dread" cannot.

### 4.9 Looks, transitions and director commands

* **Looks** (grades): natural, noir, crime, cold, warm, archive, bw, sepia, faded, punchy. The niche sets one;
  the Director box accepts "use the archive look".
* **Transitions**: none, dissolve, dip-black, dip-white, slide-left, slide-up, wipe-left, zoom, circle,
  pixelize, fade.
* **Director commands** that work offline: "hide all titles", "use the archive look", "set scene 2 to 12
  seconds". Creative rewrites need an AI connection.

Write with the grade in mind: archive and sepia looks suit past-tense, dated narration; cold suits
psychology's interior voice; punchy suits short, energetic sports lines.

### 4.10 Thumbnails

The Thumbnail maker renders one of the niche's three templates (or any other) with your **own photo** and **two short lines** (a hook and a
subject). Write a 2–4 word hook in the script plan that the video actually delivers, e.g. "41 DAYS" +
"THE LONG MARCH", or "THE LAST CALL" + "LENA MARSH".

---

## 5. Trigger reference: every graphic and the sentence that calls it

Format of each entry: **what it draws**, **what the narration must contain**, and a **verified example**.
The collection is set by the niche (§4.1). Window = how many consecutive sentences the beat may span.

### 5.1 True crime (`truecrime`)

**findings** (2–4 sentences): an investigator's statement, each point stamped with its status.
Needs an investigator source with a rank or role (Detective, Sheriff, Chief, investigators, police) and status
language: *among the possibilities, ruled out, being examined, person of interest, cleared, identified … as,
confirmed, found records*, or "No arrest had been publicly announced".

<!-- fires: truecrime/findings -->
```text
Detective Ana Ruiz said a robbery and a personal dispute were among the possibilities. She said investigators had ruled out a random attack. She added that the victim's car was being examined.
```

**timeline** (1–5): three or more **full dates**, or three or more **exact clock times on one dated day**.

<!-- fires: truecrime/timeline -->
```text
On March 3, 2023, Lena Marsh left work early and drove home. On March 4, 2023, her car was found at the reservoir. On March 9, 2023, divers searched the water for the first time.
```

**contradiction** (2–3): two attributed accounts that oppose each other (one negated), side by side.

<!-- fires: truecrime/contradiction -->
```text
Her mother, Carla Marsh, said Lena never drove to the reservoir alone at night. Detective Ana Ruiz said Lena drove to the reservoir alone at night.
```

**legal** (1–3): charges ("was charged with"), a court (a capitalised name with "Court"), a judge, and the
outcome (held without bail, convicted, sentenced), as a docket with a stamp.

<!-- fires: truecrime/legal -->
```text
Daniel Marsh was charged with second-degree murder and tampering with evidence. On June 2, 2023, he was arraigned in Harlow County Court, where Judge Ellen Park ordered him held without bail.
```

**digital** (1–3): three or more kinds of evidence in one passage (surveillance video, phone records, DNA,
receipts, cell-tower data…), as an evidence log.

<!-- fires: truecrime/digital -->
```text
Investigators collected surveillance video from the gas station, phone records from his carrier and DNA from the steering wheel.
```

**turning** (2 paragraphs' worth across chapters): a **question** (or a count of days), then a **dated event
that changes the case** (arrested, charged, identified…).

<!-- fires: truecrime/turning -->
```text
On March 3, 2023, Lena Marsh disappeared from her home in Harlow.

For months, the case went nowhere. Who had been on the road that night?

On June 1, 2023, Daniel Marsh was arrested and charged with murder.
```

**dossier** (1–3): a person the case turns on, with **age, relationship to the victim, occupation and status**.

<!-- fires: truecrime/dossier -->
```text
Investigators turned to Daniel Marsh, 41, Lena Marsh’s husband of twelve years and a long-haul truck driver who lived on the property. Within a week, detectives named him a person of interest.
```

**transcript** (1–2): a 911 call, voicemail, interview or testimony, quoted word for word.

<!-- fires: truecrime/transcript -->
```text
At 2:14 a.m. on March 3, 2023, a woman called 911 from a farmhouse outside Harlow. “He is in the house and he will not stop banging on the door,” she told the dispatcher.
```

**messages** (1–3): two or more **timestamped** texts or calls, as a phone thread.

<!-- fires: truecrime/messages -->
```text
At 9:12 p.m., Lena texted her sister: “Dan is back early and something is wrong.” At 9:20 p.m., her sister replied: “Call me right now.” At 9:31 p.m., Lena called her sister, and the call lasted four minutes.
```

**distance** (1–2): point A to point B with the distance, travel time and the window between two clock times.

<!-- fires: truecrime/distance -->
```text
The drive from the truck stop in Corwin to the farmhouse is 38 miles, about a 45-minute drive at night. A receipt put him at the truck stop at 1:05 a.m., and the 911 call came at 2:14 a.m.
```

**money** (1–3): insurance policies, transfers, withdrawals and debts, each sum with its date and beneficiary.

<!-- fires: truecrime/money -->
```text
In January 2023, Daniel Marsh took out a $750,000 life insurance policy on his wife and named himself the sole beneficiary. Two weeks before her death, $18,000 was transferred from the couple’s joint account to an account in his name.
```

**v0.4.96 — seven clean graphics** in the style of the reference video (navy screen, white type, a gold or teal
bar, items that come in exactly when they are said). They only fill gaps: the eleven graphics above are planned
first, and these never move or replace one of them.

**keyfact** (1–2): one short sentence that counts something, with a finding verb (*identified, found, revealed,
recovered, counted, confirmed…*) before it: "The review identified two accounts." Shown in large type; a short next
sentence becomes the line under it. Ages, times and money are left to the other graphics.

<!-- fires: truecrime/keyfact -->
```text
The review identified two accounts. They could not both be true.
```

**steps** (3–4): three or four short sentences (3–10 words each) that move the story on, at least two starting
with *First, Then, Next, Later, Minutes later, Finally…* Each lights up as it is read; the earlier ones dim.

<!-- fires: truecrime/steps -->
```text
First, the porch light went out. Then a car pulled away from the house. Minutes later, a dog started barking. Finally, the street went quiet.
```

**listing** (1): one sentence that names three to five things after a colon or a count ("seized three items: …").
Numbered cards slide in as each one is said.

<!-- fires: truecrime/listing -->
```text
Investigators searched the house and seized three items: a laptop, a kitchen knife, and a pair of muddy boots.
```

**quote** (1): a full quoted statement (5–45 words, starting with a capital letter) with who said it. Typed out word
by word as it is read. A 911 call, recording or interview is the transcript's; a text is the thread's.

<!-- fires: truecrime/quote -->
```text
“I never touched her and I was never in that house,” Peter Voss said later that week.
```

**relations** (1–2): two or more people named with their tie to one person ("Clara Voss's husband, Peter Voss",
"her brother, Owen Hale"). A line is drawn to each as the relationship is said.

<!-- fires: truecrime/relations -->
```text
Clara Voss's husband, Peter Voss, and her brother, Owen Hale, both spoke to detectives that week.
```

**location** (1): one named place right after what happened there (*was found, was last seen, lived, vanished…*):
"was last seen at the Hollow Creek Motel in Brandt, Oregon". A pin drops on a plain grid (never a real map).

<!-- fires: truecrime/location -->
```text
Clara Voss was last seen at the Hollow Creek Motel in Brandt, Oregon.
```

**evidence** (1): one piece of evidence and what it showed (*matched, linked, belonged to, revealed…*). The finding
is marked like a highlighter as it is said.

<!-- fires: truecrime/evidence -->
```text
DNA on the boots matched a sample taken from Peter Voss.
```

### 5.2 Football (`football`)

**stats** (1–3): three or more numbers about a player or team, counting up.

<!-- fires: football/stats -->
```text
Dario Velez scored 412 goals in 520 games for Kingsport United. He added 160 assists and won 14 trophies with the club.
```

**bracket** (1–4): two or more tournament rounds with opponents and scores, as a route to the trophy.

<!-- fires: football/bracket -->
```text
In the round of 16, Kingsport United beat Ashford City 3-1 on aggregate. In the quarter-final they knocked out Porto Vale 2-0 on aggregate. In the semi-final they beat Real Corvo 4-3, but lost to Sporting Lagoa 1-0 in the final.
```

**tactics** (1–3): a formation ("4-3-3") on a pitch board, with the tactical ideas you name as arrows
(high press, counter-attack, full-backs pushing forward, a flank).

<!-- fires: football/tactics -->
```text
Coach Marta Lind set up her side in a 4-3-3 formation built on a high press. When they won the ball, they hit teams on the counter-attack, and the full-backs pushed forward down the right flank.
```

**risefall** (2–5): three or more **dated** career moments, at least one a **fall** (injury, relegation,
sacking…), as the career's curve.

<!-- fires: football/risefall -->
```text
In 2014, Dario Velez joined Valemont FC for a club-record fee. In 2016, Velez suffered a serious knee injury that kept him out for a year. In 2018, Velez returned and won the league title with Valemont.
```

**score** (1–3): one match with its score, date, ground and competition, and each goal by minute.

<!-- fires: football/score -->
```text
On April 6, 2010, Kingsport United beat Ashford City 4-1 at Harbour Park in the Champions League. Dario Velez scored in the 21st minute, again in the 37th minute and completed his hat-trick in the 42nd minute. Tomas Brandt added a fourth in the 88th minute.
```

**compare** (exactly 2): two players with the **same** measures, side by side.

<!-- fires: football/compare -->
```text
Dario Velez scored 412 goals in 520 games and won 6 league titles. Marco Reyes scored 389 goals in 498 games and won 4 league titles.
```

**transfer** (1–3): dated moves in order with fees.

<!-- fires: football/transfer -->
```text
In 2014, Dario Velez joined Valemont FC from Kingsport United for £85 million, a club-record fee. In 2019, he moved to Sporting Lagoa for £20 million.
```

**trophies** (1–2): each kind of trophy with its count, on cabinet shelves.

<!-- fires: football/trophies -->
```text
Over his career, Velez won 6 league titles, 3 Champions League trophies, 4 domestic cups and 2 Ballons d'Or.
```

**lineup** (1): a formation with **every player named**, by line.

<!-- fires: football/lineup -->
```text
For the 2012 final, Kingsport United lined up in a 4-3-3 with Okafor in goal, Lindqvist, Duarte, Mensah and Petrov at the back, Brandt, Haller and Sousa in midfield, and Velez, Moreau and Adeyemi up front.
```

**road** (1–3): three or more dated club stops.

<!-- fires: football/road -->
```text
Velez began his career at Sporting Lagoa in 2006. He joined Kingsport United in 2008, moved to Valemont FC in 2014 and returned to Sporting Lagoa in 2019.
```

### 5.3 Combat sports (`combat`: boxing, MMA, wrestling)

**tape** (1–3): two fighters' measures (record, height, reach, weight) side by side.

<!-- fires: combat/tape -->
```text
Andre Cole stood six feet three inches tall, with a 78-inch reach and a record of 41 wins, 2 losses and 29 knockouts. Tomasz Lenko stood six feet five inches, with an 80-inch reach and a record of 33 wins, 1 loss and 25 knockouts.
```

**journey** (1–4): three or more dated **title** moments (won, defended, lost, regained) as belt plates.

<!-- fires: combat/journey -->
```text
In 2015, Andre Cole defeated Ivan Brask to win the WBC heavyweight title. In 2016, he beat Omar Diallo to defend the title. In 2018, he lost the title to Tomasz Lenko in Cardiff. In 2019, Cole beat Lenko to regain the title.
```

**legacy** (2–5): three or more dated defining moments (rivalries, returns, betrayals, departures) as polaroids.

<!-- fires: combat/legacy -->
```text
The Warden's rivalry with Kade Mercer defined an era of the promotion. In 2013, he beat Mercer at Iron Summit 9 in a match many still call the greatest ever. In 2016, his streak ended when Jax Rourke pinned him. In 2020, he returned one final time before announcing his retirement.
```

**scorecard** (1–2): the judges' cards, card by card, then the decision.

<!-- fires: combat/scorecard -->
```text
Judge Lisa Ortega scored it 115-113 for Cole, Judge Ray Mendes had it 114-114, and Judge Paul Akers scored it 116-112 for Cole. Andre Cole won by majority decision.
```

**record** (1): one fighter's wins, losses, draws and knockouts.

<!-- fires: combat/record -->
```text
Andre Cole retired in 2021 with a record of 41 wins, 2 losses and 1 draw, with 29 knockouts.
```

**weighin** (1–2): two weights at the weigh-in.

<!-- fires: combat/weighin -->
```text
At the weigh-in, Cole came in at 224 pounds, and Tomasz Lenko weighed 241 pounds.
```

**result** (1): who beat whom, how, in which round and at what time.

<!-- fires: combat/result -->
```text
In the rematch, Cole knocked out Tomasz Lenko at 2:12 of the ninth round.
```

**punches** (1–2): punches landed of thrown for two fighters.

<!-- fires: combat/punches -->
```text
Cole landed 211 of 540 punches. Lenko landed 132 of 498 punches.
```

**reign** (1–2): two or more title reigns with their lengths.

<!-- fires: combat/reign -->
```text
Rex Dalton held the Continental Championship for 412 days, from 2011 to 2012. His second reign lasted 287 days, and his third reign lasted 530 days.
```

**matchcard** (1–2): an event's pairings, main event first.

<!-- fires: combat/matchcard -->
```text
At Iron Summit 12, the card featured Rex Dalton against Kade Mercer in the main event, Nina Voss against Carla Reyes, and Jax Rourke versus Eli Stone.
```

**feud** (1–3): three or more dated meetings of the same two people.

<!-- fires: combat/feud -->
```text
In 2013, Dalton beat Kade Mercer at Iron Summit 9. In 2014, Mercer beat Dalton in a steel cage. In 2016, Dalton pinned Mercer at Iron Summit 12 to end their feud.
```

**counter** (1): how many times a champion.

<!-- fires: combat/counter -->
```text
By the end of his career, Dalton was a 9-time world champion and a 3-time Tag Team champion.
```

### 5.4 Entertainment (`entertainment`)

**career** (2–5): three or more dated moments with a rise **and** a fall (split portrait).

<!-- fires: entertainment/career -->
```text
In 2009, Lena Marsh released Paper Moons and broke through to a global audience. In 2012, she won four Grammy Awards in a single night. In 2015, she was caught in a contract scandal and her label dropped her. In 2019, she returned with Northern Lights and filled stadiums again.
```

**impact** (1–3): three or more numbers of success (copies, weeks at number one, awards, views, streams).

<!-- fires: entertainment/impact -->
```text
Velvet Hour sold more than 12 million copies worldwide and spent 9 weeks at number one. It won 3 Grammy Awards, and its videos drew 400 million views on YouTube.
```

**releases** (1–2): three or more works with their years, in quotation marks.

<!-- fires: entertainment/releases -->
```text
Lena Marsh released "Paper Moons" in 2009, "Velvet Hour" in 2012 and "Northern Lights" in 2016.
```

**chart** (1–2): two or more chart positions of one song, on a ladder.

<!-- fires: entertainment/chart -->
```text
Her single "Glass Heart" debuted at number 40 on the Hot 100, climbed to number 7 and peaked at number one.
```

**awards** (1): wins out of nominations.

<!-- fires: entertainment/awards -->
```text
Across her career, Lena Marsh received 14 Grammy nominations and won 6 of them.
```

**post** (1–3): a quoted social-media post on a plain card (no platform logo). Needs the **person's name**, the
verb **posted / tweeted** (or "wrote on Instagram / X / social media"), a colon and the quote. A pronoun alone
("she posted") is not enough: name the person in the same sentence.

<!-- fires: entertainment/post -->
```text
On March 3, 2019, Lena Marsh posted on social media: "I wrote this album in a hospital waiting room. Thank you for listening."
```

**boxoffice** (1–2): two or more takings of one film (budget, opening weekend, worldwide).

<!-- fires: entertainment/boxoffice -->
```text
Her concert film, Velvet Hour Live, cost $18 million to make. It opened to $42 million in its first weekend and grossed $310 million worldwide.
```

### 5.5 Documentary (`documentary`: history, business, psychology, faith, general)

**timeline** (1–5): three or more **full dates** (or exact clock times on a dated day). Years alone do not make a
timeline; use *arc* or *ages* for years and centuries.

<!-- fires: documentary/timeline -->
```text
On May 2, 1931, the Halvern dam project was approved. On June 14, 1933, the first concrete was poured. On September 30, 1936, the turbines turned for the first time.
```

Clock times also work once the day is set:

<!-- fires: documentary/timeline -->
```text
On March 3, 2023, at 6:10 a.m., the first train left the depot. At 6:45 a.m., the signal failed near Kassow. At 7:02 a.m., the two trains collided.
```

**figures** (1–3): three or more numbers, each followed by a **counted noun from the list in §11.1** (people,
employees, customers, countries, stores, schools…), money ("$40 million in revenue") or per cent. The first and
last sentence of the beat must both carry a figure.

<!-- fires: documentary/figures -->
```text
By 2007, Halvern Rail employed more than 18,000 people in 12 countries. That year it carried 40 million customers and ran 900 vehicles.
```

**arc** (2–5): three or more dated moments with a rise and a fall (a person, a company, an empire). Uses the
rise/fall verbs in §11.3.

<!-- fires: documentary/arc -->
```text
In 1998, Halvern Rail became the largest rail operator in the region. In 2008, a signal failure caused a crash and passengers abandoned the network. In 2013, the company sold its freight division. In 2018, the brand returned under new owners.
```

**era** (1): a chapter that **opens** on a full date, a season ("In the winter of 1941"), a decade
("In the 1960s") or a century ("In the 14th century"), at least 20 years ago: the date stamped large with the
place. A bare year ("In 1848,") does **not** stamp an era.

<!-- fires: documentary/era -->
```text
On 14 March 1848, the city of Brennholt woke to gunfire.

The garrison had expected nothing. By noon the square was full.
```

**route** (1–2): a journey through three or more **capitalised** places in order, with a **past-tense movement
verb** (led, marched, sailed, travelled, walked, fled, moved, drove, flew…) and the pattern
"from A to B, then to C, and on to D". The length, if said in the next sentence, is added. Drawn as a path
(a diagram, not a map).

<!-- fires: documentary/route -->
```text
Elias Varga led his regiment from Brennholt to Kassow, then to Telin, and on to the port of Marrow. It took them forty-one days.
```

**document** (1–3): a letter, telegram, diary, order, decree, statement, report… that the narration quotes:
"The telegram from the capital read: …" (verbs: read, said, stated, began, ended, declared, warned).

<!-- fires: documentary/document -->
```text
The telegram from the capital read: "Hold the bridge at all costs. No reinforcements are coming."
```

**family** (1–2): "A married B (in YEAR). Their children were X, Y and Z."

<!-- fires: documentary/family -->
```text
Elias Varga married Anna Roth in 1852. Their children were Karl, Mina and Josef.
```

**revenue** (1–2): three or more amounts of **one measure** with their years, as a line from zero.

<!-- fires: documentary/revenue -->
```text
Revenue grew from $40 million in 2016 to $310 million in 2019 and $1.2 billion in 2022.
```

**stock** (1): "<Company> shares / stock / share price fell|rose N per cent (in a single day), from $A to $B".
The direction must match the prices.

<!-- fires: documentary/stock -->
```text
On 9 May 2023, Orbit Foods shares fell 38 per cent in a single day, from $64 to $39.70.
```

**funding** (1–2): two or more funding rounds with amounts.

<!-- fires: documentary/funding -->
```text
Orbit Foods raised $2 million in a seed round in 2012, $15 million in a Series A in 2014 and $120 million in a Series C in 2017.
```

**deal** (1): one company buying another for a price.

<!-- fires: documentary/deal -->
```text
In 2024, Orbit Foods was acquired by Halvorsen Group for $2.3 billion.
```

**concept** (1): a term the narration defines, in the **first words of the sentence**:
"<Term> is the / a / an <definition>". The term is 1–4 words starting with a capital letter, and the
definition must turn on a definition word within its first four words (tendency, process, condition, feeling,
state, ability…; the full list is in §11.4, and words such as *program* or *measure* are not on it). The second form: "This … is known as / called <term>."
(no commas before "is known as").

<!-- fires: documentary/concept -->
```text
Cognitive dissonance is the discomfort we feel when our actions contradict our beliefs.
```

<!-- fires: documentary/concept -->
```text
This pattern of leaving home and coming back changed is known as the hero's journey.
```

**study** (1–2): a study, experiment, survey or trial with its **year, institution, researcher, participants,
duration and finding** ("found that…").

<!-- fires: documentary/study -->
```text
In a 1974 study at Halden University, Mara Quill followed 240 volunteers for six months and found that most of them rewrote their memories to match their choices.
```

**ring** (1): one share of people, "N per cent of <people>" or "N in M <people>" (people words in §11.2).

<!-- fires: documentary/ring -->
```text
By the end, 68 per cent of the volunteers defended a decision they had once called wrong.
```

**brain** (1): a named brain region (§11.5) described in the same sentence, lit on a diagram.

<!-- fires: documentary/brain -->
```text
The amygdala, the brain's alarm system, reacted before the volunteers were even aware of the choice.
```

**verse** (1–2): a scripture reference (Book chapter:verse) with the words quoted.

<!-- fires: documentary/verse -->
```text
The verse he carried everywhere was John 3:16: "For God so loved the world, that he gave his only begotten Son."
```

**sacred** (1): a **named** house of worship or holy site (Church, Monastery, Mosque, Temple, Shrine…) with when
it was built and where.

<!-- fires: documentary/sacred -->
```text
The Monastery of Saint Aurel, built in 1126 on a cliff above the Varna valley, became his home.
```

**ages** (1): three or more things dated in centuries, AD/BC or years **in one sentence**, which must include a
century or AD/BC, with one date per comma-separated clause (use the serial comma).

<!-- fires: documentary/ages -->
```text
The first chapel there was raised around 400 AD, the monastery walls in the 12th century, and the great library in 1650.
```

---

## 6. The sports edit layer (football, boxing, wrestling)

Sports projects use the Edit page workflow (editing guide, fetching, renaming, cropping, auto-fit). On top of
the collection graphics, the **sports semantic layer** (`cinegfx/sports/semantics.py`) reads the narration's
rhythm and places editorial text elements. They never overlap. Write these shapes on purpose:

| Element | Write | Effect |
|---|---|---|
| **name** | A paragraph that opens with the name alone, as a sentence: "Dario Velez." | Big name reveal. |
| **headline** | A short sentence (≤9 words) ending "was a / became the …", then a sentence with a question or ≥2 numbers. | Headline slam. |
| **numbered** | "One." point. "Two." point. "Three." point. | Numbered list beats. |
| **minimal** | "But first…", "we need to go back", "let's go back", "rewind", "years earlier". | Minimal flashback marker. |
| **label** | A month and year (or "the sixth of April 2010") plus a venue "at Harbour Park" or an event "won the …". | Date/venue label. |
| **quote** | "X said it best." followed by the quote. | Quote card. |
| **impact** | Very short sentences (≤3 words): "Four goals. One night." | Impact words. |
| **cumulative** | Two or more "number + noun" pairs in one sentence. | Stacking stat. |

<!-- fires: sports/name -->
```text
Dario Velez.

He was born in a fishing town that had never produced a professional footballer.
```

<!-- fires: sports/headline -->
```text
In his first season, Velez was a revelation. He scored 31 goals in 38 games.
```

<!-- fires: sports/numbered -->
```text
There were three reasons it worked. One. The press. Two. The pace on the break. Three. Velez himself.
```

<!-- fires: sports/minimal -->
```text
But first, we need to go back to the summer of 2006, when nobody knew his name.
```

<!-- fires: sports/label -->
```text
On the sixth of April 2010, at Harbour Park, Kingsport played the biggest game in its history.
```

<!-- fires: sports/cumulative -->
```text
That season he scored 31 goals, made 14 assists and won 3 trophies.
```

<!-- fires: sports/impact -->
```text
Four goals. One night.
```

**Edit styles** (`cinegfx/sports/planner.py`): *Automatic* (chosen from the story), *Emotional cinematic* (held
close-ups, slow motion on big moments, warm grade, nostalgic → triumphant music), *Investigative* (cool
desaturated picture, steady cutting, tension), *Historical retrospective* (longer shots, archive grade,
dissolves between chapters), *High energy* and *Analytical*. Automatic picks analytical for stats-heavy
narration, historical when the story steps back in time, otherwise emotional. **So the script chooses the
style**: lean on numbers for analytical, on "years earlier" and dated eras for historical, on people and
feeling for emotional.

---

## 7. Niche playbooks: the ten app niches

Each playbook: structure, narration voice, the graphics to plan, the facts your research must supply,
visual direction and the pitfalls. Runtime arithmetic for all: **narration words ÷ 145 + clip seconds =
minutes**.

### 7.1 True crime

**Structure (25–35 min):** HOOK (a striking moment, not a summary, 60–90 s) → content warning → subscribe line →
CHAPTER 1 the person (who the victim was; quiet, no effects) → CHAPTER 2 the day (timeline) → CHAPTER 3 the search
and investigation (findings, digital, distance) → CHAPTER 4 the suspect (dossier, money, messages) →
CHAPTER 5 the turning point (question → arrest) → CHAPTER 6 court (legal, transcript, audio breaks) →
CHAPTER 7 where things stand / memorial. A re-hook every 3–4 minutes ("But one detail didn't fit.").

**Voice:** calm, clear, respectful. Short declarative sentences. No speculation stated as fact; attribute
everything ("police said").

**Plan these graphics:** timeline (Ch 2), findings + digital (Ch 3), dossier + money or messages (Ch 4),
turning (Ch 4→5), legal + transcript (Ch 6), contradiction where family and police disagree.

**Research must supply:** full dates and exact clock times; each investigator's name and rank; the exact
status of each lead (ruled out, cleared, person of interest); charges word for word; court name, judge, outcome;
ages, relationships and occupations; amounts with dates; verbatim 911 / text / testimony quotes with times.

**Visuals:** noir look; `BASE-V` portraits and family photos, `BASE-S` custody/court, `BASE-C` location/police.
Real voices via audio breaks: family statements, the judge, the sentencing. Victim chapters stay free of
graphics stingers; the engine protects them.

**Pitfalls:** never name a suspect as guilty before a verdict; never write invented dialogue; never put
suspect footage under a victim line.

### 7.2 Football

**Structure (20–30 min):** HOOK (the defining match moment) → subscribe → CHAPTER 1 origins (the name reveal,
"years earlier") → CHAPTER 2 the breakthrough (stats, headline) → CHAPTER 3 the move (transfer, road) →
CHAPTER 4 the system (tactics, lineup) → CHAPTER 5 the fall (risefall: injury, sacking) → CHAPTER 6 the night
(score, bracket, impact lines) → CHAPTER 7 legacy (trophies, compare).

**Voice:** warm, engaged; lift for the big moments, never shout. Mix long story sentences with impact
fragments ("Four goals. One night.").

**Plan:** stats, score, bracket, tactics, lineup, risefall, transfer, trophies, road, compare, plus the
sports layer (name, headline, numbered, minimal, label, quote, impact, cumulative).

**Research must supply:** exact goal minutes, scores, dates, grounds and competitions; fees with currency;
formations; full line-ups by position; career totals (goals, games, assists, trophies by kind).

**Visuals:** punchy look; match footage fetched and cropped through the Edit page; close-ups for emotion,
wides for tactics. Pick the edit style through the script's tone (§6).

### 7.3 Boxing (and MMA)

**Structure:** HOOK (the punch / the stoppage) → subscribe → origins → the climb (record) → the title (journey) →
the rival (tape, weigh-in) → fight night (result, punches, scorecard) → the rematch → legacy (record, counter).

**Voice:** strong, focused, punchy, steady pace. Read numbers slowly.

**Plan:** tape, weighin, result, punches, scorecard, journey, record, counter.

**Research must supply:** records (W-L-D, KOs), heights, reaches, weigh-in weights, judges' names and cards,
stoppage round and time, punch stats (landed of thrown), title names and dates.

### 7.4 Wrestling

**Structure:** HOOK (the title moment or the betrayal) → subscribe → the debut → the rise (reign) → the feud
(feud, matchcard) → the turn (legacy) → the comeback → legacy (counter).

**Voice:** big, confident storyteller; dramatic, but every fact clear. Treat storylines as storylines
("in the storyline, Mercer…") and real events as real.

**Plan:** reign, feud, matchcard, legacy, counter, journey; sports layer label/impact lines for entrances.

**Research must supply:** event names, match results and stipulations, reign lengths in days, title counts.

### 7.5 Entertainment (music, film, celebrity)

**Structure:** HOOK (the peak or the scandal) → subscribe → beginnings → breakthrough (releases, chart) →
domination (impact, awards, boxoffice) → controversy (post, career fall) → return → legacy.

**Voice:** smooth and engaging; light where the story is light, serious for the hard parts.

**Plan:** career, impact, releases, chart, awards, post, boxoffice.

**Research must supply:** release titles and years; chart positions (debut, climb, peak); certified sales,
streams, views; nominations and wins; quoted posts with dates (verbatim, from the actual post); film budgets
and grosses.

**Visuals:** warm look, glossy music; the post card has no platform logo by design.

### 7.6 History

**Structure (25–40 min):** HOOK (in-scene, dated: "On 14 March 1848…") → subscribe → CHAPTER 1 the world before
(era) → CHAPTER 2 the people (family, concept for an idea of the age) → CHAPTER 3 the crisis (timeline,
document) → CHAPTER 4 the journey or campaign (route, figures) → CHAPTER 5 the turning point → CHAPTER 6 the
aftermath (figures, arc) → CHAPTER 7 legacy (ages).

**Voice:** authoritative, unhurried. Present scenes in the past tense with sensory detail drawn from sources.
Say where historians disagree.

**Plan:** **open every chapter with a full date, season, decade or century** to get an era stamp; timeline,
route, document, family, figures, arc, ages.

**Research must supply:** precise dates; place names in order of travel; distances or days; letters, telegrams
and orders quoted from the sources; marriages and children; casualty or population figures with their counted
nouns.

**Visuals:** archive / sepia looks; dissolves; projector and paper sounds are in the pack.

### 7.7 Business

**Structure:** HOOK (the collapse or the deal) → subscribe → the founder → the idea (concept) → the money
(funding) → the growth (revenue, figures) → the peak (stock, deal) → the fall (arc) → the lesson.

**Voice:** clear and confident. Say the numbers slowly and give each one a unit.

**Plan:** funding, revenue, figures, stock, deal, arc, concept.

**Research must supply:** funding rounds with amounts and years; revenue or profit series of one measure;
headcount, stores, customers, countries; share moves with dates and from/to prices; acquisition prices.

### 7.8 Psychology

**Structure:** HOOK (an everyday moment the viewer recognises) → subscribe → the question → the concept → the
study → the numbers (ring) → the brain → real cases → what to do with it.

**Voice:** calm, thoughtful, intimate, unhurried. Second person is fine for reflection ("You've felt this.").

**Plan:** concept (define every key term in a single opening sentence), study, ring, brain.

**Research must supply:** the study's year, institution, researcher, number of participants, duration and
finding; percentages "of participants / of adults…"; the brain region and what it does.

**Visuals:** cold look, soft pads. No medical claims beyond what the studies found.

### 7.9 Faith

**Structure:** HOOK (a place or a moment of prayer) → subscribe → the setting (sacred site, era) → the person
→ the scripture (verse) → the community (figures) → the history (ages) → reflection.

**Voice:** warm, respectful, reflective. Respect each tradition's own terms.

**Plan:** verse, sacred, ages, era, figures (churches, believers, pilgrims), document (letters, decrees).

**Research must supply:** exact scripture references and wording from a named translation; the site's full
name, build date and setting; dated layers of history with centuries.

### 7.10 General (any documentary)

Uses the documentary collection with a neutral kit. Pick the closest extended niche below and follow it.

---

## 8. Extended niches: every other kind of channel

Choose the **app niche** in the left column when creating the project (it decides look, sound and kit); the
documentary graphics work in all of them.

| Channel niche | App niche | Strongest graphics |
|---|---|---|
| Education / explainers | General (or Psychology for the mind) | concept, timeline, figures, ring, study |
| Science | General | concept, study, ring, timeline, figures |
| Space | General | timeline (launch dates), route, figures |
| Technology | Business | concept, funding, deal, arc, figures |
| Finance / investing | Business | stock, revenue, funding, deal, ring |
| Crypto / markets | Business | stock (with "shares"), revenue; see §10 |
| Marketing / brand stories | Business | figures, ring, arc, revenue |
| Start-ups / founders | Business | funding, arc, deal, figures |
| News / current affairs | General | document, figures, ring, timeline |
| Politics / elections | General | document, ring, timeline, figures |
| Geopolitics / geography | History or General | route, figures, timeline, era |
| Military history | History | era, route, document, figures, timeline |
| Biography | History, Entertainment or General | family, arc / career, timeline, document |
| Storytelling / narrative non-fiction | General | era, document, family, timeline |
| Mythology / folklore | History or Faith | concept ("known as"), ages, family |
| Architecture / cities | History | ages, era, figures, sacred (for religious buildings) |
| Food / culture | General | route (trade routes), figures, ages |
| Travel | General | route, era, sacred, figures |
| Nature / wildlife | General | route, figures, ring, study |
| Health / medicine | Psychology or General | concept, study, ring, brain |
| Lifestyle / self-improvement | Psychology | ring, study, concept |
| Motivation | Psychology or General | study, arc, ring |
| Music history | Entertainment | releases, chart, impact, awards, career |
| Film / TV analysis | Entertainment | boxoffice, awards, releases, career |
| Gaming / esports | Entertainment | releases, impact, career |
| Mysteries / unexplained | True crime | findings, timeline, document-style quotes |
| Scams / fraud / white-collar | True crime | money, legal, timeline, messages |
| MMA | Boxing | result, record, tape, scorecard |
| Other team sports | General | figures (with listed nouns), timeline, arc |

### 8.1 Education and science

Open each concept with a definition sentence. Then evidence (study, ring), then the history of the idea
(timeline with full dates).

<!-- fires: documentary/concept -->
```text
Photosynthesis is the process by which plants turn sunlight, water and carbon dioxide into sugar.
```

<!-- fires: documentary/concept -->
```text
Entropy is the tendency of energy in a closed system to spread out over time.
```

<!-- fires: documentary/study -->
```text
In a 2019 study at the Corrin Institute, Dr. Hal Okoro followed 1,200 patients for two years and found that those who walked daily recovered faster.
```

<!-- fires: documentary/timeline -->
```text
On October 4, 1957, Sputnik 1 reached orbit. On April 12, 1961, Yuri Gagarin became the first person in space. On July 20, 1969, Apollo 11 landed on the Moon.
```

Pitfall: "A neural network is a program that…" does not fire, because "program" is not a definition word. Write
"Machine learning is the process by which…".

### 8.2 Space

<!-- fires: documentary/route -->
```text
The Aster probe flew from Earth to Mars, then to Ceres, and on to Vesta. The journey took six years.
```

<!-- fires: documentary/timeline -->
```text
On July 4, 2031, the Aster probe launched from Kourou. On March 2, 2032, it passed Mars. On August 19, 2034, it reached Ceres.
```

### 8.3 Technology and start-ups

<!-- fires: documentary/concept -->
```text
Machine learning is the process by which a program learns patterns from examples instead of following written rules.
```

<!-- fires: documentary/funding -->
```text
Lumio raised $3 million in a seed round in 2015, $28 million in a Series A in 2017 and $90 million in a Series B in 2019.
```

<!-- fires: documentary/deal -->
```text
In 2021, Lumio was acquired by Vantor Systems for $640 million.
```

<!-- fires: documentary/arc -->
```text
In 2012, Pell Labs launched its first app and soared to the top of the store. In 2016, a data scandal hit and the company collapsed. In 2019, its founders rebuilt the company under a new name.
```

### 8.4 Finance, investing and crypto

<!-- fires: documentary/stock -->
```text
On 12 October 2022, Lumio shares rose 24 per cent in a single day, from $18 to $22.30.
```

<!-- fires: documentary/revenue -->
```text
Profits grew from $12 million in 2018 to $55 million in 2020 and $140 million in 2023.
```

For a token or coin, the stock card only fires on the words *shares / stock / share price / stock price*. If
the asset truly has shares, say so; otherwise state the move plainly and accept that no stock card is drawn.
Never call a coin a share to force the graphic.

<!-- fires: documentary/stock -->
```text
On 12 May 2022, Lumen shares fell 62 per cent in a single day, from $1.04 to $0.39.
```

### 8.5 Marketing and brand stories

<!-- fires: documentary/figures -->
```text
Within a year, the campaign reached 2 million customers in 14 countries and filled 300 stores.
```

<!-- fires: documentary/ring -->
```text
A week later, only 12 per cent of people could remember the brand.
```

"12 per cent of shoppers" does **not** fire: *shoppers* is not in the people list (§11.2), and neither is
*customers*. Words such as *people*, *adults*, *users*, *voters*, *employees* and *parents* are on it.

### 8.6 News, current affairs and politics

<!-- fires: documentary/document -->
```text
The statement from the ministry read: "The bridge will stay closed until engineers declare it safe."
```

<!-- fires: documentary/document -->
```text
The resignation letter read: "I can no longer serve a government that ignores its own laws."
```

<!-- fires: documentary/figures -->
```text
The storm left 40,000 residents without power in 3 cities and closed 120 schools.
```

<!-- fires: documentary/ring -->
```text
By election day, 41 per cent of voters said they trusted no party at all.
```

Attribute every claim; quote statements verbatim; date every development.

### 8.7 Geopolitics, trade, food and travel

<!-- fires: documentary/route -->
```text
The pipeline carried gas from Baku to Tbilisi, then to Erzurum, and on to the port of Ceyhan. It runs 1,768 kilometres.
```

<!-- fires: documentary/route -->
```text
The spice traders sailed from Calicut to Aden, then to Alexandria, and on to Venice.
```

<!-- fires: documentary/route -->
```text
Pilgrims walked from Lerin to Castell, then to Moura, and on to the coast at Sanvi. The road is 480 kilometres long.
```

### 8.8 Nature and wildlife

Write migrations in the **past tense** ("moved", not "moves"): the route detector reads past-tense verbs.

<!-- fires: documentary/route -->
```text
Every spring, the herd moved from Amboseli to Tsavo, then to Galana, and on to Malindi.
```

### 8.9 Military history

<!-- fires: documentary/figures -->
```text
By the spring of 1916, the regiment had lost 3,000 soldiers, buried 900 men and fought in 2 countries.
```

Also: era stamps for every chapter, routes for campaigns, documents for orders and telegrams.

### 8.10 Biography and storytelling

<!-- fires: documentary/family -->
```text
Tomas Hale married Ruth Okafor in 1961. Their children were Daniel, Esther and Paul.
```

<!-- fires: documentary/arc -->
```text
In 1975, Tomas Hale founded a small printing shop that became the largest publisher in the region. In 1989, a fire destroyed the presses and the business collapsed. In 1994, Hale rebuilt the company and returned to profit.
```

<!-- fires: documentary/era -->
```text
In the winter of 1952, the fishing village of Skarvik was cut off by ice for 40 days.

Nobody in the village had seen a winter like it. The boats stayed on the shore.
```

<!-- fires: documentary/era -->
```text
In the summer of 1976, the town of Brennholt ran out of water.

The wells were dry by July. The council met every night.
```

### 8.11 Mythology, architecture and religion-adjacent history

<!-- fires: documentary/ages -->
```text
The first wall around the city was built around 300 BC, the cathedral in the 13th century, and the railway station in 1890.
```

<!-- fires: documentary/sacred -->
```text
The Church of Saint Brannoc, built in 1210 on a hill above the river Tam, still holds services every Sunday.
```

### 8.12 Health, lifestyle and motivation

<!-- fires: documentary/concept -->
```text
Insulin resistance is a condition in which the body's cells stop responding to insulin.
```

<!-- fires: documentary/brain -->
```text
The hippocampus, the brain's memory centre, shrank in the volunteers who slept the least.
```

<!-- fires: documentary/ring -->
```text
In the trial, 1 in 3 patients slept less than six hours a night.
```

<!-- fires: documentary/ring -->
```text
In the survey, 7 in 10 adults said they checked their phone within ten minutes of waking.
```

<!-- fires: documentary/study -->
```text
In a 2017 trial at Northgate Hospital, Dr. Lisa Moyo followed 600 patients for two years and found that a daily walk cut hospital visits by a third.
```

<!-- fires: documentary/study -->
```text
In a 2008 experiment at Halden University, researchers asked 300 students to write down one goal and found that those who wrote it daily were twice as likely to finish it.
```

Motivation scripts often lean on anecdotes; ground each claim in a named study or a dated event instead, or
the engine has nothing to draw (and the viewer nothing to trust).

### 8.13 Music, film and gaming

<!-- fires: entertainment/chart -->
```text
Their single "Low Tide" debuted at number 52 on the Hot 100, climbed to number 9 and peaked at number one.
```

<!-- fires: entertainment/boxoffice -->
```text
Night Harbor cost $40 million to make. It opened to $65 million in its first weekend and grossed $520 million worldwide.
```

<!-- fires: entertainment/awards -->
```text
Across her career, Ada Quinn received 9 Academy Award nominations and won 3 of them.
```

<!-- fires: entertainment/releases -->
```text
Corvid Games released "Ember Road" in 2011, "Hollow Tide" in 2015 and "Starfall" in 2020.
```

<!-- fires: entertainment/impact -->
```text
Starfall sold more than 9 million copies, drew 80 million streams and won 4 awards in its first year.
```

### 8.14 Mysteries, scams and fraud

<!-- fires: truecrime/findings -->
```text
Sheriff Paul Dunne said hypothermia and a fall were among the possibilities. He said investigators had ruled out foul play. He added that the hikers' tent was being examined.
```

<!-- fires: truecrime/money -->
```text
In March 2021, Victor Hale took out a $2 million loan in his mother's name. A week later, $480,000 was transferred from the company account to an account in his name.
```

<!-- fires: truecrime/legal -->
```text
Victor Hale was charged with wire fraud and money laundering. On May 9, 2022, he appeared in Halden County Court, where Judge Mara Lin ordered him held without bail.
```

For unexplained cases, present theories as attributed possibilities, never as findings.

### 8.15 MMA

<!-- fires: combat/result -->
```text
In the rematch, Rafa Moreno knocked out Jon Kessler at 3:41 of the second round.
```

<!-- fires: combat/record -->
```text
Rafa Moreno retired in 2024 with a record of 28 wins, 4 losses and 1 draw, with 17 knockouts.
```

### 8.16 Other sports (basketball, cricket, tennis, athletics…)

There is no dedicated collection for these sports. Use the General niche and the documentary graphics:
timelines, arcs, eras, and figures **with nouns from §11.1** (countries, students, schools, people…). Sport
words like *points, rebounds, wickets, aces* are not counted by the figures card. Never re-label them to force a
graphic.

<!-- fires: documentary/figures -->
```text
Over his career, Marcus Dell played in 3 countries, coached 2,000 students and built 12 schools.
```

---

## 9. Prompt techniques for AI script writers

The repository's own workflow prompts (`prompts/script_prompt_a.md`, `script_prompt_b.md`,
`script_prompt_c.md`, `guide_writer.md`) handle research, fact ledgers, gates and the editing guide. Add the
block below to any script-writing prompt to make the output engine-ready.

### 9.1 The engine block (paste into the prompt)

```
ENGINE RULES (CASEFILE Studio)
- Output only narration paragraphs under "## HOOK" and "## CHAPTER N — Title" headings. No stage
  directions in the narration; put visual ideas in a separate VISUAL NOTES list.
- Every fact comes from the research ledger. Never invent names, numbers, dates, quotes or events.
- Introduce people as "Role Full Name" (Detective Ana Ruiz, Coach Marta Lind), then surname.
- Dates: "On Month D, YYYY," at the start of the sentence. Clock times: "At H:MM a.m./p.m.," one per sentence.
- Numbers: digits + the thing counted ("18,000 people", "$40 million in revenue", "68 per cent of adults").
- Quotes: name the speaker or document first, then a colon and the verbatim words in quotation marks.
- Each chapter must contain two GRAPHIC BEATS of different kinds from this list for the niche: <list>.
  A graphic beat is 1–3 consecutive sentences in one paragraph, written in the trigger shape.
- Open history chapters on a full date, a season ("In the winter of 1941"), a decade or a century.
- Paragraphs of 25–65 words. About 145 words per minute. Target <N> words.
- Hook → (content warning) → one subscribe line → story. A re-hook every 3–4 minutes.
- After the script, list each GRAPHIC BEAT: chapter, kind, the exact sentence(s), and the ledger IDs.
```

**With the Casefile workflow prompts (v0.4.88).** Give the script chat only this block and the
true-crime line of 9.2, not the whole guide. Where the two disagree, the workflow prompt wins:

- The word target is Prompt B's chapter budget: no more than 5% over, under is fine, never pad. Leave
  `<N>` out of the block.
- `[RC]` slots and their placeholders stay exactly as Prompt B asks; they are not narration words.
- The VISUAL NOTES and GRAPHIC BEAT lists go after the audit footer. They are not part of the script
  for the editor, which holds the narration only under `## HOOK` and `## CHAPTER N` headings.

### 9.2 Per-niche lists for `<list>`

* True crime: timeline, findings, contradiction, legal, digital, turning, dossier, transcript, messages,
  distance, money.
* Football: stats, bracket, tactics, risefall, score, compare, transfer, trophies, lineup, road + sports layer.
* Boxing / MMA / wrestling: tape, journey, legacy, scorecard, record, weighin, result, punches, reign,
  matchcard, feud, counter + sports layer.
* Entertainment: career, impact, releases, chart, awards, post, boxoffice.
* Documentary niches: timeline, figures, arc, era, route, document, family, revenue, stock, funding, deal,
  concept, study, ring, brain, verse, sacred, ages.

### 9.3 The self-check prompt

After drafting, ask the model:

```
For each chapter, list the graphic beats. For each one, quote the sentence(s) and confirm:
(1) the trigger shape from section 5 of SCRIPT-WRITING-GUIDE.md is met word for word;
(2) every number has a counted noun from the allowed list; (3) every date is full;
(4) every quote is verbatim from the ledger with its source ID; (5) two beats in a chapter are different kinds
and at least two sentences apart. Fix failures without adding facts that are not in the ledger.
```

You can also test a draft yourself: paste it into a project, attach the narration and open the Motion
graphics panel. Each placed graphic shows a "Why here" note, and proposals list their reasons (for example
"4 figures" or "a route through 4 places").

### 9.4 Techniques that unlock more of the engine

* **Rhythm for the sports layer:** alternate long narrative sentences with 2–3 word impact fragments at peaks.
* **Name-reveal paragraphs:** start a section with the name alone ("Dario Velez.") to get the reveal.
* **The question beat:** end a chapter on a real open question, then answer it with a dated event; true crime
  turns it into a turning-point graphic, and every niche gets a re-hook.
* **One measure per series:** revenue lines need one measure (revenue *or* profit) across three years.
* **Same measures for comparisons:** compare cards need both players to have the same stats in the same order.
* **Quotes that land:** keep quoted words to 6–40 words; long quotes are cut to fit and lose impact.
* **Chapter openers:** the first sentence of a chapter sets the era stamp, the chapter card's mood and often
  the first footage card. Make it concrete: a date, a place, a person.
* **Spread kinds across the video:** repeats are scored down; a script with ten different kinds looks richer
  than one with ten timelines.
* **Leave quiet space:** victim and grief passages, and reflective endings, work best with no graphic beat.

---

## 10. What the engine does not do

Be honest with clients and collaborators about these limits:

* **No invented imagery.** No generated photos, no stock footage, no AI faces. Photos come from your uploads;
  footage from your sources.
* **No real maps or logos.** Routes are diagrams of the places you name; posts have no platform logos; clubs
  have no crests unless you upload them.
* **Not every fact shape is read.** Examples that do **not** fire:
  * a year alone at the start of a chapter ("In 1848,") gives no era stamp;
  * years alone ("In 1931… In 1933… In 1936…") give no timeline;
  * hedged clock times ("around 9:30") are ignored;
  * numbers without a listed counted noun ("40 million passengers", "1,200 trains", "30 points") are not
    counted by the figures card;
  * "per cent of shoppers / of customers" makes no ring (use a word from §11.2);
  * present-tense journeys ("the herd moves from…") make no route;
  * coin or token prices make no stock card unless you write "shares/stock" (only when true);
  * a definition whose key word is not a definition word ("X is a program that…") makes no concept card;
  * "known as" definitions with commas before "is known as";
  * a post with only a pronoun ("she posted") and no name;
  * two dated items inside one clause of an *ages* list.
* **No sentiment reading.** The engine doesn't judge whether a moment is sad or exciting; it reads the
  structure. Mood comes from the niche, the music direction and your words.
* **Selection limits.** At most two graphics per chapter; extra beats are not drawn (they still help the
  story and the sports layer).
* **Sports layer only for football, boxing and wrestling niches.**
* **No rewriting.** The editor never changes your locked script; a lead-in for an audio break must be added by
  you.

---

## 11. Appendix: word lists the detectors use

Lists are copied from the code at the time of writing; the source of truth is the module named.

### 11.1 Counted nouns for *figures* (`cinegfx/collections/documentary.py`)

People: people, employees, staff, workers, members, followers, believers, worshippers, pilgrims, participants,
volunteers, subjects, patients, students, soldiers, troops, men, women, children, citizens, residents,
customers, users, subscribers, visitors, viewers, refugees, lives, deaths, victims, casualties.

Things: stores, shops, branches, offices, factories, countries, cities, languages, churches, mosques, temples,
congregations, schools, hospitals, products, phones, cars, vehicles, devices, units, barrels, tonnes, tons,
companies, startups, acquisitions, studies, experiments, trials, books, translations, copies, years,
centuries, days, miles, kilometres.

Also counted: money with a currency sign ("$40 million", "£2 billion in revenue") and per cent ("40 per cent
of the market"). Entertainment success nouns (copies, records, albums, streams, views, awards, nominations,
weeks at number one, fans, tickets, concerts, countries) count too.

### 11.2 People words for *ring* (`doc_psychology.py`)

participants, people, adults, children, kids, patients, respondents, subjects, students, volunteers, women,
men, teenagers, teens, parents, users, voters, employees, workers, Americans, Britons, Europeans, survivors,
veterans, smokers, twins, infants, babies, mothers, fathers, couples, soldiers, doctors, nurses, prisoners,
inmates, those surveyed, those asked, those tested, those studied.

### 11.3 Rise and fall verbs for *arc*, *career* and *risefall* (`_kit.py`)

Rise: signed, joined, made his/her debut, broke through, scored, won, lifted, named, captained, became,
promoted, returned, came back, recovered, rebuilt, set a record, crowned, starred, released, launched, topped,
landed, rose, soared, founded, went public, expanded, reclaimed, regained.

Fall: suffered … injury, injured, tore, relegated, sacked, fired, dropped, benched, banned, suspended, lost his
place / job / title / everything, missed, declined, slumped, arrested, charged, jailed, scandal, struggled,
fell, collapsed, went bankrupt, filed for bankruptcy, sold its business / division, crashed, was cancelled,
entered rehab, divorced, faded, stepped down, resigned, was ousted, flopped.

### 11.4 Definition words for *concept* (`doc_psychology.py`)

Definition heads: tendency, phenomenon, discomfort, feeling, belief, state, process, condition, habit,
pattern, ability, capacity, idea, instinct, urge, need, fear, way, failure, inability, act, practice,
experience, sense, illusion, error, shortcut, reaction, response, drive, mechanism, strategy, disorder, stress,
anxiety, bias, loss, change, gap, reluctance, willingness.

Named-term heads (a longer term is accepted when it ends in one): effect, bias, dissonance, syndrome, disorder,
fallacy, heuristic, paradox, complex, conditioning, theory, hypothesis, principle, phenomenon, illusion,
and many named psychology terms.

### 11.5 Brain regions for *brain*

prefrontal cortex, frontal lobe(s), motor cortex, parietal lobe(s), occipital lobe, visual cortex, temporal
lobe(s), cerebellum, brainstem, amygdala, hippocampus, hypothalamus, thalamus, insula, anterior cingulate
cortex, cingulate cortex, Broca's area, Wernicke's area, nucleus accumbens, striatum, basal ganglia, corpus
callosum, orbitofrontal cortex, pituitary gland, pineal gland.

### 11.6 Documents, movement verbs and sacred sites (`doc_history.py`, `doc_faith.py`)

Documents: telegram, letter, diary, journal, memo, order, decree, treaty, note, cable, dispatch, report, will,
proclamation, edict, manifesto, ledger, logbook, notice, petition, charter, confession, statement, warrant.

Movement verbs (route): led, marched, sailed, travelled, walked, rode, fled, moved, journeyed, drove, flew,
crossed, retreated, advanced, pushed, carried, took.

Sacred sites: Monastery, Abbey, Cathedral, Church, Chapel, Basilica, Mosque, Temple, Shrine, Synagogue, Priory,
Convent, Sanctuary, Mission, Tabernacle, Minster, Oratory, Hermitage, Pagoda, Gurdwara, Mandir, Stupa, Cave,
Grotto, Well, Spring, Mount, Mountain.

### 11.7 Attribution verbs and roles (`cinegfx/story.py`)

Attribution: said, told, reported, described, announced, confirmed, denied, testified, alleged, and similar.
Roles read before a name include Detective, Sergeant, Captain, Lieutenant, Sheriff, Deputy, Chief, Police Chief,
Officer, Agent, Special Agent, Inspector, Medical Examiner, Coroner, District Attorney, Prosecutor, Judge,
Magistrate, Justice, Mayor, Governor, Senator, President, Coach, manager, promoter, referee and captain.
Researchers in studies are read from "Dr.", "Professor", "researcher", "psychologist" and "scientist".
