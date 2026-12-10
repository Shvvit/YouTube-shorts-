#!/usr/bin/env python3
"""Fail the workflow if the rendered Short has invalid or unexpected media properties."""
import json
import subprocess
from pathlib import Path

video = Path(__file__).resolve().parent / "out" / "short_final.mp4"
if not video.is_file() or video.stat().st_size < 100_000:
    raise SystemExit("Render check failed: short.mp4 is missing or unexpectedly small")

try:
    raw = subprocess.check_output(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "stream=codec_type,codec_name,width,height",
            "-show_entries", "format=duration",
            "-of", "json", str(video),
        ],
        text=True,
        timeout=20,
    )
    data = json.loads(raw)
except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as exc:
    raise SystemExit(f"Render check failed: ffprobe could not inspect the MP4: {exc}")

streams = data.get("streams", [])
video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
duration = float((data.get("format") or {}).get("duration") or 0)

if not video_stream:
    raise SystemExit("Render check failed: no video stream")
if (video_stream.get("codec_name"), video_stream.get("width"), video_stream.get("height")) != ("h264", 1080, 1920):
    raise SystemExit(f"Render check failed: expected H.264 1080x1920, got {video_stream}")
if not audio_stream or audio_stream.get("codec_name") != "aac":
    raise SystemExit("Render check failed: expected AAC audio stream")
if not 8 <= duration <= 60:
    raise SystemExit(f"Render check failed: duration {duration:.2f}s is outside 8–60 seconds")

# Analyze the encoded output, not the pre-mix TTS source. A valid AAC
# stream can still be practically inaudible, so enforce an audible target.
try:
    audio_check = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-i", str(video),
            "-af", "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json",
            "-f", "null", "-",
        ],
        text=True, capture_output=True, timeout=90,
    )
    marker = audio_check.stderr.rfind('"input_i"')
    if audio_check.returncode != 0 or marker < 0:
        raise RuntimeError(audio_check.stderr[-1200:])
    json_start = audio_check.stderr.rfind("{", 0, marker)
    audio_metrics = json.loads(audio_check.stderr[json_start:audio_check.stderr.find("}", marker) + 1])
    integrated_loudness = float(audio_metrics["input_i"])
    true_peak = float(audio_metrics["input_tp"])
except (OSError, subprocess.SubprocessError, ValueError, KeyError, json.JSONDecodeError, RuntimeError) as exc:
    raise SystemExit(f"Render check failed: audio loudness could not be verified: {exc}")

if not -18.5 <= integrated_loudness <= -14.5:
    raise SystemExit(
        f"Render check failed: integrated loudness {integrated_loudness:.2f} LUFS "
        "is outside the target range (-18.5 to -14.5 LUFS)."
    )
if true_peak > -0.5:
    raise SystemExit(f"Render check failed: audio true peak {true_peak:.2f} dBTP is too close to clipping.")

print(
    f"MP4 verified: H.264 1080x1920 + AAC, {duration:.2f}s, "
    f"{integrated_loudness:.2f} LUFS, {true_peak:.2f} dBTP, {video.stat().st_size:,} bytes"
)
