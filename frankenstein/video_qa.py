"""Real MP4 frame sampler and image-metric adapter for Frankenstein visual QA.

Uses the existing free FFmpeg/ffprobe and Pillow dependencies. Subject detection
is explicitly reported as unavailable; no synthetic subject-coverage values are
inserted into the QA report.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import math
from pathlib import Path
import shutil
import subprocess
from typing import Sequence

from PIL import Image, ImageFilter, ImageStat

from .contracts import ContractError
from .visual_qa import FrameMetrics, QAConfig, QAReport, inspect_frames


class VideoFrameQAError(RuntimeError):
    """Raised when an MP4 cannot be probed or sampled safely."""


@dataclass(frozen=True)
class VideoFrameQAReport:
    source: str
    duration: float
    source_width: int
    source_height: int
    qa: QAReport
    subject_detection_available: bool = False


def _run(command: Sequence[str]) -> subprocess.CompletedProcess[bytes]:
    try:
        result = subprocess.run(command, capture_output=True, check=False)
    except OSError as exc:
        raise VideoFrameQAError(f"Unable to start {command[0]}: {exc}") from exc
    if result.returncode != 0:
        detail = result.stderr.decode("utf-8", errors="replace")[-1200:]
        raise VideoFrameQAError(f"{Path(command[0]).name} failed: {detail}")
    return result


def _probe(path: Path, ffprobe: str) -> tuple[float, int, int]:
    result = _run([
        ffprobe, "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height:format=duration",
        "-of", "json", str(path),
    ])
    try:
        data = json.loads(result.stdout.decode("utf-8"))
        stream = data["streams"][0]
        duration = float(data["format"]["duration"])
        width, height = int(stream["width"]), int(stream["height"])
    except (KeyError, IndexError, TypeError, ValueError, json.JSONDecodeError) as exc:
        raise VideoFrameQAError("ffprobe returned incomplete video metadata") from exc
    if not math.isfinite(duration) or duration <= 0 or width <= 0 or height <= 0:
        raise VideoFrameQAError("video duration or dimensions are invalid")
    return duration, width, height


def _dhash(image: Image.Image) -> str:
    pixels = list(image.convert("L").resize((9, 8), Image.Resampling.LANCZOS).getdata())
    value = 0
    for y in range(8):
        for x in range(8):
            value = (value << 1) | int(pixels[y * 9 + x] > pixels[y * 9 + x + 1])
    return f"{value:016x}"


def measure_frame(image: Image.Image, *, index: int, timestamp: float,
                  source_width: int, source_height: int) -> FrameMetrics:
    """Measure sharpness, exposure, clipping and perceptual hash on a decoded frame."""
    rgb = image.convert("RGB")
    gray = rgb.convert("L")
    edges = gray.filter(ImageFilter.Kernel(
        (3, 3), [0, 1, 0, 1, -4, 1, 0, 1, 0], scale=1, offset=128
    ))
    sharpness = ImageStat.Stat(edges).var[0]
    luminance = ImageStat.Stat(gray).mean[0]
    histogram = gray.histogram()
    total = max(1, sum(histogram))
    clipped = (sum(histogram[:3]) + sum(histogram[253:])) / total
    return FrameMetrics(
        index=index, timestamp=timestamp,
        width=source_width, height=source_height,
        sharpness=float(sharpness), mean_luminance=float(luminance),
        clipped_fraction=float(clipped), subject_coverage=None,
        subject_visible=None, perceptual_hash=_dhash(gray),
    )


def analyze_video(
    path: str | Path,
    *,
    sample_count: int = 8,
    preview_width: int = 360,
    ffmpeg: str = "ffmpeg",
    ffprobe: str = "ffprobe",
    config: QAConfig | None = None,
) -> VideoFrameQAReport:
    """Decode evenly spaced MP4 frames and run deterministic visual checks."""
    video = Path(path)
    if not video.is_file():
        raise VideoFrameQAError(f"MP4 does not exist: {video}")
    if sample_count < 1 or sample_count > 60:
        raise ContractError("sample_count must be between 1 and 60")
    if preview_width < 64 or preview_width > 1024:
        raise ContractError("preview_width must be between 64 and 1024")
    ffmpeg_path, ffprobe_path = shutil.which(ffmpeg), shutil.which(ffprobe)
    if not ffmpeg_path or not ffprobe_path:
        raise VideoFrameQAError("FFmpeg and ffprobe must both be installed and available in PATH")

    duration, width, height = _probe(video, ffprobe_path)
    preview_height = max(1, round(preview_width * height / width))
    metrics = []
    for index in range(sample_count):
        timestamp = duration * (index + 0.5) / sample_count
        result = _run([
            ffmpeg_path, "-v", "error", "-ss", f"{timestamp:.6f}", "-i", str(video),
            "-frames:v", "1", "-vf",
            f"scale={preview_width}:{preview_height}:flags=lanczos",
            "-f", "image2pipe", "-vcodec", "png", "pipe:1",
        ])
        try:
            from io import BytesIO
            with Image.open(BytesIO(result.stdout)) as frame:
                frame.load()
                metrics.append(measure_frame(
                    frame, index=index, timestamp=timestamp,
                    source_width=width, source_height=height,
                ))
        except Exception as exc:
            raise VideoFrameQAError(f"Could not decode sampled frame {index}: {exc}") from exc

    selected_config = config or QAConfig(
        expected_width=width, expected_height=height,
        min_sharpness=4.0, min_subject_coverage=0.0,
        max_subject_coverage=1.0, max_frozen_run=2,
    )
    return VideoFrameQAReport(
        source=str(video), duration=duration, source_width=width,
        source_height=height, qa=inspect_frames(metrics, selected_config),
        subject_detection_available=False,
    )
