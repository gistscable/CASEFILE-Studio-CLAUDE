# Soundbites on the Edit page (v0.4.91)

Real voices can now go into the edit itself, so one export has the soundbites, the logo and the
captions. Before, they could only be added after the render, on the Re-cut page.

## What a soundbite does

At a point in your narration the narration stops, the clip plays with its own picture and sound,
then the narration carries on from a second point. The narrator's words between the two points are
left out, so each line is heard once, from the real speaker. Set both points to the same time to add
a clip without skipping anything. Everything after a soundbite moves later. The music dips under it.

Both narration points are times in your narration recording. The clip's "from" and "to" are times
inside the clip's file. Times are kept exactly as you type them (1:24.75 stays 1:24.75). The edit
cuts on whole video frames (1/24 s), as the rest of a guide edit does.

## Where you find them

The **Soundbites** lane on the Edit timeline, under Overlays (guide projects only). Each block shows
who speaks. A guide "Audio break:" shows in the same lane with a dashed edge (it is set in the guide).
A red marker shows a soundbite that is switched on but left out; click it to see why.

Open the Soundbites window with **+** on the lane, by clicking a block, or by right-clicking a
caption or the narration and choosing **Add soundbite here**.

## Ways to add them

1. **From the editing guide (the usual way).** The guide has a `## Soundbites` section holding the
   re-cut tables (cut points, the clips that will play, cutaways). Load the guide in Episode setup and
   its soundbites are in the lane: "Cut from" becomes "narration stops at", "Cut to" becomes
   "continues from", and each clip keeps its window, speaker, words and planned cutaways. Clips marked
   optional come in switched off. Loading the guide again keeps what you changed on soundbites already
   in. No other table in the guide is read as a soundbite. If the section cannot be read, the Issues
   list says so.
2. **Load my re-cut list** (optional). A separate `recut_list.md`, or a guide file, can still be loaded
   in the Soundbites window. A clip already in from the guide is not added twice.
3. **Guide audio breaks** appear in the lane by themselves.
4. **By hand:** **Add a soundbite**, or right-click a caption or the narration.

Then tick "I may play this clip's original audio" on each one you clear, or use the one tick for all
the soundbites that are on. Nothing plays until it is ticked.

## Each soundbite's settings

- The clip and its from/to times (a preview plays just that part).
- Where the narration stops and where it continues.
- Who speaks and their words. The words become the clip's captions; choose "No captions on this
  clip" to show none.
- A name card (name and who they are), on or off. Turning it on fills it in from "Who speaks".
- Cutaways: pictures over the speaker while their voice plays on. Clips of 12 seconds or more get
  automatic cutaways from your BASE- pictures, by the same rules as the Re-cut page. Add your own
  (a picture tag such as `V / portrait`, which rotates, or one BASE- picture), or switch any off.
- **I may play this clip's original audio.** Your decision, clip by clip; nothing ticks it for you.
  A soundbite without it is left out of the video, and the final export is blocked until you tick
  it or switch the soundbite off. Drafts still render.

**Hear it in the edit** saves, then plays the edit from two seconds before the soundbite. Change a
time and press it again.

## Rules

- A clip is at least half a second and at most 90 seconds long, and must be inside its file.
- At most 2 minutes of narration can be skipped by one soundbite.
- Soundbites cannot overlap: one cannot start inside the narration another one skips.
- A guide audio break inside skipped narration is left out with it (the Issues list says so).

## The Re-cut page

The Re-cut page stays, for a video finished somewhere else (a CapCut export, for example). When the
project already plays soundbites from the Edit page, it warns you: re-cutting a video rendered here
would add those clips twice.

Code: `soundbites.py`; `episode.build` (the narration is split at each soundbite and the skipped part
removed); `renderer.voice_graph` (the narration jumps over the skipped part) and the scene loop
(cutaways); `/soundbites` endpoints in `app.py`; `web/src/Soundbites.jsx`. Tests:
`tests/test_soundbites_edit.py`.
