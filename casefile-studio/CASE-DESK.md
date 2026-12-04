# Case Desk (v0.4.20, updated v0.4.87)

A new **Case desk** tab. It holds the script workflow (gates 1 to 8) inside the app and
finds real footage on YouTube. It uses **no AI model and no paid service**: your own
chats still research, write and review. The Case Desk removes the carrying and the
format send-backs around them.

## The plan: finished minutes and soundbite share (v0.4.87)

The case bar asks for three numbers: **Finished minutes** (the length of the finished
film), **Soundbite share** (40, 50 or 60% of it in real clips) and **Words a minute**
(your reading speed, 145 by default). The app works out the rest and puts it in the
prompts. Example: 26 minutes at 50/50 and 145 words a minute = **1,885 narration words
+ 13:00 of clips**.

The order of the work follows from it:

1. Research (gates 1 to 4) collects enough real soundbites to fill your share
   **before any writing**.
2. **Gate 4 measures the share research actually reached.** If it is more than 5 points
   short, it says so: send the writer back for more clips, or accept a lower split and
   write down why (Approve anyway…).
3. Only then the outline and the chapters. Gates 7 and 8 measure the split again and
   warn when it fell more than 5 points below what gate 4 had.

Cases saved before v0.4.87 have no finished minutes; they keep their word target until
you type one.

## Two chats, and which text goes where

