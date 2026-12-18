# Casefile Studio v0.6.4

> **Base-image fill:** a pool of `BASE-V/S/C--tag--n` images fills gaps and clip tails with relevant, varied, labelled visuals instead of gap cards or loops. See [BASE-FILL.md](BASE-FILL.md) and `examples/base-fill/`.

> **Audio breaks (Mode O):** the narration can pause while a producer-cleared clip plays with its own sound, then resume at the same word. See [AUDIO-BREAKS.md](AUDIO-BREAKS.md).

> **Cinematic graphics (v0.4.62, Motion → Cinematic):** story-aware graphics placed from the narration where they are meaningful: findings, timeline, contradiction, legal outcome, digital evidence and turning point. They use only the script's own words and your own photos, with the same frames in the preview and the export. Engine: [cinegfx/README.md](cinegfx/README.md).
>
> **Sound design (optional, off by default):** restrained editorial sound effects planned from the motion graphics, transitions, chapters and subscribe animation, silent over soundbites and sensitive passages, ducked under the voice. Inspector → Sound. See [SOUND-DESIGN.md](SOUND-DESIGN.md).
## A source-led documentary production workspace

A working **single-workspace prototype** for a browser-based, AI-assisted true-crime YouTube workflow, with **20–40 minute episode targets**. This is not yet a fully autonomous professional production service.

The app now has a dedicated **Episode setup** path for a finished voice + narration script + footage guide + music + actual source files. The original **Research → Script → Edit → Review & export** workspace remains available for the other starting modes.

## New in v0.6.4 — Finished videos: one library for every page

- **Finished videos** (rail button with the books, the **Finished videos** tile on Home, or ☰ → Finished videos on the Edit pages) lists every finished video in Casefile, newest first. Nothing has to be saved by hand: guided **Edit** exports, **Free edit** exports, **Re-cut** results and **NyRA AutoCut** builds appear by themselves. **Upload a finished video** adds one made anywhere else (MP4, MOV, WEBM, MKV, M4V).
- Each video shows its picture, length, title, the page it came from, its project, its format (16:9, 9:16…), date and size. Search, filter by page or by format, and click the picture to play it.
- **Send to:** Open in Edit, Open in Free edit (an existing one or a new one), Use in Re-cut (it becomes the video to re-cut; Re-cut needs a video with sound), Use as raw footage (the project's source files, as if uploaded there), Use sound in NyRA AutoCut (its sound becomes AutoCut's audio, as an MP3).
- **From finished videos** sits next to Import / Upload on the pages that take a video: the Edit page's Media panel, the Media library, Free edit's media bin, Episode setup's source files and Re-cut's "The video to re-cut".
- **Own copies:** a project that uses a library video gets its own copy, a hard link to the same bytes when the disk allows it (no extra space), otherwise a real copy. Deleting one never breaks another project.
- **Remove from library** only hides a video (the projects keep their copies; **Show removed** → **Put back**). The red **Delete permanently** deletes the video and every project's copy, after a warning that lists them, and frees the space.
- Deleting a project, or deleting its videos in **Free up space**, takes them out of the library.

## New in v0.6.3 — NyRA AutoCut inside Casefile

- **NyRA AutoCut** (rail button with the film strip, or the **NyRA AutoCut** tile on Home) is the desktop app as a sub-app, with the same look, three tabs and buttons: **1. Captions → 2. Prepare scenes → 3. Build video**. It needs no project.
- **What differs from the desktop app (only what a browser forces):** each **Choose** opens your computer's file picker and uploads the file (images folder: the images directly inside the folder you pick); the export folder is a new folder in Casefile's data (`autocut/exports/…`), and the finished `final-video.mp4` downloads to your browser when the build ends (click the path to download it again); **Export scene files** downloads `scene-captions.srt` and `.json`.
- **9:16:** Build video → Video options → **Video format**: 16:9 (default, 1920 × 1080) or 9:16 (1080 × 1920, for Shorts, TikTok and Reels). Images fill the frame and are centre-cropped, so use portrait images for 9:16.
- **Captions** use the desktop app's stable-ts engine. It installs into the Docker image as an optional extra (CPU PyTorch); if it is missing, the tab says so and CapCut SRT keeps working. The first caption job downloads the Whisper model into the data folder.
- Videos render with Remotion and a headless Chrome inside the image, as on the desktop.

## New in v0.6.2 — Free edit matches the Edit page; your own photos inside cinematic graphics

