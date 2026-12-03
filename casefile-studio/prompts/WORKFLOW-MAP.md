# Workflow map: running it yourself (without the Case desk)

From a new case to the finished video with real voices. Use this when you run the chats by
hand instead of the Case desk page. The Case desk fills in the prompts and runs some checks
for you; here you do those yourself, with the small sums and checklists below.

```
 1 SCRIPT          2 RECORD        3 CAPTIONS       4 GUIDE           5 CASEFILE         6 SOUNDBITES
 WRITER chat   →   your voice  →   CAPTIONS chat →  GUIDE chat    →   load the guide →   tick each clip,
 + REVIEWER        SRT + JSON      Prompt 1         Guide-Writer      (soundbites in)    one final video
 Prompt A, B, C                                     + REVIEWER
```

## Before you start

**Open four chats** (each a new, separate chat) and keep them named:

| Chat | What it does | First thing you paste |
|---|---|---|
| **WRITER** | Research and script (stage 1) | Prompt A (`1_Script_Workflow_Prompts_A_B_and_C.md`) |
| **REVIEWER** | Checks every gate, stages 1 and 4 | The Gate Reviewer prompt (`0_Gate_Reviewer_Prompt.md`). It answers "Ready. Which gate?" |
| **CAPTIONS** | Corrects CapCut's SRT and JSON (stage 3) | Prompt 1 (`6_SRT_JSON_Prompt.md`) |
| **GUIDE** | Editing guide, with its Soundbites section (stage 4) | The Guide-Writer prompt (`2_Guide-Writer_Prompt_for_Casefile_Studio.md`) |

Paste only the text inside the grey prompt box of each file, not the notes around it.

**The files**, by their exact names:

| File | Used where |
|---|---|
| `0_Gate_Reviewer_Prompt.md` | REVIEWER chat, pasted once |
| `1_Script_Workflow_Prompts_A_B_and_C.md` | WRITER chat: Prompt A at the start, Prompt B for each chapter, Prompt C at the end |
| `SCRIPT-WRITING-GUIDE.md` | Optional, WRITER chat at Prompt B: paste only the §9.1 engine block and the true-crime line of §9.2 (the note under §9.1 says how) |
| `6_SRT_JSON_Prompt.md` | CAPTIONS chat (Prompt 1) |
| `2_Guide-Writer_Prompt_for_Casefile_Studio.md` | GUIDE chat |
| `3_Editor_Add-on_for_Casefile_Studio.md` | Attached to the GUIDE and REVIEWER chats: how the editor reads a guide |
| `editing-guide-example.md` | Attached to the GUIDE chat: the layout of a guide |

**Choose your two numbers:** the finished length and the soundbite share (how much of the film
is real people speaking in clips). Then read your targets from this table (narration at 145
words a minute):

| Finished film | Soundbite share | Clips (real voices) | Narration words |
|---|---|---|---|
| 26 min | 40% | 10:24 | 2,262 |
| 26 min | 50% | 13:00 | 1,885 |
| 26 min | 60% | 15:36 | 1,508 |

Other lengths: **clips = minutes × share**, and **words = minutes × (100 − share) % × 145**.
Example: 24 min at 50% = 12:00 of clips and 24 × 0.5 × 145 = 1,740 words.

**Fill in Prompt A's brackets** before you paste it:
- Case: name, place, dates.
- Channel: The Last Timeline.
- Target: for example `26 minutes FINISHED at a 50/50 split: about 1,885 narration words + 13:00 of real clips; narration at 145 wpm`.

## The gate loop (every gate in stages 1 and 4)

1. **WRITER/GUIDE chat** finishes a phase and stops at its gate.
2. Copy its whole answer into the **REVIEWER** chat.
3. The reviewer replies with a VERDICT, the PROBLEMS, YOUR CALL and a PASTE-READY REPLY.
4. **You decide.** YOUR CALL items are always yours: naming people (above all minors),
   sensitive details, conflicts between sources, which real voices play, rights.
5. Paste the reviewer's ready reply back to the writer, or write **approved**.
   Go on only after an APPROVE (or after you have checked a flagged point yourself).

A corrected version goes back to the reviewer: an old approval does not carry over.

## Stage 1: the script (WRITER + REVIEWER)

