# Each line of a cinematic graphic on its own time (v0.4.97)

Nothing in your existing projects changes: media, narration, SRT, soundbites, edits and settings are untouched.
A graphic you have not touched looks and times exactly as before. It draws the same frames and uses the same
cache. Nothing is saved for it until you move one of its lines.

## 1. Lines: when each one comes in

Select a cinematic graphic (Motion, then a graphic in the list). Under **Timing, motion and sound**, after **Comes up
at** and **Goes at**, the new **Lines** section lists every line the design reveals:

| Design | Its lines |
|---|---|
| Steps, list, findings, digital evidence, money trail, messages | each item, step, finding or entry |
| Timeline | each date with its event |
| Legal outcome | the date, each charge, the outcome, the court, the judge |
| Turning point | the question, the answer (date), the event |
| Person file | each row, then the status |
| Distance and time window | from, to, distance, travel time, time window |
| Evidence | the finding, then its marked words |
| Quote, call | the quote |
| Key fact | lead-in, fact, follow-up |
| Other collections (football, combat, documentary, entertainment) | each line read from the graphic's own fields |

Each line shows **At m:ss.mmm**. By default this is when the narration says the line, to the millisecond.

- **Move one line:** type a time, step it by 0.1 s, or click **set to playhead**. Only that line moves: its reveal
  and its sound effect. Every other line stays on the narration, and the words on screen stay the same.
- **Exact:** times are kept to the millisecond, never rounded (12.4567 s is stored as 12.457 s).
- **Order:** a line stays between the lines before and after it, and never before the graphic comes up.
- **Long enough to read:** a line moved later keeps the graphic up long enough to read that line. The graphic never
  gets shorter because of a move. If you then set **Goes at** earlier, a line moved past the new end is brought
  back so it is still read before the graphic goes, but never earlier than its narration time.
- **Comes up at:** a moved line keeps its time when you change when the graphic comes up. The time is on the
  timeline, not relative to the graphic.
- **back to narration** (shown once a line is moved) puts the line back exactly. The graphic is then the same as
  if you had never moved it.
- **Comes up with the graphic:** a few lines have no time of their own because the design shows them as the
  graphic opens: a list's heading, a comparison's first statement when it opens the passage, and the first line of
  a few designs in other collections. They say so; move them with **Comes up at**.

**Preview = export.** The preview sends the graphic with its moved lines to the server. The server draws it from
the same word clock as the export (`cinematic.timeline`), and the frame cache key includes the moved lines. A test
moves every movable line of every design (170 lines) and checks the picture changes at that time.

## 2. "Use my editing guide for suggestions" (off unless ticked)

Under **Cinematic (story-aware)**, next to **Suggest cinematic graphics**. The box is saved with the project. When
it is ticked, **Suggest cinematic graphics** also reads the editing guide imported for the episode (its numbered
placements: **At**, **Show**, **Label**, **Care**):

- **Where:** the placement's **At** line is found in the narration.
- **Which type:** a graphic type named in its Show, Label or Care: "a timeline graphic", "map", "quote card",
  "person file", "on-screen findings". Short words such as "location", "messages" or "timeline" count only with a
  graphic word in the same sentence ("location card", "messages on screen"), because "location exterior" or "the
  case timeline" usually means footage. A placement that asks for "a motion graphic" or "a text card" without a
  type gets the best graphic the passage has.
- **Ruled out:** a type named after "no", "not", "never", "avoid", "without" or "instead of" is not put there.
  For example: "there is no need to make a fake message screen", "do not map a route".
- **Footage:** placements that describe footage (most of them) change nothing.
- **The words on screen still come only from your narration.** A guided graphic is the same graphic its sentences
  make without the guide. The guide only decides where it goes and which type. Its reason says "Your editing guide
  (C12): …".
- The other suggestions fill around the guided ones with the usual spacing.
- If no guide is imported, or the guide names no graphic, the message after suggesting says so.

## Files

- `cinelines.py`: the lines of each design, `line_at` (only moved lines), the moved word clock, and the length.
- `cineguide.py`: reads the guide's placements for where and which type.
- `cinematic.py`: `timeline`, `full_frames`, `normalise_item`, `retime` and `suggest(use_guide=…)`.
- `app.py`: `/motion/suggest` takes `use_guide` (or uses the saved box). An item saved before v0.4.97 gets its
  `lines` when the project is opened, without saving anything.
- `web/src/motion.js`: `cleanLineAt` and `cinematicDur`, the same rules as the server.
- `web/src/MotionPanel.jsx`: the **Lines** section and the box.
- Tests: `tests/test_v097.py`, `tests/js/motionLines.test.mjs`.
