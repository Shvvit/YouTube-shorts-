"""Production gate that applies real sampled-frame QA before a Short can upload."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .video_qa import VideoFrameQAError, VideoFrameQAReport, analyze_video
from .visual_qa import QAConfig


class ProductionVisualQAError(RuntimeError):
    """Raised when sampled frames indicate a serious visual defect."""


@dataclass(frozen=True)
class ProductionVisualQASummary:
    report: VideoFrameQAReport
    errors: tuple[str, ...]
    warnings: tuple[str, ...]

    @property
    def passed(self) -> bool:
        return not self.errors


def validate_production_video(
    path: str | Path,
    *,
    sample_count: int = 12,
    min_sharpness: float = 4.0,
) -> ProductionVisualQASummary:
    """Sample the final 9:16 MP4 and fail closed on blur/frozen-frame errors.

    Subject detection is not available in the current adapter, so this gate
    never claims that characters are visible or correctly framed. Structural
    video checks remain the responsibility of video_quality.validate_video.
    """
    if sample_count < 4 or sample_count > 60:
        raise ValueError("sample_count must be between 4 and 60")
    if min_sharpness <= 0:
        raise ValueError("min_sharpness must be positive")

    report = analyze_video(
        path,
        sample_count=sample_count,
        preview_width=360,
        config=QAConfig(
            expected_width=1080,
            expected_height=1920,
            min_sharpness=min_sharpness,
            min_luminance=12.0,
            max_luminance=243.0,
            max_clipped_fraction=0.20,
            min_subject_coverage=0.0,
            max_subject_coverage=1.0,
            duplicate_distance=2,
            max_frozen_run=2,
        ),
    )
    errors = tuple(
        f"{item.code}@{item.frame_index}: {item.detail}"
        for item in report.qa.findings
        if item.severity == "error"
    )
    warnings = tuple(
        f"{item.code}@{item.frame_index}: {item.detail}"
        for item in report.qa.findings
        if item.severity != "error"
    )
    return ProductionVisualQASummary(report, errors, warnings)


def require_production_visual_quality(path: str | Path) -> ProductionVisualQASummary:
    """Convenience gate used immediately before dry-run artifact/upload."""
    try:
        summary = validate_production_video(path)
    except (VideoFrameQAError, ValueError) as exc:
        raise ProductionVisualQAError(f"Visual QA could not complete: {exc}") from exc
    if not summary.passed:
        details = "; ".join(summary.errors[:8])
        raise ProductionVisualQAError(f"Visual QA rejected the video: {details}")
    return summary