- **Your photos in any cinematic graphic** (guided Edit page and Free edit): select a cinematic graphic, then **Your photos** in the right panel. Add up to 8 photos from the project, or upload one.
  - **Auto (the default)** works like the photos a graphic finds for itself. If the design has an empty photo frame of its own (a person's portrait, a court building, a timeline card), your photo goes there and is drawn the way the design draws it. Otherwise the graphic measures where its own words and shapes land over its whole length, and puts the photo in the largest free space: sized to fit, with a thin frame and a slow push, coming in just after the graphic. It keeps clear of photos you placed yourself. If there is almost no room, the editor says so and suggests Manual.
  - **Manual**: tick it, or just drag the photo on the small frame, and it starts exactly where Auto put it. Then set its size, shape (rectangle, rounded, circle), frame (thin, accent, print, shadow), aspect, rotation and opacity, and whether it sits in front of or behind the words. You also choose when it comes in and goes out, how it enters and exits (fade, pop, rise, slide, zoom), a slow push, pull or pan, and an optional caption.
  - **The export has them**, drawn by the same code as the preview. Before this release, a Free edit export drew cinematic graphics with no photos at all (not even the design's own); that is fixed. A graphic without your photos looks and times exactly as before, and your photos stay when you change its design.
- **Free edit has the Edit page's panels:** tabs that fit (Media, Audio, Text, Stickers, Effects, Transitions, Captions, Filters, Graphics), each with its own sub-menu. Effects are picture cards. Transitions are a thumbnail grid. **Filters** has Looks with real pictures from your edit, plus Colour grade. Captions has Styles, Text and Box & position. Stickers has every category (Point & mark, Text templates, Subscribe, Arrows & shapes, Yours, Favourites, Saved, On your video). Media has search, a filter and sorting.
- **Settings on the right:** the selected clip, sticker or graphic opens in the right panel, with the list on the left. With nothing selected, the right panel shows a summary of your edit.
- **Player:** speed, volume, aspect and fullscreen controls. The "Graphic preview · not approved" tag sits in the player header instead of covering the picture.
- **Timeline:** undo and redo, + Text, + Graphic, and a clips/tracks/length count.

## New in v0.6.1 — Free edit gains captions, transitions and the guided overlay tools

The free-edit page now has dedicated panels for **Effects, Transitions, Captions, Looks, Stickers and Graphics**, alongside Media, Audio and Text. Guided projects and their renderer remain unchanged.

- **Whole-timeline captions and Whisper:** import/export SRT, add or edit cues and their timings, position them in the preview, and choose the shared caption styles. The Captions panel shows local Whisper readiness and model choices; transcription uses any audio/video clip on the timeline, mapping source in-point and playback speed back to timeline time. If `faster-whisper` is missing, the panel explains why and SRT import/export remains available. Docker tries the optional Whisper install; for a local Python environment, run `pip install -r requirements-whisper.txt`. The first use of a model downloads it.
- **Transitions:** choose an incoming transition on an adjacent video clip on the main track. Dissolve, dip, slide, wipe, zoom, circle and pixelate blend frame-exactly without changing clip boundaries. Fade in/out works on a clip even when it has no preceding picture.
- **Whole-project overlays:** preview and export subscribe CTAs, uploaded and built-in stickers, approved motion graphics, watermark logos, and burned captions in the same order. Free-edit motion uses no guided-scene background, and unsupported behind-the-player sports layers are omitted.
- **Upload a sticker:** images added from the Sticker gallery become stickers at the playhead; they are not accidentally assigned as the CTA banner.

## New in v0.6.0 — Free edit: a CapCut-style multitrack editor with no guide

**Start page → Free edit** makes a new kind of project with no script, editing guide or episode setup. Import your files and edit. Nothing is required before you export: no sign-off, narration or preflight.

- **Import** video, photos and audio (drag in or click Import). Drag a file onto the timeline, or click **+** to add it at the playhead. A number on each file shows how many clips use it.
- **Multitrack timeline:** as many video layers (picture in picture, overlays, text) and audio tracks as you need. A higher video track is drawn on top. Clips can overlap on different tracks, leave gaps (the background colour shows) and be dragged anywhere, including to another track. Dropping a clip where it would overlap another puts it on a new layer instead of covering it. Snapping goes to clip edges and the playhead (it can be turned off). Ctrl + wheel zooms the timeline.
- **Edit:** trim either edge, split at the playhead (S), duplicate (Ctrl+D), delete (Delete), undo and redo (Ctrl+Z, Ctrl+Shift+Z / Ctrl+Y). Each track can be hidden, muted, locked or deleted.
- **On the player:** drag a picture or text to move it, and drag its corners to resize it.
- **Clip settings:** position, scale, rotation, opacity, fit or fill, flip, picture fade in/out, speed (0.25×–4×), volume and sound fades. A video's own sound can be muted.
- **Text:** the Text panel has a manual name-card/lower-third form and six editable text styles, plus a Text templates shelf of animated sticker templates. Scene titles creates a regular editable overlay spanning the selected main-track photo/video clip. The guided Edit's automatic, guide-based name-card and scene-title workflows are still specific to guided projects.
- **Point & Mark and tracking:** open Stickers → Add at the playhead → Point & Mark to add a pointer, box, blur or spotlight. Select it, move the playhead onto it, then choose **Click what to follow** and click the target in the Free Edit preview; the path is stored as editable keyframes.
- **Colour:** the v0.5.5 colour grade and LUTs, for the whole video or one clip, previewed live. **Exact frame** shows the export's own picture.
- **Project:** format (16:9 YouTube or 9:16 vertical, under the player), look, and the background colour that shows in gaps.
- **Export:** 480p to 4K, 24/25/30/50/60 fps, optional high quality. The export can be cancelled, and the dialog follows it again if you close and reopen it. Earlier exports stay in the list to download.

The export renders 8-second parts in parallel, like the guided export, and joins them without re-encoding. Photos and text are drawn once, not every frame, and the sound is mixed in a separate step at the same time.

Free edit does not require a script, narration or editing guide. Its captions panel supports SRT and local transcription; its graphics panel lets you create and approve a motion graphic with your own words. Story-aware suggestions that need a guided narration remain in guided projects.

Guided projects are unchanged: the same pages, and the same FFmpeg commands for the same project.

## New in v0.5.5 — colour grading, LUTs, HDR footage, 30/60 fps and a high-quality export

**Colour grade** (Edit → Filters → Colour grade): Exposure, Contrast, Highlights, Shadows, Temperature, Tint, Saturation, Vibrance and Sharpness, for the **whole video** or for **one clip** on top of it. The player shows the grade live; **Before / After** switches it off and on. **Import .cube** adds a LUT (3D or 1D) with a strength slider. **Exact frame** renders the selected clip's frame exactly as the export will, next to the same frame without the grade. "Apply to every clip" copies a clip's grade to all of them. Undo works as usual.

In the export, a scene's grade is baked into one lookup table, so ten sliders cost no more than one. A photo is graded once, before its zoom or pan, so a grade costs no render time on photos. On video, a slider-only grade runs as a per-channel table plus a saturation step: about a third of the cost of a 3D LUT. Vibrance and imported LUTs use the 3D LUT.

**HDR footage** (iPhone HDR / Dolby Vision, HLG, PQ) is detected and tone-mapped to normal colour. It came out flat and grey before. Only HDR clips pay for it. Their editing preview copy is tone-mapped too.

**Frame rate:** the export can be 24 (default), 25, 30, 50 or 60 fps, so phone footage keeps its smooth motion. The timeline, sound, captions and graphics keep their timing; each cut lands within half a frame of its place. **High quality** (export dialog) encodes with less compression and a slower preset: about twice the encode time and a larger file.

**New projects start with the Natural look** (True Crime and General too). The old default, "Documentary", took 28% of the colour away from everything. Existing projects keep the look they have, and the other niche looks (Punchy, Warm, Archive, Cold) are unchanged.

**Fixed:** a project with narration and direct clips' own sound (and no music or sound effects) lost the last ~3 seconds of narration in the export.

A project that uses none of this renders exactly as before: the same FFmpeg commands, at the same speed.

## New in v0.5.4 — raw-footage clips export faster, with their sound exactly in place

Nothing changes for narrated/story projects: their export is built exactly as before (same FFmpeg commands, same picture and sound).

For a timeline of direct clips (v0.5.3), the export now reads only each clip's own seconds of the source for its sound. Before, every clip read the source video from 0:00 up to its out point, so a long raw video cut into many clips was read again for every clip. On a 20-minute, 1.1 GB test video, the sound step went from 10.3 s to 3.8 s (24 clips) and from 31 s to 10 s (60 clips). The saving grows with the size of the source file and the number of clips. What's left is encoding the finished soundtrack, which every export does.

Each clip's sound is also placed exactly where its picture is. Before, the sound was positioned with unrounded scene lengths while the picture uses whole frames, so it drifted about 25–30 ms late after only a few clips, and further over a long edit. A muted clip let the end of the previous clip's sound play into it; now it is silent.

The lighter preview copy of a big video is made once at a time per video (a second tab or a reload waits for the first). It runs at a lower CPU priority, so an export started while it's being made goes first.

## New in v0.5.3 — direct, full-length video clips on the edit timeline

In **Edit → Media**, click a video and choose **Add full clip to timeline**, or drag a video from the media cards onto the timeline. It becomes a full-length scene with its picture and source audio linked. The clip volume slider can mute or balance its sound against narration and music. Existing scene tools can trim, split, reorder and delete clips; direct source clips can be up to six hours. Final exports always read the original source file.

Videos above 300 MB, above 1080p, or in a non-H.264 codec are automatically given a 720p H.264 preview copy when added. You can also choose **Make a lighter preview copy** for any video. The copy is only for browser playback; it does not replace or reduce export quality. Generating it can take time and needs extra disk space.

For a direct clip with audio, **Create timed captions** uses the bundled faster-whisper engine locally, without an OpenAI key or provider upload. Choose the selected footage's audio or the uploaded narration audio. Optionally enable **Align wording to uploaded narration script**: Whisper supplies the word timings while the script supplies corrected wording. Without that option, captions preserve what Whisper heard. The first run downloads the selected speech model; later runs can use the local cache. Review recognition carefully, especially names. Captions attach to the clip and follow its split/trim edits. Download the generated SRT, or import an existing SRT for the selected clip; imported cues can also be aligned to the script. Script-aligned wording and caption timings feed the Edit page's caption-aware graphics.

A footage-only project made entirely of direct clips can render a **final** export using each clip's source audio; it does not need a separate narration track or the scripted-episode sign-offs. Missing rights notes remain a preflight warning, and missing/unreadable media still blocks export. Mixed or guide-driven story projects retain their normal narration and editorial review requirements.

## New in v0.5.2 — upload files up to 10 GB (and set the limit yourself)

The per-file upload limit is now **10 GB** (it was 512 MB). It's one line in `casefile-studio/app.py`:

```python
MAX_UPLOAD_MB = 10240
```

Change the number and restart the app, or set the environment variable `CASEFILE_MAX_UPLOAD_MB` (for example
`CASEFILE_MAX_UPLOAD_MB=20480` for 20 GB) without editing the code. The browser takes the limit from the server, so
every check and every "per file" label follows that one number, and you don't need to rebuild the frontend. Rendering
is unchanged. Bigger files just take longer to upload and to read for their sound wave. A file whose sound wave takes
too long is still added, without the wave picture, instead of failing. During an upload the file briefly takes about
twice its size on disk (a temporary copy while it arrives, then the project copy), so keep free space for that.

## New in v0.5.1 — your words stay inside their boxes

Words you type into a cinematic graphic (or that a passage puts there) no longer fall out of their containers. In every
design of every set, longer words wrap onto more lines and get smaller inside their own box, card, row or column. They
never run past the edge of the frame or over the next item. A graphic filled from a whole passage gets a short label
where the design has a label, and the full sentence where it has a card or a row. A list can't grow past the number of
items its design has room for (for example, two fighters on a punch graphic and three rows on a record graphic).
Graphics you haven't typed into look exactly as before.

## New in v0.5.0 — edit cinematic graphics like motion graphics, in every set

Cinematic graphics (true crime, documentary, football, combat, entertainment: all 65 designs) now work like the
motion graphics:

- **Your own words.** Select a graphic: the **Words** section has a box for each field and each line, filled from the
  narration. Type in any box and the graphic draws exactly what you typed. An empty box is not drawn. Add or remove
  lines, and give each line its own time (**At** · **set to playhead**).
- **Any type on any passage.** Pick sentences and any type: it is always made. If the passage has nothing that type
  reads, its sentences go into the graphic for you to edit. "Automatic" on such a passage gives a simple design
  (steps, a document, a post, stats or a tale of the tape).
- **New cinematic graphic at the playhead.** Start one from scratch, with empty boxes for your words.
- **Place it freely.** Any design, even a full-screen one, can go anywhere on screen, from 30% to full size.
- **Another layout** where a design has one (steps ↔ list, quote ↔ transcript, stats ↔ trophies, journey ↔ legacy,
  revenue ↔ funding), keeping your words.

A graphic you don't type into looks and times exactly as before. **Suggest cinematic graphics** still takes its words
only from the narration.

## New in v0.4.99 — one producer sign-off for everything that blocks the final export

**Producer sign-off — skip the itemized review** (Review & export → Advanced) now also accepts every other check
still blocking the export: pictures you replaced on the Edit page ("A scene uses an unapproved guide file"), missing
rights notes, the base images and the rest. They stay listed in **Preflight checks** as warnings marked "(signed
off)", and nothing in your cut changes. The bulk rights note now goes on every file the cut uses, including pictures
you replaced and soundbite clips. If a check changes later, or a new one appears, it blocks again until you sign off
again. What a sign-off cannot make work still blocks: no picture or narration, a missing file, or a plan that no
longer matches the narration. Also fixed: a soundbite near the end was flagged as "Narration slices exceed the
recording", but a soundbite plays its own sound, not the narration.

## New in v0.4.98 — set the narration's speed in words a minute

On the **My cloned voice on free Google Colab** card, tick **Set the speed** and type the words a minute you want
(it offers your Case desk speed first). Colab sets it before the MP3 downloads, and **Add the MP3 from Colab**
checks it again. **Set this narration to … words a minute** sets the narration already in the project, your own
recording too. Only the speaking speeds up or slows down, in your voice's own pitch; every pause keeps its length.
Off unless ticked. See [COLAB-VOICE.md](COLAB-VOICE.md#set-the-speed-words-a-minute-v0498).

**Sign off the base images.** When the base-image pool is small, the **Base images** card lists findings (repeats,
tag fallbacks, missing files) that block the final export. If you accept the fills as they are, tick **Sign off the
base images**: those findings stop blocking the final export and stay listed as warnings. Nothing in the plan
changes, a suspect's image is still never put on a line about the victim or family, and an inspection draft still
needs a reviewed plan. If a rebuild changes the findings, the card asks you to sign off again. Off unless ticked.

## New in v0.4.97 — each line of a cinematic graphic on its own time

Every line a cinematic graphic reveals (a list item, a step, a date, an outcome, the marked words) is listed under
**Lines** with when the narration says it, to the millisecond. Move one with **At** or **set to playhead**: only that
line moves, and the export matches the preview. **back to narration** puts it back. A new box, off unless ticked,
**Use my editing guide for suggestions**, lets the suggestions read your editing guide for where a graphic goes and
which type. The words on screen still come only from your narration. See
[MOTION-GRAPHICS-V097.md](MOTION-GRAPHICS-V097.md).

## New in v0.4.96 — motion graphics timed to the narration

Seven more true-crime designs (key fact, steps, list, quote, people and links, place, evidence) in the clean look of
the reference video, each graphic's own timing, entrance, exit, speed, opacity, layer and sound, a frame check that
keeps graphics off faces, your logo, name cards and captions, and optional 2K and 4K export. See
[MOTION-GRAPHICS-V096.md](MOTION-GRAPHICS-V096.md).

## New in v0.4.1 — automatic guide fallback applied across projects

- Shared inspection preview/build/source-linking paths now normalize a guide-permitted alternative that was mistakenly assigned under its missing main source. Unique source-ID filenames auto-link without a separate matching step; a single applicable image alternative can resolve an unnamed manually added still. Ambiguous alternatives and explicit contextual restrictions are not replaced with random footage.
- The selected replacement keeps **its own source time ranges, label and Care**, while narration anchors and supplied caption timing remain unchanged. Main-source in/out/review approval is not transferred. No licensing/factual/context approval is inferred.
- This logic is guide-driven, with regression coverage for other source IDs and source ranges—not a Last Timeline project-ID patch. Calling Preview or inspection Build applies it automatically.
- Corrected the misleading header action: **Make video** starts a render; **Download MP4** serves the latest completed file. Completed downloads now have an attachment endpoint, accurate missing-file errors, byte-range support, and an outside-frame direct-link fallback. A download does not queue a job or clear the session.

Source in/out instructions are applied deterministically. Prose-only spatial/privacy instructions are still review requirements, not a claim of precise pixel cropping or independent visual verification. Actual uploaded originals and the correct matching recording remain necessary. Updating this app copy does not recover a different preview's missing 19-media working state.

## New in v0.4.0 — a simple first-draft path

**Choose files → Preview my draft → Make downloadable video.** The default Episode setup screen no longer leads with mode selectors, 44 sign-offs or a separate rebuild step. Detailed source choices and final-publication controls remain behind **More settings**.

- Quick source selection automatically links unique IDs, rebuilds inspection and opens the first real visual. The main preview action uses the newly returned project, not a stale React snapshot. Editing a blank/stale guide plan cannot silently count as a successful visual preview.
- Preview checks actual server file availability. Missing uploaded bytes are explained honestly, not treated as an approval problem. No usable source means an actionable error instead of a green all-placeholder success.
- Picture inspection can work before a narration recording is added; sound/export requires the matching recording. No speech is generated or silently substituted.
- The video action rebuilds as needed, renders an explicitly unreviewed draft with visible gap cards, opens the encoded player and exposes Download. Final-publication sign-offs do not block inspection.
- Project setup auto-saves to browser IndexedDB. A saved JSON can be downloaded even when all API calls fail. It contains **metadata/references, not media bytes**; browser/site storage is not a promise of cross-device or permanent recovery. A newer browser copy is not overwritten by older server metadata.
- Explicit finish-session cleanup removes this server's owned working copies and its local setup cache only after the user confirms downloads are saved. Computer originals are untouched.

A real S01 public-reference photo from the supplied guide is loaded in the prepared 44-cue case for internal source inspection, privacy-cropped to exclude the background child. Its documentary reuse is **not** cleared, no review is inferred, no actual narration has been received here, and no real-case documentary has been rendered. This does not restore the former 19-file session shown in screenshots.

## New in v0.3.6 — cross-case isolation

Shared features are not tied to The Last Timeline: alternatives, source selectors, imported timing/caption handling, inspection/final review controls, upload progress/limits, backup and explicit cleanup apply to future projects using supported guide structure.

The reusability audit removed a legacy magic `S02`/chapter-3 restriction. Source IDs have no global editorial meaning. Restrictions are now read from the current guide's whole-episode/chapter boundaries, source-library exclusions and placement Care, together with the producer's residential-imagery flag. The Last Timeline's actual S02 exclusion remains enforced because its own guide declares it; another case can use S02 for entirely different footage.

Fourteen cross-case regressions cover other source IDs, other chapters, whole-episode restrictions, source/placement exclusions and isolation between projects. This is not a claim of automatic semantic understanding of arbitrary prose or visual content. Clear rules and final human review are still required.

## New in v0.3.5 — validated against the updated 44-placement guide

- Markdown reference links ending in source IDs now retain **each source's own preview clock**. A semicolon, `alternative`, `alternatively`, optional extension and follow-up are no longer conflated.
- The funeral conditional correctly links its named portrait S01; trial alternatives use S17's 5–9s and 20–24s windows, not the FOX windows. Derived portrait/courtroom labels do not falsely identify a portrait as funeral video or generic court footage as Sinardi speaking.
- C34's ban on replacing a 2024 hearing with 2026 footage stays intact. S26's follow-up is recorded separately from S25, and S20 is an optional manual source, not a required download. The single-source slot does not silently auto-splice follow-ups.
- Original source Markdown/script/captions remain unchanged. The new prepared **The Last Timeline — updated 44-placement guide** case contains documents and timing metadata only: no recovered media, narration or real-case export is claimed.

The exact supplied guide is retained at `examples/the-last-timeline/editing-guide-44.md`; the earlier 43-placement example is not overwritten. Case-specific regression and browser audits are in QA. See the user-facing `The-Last-Timeline-Guide-Check.md` in the workspace root for the replacement table and next small real-file test.

## New in v0.3.4 — alternatives, clear reviews, real upload progress

- Guide-scoped **Automatic / Main / Alternative** selection per placement. A missing/unusable main can use a named, linked, guide-permitted alternative; user choices are validated against the guide. Text-only visual rules require an explicit matching choice rather than random substitution.
- Explicit placement/source-library alternative fields and positive local conditional rules are read. Negated/global research mentions do not become substitution permissions. Main/alternative source clocks, labels and review records stay separate.
- The counter now says **Final placement sign-offs** and explicitly explains that zero is okay for inspection. Timing/transcript/caption/placement controls have plain-language help; sign-offs do not perform synchronization or import visuals.
- **Real XHR upload progress** displays bytes and percentage, followed by a distinct media-processing phase. The bar is brought into view. Visible current limits: **10 GB per media file (MAX_UPLOAD_MB, since v0.5.2), 30 files per batch**; oversized/count-invalid selections are rejected before upload.
- Sub-second remaining gaps use millisecond display, not a misleading 0:00 label.

Read **[GUIDE-ALTERNATIVES.md](GUIDE-ALTERNATIVES.md)**. The actual updated 44-placement guide has not yet been supplied in this workspace; do not claim the user's two specific missing sources have been resolved from synthetic tests alone.

## New in v0.3.3 — see the edit before publication checks

- **Inspection draft** mode shows explicitly linked but unapproved source candidates instead of requiring legal/editorial sign-off before seeing any footage. Disclosures are visible in the timeline and burned into inspection MP4s; final export remains blocked until genuine reviews and a reviewed-plan rebuild.
- Source rows have a visible **Preview uploaded video/image** action. Unique source-ID filenames auto-link after upload, without inferring approvals.
- Valid source windows loop within their own scene to cover the narration span; playback never reads past the reviewed crop. Opening-source samples are explicitly disclosed, mismatched excerpt clocks are not guessed, and known restricted chapters/required stops remain blocked. Exact shot identity, privacy and other Care requirements still require human review.
- **View timeline** opens on the first real visual. **Review & export** plays the actual encoded MP4 inline before download.
- **Save backup** downloads current browser project metadata even if the API is unavailable. It does not contain media. Session cleanup requires explicit confirmation that downloads are saved and only removes that project's server-side copies/jobs/exports.
- Corrected the preflight warning that incorrectly labeled imported caption blocks as word-count estimates. Footage assignment is no longer mislabeled as factual source sign-off.

Read **[INSPECTION-WORKFLOW.md](INSPECTION-WORKFLOW.md)** for candidate selection, inspection versus reviewed exports, backup, and cleanup. This update does not claim to restore the user's previous 21-media working session or verify a real documentary's acoustic/editorial accuracy.

## New in v0.3.2 — easy-to-find timestamp input

- A dedicated **Narration timestamps (SRT / JSON)** panel is directly below the four audio/document cards, with a persistent **Upload SRT / JSON** button. It is no longer buried in Finished narration.
- A **SRT / JSON timestamps** shortcut at the top scrolls straight to it. Attached filenames explicitly say **Attached to this project**; imports are per episode.
- The Source files section explicitly states that guide links are references, **not automatically downloaded media**. Upload actual authorized footage/photos; full originals and original filenames can be used.
- The interface displays **v0.3.2**, and CSS/script URLs are versioned to make stale-browser-cache issues easier to spot.
- This is a code/UI update. No existing project, audio, guide, source binding, or export is automatically replaced. See **[TIMESTAMP-INPUTS.md](TIMESTAMP-INPUTS.md)**. The optional code-only updater preserves `data/` rather than replacing it with example data.

## New in v0.3.1 — CapCut timing + optional exact-caption track

- Import a full CapCut `draft_info.json` (up to 32 million characters), then its matching SRT, in either order. `.srt.md` uploads are accepted when their content is SRT. Only sanitized caption/timing data and an audio **basename** are retained; device IDs and local paths are not copied into the project.
- Relative word-unit milliseconds are placed on the segment's microsecond timeline. A date/phrase may be one timed unit: no interior start is labeled exact. Single-word substitutions are explicit **review candidates**, not approved matches or acoustic alignment.
- SRT blocks, including continuous-caption holds, are preserved in the sidecar. Burn-in caption fragments follow the same clock across visual cuts. Empty imported intervals never regenerate estimated captions. **Captions OFF changes visibility only**, not guide cuts or the narration clock.
- Transcript differences have a visible review panel and separate producer sign-off. Files with mismatched starts are rejected instead of globally shifted; mismatched recording duration is flagged instead of stretched.
- **The Last Timeline now has the two supplied timing exports loaded:** 390 caption blocks, 2,353 timed units, 43 proposed cue starts (35 normalized matches + 8 text-substitution candidates), a 15:03.533 exported clock, and a **56-scene all-gap timed plan**. Actual narration, music, and footage are still missing. Its original script/guide are unchanged; it is not a finished video.

See **[CAPCUT-TIMING.md](CAPCUT-TIMING.md)** for this input audit, limits, and the next required file.

## New in v0.3 — the supplied episode-pack workflow

Open **The Last Timeline → Episode setup** in the included workspace. Its user-supplied script and real-footage guide are already loaded in separate cards; **no narration, music, or source media has been supplied**. The two original uploads remain unchanged. See **[EPISODE-WORKFLOW.md](EPISODE-WORKFLOW.md)** for the practical, nontechnical walkthrough.

- Separate inputs for **finished narration, background music, narration script, editing guide, optional SRT/word timings, and actual source files**. A guide cannot silently overwrite the script.
- Local **At / Show / Preview / Label / Care** parsing in the supplied guide's format. The supplied pack has **2,366 spoken words, a hook + 12 chapters, 43/43 matching phrases, 24 references, and 15 sources used by placements**.
- Explicit source-ID bindings (including **S01**, not S1), filename suggestions, per-file reuse notes/attestations, and per-placement exact local in/out and Care/context reviews. No imported source or permission is automatically approved.
- Guide-aware planning: source/date labels, muted source audio, explicit stop requirements for context switches, residential-source restrictions in chapter 3, no unrelated substitutions, and **marked gap cards only for placements with no usable file** (a short crop loops within its own scene instead of being padded with unrelated footage).
- The uploaded voice is the continuous master. Guided renders require that real recording, preserve its full order/runtime, and reject stale plans, altered guide timing, unapproved sources, or out-of-range footage. Source files cannot masquerade as the voice/music role. There are no silent guide-documentary exports.
- Music loops and ducks under the voice. Local commands include **“set music to 8%”**, look changes, captions, and titles. Destructive guide timing/story commands are rejected; revise guide cues in Setup and rebuild instead.
- Plans without audio are allowed, but rendering stays disabled. The included **56-scene timed plan has no media**, uses the supplied CapCut clock rather than the historical 145-wpm estimate, and is not a documentary. The exact recording must still be uploaded and checked.
- The exported **frozen episode plan** records cue phrases, exact file windows, labels, Care rules, linked files, recorded reuse notes, and visual gaps alongside the existing handoff files.

**No AI key is needed for this path.** This version does not download YouTube/news footage, request licenses, semantically identify people/places, automatically crop/blur privacy details, or implement cleared broadcast inserts between narration paragraphs. Supply safe authorized files and review context yourself. Free-text editing-brief notes are recorded, not arbitrarily executed.

### Start with your supplied inputs

1. Open the live app, switch to **The Last Timeline**, and click **Episode setup**. A fresh browser normally opens this project by default.
2. Add your **finished narration** in card 1 and optional **background music** in card 2. The script and editing guide in cards 3 and 4 are already present.
3. Import the actual authorized source clips/photos. Match names such as `S03.mp4` or link each source manually. Record reuse notes and review each cue's exact local window, label, and Care instructions.
4. Check the proposed cue positions and transcript differences against the voice; optionally import the matching CapCut JSON + SRT, then **Preview / Rebuild episode plan**.
5. **View timeline** or **Create review video**. If coverage is incomplete, explicitly allow visibly marked gap cards for an internal review-only MP4. The app never invents the missing real footage.
6. Watch the whole MP4 and resolve factual, source, privacy/context, timing, rights, and picture/sound checks before considering a final export. Structural preflight and producer attestations are not independent verification or legal clearance.

For the next episode, use **New project → Narration + media** and supply the same separate inputs. Other guide formats need adaptation; the parser is not a general semantic understanding engine.

### Retained from v0.2

- **Produce draft:** a guided, resumable run from the material you have. It assembles scenes, fills missing visual assignments from your imports, reuses or explicitly generates narration, and queues a real review render.
- **Human review stops:** topic research stops for source review; AI-written scripts stop for producer approval before narration. No source is marked reviewed automatically.
- **Per-run paid consent:** paid work is off by default, needs a connected key and explicit approval for that run, and has a configurable narration-character ceiling. This is not a currency budget or a cap on other provider charges. Saved stages are reused on the next run; consent resets when reopening the production dialog.
- **Stronger preflight:** unresolved factual markers, missing source IDs, missing files or rights notes, narration bounds, script approval, and editorial sign-offs. Final rendering stays locked when blocking checks fail.
- **A portable claim trail:** `[S1]`, `[S1, S2]`, and related source references survive assembly and scene edits. Edit a scene's source IDs and chapter label in its inspector.
- **Publication handoff:** every new export includes its frozen preflight report, chapter draft, and publication checklist alongside the MP4, SRT, source notes, and project snapshot. These are aids for a producer—not a publishing or legal-clearance service.

### Explore the unchanged fictional sample

1. Open the **Casefile Studio** live preview.
2. Switch projects and explore **The Blackwater tapes**, the clearly labeled fictional sample. It contains AI-created illustrative scenery, no real case facts, and no spoken narration.
3. In **Edit**, select a scene, change its duration, drag a trim handle, or split it at the playhead.
4. Type **“use the archive look”** or **“set scene 2 to 12 seconds”** into the direction box. These commands work without an AI key. Undo restores the previous saved edit.
5. Open **Review & export**. A real, approximately 88-second **720p silent sample MP4** has already been rendered in this workspace and can be downloaded from the export history.
6. Open **Produce draft** to inspect the production path and deliberate review stops. Use **Preflight checks** in Review to see what still prevents a final export.
7. Create a **New project** for your actual material. Do not repurpose the fictional demo for real case research; its fictional disclosure is deliberately retained in rendered files.

## What works now

| Feature | Status / requirements |
|---|---|
| Project creation, autosave, and reload persistence | Local JSON files on the server |
| Four project entry points | Topic, finished script, narration + media, raw footage |
| Source library and producer review | Manual source links, offline records, producer-verified notes, scene-level source IDs |
| Guided production | Available-stage runner; pauses/resumes at source, script, media, consent, and connection gates |
| AI-script approval | Text + cited-source fingerprint; substantive text/source edits require fresh producer approval |
| Script-to-scene assembly | Local paragraph/sentence splitting, estimated timing at 145 wpm |
| Media import | Images, video, audio, TXT, and Markdown |
| Visual assignment | Episode Setup: exact guide source bindings + reviewed ranges; nonguide legacy assembly: filename matching/rotation |
| Scene editing | Reorder, duration, source in-point, split, left/right trim, titles, motion, transitions |
| Editable look | Noir, archive, natural |
| Captions | Guided imported SRT/CapCut blocks preserved; visibility optional. No-import fallback remains estimated. |
| Audio | Uploaded narration/music; actual waveform extraction; approximate browser playback |
| Render engine | Real FFmpeg H.264 MP4, 24 fps, 480p / 720p / 1080p, optional 2K (1440p) and 4K (2160p) since v0.4.96, AAC when audio is present |
| Export audio processing | Guide: unchanged continuous voice with music ducking/looping/fades and mix limiting; legacy: also narration leveling |
| Scene/audio linkage | Guide projects: continuous preserved master; legacy nonguide projects: source slices follow scene reordering/trimming |
| Export artifacts | MP4, SRT, source/rights notes, project snapshot, preflight Markdown/JSON, chapters, and publication checklist |
| Draft/final gate | Watermarked drafts; editorial preflight required for final export; missing media blocks all renders |
| Local text commands | Captions, titles, look, music level; scene duration/move are restricted to nonguide projects |
| AI research, writing, narration, transcription, creative direction | Optional provider adapters; requires a separately billed API key |

**What is not automatic:** the app does not find and license a complete set of true-crime visuals or music. You must provide/clear the assets. It also does not independently verify case facts, do legal clearance, or reliably make every creative decision a professional editor would make.

## Optional AI connection

Open **Settings / Connect AI** and enter an **OpenAI API key in the app's private connection field**, not in the conversation.

- The API key is held in server memory for that browser session. It is never written to project JSON, media, export manifests, or browser storage.
- An opaque session token is stored in `sessionStorage`; this is not the API key. The same-origin session header supports embedded live previews where third-party cookies are blocked.
- Restarting the server disconnects the key. Disconnecting does not cancel an AI request already in progress.
- Account/model access and API billing are separate from any chat subscription.
- Research sends the topic to the provider's web-search tool. Writing/direction send the relevant text and asset metadata. Narration sends script text. Transcription sends the selected audio in compressed chunks.
- No paid AI calls were made while building the sample. Live paid-provider operations are **wired but not credential-tested**; adapter behavior is covered by mocked-response tests.

Defaults: Responses API with `gpt-4.1` for writing/editing and web research; `whisper-1` for segment-timed transcription; Speech API with `gpt-4o-mini-tts` / `onyx` for narration. Model fields are editable in Settings.

**Provider lifecycle warning:** the provider documentation retrieved on 23 October 2026 says the current Speech API model defaults are scheduled to shut down on **6 January 2027**. The narration adapter will need migration to the provider's replacement workflow before then; changing the model name alone may not be enough. The adapter lives in `ai.py`.

Provider references:
- https://developers.openai.com/api/docs/guides/tools-web-search
- https://developers.openai.com/api/docs/guides/text-to-speech
- https://developers.openai.com/api/docs/guides/speech-to-text

### Use legacy Produce draft (projects without an editing guide)

Open **Produce draft**, choose any source recording, and review the stage plan. **Fill missing visual assignments** preserves curated choices. Paid work and voice generation require separate explicit choices; the app never silently chooses paid narration. With no voice or visuals it stops, unless you explicitly allow a **silent picture draft** or **placeholder visuals** for review.

Click **Run available stages**. When the workflow pauses, use its **Open Research / Script / Edit / Settings** action to resolve the issue. Reopen Produce draft and approve any paid work needed for the next run. A finished run creates a watermarked MP4; it does not publish or clear the final review checks. Exports are snapshots, so rerun after making edits.

The following manual stage controls also remain available. Clicking a manual AI research/write/transcribe/narrate button directly requests provider work with the connected key; the guided run's paid-consent checkbox does not govern those separate manual actions.

### Workflow by starting material

**Topic only**
1. Enter a specific case name, location, and identifying context in Research.
2. Research the case with a connected API key.
3. Open original sources, record checked facts/context in the notes, and mark sources reviewed.
4. Draft from reviewed sources, then read and approve the AI script in Script before generating narration. The requested length is a target, not permission to pad with invented material.
5. Import licensed visuals and music. Review the scene assignments and source IDs.
6. Generate or upload narration; review the edit, run Preflight checks, and render.

**Finished script**
1. Paste the script or import a TXT/Markdown file.
2. Use blank lines between scene-sized paragraphs, usually 35–65 words.
3. Import your media, then Build timeline.
4. Add a voice track or generate narration. Generated voice lengths align the scene durations.

**Recorded narration + script / editing guide**
1. Use **Episode setup**, not Transcribe & assemble. See [EPISODE-WORKFLOW.md](EPISODE-WORKFLOW.md). No AI key is needed; import the script and guide separately and upload the finished voice/music.

**Recorded narration without an editing guide (legacy path)**
1. Use the existing media library to import files and select the voice track in the Audio panel or media details.
2. With an AI connection, use Transcribe & assemble for source-segment timing.
3. Alternatively, paste the matching script and build locally; timing is estimated and needs review.

**Raw footage / interview**
1. Import the recording.
2. Use Transcribe & assemble. This assembles a source-aligned timeline for the selected recording and replaces the current timeline; Undo is available.
3. Refine the sequence, add B-roll, and review every cut. This is not yet a multicamera editor or an automatic multi-interview documentary assembler.

## Run the source locally

Tested with Python 3.13, Node 20, and FFmpeg 7 on Linux. Python 3.11+ is recommended.

### 1. Install system tools

Install `ffmpeg` and `ffprobe`, with H.264, AAC, and libass/subtitle support. Install DejaVu Sans fonts for titles and captions.

Debian/Ubuntu:
```bash
sudo apt-get update
sudo apt-get install ffmpeg fonts-dejavu-core
```

macOS (no Docker needed; the DejaVu fonts bundled in `web/assets/fonts` are used when the system has none):
```bash
brew install python@3.12 ffmpeg
```
See `Local Runs.md` at the repo root for the full native setup, including bringing over data from the Docker volume.

### 2. Install Python dependencies
```bash
cd casefile-studio
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
```

### 3. Launch

The bundle includes prebuilt browser assets; Node is only needed to change/rebuild the UI.

```bash
./run.sh
# or:
python -m uvicorn app:app --host 0.0.0.0 --port 8000
```

Open `http://localhost:8000` in your browser. In a hosted preview, use its provided URL instead. The browser uses only relative API/media URLs—no browser-facing localhost backend calls.

### Rebuild the frontend
```bash
npm ci
npm run build
```
The frontend is React + Lucide icons, bundled by esbuild. Its font, CSS, scripts, and sample image are served locally; no CDN is needed at runtime.

### Docker (private local test)

**On a Mac, double-click `Start Casefile.command`** in this folder (v0.4.94). It builds the app from
this folder, stops any older Casefile that is still running, starts the new one with your projects
(the `casefile-data` volume) and opens it in the browser. Because it builds every time, the app is
always the version of the folder you double-clicked. The first build takes several minutes; later
ones take seconds. If macOS says the file is from an unidentified developer, right-click it, choose
**Open**, then **Open** again (only the first time).

**`Clean Docker.command`** deletes Docker's old copies of the app (one is left behind after every
update) and its build cache, and shows the space before and after. It never deletes volumes, so your
projects stay; it checks that `casefile-data` is still there at the end. For the app's own cache and
finished videos, use **Free up space** on the app's start page (beside the project count): cache,
leftover work folders, old job records, old safety copies and files no project uses are ticked; the
finished renders and re-cuts are listed with their size, and only the ones you tick are deleted.

By hand:

```bash
docker build -t casefile-studio .
docker run --rm -p 127.0.0.1:8000:8000 -e PORT=8000 -v casefile-data:/app/data casefile-studio
```

Never run `docker system prune --volumes` or `docker volume prune`: they delete `casefile-data`,
and every project with it.

The Docker image excludes the workspace data. It creates the fictional demo on first run; render its sample export if you want one inside that installation.

## Tests and verification

```bash
pip install -r requirements-dev.txt
python -m pytest -q tests
```

**92 passing regression tests** cover the original editor plus guided production, paid-consent/connection safeguards, character caps, review stops, cancellation/error preservation, stage reuse, recording selection and source alignment, AI approval/invalidation, source preservation, missing rights/files, voice bounds, export artifacts, and real FFmpeg renders. Provider responses are mocked. New Episode tests parse both supplied documents, exercise explicit roles, permission/context/range guards, word/SRT clocks, stale-plan/tamper rejection, full contiguous narration, and guide labels. A real short guide render verifies that source audio is muted and the narration tail survives; the legacy integration test still verifies reordered narration by output frequency.

Optional browser smoke test against a running server:
```bash
python -m playwright install --with-deps chromium
python tests/browser_smoke.py
python tests/browser_production.py
python tests/browser_episode.py
```

**29 passing browser checks** (10 original + 8 legacy guided-production + 11 Episode Setup checks) cover the editor, real queued MP4 export/download, producer approval/invalidation, paid-stage gating, preflight navigation to a rights repair, final-export locking, automatic visual fill, frozen handoff downloads, persistence, and mobile layouts. No browser runtime errors were observed. The AI-origin text used to test approval UI is an explicitly simulated temporary fixture, not a live provider response.

Historical v0.2 long-form technical check (not rerun as a complete v0.3 guide-driven documentary):
```bash
python tests/long_render_check.py
```
A real **20-minute synthetic render passed in v0.2**: 60 scenes, 28,800 frames at 24 fps, 854×480 H.264/AAC, 12 video scenes, 8 moving-still scenes, captions, test-tone narration, and a music bed. Output duration was **1200.0 seconds**; the caption end and non-silent audio at the tail were verified. It took **207.94 seconds** on this sandbox for this particular media mix. This is **not** a 1080p performance promise, speech-sync assessment, real case documentary, production load test, or paid-provider validation. The test deletes its large synthetic fixtures/output after success and keeps `qa/long-form-validation.json`.

Also verified: the approximately 88-second 720p silent fictional demo, short real picture/audio test renders, and a short 1080p render. A complete **real 20–40 minute episode with live paid AI** still has **not** been end-to-end validated.

## Limits and professional-production work still needed

- **Single shared workspace, no user authentication.** Do not expose this prototype publicly or upload confidential evidence. Production needs authentication, per-user authorization, private object storage, signed downloads, retention/deletion controls, and an audit trail.
- Jobs run in a thread pool; one CPU render runs at a time. Interrupted jobs are marked after restart, not automatically resumed. Guided production can reuse already-saved stages when you explicitly run it again; it cannot recover an in-flight provider request. Cancellation/errors can still incur provider charges. Projects are read-only during non-render production jobs. A production system needs a durable queue, managed workers, quotas, and observability.
- CPU rendering can take substantial time for a 20–40 minute episode. The synthetic 480p test is only one measured media mix; no production performance or load guarantee is made.
- Import limit: **10 GB per file by default (`MAX_UPLOAD_MB` in `app.py`, or `CASEFILE_MAX_UPLOAD_MB`), 30 files per batch**. Project limit: **400 scenes**, up to **90 minutes** exported. Large camera masters may need external proxy/transcode storage.
- Supported output is **16:9** and **9:16**, up to **4K (2160p, since v0.4.96)**, at **24 fps**. No HDR, broadcast color management, multicam, ripple-edit parity with a professional NLE, or NLE interchange export is implemented.
- Browser monitor/mix is an approximate editing preview; the downloaded MP4 is authoritative. Export applies the selected subtitles/titles and music processing. Guide narration stays a continuous master; the legacy nonguide renderer also levels narration.
- Script-derived captions are estimated. Generated narration is scene-aligned, not word-aligned. Transcription gives source-segment alignment but still requires recognition/timing review.
- Creative AI narration rewrites detach the old voice track to avoid silently mismatching speech. Re-record or regenerate it.
- Build timeline is required after script-only edits; final export rejects unapplied script changes.
- Legacy automatic visual assignment is basic filename matching/rotation. Episode Setup uses the supplied guide IDs and reviewed source windows, but still does not semantically verify images, context, identities, or rights.
- Final export checks combine structural checks with producer attestations, **not** independent fact checking or legal clearance. Source links and rights notes do not prove truth or permission. The chapter draft may need grouping to meet YouTube chapter requirements; publication notes flag short/fewer-than-three chapter drafts.
- Media removed from a project is retained on disk so undo/history and existing manifests can still reference it. Production needs a deliberate retention/garbage-collection policy. Back up and delete the entire workspace data deliberately when appropriate.

## Project structure

```text
app.py                 FastAPI routes, sessions, jobs, shared export writer
storage.py             Atomic JSON persistence, scene assembly, demo seeding
renderer.py            FFmpeg rendering, audio processing, captions, media probing
ai.py                  Optional paid-provider adapters
production.py          Resumable guided stages, consent and review stops
editorial.py           Source trail, script approval, preflight, handoff notes
episode.py             Local guide/script/timing parsing, bindings, bounded planning
episodic workflow docs EPISODE-WORKFLOW.md + supplied examples/the-last-timeline/
web/src/main.jsx       React editing workspace
web/src/ProductionTools.jsx  Legacy guided production and preflight dialogs
web/src/EpisodeSetup.jsx     Separate-input guide-led Episode Setup screen
web/src/episode.css     Responsive Episode Setup additions
web/src/styles.css     Responsive local styles
web/src/production.css Guided production / editorial additions
web/assets/            Prebuilt UI, local font, illustrative sample image
data/projects/         Saved projects (no API keys)
data/media/            Uploaded/generated media
data/exports/          Actual MP4s and companion files
data/jobs/             Job status records
tests/                 API, production, browser, and long-form tests
qa/                    Verification reports (created by test runs)
```

The sample is fictional. Its AI-created scenery is illustrative, never case evidence. DM Sans is bundled under the SIL Open Font License; see `web/assets/FONT-LICENSE.txt`.