| Gate | WRITER does | Check these yourself before you approve |
|---|---|---|
| **0** | Confirms it understood | – |
| **1 Source Pack** | Official sources first, then news. Every YouTube video gets an ID: S01, S02 … | Every source has a date (a date only inside the link does not count); a table or a list are both fine. Delete any source you don't trust. The S-IDs never change after this. |
| **2 Fact Ledger** | Table: ID, claim, link, date, VERIFIED / ATTRIBUTED / EXCLUDED, footage, soundbite | VERIFIED = official source or two separate outlets. One outlet only = ATTRIBUTED. Footage links are YouTube only. |
| **3 Name Register** | Spellings, roles, name-card wording, the **Project setup** block | Project setup is exactly: `## Project setup`, then `- Case:`, `- Victim:`, `- Suspect:`, `- Avoid tags:`. Plain names: no ages, no brackets. |
| **4 Footage & Soundbite Map** | Footage map, soundbite sheet, Re-cut candidates RC-01, RC-02 … | **The share sum below.** Words in the sheet are the real spoken words (or VERIFY), never a number. No two clip windows overlap. |
| **5 Outline** | Hook, warning, subscribe, chapters; every ledger ID in one chapter; every RC placed | RC-01 is the cold open in the HOOK (within ~15–20 s), then the narrator, then warning + subscribe. Never a subscribe line straight after a clip. Runtime: words ÷ 145 + clip time = your length. |
| **6 Chapters** | One chapter at a time (paste **Prompt B** for each) | Word count no more than 5% over the chapter's budget; under budget is fine, never pad. The footer says "repeated soundbite words: none" and "untraceable sentences: none". |
| **7 Full audit** | Paste **Prompt C** | The split is still close to gate 4 (sum below). Fix only what the audit found. |
| **8 Lock** | The locked package files | Nothing changed since gate 7. `recut_plan.md` has the real words in Words, not counts. |

**Filling Prompt B** (once per chapter): copy from the approved outline the chapter number,
its ledger IDs, its RC slots (or "none") and its word budget.

**At the lock, also ask the WRITER for:** "the script for the editor: narration only, under
`## HOOK` and `## CHAPTER n` headings". Casefile loads that file in stage 5.

**The locked package** (keep these together, you need them in stage 4):
`script_v1_1.md`, `script_v1_1_narration.txt`, `script_v1_0.md`, `script_v1_0_narration.txt`,
`soundbite_sheet.md`, `footage_map.md`, `recut_plan.md`, `readaloud_and_setup.md`.

### The share sum (gate 4, again at gate 7)

The Case desk does this for you; by hand it takes a minute.

1. Add up the lengths of all the RC clips in the Re-cut candidates (seconds).
2. **Gate 4:** clip seconds ÷ (finished minutes × 60) × 100 = the share research reached.
   Example: 219 s of clips in a 26-minute film = 219 ÷ 1,560 = **14%**.
3. **More than 5 points below your share?** Do one of two things, **before any writing**:
   - send the writer back for more verified soundbites, or
   - accept a lower split, and write down why (for example "only two interviews exist").
4. **Gate 7:** clip seconds ÷ (clip seconds + narration words ÷ 145 × 60) × 100 = the split
   of the finished script. If it is more than 5 points below gate 4's, ask which clip was
   dropped. Every dropped clip needs your yes.

Also at gate 4: about **one clip every 20 to 60 seconds of narration**, several per chapter.
Narration seconds ÷ number of clips tells you: 1,560 s ÷ 16 clips = one every 98 s, too few.
The share you set is a target, never a ceiling. **A soundbite has no maximum length** (since v0.4.95):
a court proceeding, sentencing, police briefing or ceremony of 5–8 minutes or longer plays whole
when it is meaningful. It is chosen for what it adds to the story, never for its length, and is
never padded with silence or repeats.

## Stage 2: record

1. Record **`script_v1_1_narration.txt`** (the clips fill the gaps), in Casefile (05 Voice)
   or CapCut. Record `script_v1_0_narration.txt` only if you decide no real audio plays.
2. In CapCut keep a draft with the narration only: one audio clip that starts at 0:00,
   untrimmed, at normal speed.
3. Export the **SRT** and the **JSON** (draft_info.json) from that draft.

## Stage 3: correct the captions (CAPTIONS chat)

1. Attach the narration script, CapCut's SRT and its JSON. Paste **Prompt 1**.
2. It returns a corrected `.srt` and a corrected `.json`, and a short report.
3. **Check the report:** the number of cues and every timestamp unchanged; every JSON timing
   value, ID and track unchanged; the SRT and the JSON agree. If it says a check failed, or
   it did not run the checks, do not use the files: ask it to redo from the originals.
4. It lists places it was not sure about. Listen to those yourself.

Only words change here: names, spellings, figures. Never timing.

## Stage 4: the editing guide (GUIDE + REVIEWER)

**Attach to the GUIDE chat:**
- the corrected SRT and JSON from stage 3;
- the locked package from gate 8: `script_v1_1.md`, `soundbite_sheet.md`, `footage_map.md`,
  `recut_plan.md`, `readaloud_and_setup.md` (this case's own files);
- `editing-guide-example.md` (layout only);
- `3_Editor_Add-on_for_Casefile_Studio.md` (how the editor reads a guide). Attach it to the
  REVIEWER chat too, before GV1.

Do **not** attach another case's `recut_plan.md` or `recut_list.md` (for example Maurco's):
the chat may copy its clips and times.

