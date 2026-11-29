# 6 SRT/JSON — correct the CapCut captions, then write the guide

These prompts are for a **future case**. The attached example guides are templates for presentation and workflow only—not sources of case facts, names, clips, timings, project length, scene counts, or audio-insert counts.

## How to use

1. Attach the new narration script, original CapCut SRT and draft JSON; paste **Prompt 1**. If the SRT was saved with a `.md` extension but contains SubRip captions, attach it as it is and ask for a usable `.srt` output.
2. After receiving the corrected SRT and JSON, attach them along with the new narration, this case's locked package (`script_v1_1.md`, `soundbite_sheet.md`, `footage_map.md`, `recut_plan.md`, `readaloud_and_setup.md`), the guide example (`editing-guide-example.md`) and the Editor Add-on, and paste the **Guide-Writer prompt** (`2_Guide-Writer_Prompt_for_Casefile_Studio.md`). If the same chat already has the narration, it can use that instead of asking for it again.

In Casefile Studio both steps sit in the Case desk, under **After recording: captions** (v0.4.87). Casefile can make the same correction itself, with no chat, and it checks a chat's corrected files: same cues, same timestamps, same JSON timing, IDs and tracks.

---

## Prompt 1 — Correct the CapCut SRT and JSON

```
I am attaching my final narration script, a CapCut-generated SRT and the matching CapCut draft JSON. Compare the caption text in both files with the narration and correct clear transcription mistakes: spelling, names, words and incorrect figures such as dates, ages and numbers. Use the narration as the reference, but do not rewrite it or force uncertain differences to match. If you cannot confidently tell what was spoken or make a correction without changing timing or segmentation, leave it unchanged and report it.

**Do not change timing.** Preserve every SRT cue number, cue order, division into cues, and every start and end timestamp exactly as supplied—including the first cue. In the JSON, preserve all project, audio, video, caption-segment and word-level timing values and arrays, FPS, IDs, track structure, media references and unrelated metadata. Do not add, remove, split or merge cues or timed word slots, or move narration. A continuous SRT cue end and a raw JSON caption-segment end may legitimately differ; do not force them to match.

Inspect the JSON structure first. Match each caption segment to the correct text material, and update the necessary representations of corrected text consistently—for example, recognized text, embedded `content` and `base_content`, and the existing word-text entries if those fields are present. Preserve the existing word start/end arrays and their lengths. Adjust text-character style ranges only if needed to accommodate corrected text; do not change the appearance or unrelated fields.

Work on copies. Return a usable **corrected** **`.srt`** **file** and a valid **corrected** **`.json`** **file**, leaving the originals and the narration script untouched. Compare input and output programmatically: verify all SRT timestamp lines and cue counts are unchanged; verify every JSON timing value, word-timing array, ID and track structure is unchanged; and check that the changed caption text is consistent across the SRT and JSON. Briefly report how many corrections were made, any unresolved differences, and whether the checks passed. If no audio was supplied, do not claim you listened to it.
```
