#!/usr/bin/env python3
"""Generate a free local Piper Amy voiceover and mix it into the rendered Short."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys

from pathlib import Path

from languages import language_profile

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "out"
RESEARCH = ROOT / "research"
LANGUAGE = os.getenv("SHORTS_LANGUAGE", "en").strip().lower()
PROFILE = language_profile(LANGUAGE)
MODEL = ROOT / "models" / (PROFILE["piper_model"] + ".onnx")
CONFIG = ROOT / "models" / (PROFILE["piper_model"] + ".onnx.json")
NARRATION = RESEARCH / "narration.txt"
VIDEO = OUT / "short.mp4"
VOICE = OUT / "voiceover.wav"
FINAL = OUT / "short_final.mp4"
KOKORO_MODEL = ROOT / "models" / "kokoro-v1.0.int8.onnx"
KOKORO_VOICES = ROOT / "models" / "voices-v1.0.bin"


def pause_audio(duration_ms: int, sample_rate: int) -> list[float]:
    """Return exact digital silence for a bounded explicit narration pause."""
    if not 50 <= duration_ms <= 5000 or sample_rate <= 0:
        raise ValueError("Narration pause or sample rate is outside safe bounds.")
    return [0.0] * int(sample_rate * duration_ms / 1000)


def probe_duration(path: Path) -> float:
    raw = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
        text=True, timeout=20,
    )
    return float(json.loads(raw)["format"]["duration"])


def main() -> None:
    import numpy as np
    import soundfile as sf

    for path in (MODEL, CONFIG, NARRATION, VIDEO):
        if not path.is_file():
            raise SystemExit(f"Voiceover input missing: {path}")
    text = NARRATION.read_text(encoding="utf-8").strip()
    if len(text.split()) < 15:
        raise SystemExit("Narration is unexpectedly short; refusing to create a silent/empty voice track.")

    # Prefer Kokoro's more expressive neural voice when its verified model is
    # available; retain Piper as a deterministic, free fallback.
    if LANGUAGE == "en" and KOKORO_MODEL.is_file() and KOKORO_VOICES.is_file():
        from kokoro_onnx import Kokoro

        tts = Kokoro(str(KOKORO_MODEL), str(KOKORO_VOICES))
        chunks = []
        sample_rate = None
        cursor = 0
        for match in re.finditer(r"\[PAUSE:(\d{2,4})\]", text):
            segment = text[cursor:match.start()].strip()
            if segment:
                samples, current_rate = tts.create(
                    segment, voice="am_michael", speed=0.98, lang="en-us"
                )
                if sample_rate is not None and current_rate != sample_rate:
                    raise RuntimeError("Kokoro changed sample rate between narration segments.")
                sample_rate = current_rate
                chunks.append(np.asarray(samples, dtype=np.float32))
            if sample_rate is None:
                sample_rate = 24000
            chunks.append(pause_audio(int(match.group(1)), sample_rate))
            cursor = match.end()
        tail = text[cursor:].strip()
        if tail:
            samples, current_rate = tts.create(
                tail, voice="am_michael", speed=0.98, lang="en-us"
            )
            if sample_rate is not None and current_rate != sample_rate:
                raise RuntimeError("Kokoro changed sample rate between narration segments.")
            sample_rate = current_rate
            chunks.append(np.asarray(samples, dtype=np.float32))
        if not chunks or sample_rate is None:
            raise RuntimeError("Kokoro returned empty narration audio.")
        sf.write(VOICE, np.concatenate(chunks), sample_rate, subtype="PCM_16")
        voice_engine = "Kokoro am_michael"
    else:
        chunks = []
        sample_rate = None
        cursor = 0
        segment_index = 0
        for match in re.finditer(r"\[PAUSE:(\d{2,4})\]", text):
            segment = text[cursor:match.start()].strip()
            if segment:
                segment_path = OUT / f"voice-segment-{segment_index}.wav"
                subprocess.run(
                    ["piper", "--model", str(MODEL), "--config", str(CONFIG),
                     "--output_file", str(segment_path), "--sentence_silence", "0.20",
                     "--noise_scale", "0.68", "--noise_w", "0.80"],
                    input=segment, text=True, check=True, timeout=180,
                )
                audio, current_rate = sf.read(segment_path, dtype="float32")
                segment_path.unlink(missing_ok=True)
                if sample_rate is not None and current_rate != sample_rate:
                    raise RuntimeError("Piper changed sample rate between narration segments.")
                sample_rate = current_rate
                chunks.append(np.asarray(audio, dtype=np.float32))
                segment_index += 1
            if sample_rate is None:
                sample_rate = 22050
            chunks.append(pause_audio(int(match.group(1)), sample_rate))
            cursor = match.end()
        tail = text[cursor:].strip()
        if tail:
            segment_path = OUT / f"voice-segment-{segment_index}.wav"
            subprocess.run(
                ["piper", "--model", str(MODEL), "--config", str(CONFIG),
                 "--output_file", str(segment_path), "--sentence_silence", "0.20",
                 "--noise_scale", "0.68", "--noise_w", "0.80"],
                input=tail, text=True, check=True, timeout=180,
            )
            audio, current_rate = sf.read(segment_path, dtype="float32")
            segment_path.unlink(missing_ok=True)
            if sample_rate is not None and current_rate != sample_rate:
                raise RuntimeError("Piper changed sample rate between narration segments.")
            sample_rate = current_rate
            chunks.append(np.asarray(audio, dtype=np.float32))
        if not chunks or sample_rate is None:
            raise RuntimeError("Piper returned empty narration audio.")
        sf.write(VOICE, np.concatenate(chunks), sample_rate, subtype="PCM_16")
        voice_engine = "Piper " + PROFILE["name"] + " (" + PROFILE["piper_model"] + ")"
    video_seconds = probe_duration(VIDEO)
    voice_seconds = probe_duration(VOICE)
    # Scene durations are derived from narration length. Permit only a small
    # final timing correction in either direction; never let audio end far before
    # the last slide or accelerate speech to force a bad timeline to fit.
    target_voice_seconds = max(1.0, video_seconds - 0.12)
    tempo = voice_seconds / target_voice_seconds
    if not 0.88 <= tempo <= 1.12:
        raise SystemExit(
            f"Voiceover/timeline mismatch: source audio {voice_seconds:.2f}s, "
            f"video {video_seconds:.2f}s (required tempo {tempo:.2f}x; allowed 0.88–1.12). "
            "Adjust scene durations instead of speeding up or stretching the narration."
        )
    voice_filter = f"[0:a]volume=0.28[base];[1:a]atempo={tempo:.4f},volume=1.0[voice];"
    # TTS model output can be much quieter than expected. Normalize the final
    # mix to a Shorts-friendly integrated loudness while protecting true peaks.
    voice_filter += (
        "[base][voice]amix=inputs=2:duration=first:dropout_transition=2[mix];"
        "[mix]loudnorm=I=-16:TP=-1.5:LRA=11[normalized]"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(VIDEO), "-i", str(VOICE),
            "-filter_complex", voice_filter,
            "-map", "0:v:0", "-map", "[normalized]", "-c:v", "copy", "-c:a", "aac",
            "-b:a", "192k", "-movflags", "+faststart", str(FINAL),
        ],
        check=True, timeout=180,
    )
    print(
        f"Voiceover mixed: {voice_engine}; {voice_seconds:.2f}s source / "
        f"{video_seconds:.2f}s video / atempo={tempo:.4f}"
    )
    print(f"Final video: {FINAL} ({FINAL.stat().st_size:,} bytes)")


if __name__ == "__main__":
    try:
        main()
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError, KeyError, ValueError) as exc:
        print(f"VOICEOVER ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
