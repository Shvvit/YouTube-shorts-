"""Strict validation for generated YouTube Shorts files."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path


class VideoValidationError(RuntimeError):
    """Raised when an MP4 is incomplete, malformed, or below delivery specs."""


def _run(command: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, capture_output=True, text=True, check=False)


def _ratio(value: str) -> float:
    numerator, denominator = value.split("/", 1)
    denominator_value = float(denominator)
    if denominator_value == 0:
        raise ValueError("zero denominator")
    return float(numerator) / denominator_value


def validate_video(
    path: str | Path,
    expected_duration: float | None = None,
    *,
    min_width: int = 1080,
    min_height: int = 1920,
) -> dict:
    """Probe and fully decode an MP4 before it is saved or uploaded."""
    video_path = Path(path)
    if not video_path.is_file():
        raise VideoValidationError(f"MP4 does not exist: {video_path}")
    if video_path.stat().st_size < 10_000:
        raise VideoValidationError("MP4 is suspiciously small (under 10 KB)")

    probe = _run([
        "ffprobe", "-v", "error", "-show_streams", "-show_format",
        "-of", "json", str(video_path),
    ])
    if probe.returncode != 0:
        raise VideoValidationError(f"ffprobe failed: {probe.stderr[-1500:]}")
    try:
        metadata = json.loads(probe.stdout)
    except json.JSONDecodeError as exc:
        raise VideoValidationError("ffprobe returned invalid JSON") from exc

    streams = metadata.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)
    if video is None:
        raise VideoValidationError("MP4 has no video stream")
    if audio is None:
        raise VideoValidationError("MP4 has no audio stream")
    if video.get("codec_name") != "h264":
        raise VideoValidationError(f"Expected H.264 video, got {video.get('codec_name')}")
    if audio.get("codec_name") != "aac":
        raise VideoValidationError(f"Expected AAC audio, got {audio.get('codec_name')}")

    width, height = int(video.get("width", 0)), int(video.get("height", 0))
    if width < min_width or height < min_height:
        raise VideoValidationError(
            f"Resolution too low: {width}x{height}; required at least {min_width}x{min_height}"
        )
    if abs((width / height) - (9 / 16)) > 0.003:
        raise VideoValidationError(f"Video is not 9:16 vertical: {width}x{height}")

    try:
        fps = _ratio(video.get("avg_frame_rate", video.get("r_frame_rate", "0/1")))
    except (ValueError, ZeroDivisionError):
        fps = 0.0
    if fps < 24:
        raise VideoValidationError(f"Frame rate too low: {fps:.3f} fps")

    duration = float(metadata.get("format", {}).get("duration") or video.get("duration") or 0)
    if duration <= 0:
        raise VideoValidationError("MP4 has no valid duration")
    if expected_duration is not None:
        tolerance = max(0.75, expected_duration * 0.02)
        if abs(duration - expected_duration) > tolerance:
            raise VideoValidationError(
                f"Duration mismatch: expected {expected_duration:.2f}s, got {duration:.2f}s"
            )

    audio_duration = audio.get("duration")
    if audio_duration not in (None, "N/A"):
        if abs(float(audio_duration) - duration) > max(1.0, duration * 0.03):
            raise VideoValidationError(
                f"Audio/video duration mismatch: audio={float(audio_duration):.2f}s, video={duration:.2f}s"
            )

    decode = _run(["ffmpeg", "-v", "error", "-i", str(video_path), "-f", "null", "-"])
    if decode.returncode != 0 or decode.stderr.strip():
        raise VideoValidationError(
            f"Full MP4 decode failed: {(decode.stderr or 'unknown FFmpeg error')[-2000:]}"
        )

    return {
        "path": str(video_path),
        "width": width,
        "height": height,
        "fps": fps,
        "duration": duration,
        "video_codec": video["codec_name"],
        "audio_codec": audio["codec_name"],
        "size_bytes": video_path.stat().st_size,
    }
