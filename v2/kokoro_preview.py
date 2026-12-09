#!/usr/bin/env python3
"""Generate non-blocking Kokoro voice samples so narration can be compared by ear."""
from __future__ import annotations

import json
import time
from pathlib import Path

import soundfile as sf
from kokoro_onnx import Kokoro

ROOT = Path(__file__).resolve().parent
MODEL = ROOT / "models" / "kokoro-v1.0.int8.onnx"
VOICES = ROOT / "models" / "voices-v1.0.bin"
NARRATION = ROOT / "research" / "narration.txt"
OUT = ROOT / "out"


def main() -> None:
    for path in (MODEL, VOICES, NARRATION):
        if not path.is_file():
            raise SystemExit(f"Kokoro preview input missing: {path}")
    text = NARRATION.read_text(encoding="utf-8").strip()
    if len(text.split()) < 12:
        raise SystemExit("Narration is too short for a meaningful voice comparison.")

    OUT.mkdir(parents=True, exist_ok=True)
    tts = Kokoro(str(MODEL), str(VOICES))
    results = []
    for voice in ("am_michael", "af_heart"):
        started = time.monotonic()
        samples, sample_rate = tts.create(text, voice=voice, speed=1.0, lang="en-us")
        if len(samples) == 0 or sample_rate <= 0:
            raise RuntimeError(f"Kokoro returned empty audio for {voice}.")
        filename = f"voiceover_kokoro_{voice}.wav"
        output = OUT / filename
        sf.write(output, samples, sample_rate, subtype="PCM_16")
        duration = len(samples) / sample_rate
        results.append({
            "voice": voice,
            "file": filename,
            "sample_rate": sample_rate,
            "duration_seconds": round(duration, 2),
            "generation_seconds": round(time.monotonic() - started, 2),
        })
        print(f"Kokoro preview ready: {filename} ({duration:.2f}s)")
    (OUT / "voice_comparison.json").write_text(
        json.dumps(results, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