Paste the **Guide-Writer prompt**, then run the gate loop for each phase:

| Gate | GUIDE does | Check these yourself |
|---|---|---|
| **GV1 Inventory** | Timed beats, safe windows per source, the no-go windows around each clip | Coverage sums are shown. |
| **GV2 Base list + soundbites** | Base table (clips first), then the guide's `## Soundbites` section with Cut from / Cut to read from the JSON | **The base check and the soundbites check below.** |
| **GV3 Cards** | One chapter of cards at a time | No suspect picture under a victim or family line. |
| **GV4 Assemble + audit** | The whole guide, checked in code | No `Audio break:` lines anywhere. |

**Ask at GV4 for the hand-over:** the guide (`editing_guide.md`, with its Soundbites section), the script for
the editor, and the download list (which YouTube video to save under which name). No zip of base
pictures: Casefile makes the base clips and stills itself from the S-ID and window or time on each
row of the guide's Base clips table. Only a base file with no YouTube source (an official photo from
a police or court website) is saved by hand, under the name the guide gives it.

### The base check (GV2)

Look at the guide's Base clips table:
- **clips first:** wherever the real footage moves (the street, the courthouse, a press conference,
  a vigil) the row is a clip (`.mp4`); a still (`.jpg`) only where a still is the real thing (an
  official photo, a booking photo, a document);
- the chat shows how many clips and stills each group (V, S, C) has, and gives a reason for any group
  that is mostly stills;
- every clip has an S-ID and a window of 8 to 20 seconds (shots run up to 8 s, and a clip shorter than
  the shot is never used there);
- no clip window overlaps a soundbite (RC) window.

### The soundbites check (GV2)

Put the guide's `## Soundbites` section next to your locked `recut_plan.md`:
- the same RC numbers, nothing missing, nothing added (a dropped clip needs your yes);
- the same clip (S-ID) and the same window for each RC;
- Words holds the spoken words, never a number like "39";
- every RC has one row in the cut table and one in the clip table.

## Stage 5: Casefile (load and render)

1. Start a **new project**.
2. **Episode setup:** load the script for the editor, the editing guide, the corrected SRT,
   the corrected JSON and the recording. Upload at most 30 files at a time.
3. **Footage:** use **Fetch from guide**, or download each video on the list complete (not
   trimmed) and upload it under its listed name, for example `S16.mp4`.
4. **Base clips and stills:** Fetch from guide makes them too: each clip cut to its window, each
   still taken at its time, already named. If YouTube refused a download, upload that video under its
   S-ID name (`S03.mp4`) and press **Cut from my footage** in the same panel: it makes every base file
   that comes from a video already in the project. Upload by hand only the files with no YouTube
   source, under the names the guide gives.
5. Read the **Base images** panel: it must show no warning line. If it does, paste the panel
   and the Issues list to the REVIEWER. Do not add or rename files to silence a message.
6. **Review & export** → Advanced → **Producer sign-off** → **Make final video**.
7. Judge the **downloaded** file, not the player inside the app.

Since v0.4.93 base items are clips first, and you no longer cut, rename or zip base files yourself.
Since v0.4.87 you no longer set the first placement to 0:00 (step 8 of the old v0.4.18 Add-on): the app
covers the moment before the first word itself. Doing it anyway does no harm.

**Things that undo a step:** any upload, Reshuffle or guide load after the sign-off needs a
new sign-off. Do the sign-off last.

## Stage 6: the real voices (Edit page, before the final video)

Do this before step 6 of stage 5 (the sign-off and **Make final video**).

1. Loading the guide already put its soundbites in the **Soundbites** lane of the Edit page
   (optional ones switched off). Episode setup says how many came in.
2. If a clip is missing, use **Fetch from guide** (or upload it named `S05.mp4` and so on).
3. Open **Soundbites**. On each one, tick **I may play this clip's original audio** (or the one
   tick for all that are on). That is your decision.
4. Press **Hear it in the edit** at each one. If a word is clipped, move "stops at" or
   "continues from" by a few tenths of a second.
5. Then sign off and **Make final video**. The real voices are in it: one export.

**Re-cut page (optional):** only for a video finished somewhere else, such as a CapCut export.
Ask the GUIDE chat for a separate `recut_list.md`, load it on the Re-cut tab, tick each insert,
make the re-cut and download. Never use both ways for the same video, or each clip plays twice.

## Hand-over checklist

| From | To | Files |
|---|---|---|
| Stage 1 (gate 8) | Stage 2, 4, 5 | The locked package + the script for the editor |
| Stage 2 | Stage 3 | CapCut SRT + JSON (originals) |
| Stage 3 | Stage 4, 5 | Corrected SRT + corrected JSON |
| Stage 4 (GV4) | Stage 5, 6 | `editing_guide.md` (with its Soundbites section), download list, any base file with no YouTube source |
| Stage 6 | You | The final video, real voices in it |
