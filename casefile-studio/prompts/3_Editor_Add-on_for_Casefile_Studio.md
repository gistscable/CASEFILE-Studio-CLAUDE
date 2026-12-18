# Editor Add-on for Casefile Studio (v0.6.4)

*How Casefile Studio reads an editing guide, written down so a new film loads cleanly the first time. Attach this file to the GUIDE chat and to the REVIEWER chat, next to the Guide-Writer prompt.*

The Guide-Writer prompt (`2_Guide-Writer_Prompt_for_Casefile_Studio.md`) is the instruction. This file only explains how the editor reads what the prompt asks for. The rules were first found in the editor's own code, read and then run, on commit `6f38ce9` (v0.4.18, 11 November 2026). They were checked again on v0.4.88 (section 6). v0.4.89 (fast playback, favourites) and v0.4.90 (a graphic type previews on the screen before you add it) change nothing in how a guide is read. v0.4.91 adds soundbites on the Edit page: the guide's own `## Soundbites` section (the re-cut tables) is read when the guide is loaded, so the real voices go into the one final export (step 10). The rest of the guide is read the same way, and no other table in it is read as a soundbite. v0.4.92 (soundbites shown as a split on the picture and narration tracks, Split and insert, drag the edges) changes nothing in how a guide is read. v0.4.93 changes rule 26: base clips first (the editor already handled them; the old wording pushed stills), and "Cut from my footage" makes base clips and frames from an S-ID video already in the project. v0.4.94 (Free up space on the start page, Mac double-click files to start the app and to clean Docker) changes nothing in how a guide is read. v0.4.95: a soundbite has no maximum length (the old 90-second limit and the 2-minute narration-skip limit are gone, on the Edit page and the Re-cut page); never shorten, split or drop one for its length. v0.4.96 (motion graphics timed to the narration, per-graphic timing, motion, sound and layer, a frame check for faces, 2K and 4K export) changes nothing in how a guide is read. v0.4.97 (each line of a cinematic graphic on its own time) adds one optional box, off unless ticked: "Use my editing guide for suggestions". When it is ticked, suggesting cinematic graphics also reads each placement's **Show**, **Label** and **Care** for a graphic type named there ("a timeline graphic", "map", "quote card"), and puts that type at the placement's **At** line; a type named after "no", "not", "never", "avoid" or "without" ("there is no need to make a fake message screen") is not put there. Placements that describe footage change nothing, and the words on a graphic still come only from the narration. With the box off, a guide is read exactly as before. v0.4.98 (a set speed in words a minute for the narration made on Colab) changes nothing in how a guide is read. v0.4.99 (the producer sign-off also accepts the other export checks, such as pictures you replaced and rights notes) changes nothing in how a guide is read. v0.5.0 (cinematic graphics you can edit like the motion graphics: your own words, any type on any passage, a new one at the playhead) changes nothing in how a guide is read; suggestions still take their words from the narration. v0.5.1 (your own words wrap and scale inside their boxes) and v0.5.2 (a 10 GB upload limit, one setting) change nothing in how a guide is read. v0.5.3 adds direct full-length clips to the Edit timeline and local captions; it does not change how an editing guide is read. v0.5.4 (direct clips' sound in the export: faster and frame-exact) changes nothing in how a guide is read. v0.5.5 (colour grading, LUTs, HDR tone mapping, 30/60 fps and high-quality export, Natural as the new default look) changes nothing in how a guide is read. v0.6.0 adds Free edit projects (a multitrack timeline with no guide, script or episode setup); they never read an editing guide, and guided projects read one exactly as before. v0.6.1 (captions, transitions and overlays in Free edit), v0.6.2 (Free edit gets the guided Edit page's panels and player; your own photos inside any cinematic graphic), v0.6.3 (NyRA AutoCut, a separate sub-app) and v0.6.4 (the Finished videos library: every finished video usable on any page) change nothing in how a guide is read. If the editor is updated, run the test in section 3 again before trusting a rule.

## 1. Your part (producer)

1. Run the pipeline: Script Workflow, record, correct the captions, Guide-Writer, with the Gate Reviewer at every gate. Lock the script before you record.
2. Real voices come from the guide's `## Soundbites` section; a guide with soundbites has no Audio break lines.
3. In CapCut keep a draft with the narration only: one audio clip that starts at 0:00, untrimmed, at normal speed. Export the SRT and JSON from it and correct their words (Case desk → After recording, or Prompt 1 in `6_SRT_JSON_Prompt.md`). Timing never changes.
4. At the last guide gate (GV4) ask for the hand-over package:
   - the guide (with its `## Soundbites` section);
   - the script for the editor (narration only);
   - the base pictures, already named, in one zip;
   - the download list (which YouTube video to save under which name);
   - the test report from section 3, ending in `RESULT: PASS`, if the chat can run code.
