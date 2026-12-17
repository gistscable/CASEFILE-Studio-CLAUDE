#!/usr/bin/env python3
"""Align an authoritative story script to narration audio and export SRT."""

from __future__ import annotations

import argparse
import json
import multiprocessing
import subprocess
import sys
from pathlib import Path

import stable_whisper


def emit(kind: str, **payload: object) -> None:
    print(
        "NYRA_PROGRESS:"
        + json.dumps({"type": kind, **payload}, ensure_ascii=False),
        flush=True,
    )


def validate_segments(segments: list[dict]) -> dict:
    gaps: list[float] = []
    overlaps: list[float] = []
    durations: list[float] = []

    for index, segment in enumerate(segments):
        start = float(segment["start"])
        end = float(segment["end"])
        durations.append(max(0.0, end - start))

        if index == 0:
            continue

        previous_end = float(segments[index - 1]["end"])
        difference = start - previous_end
        if difference > 0:
            gaps.append(difference)
        elif difference < 0:
            overlaps.append(abs(difference))

    return {
        "captionCount": len(segments),
        "wordCount": sum(len(segment.get("words") or []) for segment in segments),
        "firstStartSeconds": float(segments[0]["start"]) if segments else None,
        "lastEndSeconds": float(segments[-1]["end"]) if segments else None,
        "averageCaptionSeconds": (
            sum(durations) / len(durations) if durations else 0
        ),
        "longestCaptionSeconds": max(durations, default=0),
        "gapCount": len(gaps),
        "largestGapSeconds": max(gaps, default=0),
        "overlapCount": len(overlaps),
        "largestOverlapSeconds": max(overlaps, default=0),
    }


def format_srt_timestamp(seconds: float) -> str:
    milliseconds = max(0, round(seconds * 1000))
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, millis = divmod(remainder, 1000)
    return f"{hours:02}:{minutes:02}:{secs:02},{millis:03}"


def write_srt(path: Path, segments: list[dict]) -> None:
    blocks = []
    for index, segment in enumerate(segments, start=1):
        blocks.append(
            "\n".join(
                [
                    str(index),
                    (
                        f"{format_srt_timestamp(float(segment['start']))} --> "
                        f"{format_srt_timestamp(float(segment['end']))}"
                    ),
                    str(segment["text"]).strip(),
                ]
            )
        )
    path.write_text("\n\n".join(blocks) + "\n", encoding="utf-8")


def get_audio_duration(audio_path: Path) -> float | None:
    try:
        completed = subprocess.run(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(audio_path),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        return float(completed.stdout.strip())
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--audio", required=True)
    parser.add_argument("--script", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--model", default="small.en")
    parser.add_argument("--language", default="en")
    args = parser.parse_args()

    audio_path = Path(args.audio).expanduser().resolve()
    script_path = Path(args.script).expanduser().resolve()
    output_dir = Path(args.output).expanduser().resolve()

    if not audio_path.is_file():
        raise FileNotFoundError(f"Narration audio was not found: {audio_path}")
    if not script_path.is_file():
        raise FileNotFoundError(f"Story script was not found: {script_path}")

    script = script_path.read_text(encoding="utf-8").strip()
    if not script:
        raise ValueError("The story script is empty.")

    output_dir.mkdir(parents=True, exist_ok=True)
    emit("stage", stage="Loading alignment model", progress=5)

    model = stable_whisper.load_model(args.model)

    emit("stage", stage="Aligning script to narration", progress=15)
    result = model.align(
        str(audio_path),
        script,
        language=args.language,
        suppress_silence=True,
        verbose=False,
    )

    if result is None or not result.segments:
        raise RuntimeError(
            "The alignment engine did not return any timed words."
        )

    emit("stage", stage="Creating readable captions", progress=82)

    # Preserve the authoritative words while producing short, readable source
    # captions. These remain separate from NyRA's later visual-scene merging.
    (
        result
        .split_by_gap(0.45)
        .split_by_punctuation(
            [(".", " "), ("?", " "), ("!", " ")],
            min_words=4,
        )
        .split_by_duration(4.5, even_split=False)
        .split_by_length(
            max_chars=56,
            max_words=12,
            even_split=False,
        )
    )

    speech_srt_path = output_dir / "speech-captions.srt"
    capcut_srt_path = output_dir / "capcut-style-captions.srt"
    words_path = output_dir / "words.json"
    report_path = output_dir / "alignment-report.json"

    result.save_as_json(str(words_path))

    result_data = result.to_dict()
    segments = result_data.get("segments") or []
    write_srt(speech_srt_path, segments)

    continuous_segments = [
        {
            **segment,
            "start": float(segment["start"]),
            "end": float(segment["end"]),
        }
        for segment in segments
    ]

    for index in range(len(continuous_segments) - 1):
        continuous_segments[index]["end"] = float(
            continuous_segments[index + 1]["start"]
        )

    audio_duration = get_audio_duration(audio_path)
    if continuous_segments and audio_duration is not None:
        continuous_segments[-1]["end"] = max(
            float(continuous_segments[-1]["end"]),
            audio_duration,
        )

    write_srt(capcut_srt_path, continuous_segments)

    report = {
        "status": "completed",
        "engine": "stable-ts forced alignment",
        "model": args.model,
        "language": args.language,
        "audioFile": str(audio_path),
        "scriptFile": str(script_path),
        "speechSrt": str(speech_srt_path),
        "capcutStyleSrt": str(capcut_srt_path),
        "speechTiming": validate_segments(segments),
        "continuousTiming": validate_segments(continuous_segments),
        **validate_segments(segments),
    }
    report_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    emit(
        "complete",
        stage="Captions generated",
        progress=100,
        speechSrtPath=str(speech_srt_path),
        capcutStyleSrtPath=str(capcut_srt_path),
        wordsPath=str(words_path),
        reportPath=str(report_path),
        report=report,
    )
    return 0


if __name__ == "__main__":
    multiprocessing.freeze_support()

    try:
        raise SystemExit(main())
    except Exception as error:
        emit("error", stage="Alignment failed", message=str(error))
        print(str(error), file=sys.stderr)
        raise
