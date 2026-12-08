"""Deterministic animation channel timelines with safe interpolation."""
from __future__ import annotations
from dataclasses import dataclass
import math
from typing import Iterable
from .contracts import ContractError

@dataclass(frozen=True)
class AnimationKey:
    time: float
    value: float

@dataclass(frozen=True)
class AnimationTrack:
    id: str
    actor_id: str
    channel: str
    keys: tuple[AnimationKey, ...]
    start: float
    end: float
    easing: str = "smooth"

@dataclass(frozen=True)
class AnimationState:
    actor_id: str
    channel: str
    value: float

_ALLOWED = {"position_x", "position_y", "position_z", "yaw", "walk_cycle", "gesture", "expression"}
_EASING = {"linear", "smooth", "step"}

def _finite(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ContractError(f"{name} must be finite")
    return float(value)

class AnimationTimeline:
    def __init__(self, tracks: Iterable[AnimationTrack], actor_ids: Iterable[str], duration: float):
        self.duration = _finite(duration, "duration")
        if self.duration <= 0:
            raise ContractError("animation duration must be positive")
        known = set(actor_ids)
        items = tuple(tracks)
        ids = [track.id for track in items]
        if len(ids) != len(set(ids)):
            raise ContractError("animation track IDs must be unique")
        occupied: dict[tuple[str, str], list[AnimationTrack]] = {}
        for track in items:
            if not track.id or track.actor_id not in known:
                raise ContractError("animation track references an unknown actor or empty ID")
            if track.channel not in _ALLOWED or track.easing not in _EASING:
                raise ContractError("unsupported animation channel or easing")
            start, end = _finite(track.start, "track.start"), _finite(track.end, "track.end")
            if start < 0 or end <= start or end > self.duration:
                raise ContractError("animation track has invalid bounds")
            if len(track.keys) < 2:
                raise ContractError("animation track needs at least two keyframes")
            last = -math.inf
            for key in track.keys:
                t, value = _finite(key.time, "key.time"), _finite(key.value, "key.value")
                if t < start or t > end or t <= last:
                    raise ContractError("animation keyframes must be ordered within track bounds")
                last = t
            if track.keys[0].time != start or track.keys[-1].time != end:
                raise ContractError("animation track must have keys at both endpoints")
            occupied.setdefault((track.actor_id, track.channel), []).append(track)
        for channel, group in occupied.items():
            group.sort(key=lambda item: item.start)
            for left, right in zip(group, group[1:]):
                if left.end > right.start:
                    raise ContractError(f"overlapping animation tracks for {channel}")
        self.tracks = tuple(sorted(items, key=lambda item: (item.start, item.actor_id, item.channel, item.id)))

    @staticmethod
    def _ease(amount: float, mode: str) -> float:
        if mode == "step":
            return 0.0
        if mode == "smooth":
            return amount * amount * (3 - 2 * amount)
        return amount

    def evaluate(self, time: float) -> tuple[AnimationState, ...]:
        current = _finite(time, "time")
        if not 0 <= current <= self.duration:
            raise ContractError("animation evaluation time outside timeline")
        states = []
        for track in self.tracks:
            if not track.start <= current <= track.end:
                continue
            pair = next(((a, b) for a, b in zip(track.keys, track.keys[1:])
                         if a.time <= current <= b.time), None)
            if pair is None:
                value = track.keys[0].value if current <= track.start else track.keys[-1].value
            else:
                left, right = pair
                amount = (current - left.time) / (right.time - left.time)
                amount = self._ease(amount, track.easing)
                value = left.value + (right.value - left.value) * amount
            states.append(AnimationState(track.actor_id, track.channel, value))
        return tuple(sorted(states, key=lambda item: (item.actor_id, item.channel)))
