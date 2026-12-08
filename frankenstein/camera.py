"""Deterministic camera framing and visibility checks for vertical Shorts.

Coordinate convention matches world.py: x = left/right, y = up, z = depth.
Camera looks toward -Z by default. All distances use the scene's world units.
This is a renderer-independent prototype; no Three.js integration yet.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Sequence

from .contracts import ContractError


_EPS = 1e-7


def _finite(value: object, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ContractError(f"{field} must be a finite number")
    number = float(value)
    if not math.isfinite(number):
        raise ContractError(f"{field} must be a finite number")
    return number


def _vec3(value: object, field: str) -> tuple[float, float, float]:
    if not isinstance(value, (tuple, list)) or len(value) != 3:
        raise ContractError(f"{field} must contain [x, y, z]")
    result = tuple(_finite(v, field) for v in value)
    if any(abs(v) > 10000 for v in result):
        raise ContractError(f"{field} exceeds safe world bounds")
    return result


@dataclass(frozen=True)
class Subject:
    id: str
    center: tuple[float, float, float]
    size: tuple[float, float, float]


@dataclass(frozen=True)
class Obstacle:
    id: str
    minimum: tuple[float, float, float]
    maximum: tuple[float, float, float]


@dataclass(frozen=True)
class CameraConfig:
    aspect: float = 9 / 16
    vertical_fov: float = 42.0
    margin: float = 1.18
    safe_horizontal: float = 0.88
    safe_vertical: float = 0.86
    min_distance: float = 1.0
    max_distance: float = 80.0
    near: float = 0.1
    far: float = 200.0


@dataclass(frozen=True)
class CameraPlan:
    position: tuple[float, float, float]
    target: tuple[float, float, float]
    vertical_fov: float
    aspect: float
    distance: float
    visible_subjects: tuple[str, ...]
    shot: str


def _validate_subject(subject: Subject) -> tuple[float, float, float]:
    if not isinstance(subject.id, str) or not subject.id.strip():
        raise ContractError("subject.id must not be empty")
    center = _vec3(subject.center, f"subject {subject.id} center")
    size = _vec3(subject.size, f"subject {subject.id} size")
    if any(v <= 0 or v > 100 for v in size):
        raise ContractError(f"subject {subject.id!r} size must be positive and <= 100")
    return center


def _validate_obstacle(obstacle: Obstacle) -> None:
    low = _vec3(obstacle.minimum, f"obstacle {obstacle.id} minimum")
    high = _vec3(obstacle.maximum, f"obstacle {obstacle.id} maximum")
    if any(a >= b for a, b in zip(low, high)):
        raise ContractError(f"obstacle {obstacle.id!r} has invalid bounds")


def _segment_intersects_aabb(start, end, obstacle: Obstacle) -> bool:
    """Slab test against a padded obstacle; endpoint contact is considered blocked."""
    low = tuple(v - 0.12 for v in obstacle.minimum)
    high = tuple(v + 0.12 for v in obstacle.maximum)
    t_min, t_max = 0.0, 1.0
    for axis in range(3):
        delta = end[axis] - start[axis]
        if abs(delta) < _EPS:
            if start[axis] < low[axis] or start[axis] > high[axis]:
                return False
            continue
        a = (low[axis] - start[axis]) / delta
        b = (high[axis] - start[axis]) / delta
        if a > b:
            a, b = b, a
        t_min = max(t_min, a)
        t_max = min(t_max, b)
        if t_min > t_max:
            return False
    return True


def plan_camera(subjects: Sequence[Subject], *, shot: str = "medium",
                config: CameraConfig = CameraConfig(),
                obstacles: Sequence[Obstacle] = ()) -> CameraPlan:
    """Fit all subjects in a stable frontal 9:16 composition and reject occluded paths.

    Supported shot scales: close, medium, wide. Camera remains on +Z looking at
    the subject group. The result is deterministic and independent of frame rate.
    """
    if not subjects:
        raise ContractError("camera needs at least one subject")
    if shot not in {"close", "medium", "wide"}:
        raise ContractError(f"unsupported camera shot {shot!r}")
    if not 0.1 <= config.aspect <= 4:
        raise ContractError("camera aspect must be between 0.1 and 4")
    if not 10 <= config.vertical_fov <= 100:
        raise ContractError("camera vertical_fov must be between 10 and 100 degrees")
    if not 1.0 <= config.margin <= 2.5:
        raise ContractError("camera margin must be between 1 and 2.5")
    if not 0.2 <= config.safe_horizontal <= 1 or not 0.2 <= config.safe_vertical <= 1:
        raise ContractError("camera safe areas must be between 0.2 and 1")
    if not 0 < config.near < config.far:
        raise ContractError("camera clipping planes are invalid")

    ids = [subject.id for subject in subjects]
    if len(ids) != len(set(ids)):
        raise ContractError("camera subject IDs must be unique")
    centers = [_validate_subject(subject) for subject in subjects]
    for obstacle in obstacles:
        _validate_obstacle(obstacle)

    # Group bounds preserve every subject, not just the group center.
    min_x = min(c[0] - s.size[0] / 2 for c, s in zip(centers, subjects))
    max_x = max(c[0] + s.size[0] / 2 for c, s in zip(centers, subjects))
    min_y = min(c[1] - s.size[1] / 2 for c, s in zip(centers, subjects))
    max_y = max(c[1] + s.size[1] / 2 for c, s in zip(centers, subjects))
    min_z = min(c[2] - s.size[2] / 2 for c, s in zip(centers, subjects))
    max_z = max(c[2] + s.size[2] / 2 for c, s in zip(centers, subjects))
    target = ((min_x + max_x) / 2, (min_y + max_y) / 2, (min_z + max_z) / 2)

    vfov = math.radians(config.vertical_fov)
    hfov = 2 * math.atan(math.tan(vfov / 2) * config.aspect)
    half_h = (max_y - min_y) / 2
    half_w = (max_x - min_x) / 2
    depth_half = (max_z - min_z) / 2
    # Keep extra breathing room for close/medium/wide framing.
    shot_factor = {"close": 1.0, "medium": 1.22, "wide": 1.55}[shot]
    required = max(
        half_h / (math.tan(vfov / 2) * config.safe_vertical),
        half_w / (math.tan(hfov / 2) * config.safe_horizontal),
        0.5,
    ) * config.margin * shot_factor
    distance = max(config.min_distance, required + depth_half)
    if distance > config.max_distance:
        raise ContractError("subjects cannot fit inside camera distance limit")
    if distance <= config.near + depth_half:
        raise ContractError("subjects would cross the camera near clipping plane")

    # The camera is placed on +Z and looks straight toward the group.
    position = (target[0], target[1], target[2] + distance)
    for obstacle in obstacles:
        if _segment_intersects_aabb(position, target, obstacle):
            raise ContractError(f"camera view is blocked by obstacle {obstacle.id!r}")

    # Verify all eight corners of every subject against the safe frame.
    visible = []
    for subject, center in zip(subjects, centers):
        sx, sy, sz = subject.size
        for x in (center[0] - sx / 2, center[0] + sx / 2):
            for y in (center[1] - sy / 2, center[1] + sy / 2):
                for z in (center[2] - sz / 2, center[2] + sz / 2):
                    depth = position[2] - z
                    if depth <= config.near:
                        raise ContractError(f"subject {subject.id!r} is behind camera")
                    nx = (x - target[0]) / (depth * math.tan(hfov / 2))
                    ny = (y - target[1]) / (depth * math.tan(vfov / 2))
                    if abs(nx) > config.safe_horizontal + 1e-5 or abs(ny) > config.safe_vertical + 1e-5:
                        raise ContractError(f"subject {subject.id!r} falls outside vertical safe frame")
        visible.append(subject.id)

    return CameraPlan(position, target, config.vertical_fov, config.aspect,
                      distance, tuple(visible), shot)
