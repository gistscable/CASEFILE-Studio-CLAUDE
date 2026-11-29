"""Re-cut the files the Case desk pastes from the full prompt documents.

The full documents (0_, 1_, 2_, 6_) are the producer's wording; change those, then
run ``python prompts/extract.py``. tests/test_casedesk_v087.py checks they agree.
"""
from __future__ import annotations

import re
from pathlib import Path

HERE = Path(__file__).parent
SPLIT = {
    "0_Gate_Reviewer_Prompt.md": ["gate_reviewer.md"],
    "1_Script_Workflow_Prompts_A_B_and_C.md": ["script_prompt_a.md", "script_prompt_b.md", "script_prompt_c.md", "script_resume.md"],
    "2_Guide-Writer_Prompt_for_Casefile_Studio.md": ["guide_writer.md"],
    "6_SRT_JSON_Prompt.md": ["srt_json_fix.md"],
}


def blocks(text):
    return re.findall(r"^```[^\n]*\n(.*?)^```", text, re.S | re.M)


def extracted():
    out = {}
    for doc, names in SPLIT.items():
        found = blocks((HERE / doc).read_text(encoding="utf-8"))
        if len(found) < len(names):
            raise ValueError(f"{doc} has {len(found)} code blocks; {len(names)} expected.")
        for name, body in zip(names, found):
            out[name] = body.strip() + "\n"
    return out


if __name__ == "__main__":
    for name, body in extracted().items():
        (HERE / name).write_text(body, encoding="utf-8")
        print("wrote", name)