5. Download each video on the list complete, not trimmed, and save it under the listed name, for example `S16.mp4`. The guide's times count from the start of the complete video.
6. Start a new project in Casefile Studio and load the narration script, the editing guide, the SRT, the JSON, the recording, the footage and the base pictures. Upload at most 30 files at a time.
7. Read the Base images panel. It must show no warning line. If it shows one, paste the panel and the Issues list to the reviewer. Do not add or rename pictures to silence a message.
8. Open "Review & export", then "Advanced: final publication checks and session cleanup". Press "Producer sign-off — skip the itemized review", then "Make final video".
9. Judge the downloaded file only. The player inside the app skips and breaks the sound; the file does not.
10. Real voices, before step 8 (v0.4.91): loading the guide in step 6 already put its soundbites in the Edit page's Soundbites lane (optional ones switched off). Get any clip that is not in the project yet with Fetch from guide, or upload it named like `S16.mp4`. Open **Soundbites**, tick "I may play this clip's original audio" on each one you use (or the one tick for all that are on), press **Hear it in the edit** to check, and save. On the timeline each soundbite is a split: the clip sits on the picture track with a gold edge, and the narration track shows a gap with the clip's own sound in it; drag the gold edges to change where the clip starts or ends, or where the narration stops and continues (v0.4.92). The final video then has them in it. Do not load the same soundbites on the Re-cut page as well, or each clip plays twice. The Re-cut page (and a separate `recut_list.md`) is optional: only for a video finished somewhere else, such as a CapCut export.

The first placement no longer needs setting to 0:00 by hand (the old step 8): since v0.4.87 the editor covers the moment before the first word itself.

Any upload, Reshuffle or guide load after the sign-off needs a new sign-off. Do the sign-off last.

## 2. Rules for the guide writer

**Format**

1. Every card heading is literally `### N. Narration beat`. A descriptive title in place of "Narration beat" makes the editor skip the card, and a guide with no readable card is rejected with "No placements found".
2. Follow the layout of the editor's `editing-guide-example.md`: `## Project setup`, then `## Script-by-script placement` with `### HOOK`, `### CHAPTER 1` and so on, then the source library, the base table and the file checklist.
3. Number the cards 1, 2, 3 through the whole guide. A number used twice is rejected.
4. A fill-only card has At, Fill, Show and Care. It has no Preview and no Source ID.
5. The Preview field holds exactly one time range, written `~M:SS–M:SS`, in whole seconds or decimals (`~1:24.75–1:30.50` is read as 84.75–90.50 seconds exactly), at least half a second long and inside the video. A time range in the video's title, such as "3:33–3:36", is read as the window instead of yours. Take it out of the title.
6. "Your timing" and "Crop fill" are for people. The editor ignores them.
7. The editor reads three kinds of wording as instructions. Write them only on purpose.
   - "stop before" in Show or Care: the card is held back until the producer types a stop time.
   - "or" or "alternatively" between two Source IDs in Preview: the second becomes an alternative source.
   - "do not use in chapter 3" in a source note: that source is blocked in that chapter.
8. Limits: 300 footage cards, 300 fill-only cards, 200 sources, 500,000 characters in the guide, 200,000 in the script, 90 minutes.

**Timing**

9. A card starts at the first word of its At phrase and runs until the next card's At phrase. Nothing else sets its timing.
10. Copy the At phrase from the first words of the card's narration. Three to five words are enough. No quotation mark inside it.
11. The phrase must occur exactly once in its chapter. The editor ignores capitals and punctuation when it compares.
12. Card 1's At phrase starts with the first word of the script, so the first card opens the film.
13. A footage card shorter than half a second is not shown. A base picture replaces it and the editor reports a placement without a usable clip.
14. A Preview window is either at least as long as its card, or at least half a second shorter. A window that is 1 to 9 frames shorter (up to 0.4 seconds) makes the clip jump back to its start for those frames. When the window is half a second or more shorter, a base picture covers the rest.
15. A film may hold at most 400 shots, counting footage shots and base shots. The Last Timeline had 165 in 10 minutes. Above 400 the editor first stretches the base shots and then refuses the plan. A 30-minute film therefore needs an average shot of 4.5 seconds or more.
16. The lead-in (the moment before the first word) needs nothing: since v0.4.87 a lead-in under half a second belongs to card 1, and a longer one is covered by base pictures.

