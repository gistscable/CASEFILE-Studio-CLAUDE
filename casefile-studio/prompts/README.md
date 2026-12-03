# Prompts (v3, 2026-11-24)

**Running the chats by hand, without the Case desk?** Start with `WORKFLOW-MAP.md`: every stage, what to paste and attach, and the checks to do yourself.

- `0_Gate_Reviewer_Prompt.md` — a second chat that checks every gate.
- `1_Script_Workflow_Prompts_A_B_and_C.md` — research, footage & soundbite map, script with Re-cut slots, locked package (incl. `recut_plan.md`).
- `2_Guide-Writer_Prompt_for_Casefile_Studio.md` — editing guide with its `## Soundbites` section, in the format `recut.parse` reads (a separate `recut_list.md` only on request).
- `6_SRT_JSON_Prompt.md` — Prompt 1: correct CapCut's SRT and JSON against the locked script, words only. After it comes the Guide-Writer prompt (there is no Prompt 2).

v3: soundbite-rich films. The producer sets the finished minutes and a soundbite share
(40, 50 or 60%); research collects the clips for it before writing; RC-01 and RC-02 are the cold open, played
back to back with no narration between. The CTA line comes after the promise and setup, before
Chapter 1. Since v0.4.95 a soundbite has no maximum length.

The Case desk pastes the files cut out of these documents (`script_prompt_a.md` …
`srt_json_fix.md`). After changing a full document, run `python prompts/extract.py`;
`tests/test_casedesk_v087.py` fails until the cut files match.

The three share one rule set; change them together. `tests/test_recut_delete.py` checks that the
recut_list.md format in the Guide-Writer prompt still parses.
