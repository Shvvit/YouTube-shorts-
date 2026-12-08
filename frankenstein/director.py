"""Deterministic, frame-rate-independent actor timeline evaluation."""
from __future__ import annotations
from dataclasses import dataclass
import math
from typing import Mapping, Sequence
from .contracts import ContractError, ScenePlan

@dataclass(frozen=True)
class TransformKeyframe:
    time: float
    position: tuple[float, float, float]
    yaw: float = 0.0

@dataclass(frozen=True)
class ActorState:
    actor_id: str
    position: tuple[float, float, float]
    yaw: float
    action: str

@dataclass(frozen=True)
class PropState:
    prop_id: str
    attached_to: str | None
    placement: str
    position: tuple[float, float, float] | None
    scale: float

@dataclass(frozen=True)
class DirectorSnapshot:
    time: float
    actors: tuple[ActorState, ...]
    props: tuple[PropState, ...]

def _finite_number(value: object, field: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ContractError(f"{field} must be a finite number")
    number = float(value)
    if not math.isfinite(number):
        raise ContractError(f"{field} must be a finite number")
    return number

def _vector3(value: Sequence[float], field: str) -> tuple[float, float, float]:
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise ContractError(f"{field} must contain exactly three coordinates")
    result = tuple(_finite_number(v, field) for v in value)
    if any(abs(v) > 10000 for v in result):
        raise ContractError(f"{field} coordinates exceed safe world bounds")
    return result

def _angle_lerp(start: float, end: float, amount: float) -> float:
    delta = (end - start + math.pi) % (2 * math.pi) - math.pi
    return start + delta * amount

class DirectorTimeline:
    """Pure absolute-time evaluation; repeated evaluate(t) calls are identical."""
    def __init__(self, scene: ScenePlan,
                 paths: Mapping[str, Sequence[Mapping[str, object]]] | None = None) -> None:
        self.scene = scene
        self._actor_ids = tuple(sorted(actor.id for actor in scene.actors))
        self._paths: dict[str, tuple[TransformKeyframe, ...]] = {}
        supplied = paths or {}
        unknown = set(supplied) - set(self._actor_ids)
        if unknown:
            raise ContractError(f"paths reference unknown actors: {sorted(unknown)}")
        for actor_id in self._actor_ids:
            raw_frames = supplied.get(actor_id, ())
            if not isinstance(raw_frames, (list, tuple)):
                raise ContractError(f"path for {actor_id!r} must be a list of keyframes")
            frames = []
            previous_time = -1.0
            for index, raw in enumerate(raw_frames):
                if not isinstance(raw, Mapping):
                    raise ContractError(f"keyframe {index} for {actor_id!r} must be an object")
                time = _finite_number(raw.get("time"), "keyframe.time")
                if not 0 <= time <= scene.duration:
                    raise ContractError(f"keyframe time for {actor_id!r} is outside the scene")
                if time <= previous_time:
                    raise ContractError(f"keyframe times for {actor_id!r} must be strictly increasing")
                position = _vector3(raw.get("position"), "keyframe.position")
                yaw = _finite_number(raw.get("yaw", 0.0), "keyframe.yaw")
                frames.append(TransformKeyframe(time, position, yaw))
                previous_time = time
            self._paths[actor_id] = tuple(frames)
        self._actions = tuple(sorted(scene.actions, key=lambda a: (a.start, a.actor_id, a.name)))
        self._props = tuple(sorted(scene.props, key=lambda p: p.id))

    @staticmethod
    def _transform_at(frames: tuple[TransformKeyframe, ...], time: float):
        if not frames:
            return (0.0, 0.0, 0.0), 0.0
        if time <= frames[0].time:
            return frames[0].position, frames[0].yaw
        if time >= frames[-1].time:
            return frames[-1].position, frames[-1].yaw
        for left, right in zip(frames, frames[1:]):
            if left.time <= time <= right.time:
                amount = (time - left.time) / (right.time - left.time)
                position = tuple(a + (b - a) * amount for a, b in zip(left.position, right.position))
                return position, _angle_lerp(left.yaw, right.yaw, amount)
        raise RuntimeError("internal timeline interpolation invariant failed")

    def evaluate(self, time: float) -> DirectorSnapshot:
        current = _finite_number(time, "time")
        if not 0 <= current <= self.scene.duration:
            raise ContractError(f"time must be between 0 and {self.scene.duration}")
        actors = []
        for actor_id in self._actor_ids:
            position, yaw = self._transform_at(self._paths[actor_id], current)
            active = [a for a in self._actions
                      if a.actor_id == actor_id and a.start <= current < a.start + a.duration]
            if len(active) > 1:
                raise ContractError(f"actor {actor_id!r} has overlapping actions at t={current:g}")
            actors.append(ActorState(actor_id, position, yaw, active[0].name if active else "idle"))
        props = tuple(PropState(p.id, p.attached_to, p.placement, p.position, p.scale)
                      for p in self._props)
        return DirectorSnapshot(current, tuple(actors), props)