**Fill hints and base pictures**

17. Every message under "Base images" blocks the final video, not only the draft. The target is none.
18. Every fill-only card and every card whose clip window is shorter than its card carries a Fill hint. A hint on the other footage cards does no harm, and it decides the picture if a file is missing.
19. The word trap. The editor reads words, not meaning. If the words spoken during a base shot include one of the following, and not the suspect's name, an `S` hint is switched to the victim's pictures: mother, father, mom, dad, parent, grandfather, grandmother, grandparent, family, families, funeral, vigil, grief, grieving, mourn, memorial, buried, burial, loved ones, brother, sister, widow, bereaved, tribute. This happens even when the line is about the suspect's own relatives. On such cards write `C`, or `V` when the line is about the victim's family.
20. Without a hint the editor chooses by the words too. The suspect's name alone gives a suspect picture. The victim's name or a family word gives a victim picture. Anything else alternates between location and victim pictures.
21. Every tag in a hint, year tags included, must exist on at least one base file of that bucket, and on two files when five or more shots ask for it.
22. No picture may return within 90 seconds. For each hint, count the shots that ask for it inside any 90 seconds; the pictures that carry all of its tags must be at least that many. Hints that share pictures count together.
23. A stretch of cover longer than 8 seconds is cut into shots of about 6 seconds, and each shot needs its own picture. The tail of a clip that is shorter than its card counts as a shot too.
24. Each bucket needs at least one picture per four shots, and no picture is used more than four times.
25. The base table lists exactly the files that are delivered. A listed file that is not uploaded is a blocker.
26. Base clips first. Where the real footage moves, a base item is a clip (`.mp4`) with an S-ID and a window of 8 to 20 seconds in the base table; a frame (`.jpg`) only where a still is the real thing (an official photo, a booking photo, a document). The editor plays a clip once, muted, from a different point inside its window each time it is used, and never uses a clip shorter than the shot. A clip over 45 seconds with no window gets a warning, because any part of it may be used.
27. The producer does not cut or rename base files. Fetch from guide cuts each base clip to its window and captures each frame at its time. When YouTube refuses the download, the producer uploads the S-ID video (for example `S03.mp4`), and **Cut from my footage** in the same panel makes the base clips and frames from it. A row needs the S-ID (or the source's YouTube link) and its window or time for this to work.

**The other files**

28. The script for the editor holds the narration only, word for word. It begins with the line `## HOOK` and continues with `## CHAPTER 1` and so on. Every other line in the file is read as spoken words.
29. One footage file per source, named by its Source ID alone (`S16.mp4`).

## 3. Test before hand-over

The editor's code is public, so a guide can be tried in it before the producer loads anything. `casefile_kit.zip` holds the tools. They need a chat that can run code. The kit's `setup.sh` still points at the editor's old repository; give it this one:

```
CASEFILE_REPO=https://github.com/gistscable/CASEFILE-Studio-CLAUDE CASEFILE_SUBDIR=casefile-studio bash setup.sh
python3 test_guide.py example_case
python3 test_guide.py my_case
```

The first line fetches the editor's code. The second runs The Last Timeline as a self-test and must end in `RESULT: PASS`. The third tests the new guide. `README.md` in the kit lists the files a case folder needs. `--keep-lead-in` leaves the first placement where it is (nothing set by hand), which is how the editor is used since v0.4.87.

The test loads the real script, guide, SRT, JSON and base pictures, with stand-in videos named by Source ID. It checks that every card is read, every At phrase is found once, every Preview window is read as written, and the Base images panel is empty. It rebuilds the plan 300 times with the pictures in a different order; the panel must stay empty. It then does the sign-off, looks for shots shorter than half a second, renders the final video and measures the file.

Without code, check rules 1, 5, 11, 14, 19, 21 and 22 by hand. Two rules caused the guide failures on The Last Timeline: rule 1 (guide v1 was rejected) and rule 19 (guide v3 gave two Base images warnings). The third failure, the lead-in, is fixed in the editor.

## 4. If something goes wrong

| Message or symptom | What it means | What to do |
| --- | --- | --- |
| "No placements found…" | No card heading reads `### N. Narration beat` | Send the guide back (rule 1) |
| Fewer placements than cards | Some headings have another title | Send the guide back (rule 1) |
| "Some At phrases are missing or ambiguous within their chapter" | An At phrase is not word for word, or occurs twice in its chapter | Send the guide back (rules 10 and 11) |
| "Guide asks for victim '…' images N time(s) but only 0 uploaded" | An `S` hint sits under a family word, or a tag has no picture | Change that card's Fill hint (rules 19 and 21). Do not add a renamed copy |
| "N fill(s) repeat an image sooner than 90 seconds because the pool is small" | Too few pictures for one hint in one stretch | Add pictures with that tag or change the hints (rule 22) |
| "… base images: N uploaded, about M needed" | Too few pictures in that bucket | Add pictures (rule 24) |
| "The guide lists N base file(s) not uploaded yet" | A file named in the base table is missing | Upload it, or have it taken off the table (rule 25) |
| "N guide placement(s) have no usable clip yet, so base images stand in for them" | A footage file is missing, misnamed or trimmed, or a card is shorter than half a second | Upload the complete video under the listed name; otherwise send the guide back |
| "Guide preview times do not fit this uploaded file" | The file is shorter than the guide's window, usually a trimmed download | Download the complete video |
| "This plan exceeds 400 scenes…" | Too many shots | Send the guide back (rule 15) |
| "The rendered video/audio does not cover the complete planned narration…" | The finished file came out shorter than the plan. Since v0.4.87 the lead-in no longer causes it | Make the final video again; if it repeats, send the message and the render report to whoever maintains the editor |
| "Make final video" is locked | No sign-off yet, or an Issue is still open | Section 1, step 8; read the Issues list |
| A clip jumps back to its start for a moment | Its Preview window is a few frames shorter than its card | Send the guide back (rule 14) |
| Picture skips or sound breaks in the app's player | The in-app player | Ignore it; judge the downloaded file |

## 5. One-time repair of the editor (done)

Two changes were proposed on commit `6f38ce9` to end the old producer step 8.

**a. `episode.py`, in `build()`: done in v0.4.87.** A lead-in shorter than a usable shot (under 12 frames) becomes part of the first placement.

**b. `renderer.py`, `"-bf", "0"` in the per-scene encode: not needed, and not added.** It only guarded against an opening scene of one or two frames, which (a) no longer makes. On v0.4.88, without `-bf 0` and without step 8, the final render of a 2-frame and of a 1-frame lead-in is complete (section 6).

**c. For information.** The lead-in repair in `app.py` (`producer_signoff`, "start the first approved placement at 0:00") is still there as a fallback; with (a) it has nothing left to do.

## 6. What was tested, and what was not

**First tests, on commit `6f38ce9` (v0.4.18), 12 November 2026,** with the real script, guide, SRT, JSON and base pictures of The Last Timeline, stand-in videos and a stand-in voice:

| Case | Result on v0.4.18 |
| --- | --- |
| Guide v4 with step 8 | No warning in 600 picture orders; sign-off ready; final render complete, 14,960 frames |
| Guide v4 without step 8 | The render is rejected with the "does not cover" message |
| Guide v4, first word moved to 0.04 s (1 frame), without step 8 | Rejected in the same way |
| Guide v4, first word moved to 0.125 s and 0.25 s (3 and 6 frames), without step 8 | Render complete; the plan opens with a base shot of 3 or 6 frames |
| Guide v3 | Both Base images warnings, in each of 100 picture orders |
| Guide v1 | Rejected at import: "No placements found" |
| Guide v4 with a window 7 frames shorter than its card | Render complete, but the clip jumps back to its start for 7 frames (seen in the rendered frames) |
| Guide v4 with card 1 made fill-only | Render complete |
| The editor's own example guide, no SRT and no JSON | Render complete |

Confirmed on the producer's Mac: the first row, with the real footage and recording.

**Re-checked on v0.4.88** (same kit, same files, nothing set by hand):

| Case | Result on v0.4.88 |
| --- | --- |
| Guide v4, first word at 0.1 s (2 frames), 108 of its 111 Preview windows rewritten with decimals (`~1:26.60–1:31.60`), without step 8 | Every window read exactly as written (to 1 ms); no warning in 600 picture orders; sign-off ready; final render complete, 14,960 frames, picture and sound 623.333 s |
| Guide v4, first word moved to 0.04 s (1 frame), without step 8 | Final render complete, 14,960 frames; no shot shorter than half a second |

Read again in the v0.4.88 code, unchanged: the card heading rule (1), the limits (8), the 400-shot limit (15), the word-trap word list (19), 90 seconds between repeats and at most four uses (22, 24), the 45-second base clip rule (26; v0.4.93 adds clips first and the 8 s minimum window, which follows from the 8-second shot limit in 23).

Not re-checked on v0.4.88: the 7-frame-short window (14) and the Base images warnings of guide v3 (19, 21, 22); they stand as tested on `6f38ce9`. Not tested anywhere: what any picture shows, and the buttons on the editor's page.
