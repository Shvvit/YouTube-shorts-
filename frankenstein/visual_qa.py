"""Renderer-neutral visual QA for measured frames and sampled video timelines."""
from __future__ import annotations
from dataclasses import dataclass
import math
from typing import Iterable
from .contracts import ContractError

@dataclass(frozen=True)
class FrameMetrics:
    index: int
    timestamp: float
    width: int
    height: int
    sharpness: float
    mean_luminance: float
    clipped_fraction: float
    subject_coverage: float | None = None
    subject_visible: bool | None = None
    perceptual_hash: str = ""

@dataclass(frozen=True)
class QAConfig:
    expected_width: int = 1080
    expected_height: int = 1920
    min_sharpness: float = 35.0
    min_luminance: float = 18.0
    max_luminance: float = 238.0
    max_clipped_fraction: float = 0.12
    min_subject_coverage: float = 0.025
    max_subject_coverage: float = 0.88
    duplicate_distance: int = 2
    max_frozen_run: int = 3

@dataclass(frozen=True)
class QAFinding:
    code: str
    frame_index: int
    severity: str
    detail: str

@dataclass(frozen=True)
class QAReport:
    passed: bool
    checked_frames: int
    findings: tuple[QAFinding, ...]

def _hash_distance(first: str, second: str) -> int:
    if len(first) != len(second) or not first:
        raise ContractError("perceptual hashes must have equal non-zero lengths")
    try:
        return (int(first, 16) ^ int(second, 16)).bit_count()
    except ValueError as exc:
        raise ContractError("perceptual hashes must be hexadecimal") from exc

def inspect_frames(frames: Iterable[FrameMetrics], config: QAConfig = QAConfig()) -> QAReport:
    items = tuple(frames)
    if not items:
        raise ContractError("visual QA needs at least one sampled frame")
    if config.expected_width <= 0 or config.expected_height <= 0 or config.max_frozen_run < 1:
        raise ContractError("invalid visual QA configuration")
    findings = []
    previous_time = -math.inf
    frozen = 0
    previous_hash = None
    seen_hashes: list[tuple[int, str]] = []
    for frame in items:
        if frame.index < 0 or not math.isfinite(frame.timestamp) or frame.timestamp <= previous_time:
            raise ContractError("frame indices/timestamps must be valid and timestamps increasing")
        previous_time = frame.timestamp
        numeric = (frame.sharpness, frame.mean_luminance, frame.clipped_fraction)
        if any(not math.isfinite(value) for value in numeric):
            raise ContractError("frame metrics must be finite")
        if frame.subject_coverage is not None and not math.isfinite(frame.subject_coverage):
            raise ContractError("subject coverage must be finite")
        if frame.width != config.expected_width or frame.height != config.expected_height:
            findings.append(QAFinding("resolution", frame.index, "error", "unexpected frame dimensions"))
        if frame.sharpness < config.min_sharpness:
            findings.append(QAFinding("blur", frame.index, "error", "frame sharpness below threshold"))
        if frame.mean_luminance < config.min_luminance or frame.mean_luminance > config.max_luminance:
            findings.append(QAFinding("exposure", frame.index, "warning", "frame is too dark or too bright"))
        if not 0 <= frame.clipped_fraction <= 1 or frame.clipped_fraction > config.max_clipped_fraction:
            findings.append(QAFinding("clipping", frame.index, "warning", "too many clipped pixels"))
        # Subject coverage requires a detector or renderer-provided mask. None means
        # "not measured" and must never be treated as a successful detection.
        if frame.subject_coverage is not None:
            if not 0 <= frame.subject_coverage <= 1:
                raise ContractError("subject coverage must be between 0 and 1")
            if frame.subject_coverage < config.min_subject_coverage:
                findings.append(QAFinding("subject_missing", frame.index, "error", "main subject is missing or too small"))
            if frame.subject_coverage > config.max_subject_coverage:
                findings.append(QAFinding("framing", frame.index, "warning", "subject fills too much of the frame"))
        if frame.subject_visible is False:
            findings.append(QAFinding("subject_missing", frame.index, "error", "main subject is missing"))
        if previous_hash is not None and frame.perceptual_hash == previous_hash:
            frozen += 1
        else:
            frozen = 1
        if frozen > config.max_frozen_run:
            findings.append(QAFinding("frozen_video", frame.index, "error", "too many consecutive identical frames"))
        if previous_hash is not None and _hash_distance(previous_hash, frame.perceptual_hash) <= config.duplicate_distance:
            findings.append(QAFinding("near_duplicate", frame.index, "warning", "consecutive frames are almost identical"))
        for old_index, old_hash in seen_hashes:
            if frame.index - old_index > 2 and _hash_distance(old_hash, frame.perceptual_hash) == 0:
                findings.append(QAFinding("repeated_shot", frame.index, "warning", f"frame closely repeats frame {old_index}"))
                break
        seen_hashes.append((frame.index, frame.perceptual_hash))
        previous_hash = frame.perceptual_hash
    passed = not any(item.severity == "error" for item in findings)
    return QAReport(passed, len(items), tuple(findings))
