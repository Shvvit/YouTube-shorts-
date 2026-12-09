"""Renderer-aware character visibility checks for sampled Three.js frames.

This validates geometric visibility metadata collected from the actual renderer.
It does not claim pixel-perfect segmentation or semantic object recognition.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import math
from pathlib import Path
from typing import Any


class SubjectVisibilityError(RuntimeError):
    """Raised when sampled render frames do not contain a measurable character."""


@dataclass(frozen=True)
class SubjectVisibilityReport:
    checked_samples: int
    visible_samples: int
    warning_samples: int
    duration: float
    checked_interactions: int = 0


def _finite_number(value: Any, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise SubjectVisibilityError(f"{label} must be numeric")
    result = float(value)
    if not math.isfinite(result):
        raise SubjectVisibilityError(f"{label} must be finite")
    return result


def validate_character_visibility_manifest(
    manifest: dict[str, Any],
    *,
    expected_duration: float | None = None,
    min_coverage: float = 0.0025,
) -> SubjectVisibilityReport:
    """Require at least one on-screen, unoccluded character in every sample."""
    if not isinstance(manifest, dict) or manifest.get("schema_version") != 1:
        raise SubjectVisibilityError("Unsupported or missing renderer QA manifest schema")
    duration = _finite_number(manifest.get("duration"), "duration")
    if duration <= 0:
        raise SubjectVisibilityError("duration must be positive")
    if expected_duration is not None:
        expected = _finite_number(expected_duration, "expected_duration")
        if expected <= 0 or abs(duration - expected) > max(0.75, expected * 0.02):
            raise SubjectVisibilityError("renderer QA manifest duration does not match the final video")
    width, height = manifest.get("width"), manifest.get("height")
    if not isinstance(width, int) or not isinstance(height, int) or width < 1 or height < 1:
        raise SubjectVisibilityError("renderer QA manifest dimensions are invalid")
    samples = manifest.get("samples")
    if not isinstance(samples, list) or len(samples) < 2:
        raise SubjectVisibilityError("renderer QA manifest needs at least two frame samples")
    previous_time = -1.0
    visible_samples = 0
    warning_samples = 0
    checked_interactions = 0
    for index, sample in enumerate(samples):
        if not isinstance(sample, dict):
            raise SubjectVisibilityError(f"sample {index} is not an object")
        timestamp = _finite_number(sample.get("time"), f"sample {index} time")
        if timestamp < 0 or timestamp > duration + 0.05 or timestamp <= previous_time:
            raise SubjectVisibilityError(f"sample {index} has an invalid or unordered timestamp")
        previous_time = timestamp
        expected = sample.get("expectedCharacters")
        characters = sample.get("characters")
        if not isinstance(expected, int) or expected < 1 or not isinstance(characters, list):
            raise SubjectVisibilityError(f"sample {index} has invalid character metadata")
        if len(characters) != expected:
            raise SubjectVisibilityError(f"sample {index} character count does not match its metadata")
        visible = 0
        for char_index, character in enumerate(characters):
            if not isinstance(character, dict) or not isinstance(character.get("visible"), bool):
                raise SubjectVisibilityError(f"sample {index} character {char_index} has invalid visibility")
            if not isinstance(character.get("inFrame"), bool):
                raise SubjectVisibilityError(f"sample {index} character {char_index} has invalid frame bounds")
            coverage = _finite_number(character.get("coverage"), f"sample {index} character {char_index} coverage")
            if not 0 <= coverage <= 1:
                raise SubjectVisibilityError(f"sample {index} character {char_index} coverage is outside 0..1")
            if character["visible"] and character["inFrame"] and coverage >= min_coverage:
                visible += 1
        if visible == 0:
            raise SubjectVisibilityError(
                f"no measurable character is visible at {timestamp:.2f}s (sample {index})"
            )
        visible_samples += 1
        if visible < expected:
            warning_samples += 1
        if "interactions" in sample:
            interactions = sample["interactions"]
            if not isinstance(interactions, list):
                raise SubjectVisibilityError(f"sample {index} interactions must be a list")
            for interaction_index, interaction in enumerate(interactions):
                label = f"sample {index} interaction {interaction_index}"
                if not isinstance(interaction, dict):
                    raise SubjectVisibilityError(f"{label} must be an object")
                if not isinstance(interaction.get("visible"), bool) or not isinstance(interaction.get("inFrame"), bool):
                    raise SubjectVisibilityError(f"{label} has invalid visibility metadata")
                distance = _finite_number(interaction.get("distance"), f"{label} distance")
                if distance < 0:
                    raise SubjectVisibilityError(f"{label} distance cannot be negative")
                if not interaction["inFrame"] or not interaction["visible"]:
                    raise SubjectVisibilityError(f"held prop is not visible at {timestamp:.2f}s")
                if distance > 0.28:
                    raise SubjectVisibilityError(f"hand-to-prop contact is broken at {timestamp:.2f}s")
                checked_interactions += 1
    return SubjectVisibilityReport(len(samples), visible_samples, warning_samples, duration, checked_interactions)


def require_character_visibility(
    manifest_path: str | Path,
    *,
    expected_duration: float | None = None,
) -> SubjectVisibilityReport:
    path = Path(manifest_path)
    if not path.is_file():
        raise SubjectVisibilityError(f"renderer QA manifest is missing: {path.name}")
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise SubjectVisibilityError(f"renderer QA manifest cannot be read: {exc}") from exc
    return validate_character_visibility_manifest(manifest, expected_duration=expected_duration)
