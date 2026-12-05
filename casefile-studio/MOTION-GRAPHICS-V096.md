# Motion graphics timed to the narration (v0.4.96)

The reference video (`More Motion Graphics Sample.mp4`) is only a style guide. Its look was rebuilt in code:
dark navy, a small label at the top, a thin progress line, calm quick fades and slides. The video itself is
never used as an overlay or template.

Nothing in your existing projects changes: media, narration, SRT, soundbites, edits and settings are untouched.
Graphics you already have look and time exactly as before until you change them.

## 1. Seven new designs, chosen by what the narration says

| When the narration has… | Design | Example |
|---|---|---|
| one short, strong fact | **Key fact** | "TWO ACCOUNTS" with a teal line |
| events in order ("First… Then… Minutes later…") | **Steps** (earlier lines dim) | |
| a counted list ("three items: a laptop, a knife…") | **List** (numbered, one at a time) | |
| a spoken quote with who said it | **Quote** (typed as it is said, gold bar) | |
| how people are linked (husband, brother…) | **People and links** | |
| a place (last seen at…, in town, state) | **Place** (pin and name) | |
| a piece of evidence and what it showed | **Evidence** (the finding marked word by word) | |

These join the existing ones (timeline, findings, comparison, legal outcome, digital evidence, turning point,
person file, call, messages, distance, money trail).

- **Exact timing.** Every word, date and name on screen appears when it is said. The time comes from your SRT
  or narration, to the millisecond. Preview and export use the same frames.
- **Only your words.** All text comes from your narration. A design that can't be filled from what is said is
  not offered.
- **The existing graphics come first.** The new designs only fill gaps. They never move or replace a graphic the
  app would have suggested before. The approved Javits plan only gained the father's quote. The sheriff plan is
  identical.
- **No repeats close together.** The same rules as before keep similar designs apart.

## 2. Each graphic's own controls (Motion panel → select a cinematic graphic)

Under **Timing, motion and sound**:

- **Comes up at / Goes at.** Type an exact time, step it, or set it to the playhead.
  - Moving the start does **not** move the words. Each word still appears when it is said.
  - An earlier start shows the graphic up to 3 seconds before its first word.
  - A later start shows the words already said all at once.
- **Entrance and exit.** As designed, fade, slide up or down, slide from the side, zoom, or wipe.
- **Entrance and exit speed.** 0.5× to 2×. This only changes how fast it comes in and goes out, never when the words appear.
- **Opacity.** 30% to 100%.
- **Layer.** −5 to +5. Higher is on top when two graphics overlap, in both preview and export.
- **Sound effects.** As designed, Subtle (quieter, no typing sounds), Only in and out, or Off, plus a volume of −12 to +6 dB.
  - The sounds still dip under every voice.
  - Changing only sound or layer does not redraw the graphic, so it's instant.

Look (font, size, colours, background, photo, position and scale), status (approve, draft), replace (make it
again), hide captions and remove all work as before.

## 3. Keeping graphics off faces, captions and labels

Turn on **Propose how each graphic is presented** in the Motion panel. Each graphic is now also checked for what
it would cover:

- **faces in your footage** (a small face finder, about 1 MB, runs on the server);
- your **logo**;
- **name cards**;
- **captions** (unless the graphic hides them);
- **stickers**.

What happens:

1. If it would cover something, it is made smaller and moved to the left or right side, wherever nothing is covered.
2. If neither side is free, it goes **full screen**.
3. If a name card is about to finish, the graphic **starts a moment later**, at the next pause. Its words stay in sync.
4. Each proposal shows what was checked ("Checked: nothing it would cover, no faces").

Nothing changes until you press **Apply**.

**Docker:** the face finder needs `onnxruntime` (about 40 MB; installed by the Dockerfile). Without it,
proposals still work, and the list says "Faces were not checked".

## 4. 2K and 4K export

The resolution lists now include:

- **1440p (2K):** 2560×1440, or 1440×2560 portrait;
- **2160p (4K):** 3840×2160, or 2160×3840 portrait.

The video bitrate grows with the size (about 22 Mb/s at 2K and 50 Mb/s on Mac hardware at 4K; otherwise the same
quality setting as 1080p). The app renders fewer scenes at once at these sizes so memory is not exhausted.
Graphics are drawn at the export size, so text stays sharp.

How long one 6-second graphic took to draw on the 2-core test machine:

| Size | Time | File |
|---|---|---|
| 1080p | 2.9 s | 2.7 MB |
| 2K | 20.5 s | 6.6 MB |
| 4K | 39.5 s | 14.6 MB |

Expect a whole episode at 4K to take several times longer than 1080p.

## 5. Checked

- The new designs were compared frame by frame with the reference video: same colours, layout, label and progress line.
- Face check: finds the face on `kenny.jpg`, `crump.jpg` and `javits.jpg`; none on the courthouse, candles, tracks or a blank picture.
- A graphic proposed over a face never touches the face box afterwards.
- Browser and server compute the same start and end in every case tested (`tests/js/motionFx.test.mjs`, `tests/test_v096.py`).
