"""Smooth, deterministic 3D camera paths and motivated shot cuts."""
from __future__ import annotations
from dataclasses import dataclass
import math
from typing import Iterable
from .contracts import ContractError

@dataclass(frozen=True)
class CameraKey:
    time: float
    position: tuple[float, float, float]
    target: tuple[float, float, float]

@dataclass(frozen=True)
class CameraShot:
    id: str
    start: float
    end: float
    keys: tuple[CameraKey, ...]
    motivation: str
    easing: str = "smooth"

@dataclass(frozen=True)
class CameraState:
    position: tuple[float, float, float]
    target: tuple[float, float, float]
    shot_id: str

def _vec(value, field):
    if not isinstance(value, (tuple, list)) or len(value) != 3:
        raise ContractError(f"{field} must be a 3D vector")
    result = tuple(float(v) for v in value)
    if any(not math.isfinite(v) or abs(v) > 10000 for v in result):
        raise ContractError(f"{field} must contain finite bounded values")
    return result

class CameraMotionTimeline:
    def __init__(self, shots: Iterable[CameraShot], duration: float):
        if isinstance(duration, bool) or not isinstance(duration, (int, float)) or not math.isfinite(duration) or duration <= 0:
            raise ContractError("camera timeline duration must be positive and finite")
        self.duration = float(duration)
        self.shots = tuple(sorted(shots, key=lambda shot: (shot.start, shot.id)))
        if not self.shots:
            raise ContractError("camera timeline needs at least one shot")
        ids = [shot.id for shot in self.shots]
        if len(ids) != len(set(ids)):
            raise ContractError("camera shot IDs must be unique")
        previous_end = 0.0
        for shot in self.shots:
            if not shot.id.strip() or not shot.motivation.strip():
                raise ContractError("every camera shot needs an ID and motivation")
            if shot.easing not in {"linear", "smooth"}:
                raise ContractError("unsupported camera easing")
            if not all(math.isfinite(v) for v in (shot.start, shot.end)) or shot.start < previous_end or shot.end <= shot.start or shot.end > self.duration:
                raise ContractError("camera shots must be ordered, non-overlapping and in bounds")
            if len(shot.keys) < 2:
                raise ContractError("camera shot needs at least two keys")
            last = -math.inf
            for key in shot.keys:
                if not math.isfinite(key.time) or key.time < shot.start or key.time > shot.end or key.time <= last:
                    raise ContractError("camera key times must be ordered within shot")
                _vec(key.position, "camera position")
                _vec(key.target, "camera target")
                last = key.time
            if shot.keys[0].time != shot.start or shot.keys[-1].time != shot.end:
                raise ContractError("camera path needs keys at shot boundaries")
            previous_end = shot.end

    def evaluate(self, time: float) -> CameraState:
        if isinstance(time, bool) or not isinstance(time, (int, float)) or not math.isfinite(time) or not 0 <= time <= self.duration:
            raise ContractError("camera evaluation time outside timeline")
        active = [shot for shot in self.shots if shot.start <= time <= shot.end]
        if not active:
            raise ContractError("camera timeline has a gap at requested time")
        shot = active[-1]
        pair = next(((a, b) for a, b in zip(shot.keys, shot.keys[1:]) if a.time <= time <= b.time), None)
        if pair is None:
            key = shot.keys[0] if time < shot.start else shot.keys[-1]
            return CameraState(key.position, key.target, shot.id)
        left, right = pair
        amount = (time - left.time) / (right.time - left.time)
        if shot.easing == "smooth":
            amount = amount * amount * (3 - 2 * amount)
        pos = tuple(a + (b - a) * amount for a, b in zip(left.position, right.position))
        target = tuple(a + (b - a) * amount for a, b in zip(left.target, right.target))
        return CameraState(pos, target, shot.id)
