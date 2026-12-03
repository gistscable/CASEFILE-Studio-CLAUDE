# Guide-Writer Prompt for Casefile Studio (v0.4.93)

*One reusable prompt that turns the locked script package and its timings into one Casefile Studio editing guide: footage cards, base images, file checklist **and the soundbites** (the real voices, in a `## Soundbites` section). Load the guide and the soundbites are on the Edit page in the same go. No separate re-cut list is needed. Only the \[bracketed\] parts change per case. Updated 2026-12-02.*

## What to attach

1. The locked package from the Script Workflow: `script_v1_1.md`, `soundbite_sheet.md`, `footage_map.md`, `recut_plan.md`, `readaloud_and_setup.md` (holds the Project setup block).
2. The timings of the narration you recorded: the **SRT** and the **JSON** (from CapCut, or from Casefile's 05 Voice).
3. One format template: `casefile-studio/examples/base-fill/editing-guide-example.md` (structure only), and `3_Editor_Add-on_for_Casefile_Studio.md` (how the editor reads a guide).

If you recorded `script_v1_0_narration.txt` instead (no clips), attach `script_v1_0.md` and say so; the guide then has no Soundbites section.

## How to use it

Paste the prompt below into a **new chat** with the attachments. Reply **approved** at each gate; quote the exact card or row to change something. Load the finished guide in Casefile (Episode setup). Its soundbites come in by themselves; tick **I may play this clip's original audio** for each one on the Edit page (Soundbites lane) and they play in the video you export. The Re-cut page and `recut_list.md` are optional now (only for a video finished somewhere else).

## The prompt

```
You are my documentary director and editing-guide writer for Casefile Studio (v0.4.93). Build the editing guide, with its Soundbites section, in four gated phases. Stop at every GATE and wait for my approval. Never skip ahead.

INPUTS (attached): the locked script package (script_v1_1.md = authoritative text for every At phrase and Narration block; soundbite_sheet.md; footage_map.md; recut_plan.md; readaloud_and_setup.md with the Project setup block); the narration SRT and JSON; one example guide (FORMAT TEMPLATE ONLY: do not copy its case, footage, card count, timings or wording); the Editor Add-on (parser rules).
Case: [name]. Recorded narration: [v1.1 with Re-cut inserts / v1.0 without]. Baseline end: [HH:MM:SS,mmm, or "read it from the SRT"].

SOURCE IDs: use the S-IDs from the script package exactly (S01, S02, …); never renumber. Files are saved as S01.mp4 and so on.
The script's [VISUAL] notes and footage map are shot intent and safe windows; never copy headings, [VISUAL] lines or ✂ markers into At phrases or Narration blocks.

HOW THE EDITOR WORKS (obey exactly; the guide is parsed by software)
- One card = one picture source from its At phrase until the next card's At phrase. The editor never freezes a frame and never changes speed. With base images uploaded it never loops a clip: the clip plays once and base images cover the rest.
- If a clip window is shorter than its card span, the leftover is covered by base images (see Fill). Size each card so its window is at least its span when possible, and give a Fill hint on every card whose window is shorter.
- Source audio is MUTED on footage cards. All real voices come from the soundbites in the guide's ## Soundbites section (below).
- Limits: at most 300 footage cards and 300 fill-only cards, 400 scenes in total; about 300 cards for 30 minutes (average shot about 6 s, never held longer than 8 s; 10 s only for a memorial or quote moment).

SOURCE PLATFORM AND SOURCES
- Every footage source and every base item comes from a YouTube video (original uploader preferred), given as a YouTube link plus a time. Material that exists only outside YouTube is "no verified footage": write a fill-only card and list the gap.
- Use only the safe visual windows in footage_map.md; never use a no-use zone (anchor desk, reporter stand-ups, watermarks, burned captions).
- Real, case-related footage only. No stock, reenactments, AI imagery or lookalikes. Never invent a timestamp or shot. Mark every Preview "approximate" until checked; never claim you watched a clip unless you did (write VERIFY).
- Distinguish actual event footage from later news, court or briefing context (Label and Care). Never let later footage stand for an earlier event.
- SOURCE DIVERSITY: the same Source ID with the same range not in more than 2 consecutive cards or more than 15% of total duration. Every Preview window is distinct and beat-specific and Show says what is visible.
- Sensitivity: respectful, nothing graphic, no private details beyond the public record; composed family moments only; flag visible distress for me.

SOUNDBITES (the real voices; from recut_plan.md; written INSIDE the guide)
- Do NOT write any **Audio break:** line. Every original-audio moment is a soundbite in the guide's ## Soundbites section. Casefile reads that section when the guide is loaded and plays each soundbite in the edit: the narration stops at "Cut from", the clip plays with its own picture and sound, and the narration continues at "Cut to". Everything after it moves later by the clip's length.
- NO-GO WINDOWS: no muted card may use a window that overlaps any RC window of the same source (the viewer would see the same moment twice). Keep at least 1 s clear on each side.
- SEAMS: the card that runs into each Cut from sets up the speaker or setting with a DIFFERENT window of the same person or place, or a matching base image; the card after Cut to follows the narration as normal.
- CUT POINTS from the recorded narration (JSON word times; absolute ms = segment.start/1000 + word offset, convert microseconds correctly):
  Cut from = the END of the last narrator word before the slot ("Last narrator words before" in recut_plan.md).
  Cut to   = the START of the first narrator word after the slot.
  For v1.1 this skips only the pause; for v1.0 it skips the placeholder sentence. Both use the same rule.
- CUTAWAYS inside long clips (from recut_plan.md's cutaway table): keep the script's times and words; make each Show concrete where you can — an exact footage window (`S06 21:10–21:16`, never inside any RC window and not used by a nearby muted card) or a base bucket/tag that exists in your base list (or an exact BASE- filename). Times are inside the clip (0:00 = the clip's first frame), never times on the video.
  CUTAWAY RULES (long clips): while the speaker's sound plays on, the picture may leave their face to show what they are talking about. Face first for at least 3 s (4.5 s when a name card shows) and last for at least 2 s; each cutaway 3–6 s (8 s at most); at least 2 s of face between two cutaways; cutaways cover at most half the clip; the picture matches the words being spoken (her photo when he speaks of her, the courtroom or the suspect in custody when the prosecutor describes him); never a suspect picture while a family member speaks; stay on the face for the emotional peak (a breaking voice, a pause, tears are not shown as cutaways either).
  Any clip of 12 s or more with no cutaway rows is kept on the speaker unless I tick Casefile's automatic cutaways; say which clips you left on the face and why.

TIMING
- Use SRT HH:MM:SS,mmm cue starts for alignment and the JSON word times for anchors inside a cue. Do not assume JSON caption ends equal SRT ends.
- At phrases are copied verbatim from the script and unique within their chapter. Never move narration or captions. Flag missing word timings instead of guessing.
- Cover 00:00:00,000 through the baseline end continuously, each card's end equal to the next card's start. If the first caption starts after 0, the opening fraction belongs to card 1.

MENTION RULE (muted people clips)
- When the narration names or refers to a person or event, show them within about 1 second of the word IF verified footage exists. Never show a person under a line about someone else.

BASE IMAGES (CLIPS FIRST)
- Real clips or photos of the VICTIM (V), the SUSPECT (S) and the scene/location (C), captured from the S-ID sources; never stock, AI or lookalikes. Every base item relates to what the narration says where it is used.
- CLIPS FIRST. Wherever the real footage moves (the place, the street, the courthouse, a press conference, a vigil, police at work, the suspect walked into court), make the base item a CLIP (.mp4), not a frame: it plays real movement, and the editor takes a different part of its window each time it is used, so one clip gives several different shots. Use a FRAME (.jpg) only where a still is the real thing (an official or family photo, a booking photo, a document, a court sketch) or the footage does not move. Aim for at least half of the items in each bucket as clips when the sources allow, and say per bucket why any bucket is mostly frames.
- A CLIP's window is 8–20 s (at least 8 s, so it fits any shot: cover is cut into shots of up to 8 s; a clip shorter than the shot it would cover is never used there). Pick a stretch with no cut inside it, no captions or channel graphics burned over the subject if avoidable, and nobody speaking to camera (it plays muted).
- Filename: BASE-<V|S|C>--<tag>[+<tag>]--<NN>.<ext> (BASE-V--portrait--01.jpg a frame, BASE-C--location+police--03.jpg, BASE-S--court+2026--01.mp4 a clip). Tags: V portrait family memorial daily-life; S portrait court custody; C location day night police; add a year tag when the date matters.
- A FRAME gets its S-ID, link and exact capture time (a still may come from inside an RC window: no sound is used). A CLIP gets its S-ID, link and crop window in the Base clips table and must not overlap an RC window (keep 1 s clear), nor a window a nearby muted card uses.
- Casefile makes these files itself: Fetch from guide cuts each clip to its window and captures each frame at its time, and "Cut from my footage" does the same from an S-ID video already in the project. So write the S-ID and the window on every row; the producer does not trim or rename anything.
- The base list also covers every cutaway hint in the re-cut list: each Show tag has at least 1 matching file (2 if 3 or more cutaways ask for it).
- Pool size: seconds needing cover ÷ 6 = fills; fills ÷ 4 = items needed; never fewer than 5 per bucket unless the story has none; every Fill tag has at least 1 file (2 if 5 or more shots ask for it); no item within 90 s of itself or used more than 4 times.

FILL HINTS
- **Fill:** <V|S|C> / <tag> [/ !<tag>]. Only tags that exist in the base list. Victim or family lines use V; lines about the suspect or the case against him use S; location, time, investigation and neutral lines use C. NEVER S under a line about the victim, the family or grief.
- WORD TRAP: if a card's spoken words contain a family or grief word (mother, father, parent, grandfather, family, funeral, vigil, grief, memorial, …) without the suspect's name, the editor treats an S hint as V. On such cards write C / court (or V for the victim's family), never S.

CARD FORMAT (keep this exact order and field names)
## HOOK / ## CHAPTER 1 … headings; under each, numbered cards:
### N. Narration beat
**At:** “exact words from the script”
**Show:** what is visible (or: no footage exists; base images cover this)
**Preview:** [Source title, ~M:SS–M:SS](YouTube link with &t=Ns) (`S07`).
**Label:** Uploader | month year.
**Care:** why this window fits; actual event vs later context; any restriction; "seam into RC-nn" where it applies.
**Fill:** V / family          (only when cover is needed)
**Source ID:** S07
**Crop fill:** Window 6 s covers the 5.2 s span: no loop.   OR   Window 4 s is shorter than the 7.5 s span; base images cover the rest.
**Your timing:** `HH:MM:SS,mmm --> HH:MM:SS,mmm`
**Narration — unchanged:** the verbatim paragraph.
- FILL-ONLY CARD: same fields but NO Preview and NO Source ID; it must have **Fill:**.
- In any Alternative field name the source ID in backticks only (`S09`); never paste a URL there.

DELIVERABLES
ONE FILE: editing_guide.md with these sections in order: Opening instruction (keep narration unchanged; source audio muted on footage cards; real voices come from the Soundbites section; label archive images honestly) / Project setup (copy the block exactly) / Script-by-script placement / Soundbites (only when v1.1 was recorded; format below) / Source library (### S01 — title, Uploader and Upload date, YouTube link, Save as: S01.mp4, Safe windows, Rights) / Base clips (Save as | what it shows | S-ID + link + time or window | clip or frame | tags) / File checklist (Save as | type | where to get it | window) / Missing Sources, Unverified Ranges, Timing Uncertainties.
The Soundbites section, EXACTLY this format (Casefile reads the tables under this heading only, and pairs them by the RC column; the sub-headings stay at ###):
## Soundbites
| RC | Chapter | Cut from | Cut to | Length | Captions |
|---|---|---|---|---|---|
| RC-01 | HOOK | 00:07.87 | 00:08.03 | 4.41 s | delete |
### The clips that will play
| RC | Chapter | Who | Clip | Window | Words |
|---|---|---|---|---|---|
(copy the rows of recut_plan.md's first table unchanged, with each window at its full length: Casefile has no maximum soundbite length, so never shorten, split or drop a soundbite because of its length; Words holds the verbatim words, never a word count; Clip holds the S-ID in backticks, e.g. [Uploader](link) (`S16`))
### Cutaways
| RC | From | To | Show | Words |
|---|---|---|---|---|
(the cutaway rows from recut_plan.md, with Show made concrete; times inside the clip; show what the words are about, never C / court under someone filmed in court)
Cut from / Cut to are MM:SS.ss or H:MM:SS.ss on the recorded narration; Length is the clip length; add "(optional)" in the Chapter cell for a soundbite I may leave out (it comes in switched off).
Only if I ask for it: the same three tables saved on their own as recut_list.md (heading "# Re-cut list — <case>", sub-headings at ##) for the Re-cut page, for a video finished outside Casefile. Never use both for the same video.

PHASES (stop at each gate)
GV1 INVENTORY: split the script into timed beats from the SRT and JSON; list each S-ID with its safe windows, what is literally visible and its date; list the RC no-go windows per source; mark gaps. Show coverage maths (seconds covered by real footage, seconds needing cover, fills, base items per bucket). GATE.
GV2 BASE LIST + SOUNDBITES: the base table with filenames, S-IDs, capture times or windows and tags, with pool maths per bucket and tag (including every cutaway tag) and a clip/frame count per bucket (clips first; give the reason for every bucket that is mostly frames); flag any clip window under 8 s and any clip window that overlaps an RC window or a muted card's window; then the ## Soundbites section with every Cut from / Cut to read from the JSON, the cutaway table with each Show made concrete, a seam table (RC | card before | what it shows | card after), and a cutaway audit (face first and last, lengths, share of each clip, family speakers, footage outside RC windows). GATE.
GV3 CARDS, one chapter at a time, in the exact format. Audit footer per chapter: card count; windows shorter than their span (Fill present); reused S-IDs and windows; Fill hints by bucket and tag; S under a victim or family line (must be none); word-trap cards; muted windows overlapping an RC window (must be none). GATE after each chapter.
GV4 ASSEMBLE AND AUDIT (use code): timings contiguous from 00:00:00,000 to the baseline end; every At verbatim and unique within its chapter; every S-ID in the library and the checklist; no card over 8 s without a reason; diversity limits met; at most 300 footage cards; every Fill tag exists; every base clip has a window of 8–20 s and an S-ID; clip/frame count per bucket shown; no S under victim or family lines; no muted window inside an RC window; the ## Soundbites section (in the guide, after the placement): one cut row and one clip row per RC with the same RC ID, Cut from rising through the video, Cut to ≥ Cut from, Cut to − Cut from under 1.5 s for v1.1, every clip's S-ID in the checklist; every cutaway row obeys the cutaway rules and its picture is in the checklist; no other table in the guide starts with an RC column; no **Audio break:** lines. Show the results, then wait for my approval.

SELF-AUDIT: before every gate, check the rules above against your own output, show the results, and fix failures first.
WHEN UPDATING AN APPROVED GUIDE: never silently replace a source, window, timing or card. Propose the change and wait.
```

## In Casefile after the guide

1. **Episode setup:** load the guide, timings and narration. Check the Issues and Base images panels.
2. **Fetch from guide** downloads the footage and makes the `BASE-…` clips and stills from their S-ID and window or time. If YouTube refuses a video, upload it under its S-ID name (`S03.mp4`) and press **Cut from my footage**. Upload by hand only base files with no YouTube source. Render.
3. **Edit page, Soundbites lane:** the guide's soundbites are already there (optional ones switched off). Open **Soundbites**, check each clip's times and **Cutaways**, and tick **I may play this clip's original audio** on each one you clear (or the one tick for all that are on). Press **Hear it in the edit** to check, then export once. Clips of 12 s or more with no planned cutaways get matching base images.
4. **Re-cut page (optional):** only for a video finished somewhere else. Do not also load the same soundbites there.

## What changed (2026-12-02, v0.4.93)

| Before | Now |
| --- | --- |
| Base items delivered as stills (`.jpg`) by default | Clips first: a base clip (8–20 s window) wherever the real footage moves; frames only where a still is the real thing |
| Producer cuts and renames base clips | Casefile cuts them: Fetch from guide, or "Cut from my footage" from an S-ID video already in the project |

## What changed (2026-12-01, v0.4.91)

| Before | Now |
| --- | --- |
| Soundbites in a separate `recut_list.md`, loaded on the Re-cut page after the render | Soundbites in the guide's own `## Soundbites` section; loading the guide puts them on the Edit page, one export |
| Re-cut page needed for every video with real voices | Re-cut page optional (a video finished elsewhere) |

## What changed (2026-11-22)

| Before | Now |
| --- | --- |
| Audio breaks (Mode O) planned by the guide writer | No audio breaks. Real voices come from the script's Re-cut plan and play on the Re-cut page |
| Re-cut list made separately | GV2 makes `recut_list.md` from the recorded narration, in the exact format Casefile reads |
| No rule against reusing the clip's own moment | RC no-go windows: muted cards never show the same moment the clip will play |
| Source IDs remapped (U1 → S01) | S-IDs come from the script package unchanged |
| CapCut timings only | CapCut or Casefile 05 Voice timings |
| Long clips held one shot | A cutaway table in `recut_list.md`: pictures over the speaker's sound, by their words |
