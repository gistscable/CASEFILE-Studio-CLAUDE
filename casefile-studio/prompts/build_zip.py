"""Build downloads/casefile-workflow-prompts.zip from its sources, byte for byte.

    python prompts/build_zip.py

Every file in the zip is a copy of a file in this repository (ZIP_FILES). Change the
source, then run this; tests/test_v088.py fails while the zip and its sources differ.
The zip is deterministic (fixed dates and order), so an unchanged build leaves it unchanged.
"""
from __future__ import annotations

import zipfile
from pathlib import Path

APP = Path(__file__).resolve().parents[1]          # casefile-studio/
ZIP = APP.parent / "downloads" / "casefile-workflow-prompts.zip"
FOLDER = "Casefile workflow prompts/"
# name inside the zip -> source, relative to casefile-studio/
ZIP_FILES = {
    "00 READ FIRST - Workflow map.md": "prompts/WORKFLOW-MAP.md",
    "0_Gate_Reviewer_Prompt.md": "prompts/0_Gate_Reviewer_Prompt.md",
    "1_Script_Workflow_Prompts_A_B_and_C.md": "prompts/1_Script_Workflow_Prompts_A_B_and_C.md",
    "2_Guide-Writer_Prompt_for_Casefile_Studio.md": "prompts/2_Guide-Writer_Prompt_for_Casefile_Studio.md",
    "3_Editor_Add-on_for_Casefile_Studio.md": "prompts/3_Editor_Add-on_for_Casefile_Studio.md",
    "6_SRT_JSON_Prompt.md": "prompts/6_SRT_JSON_Prompt.md",
    "SCRIPT-WRITING-GUIDE.md": "SCRIPT-WRITING-GUIDE.md",
    "editing-guide-example.md": "examples/base-fill/editing-guide-example.md",
}
STAMP = (2026, 1, 1, 0, 0, 0)


def build(path: Path = ZIP) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, src in ZIP_FILES.items():
            info = zipfile.ZipInfo(FOLDER + name, STAMP)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, (APP / src).read_bytes(), compresslevel=9)
    return path


if __name__ == "__main__":
    out = build()
    print(f"wrote {out} ({out.stat().st_size:,} bytes, {len(ZIP_FILES)} files)")