Two chats for the script: a **WRITER** chat (researches and writes) and a **REVIEWER** chat
(checks the writer's work). The captions and guide steps further down use their own chats,
**CAPTIONS** and **GUIDE**. Every copy button names the chat its text goes into.

Each gate is five numbered steps:

1. **Ask for it** (WRITER chat). Copy the prompt. Gate 1 gives Prompt A with your case,
   channel and target filled in; chapters give Prompt B with the chapter number, its ledger
   IDs and word budget from your outline; gate 7 gives Prompt C.
2. **Bring the writer's answer here.** Paste it or load its .md file, press **Check it**.
3. **Get it reviewed** (REVIEWER chat). Copy the packet, paste it there, then paste the
   reviewer's whole reply back and press **Read the reply**. The app reads its VERDICT and
   shows the YOUR CALL decisions. The first time, use **Start a REVIEWER chat** to copy the
   reviewer's own prompt.
4. **Decide.** **Approve this gate** is switched off while the automatic checks show a
   problem that must be fixed, or while the reviewer's verdict is APPROVE WITH CHANGES or
   SEND BACK (or has no clear verdict). The reasons are listed. A corrected version needs a
   fresh review: the old reply does not carry over. "Approve anyway…" exists for the case
   where you checked a flagged point yourself; it asks why and records your reason.
5. **Tell the writer** (WRITER chat). The button gives either "approved, continue" or the
   numbered corrections, built from the checks and the reviewer's paste-ready reply.

The footage search at the bottom runs in the app, not in a chat. Its approved uploads are
added to the gate 2 and gate 4 prompts for the WRITER chat automatically.

## What is checked in code

| Gate | Checks |
|---|---|
| 1 Source Pack | links present; official/primary section; every source dated; confidence notes; listing pages instead of articles; transcript treated as a lead; exclusions listed |
| 2 Fact Ledger | every row has ID, link, date and a valid status; duplicate IDs; footage column is a YouTube link or "none verified" (rule 9); VERIFIED on a single outlet with no official source (rule 10) |
| 3 Name Register | register table found; Project setup block in the exact format the editor reads (plain bullets, plain names, no ages or brackets); minors and witnesses mentioned |
| 4 Footage Map | every beat marked green/yellow/red; every gap has a V, S or C bucket; YouTube-only links; every usable ledger ID mapped once; seconds needing base pictures and the smallest pool per bucket; **the soundbite share the Re-cut candidates reach** against your share; one insert every 20 to 60 seconds; overlapping windows; Words must be the clip's own words, never a count |
| 5 Outline | every ledger ID in exactly one chapter; no EXCLUDED rows; word budget and runtime against your target; hook, warning, subscribe; re-hooks; RC-01 then RC-02 as the cold open in the hook (back to back, no narration between), then the promise and setup, the warning and your CTA line before Chapter 1; never a CTA straight against a clip |
| 6 Chapters | word count no more than 5% over the budget (under budget is fine, never padded); audit footer present; IDs belong to that chapter; "Untraceable sentences: none"; spellings the register rules out; guilt words; six-word runs repeated from earlier chapters |
| 7 Full audit | word count and runtime; the finished runtime and clip/narration split, against gate 4; approved chapters that changed; repeated eight-word runs; narration that repeats a clip's own words; register spellings; read-aloud list; an as-of date |
| 8 Lock | all of gate 7, plus the narration is word for word the audited script; the recut_plan.md table (clips, windows, the clip's words) against the gate 4 sheet |

After the lock, **Download the script for the editor** gives the narration under
`## HOOK` and `## CHAPTER n`, ready for Episode setup.

## After recording: captions, guide, Re-cut page (v0.4.87)

A panel under the gates, for after you have recorded the voice and CapCut has made the
captions. It follows doc 6 (SRT/JSON).

1. **Load CapCut's files**: the SRT, the JSON (draft_info.json), or both.
2. Correct them, one of two ways:
   - **Correct them here** (no chat needed). The app compares every caption word with the
     locked script (gate 8) and fixes clear mistakes: names, spellings, capitals. Speech
     written differently is left alone ("fourteen" for "14", "twenty thousand dollars" for
     "$20,000", "17th" for "17"). Places it is not sure about are listed for you to check by
     ear. Only words change: every cue, timestamp, timing value, ID and track stays as
     CapCut wrote it. Download the corrected SRT and JSON, and/or **Load them into the
     project** (the same as Episode setup's timing upload).
   - **Or use a chat**: copy Prompt 1 into your CAPTIONS chat with the script and the two
     files. Load what the chat returns and press **Check the chat's files**. It gives PASS
     or FAIL: FAIL if the chat moved a timestamp, changed a timing value, split or merged a
     cue or word slot, or changed an ID.
3. **The editing guide**: copy the Guide-Writer prompt into your GUIDE chat. When it gives
   you the guide, paste the whole guide (or its `## Soundbites` section; an old `recut_list.md`
   also works) in the box and press **Send to Re-cut page**. The app
   compares it with the locked recut_plan.md (same inserts, clips and windows; the clip's
   words, not a count) and puts it on the Re-cut page.

Code: `captionfix.py` (no AI model). Endpoints: `/casedesk/captions/correct`,
`/casedesk/captions/check`, `/casedesk/captions/use`, `/casedesk/recut-list`.

Checked against the real Javits Frimpong files: the pool it computed from the footage map
(V 14, C 12) is the pool that project ended up approving.

**What it cannot do:** tell whether a claim is true, read an article, judge wording or
sensitivity, or clear rights. Those stay with you and your reviewer chat.

## Find real footage on YouTube

Free search through yt-dlp (already in the image), no API key. Type search phrases or
press **Suggest searches** (built from the victim and suspect names in Project setup).
Results are **candidates only**. Open each one, then **Approve** (it gets a Source ID
and its upload date is read) or **Reject**, and say what it shows. Nothing is downloaded
here. **Copy approved sources** gives the list for your script chat; the gate 2 and gate 4
prompts include it automatically. Downloading still happens later, from the guide, with
Fetch from guide.

## Where it is kept

`data/casedesk/<project id>.json` in the same Docker volume as your projects.
Code: `casedesk.py`, `discovery.py`, `web/src/CaseDesk.jsx`, prompts in `prompts/`
(your own Prompt A, B, C and reviewer prompt; edit those files to change the wording).
Tests: `tests/test_casedesk.py`, `tests/test_casedesk_v087.py`.
