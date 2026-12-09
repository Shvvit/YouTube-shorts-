#!/usr/bin/env python3
"""Generate a free local Piper Amy voiceover and mix it into the rendered Short."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "out"
RESEARCH = ROOT / "research"
MODEL = ROOT / "models" / "en_US-amy-medium.onnx"
CONFIG = ROOT / "models" / "en_US-amy-medium.onnx.json"
NARRATION = RESEARCH / "narration.txt"
VIDEO = OUT / "short.mp4"
VOICE = OUT / "voiceover.wav"
FINAL = OUT / "short_final.mp4"


def probe_duration(path: Path) -> float:
    raw = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
        text=True, timeout=20,
    )
    return float(json.loads(raw)["format"]["duration"])


def main() -> None:
    for path in (MODEL, CONFIG, NARRATION, VIDEO):
        if not path.is_file():
            raise SystemExit(f"Voiceover input missing: {path}")
    text = NARRATION.read_text(encoding="utf-8").strip()
    if len(text.split()) < 15:
        raise SystemExit("Narration is unexpectedly short; refusing to create a silent/empty voice track.")

    subprocess.run(
        ["piper", "--model", str(MODEL), "--config", str(CONFIG), "--output_file", str(VOICE), "--sentence_silence", "0.12", "--noise_scale", "0.72", "--noise_w", "0.85"],
        input=text, text=True, check=True, timeout=180,
    )
    video_seconds = probe_duration(VIDEO)
    voice_seconds = probe_duration(VOICE)
    # Fit the complete narration to the rendered timeline instead of failing
    # when Piper is a little slower than the video. Keep the speed change subtle.
    target_voice_seconds = max(1.0, video_seconds - 0.35)
    tempo = max(1.0, voice_seconds / target_voice_seconds)
    if tempo > 1.15:
        raise SystemExit(
            f"Voiceover needs {tempo:.2f}x speed to fit {video_seconds:.2f}s video; "
            "refusing an excessively fast narration. Shorten the script or extend the video."
        )
    voice_filter = f"[0:a]volume=0.28[base];[1:a]atempo={tempo:.4f},volume=1.0[voice];"
    voice_filter += "[base][voice]amix=inputs=2:duration=first:dropout_transition=2[mix]"
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(VIDEO), "-i", str(VOICE),
            "-filter_complex", voice_filter,
            "-map", "0:v:0", "-map", "[mix]", "-c:v", "copy", "-c:a", "aac",
            "-b:a", "192k", "-movflags", "+faststart", str(FINAL),
        ],
        check=True, timeout=180,
    )
    print(
        f"Voiceover mixed: {voice_seconds:.2f}s source / {video_seconds:.2f}s video "
        f"/ atempo={tempo:.4f}"
    )
    print(f"Final video: {FINAL} ({FINAL.stat().st_size:,} bytes)")


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError, KeyError, ValueError) as exc:
        print(f"VOICEOVER ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
