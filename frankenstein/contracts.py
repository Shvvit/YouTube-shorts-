"""Versioned, dependency-free scene contract for the Frankenstein engine.

Accepts both the current generator's legacy scene shape and the new explicit
actor/action/prop/shot representation. Input mappings are never mutated.
"""
from __future__ import annotations
from dataclasses import dataclass
import re
from typing import Any, Mapping

CONTRACT_VERSION = 1
_ALLOWED_PLACEMENTS = {"floor", "wall", "table", "hand", "outdoor", "unknown"}
_ALLOWED_SHOTS = {"static", "track", "orbit", "pan", "dolly", "crane", "cut"}
_ID_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,63}$")


class ContractError(ValueError):
    """Raised when scene data violates a hard engine contract."""


def _text(value: Any, field: str, *, required: bool = True, limit: int = 1200) -> str:
    if value is None and not required:
        return ""
    if not isinstance(value, str):
        raise ContractError(f"{field} must be a string")
    value = value.strip()
    if required and not value:
        raise ContractError(f"{field} must not be empty")
    if len(value) > limit:
        raise ContractError(f"{field} exceeds {limit} characters")
    return value


def _number(value: Any, field: str, *, minimum: float, maximum: float) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ContractError(f"{field} must be a number")
    result = float(value)
    if not minimum <= result <= maximum:
        raise ContractError(f"{field} must be between {minimum} and {maximum}")
    return result


def _identifier(value: Any, field: str) -> str:
    value = _text(value, field, limit=64)
    if not _ID_RE.fullmatch(value):
        raise ContractError(f"{field} contains unsupported characters")
    return value


def _position(value: Any, field: str) -> tuple[float, float, float] | None:
    if value is None:
        return None
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise ContractError(f"{field} must contain exactly [x, y, z]")
    return tuple(_number(v, field, minimum=-10000, maximum=10000) for v in value)


@dataclass(frozen=True)
class ActorSpec:
    id: str
    role: str = ""


@dataclass(frozen=True)
class ActionSpec:
    actor_id: str
    name: str
    start: float
    duration: float
    target_id: str | None = None
    prop_id: str | None = None


@dataclass(frozen=True)
class PropSpec:
    id: str
    kind: str
    placement: str = "unknown"
    scale: float = 1.0
    attached_to: str | None = None
    position: tuple[float, float, float] | None = None


@dataclass(frozen=True)
class ShotSpec:
    start: float
    duration: float
    kind: str = "static"
    focus: tuple[str, ...] = ()
    motivation: str = ""


@dataclass(frozen=True)
class ScenePlan:
    version: int
    id: str
    duration: float
    location: str
    visual: str
    narration: str
    actors: tuple[ActorSpec, ...]
    actions: tuple[ActionSpec, ...]
    props: tuple[PropSpec, ...]
    shots: tuple[ShotSpec, ...]
    legacy_action: str = ""

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any], index: int = 1) -> "ScenePlan":
        if not isinstance(raw, Mapping):
            raise ContractError("scene must be an object")
        version = raw.get("version", CONTRACT_VERSION)
        if version != CONTRACT_VERSION:
            raise ContractError(f"unsupported scene contract version: {version!r}")

        scene_id = _identifier(raw.get("id", f"scene-{index}"), "scene.id")
        duration = _number(raw.get("duration", 4), "scene.duration", minimum=0.1, maximum=60)
        location = _text(raw.get("location", "unspecified"), "scene.location", limit=160)
        visual = _text(raw.get("visual", raw.get("description", "Legacy scene")), "scene.visual")
        narration = _text(raw.get("narration", raw.get("text", "")), "scene.narration", required=False, limit=500)
        legacy_action = _text(raw.get("action", ""), "scene.action", required=False, limit=500)

        actor_data = raw.get("actors", raw.get("characters", []))
        if not isinstance(actor_data, list):
            raise ContractError("scene.actors must be a list")
        actors = []
        for item in actor_data:
            if isinstance(item, str):
                actors.append(ActorSpec(_identifier(item, "actor.id")))
            elif isinstance(item, Mapping):
                actors.append(ActorSpec(
                    _identifier(item.get("id"), "actor.id"),
                    _text(item.get("role", ""), "actor.role", required=False, limit=120),
                ))
            else:
                raise ContractError("each actor must be an ID or object")
        actor_ids = [actor.id for actor in actors]
        if len(actor_ids) != len(set(actor_ids)):
            raise ContractError("actor IDs must be unique")

        prop_data = raw.get("props", [])
        if not isinstance(prop_data, list):
            raise ContractError("scene.props must be a list")
        props = []
        for number, item in enumerate(prop_data, 1):
            if isinstance(item, str):
                slug = re.sub(r"[^a-zA-Z0-9_.-]+", "-", item.strip().lower()).strip("-")
                props.append(PropSpec(
                    _identifier(slug or f"prop-{number}", "prop.id"),
                    _text(item, "prop.kind", limit=100),
                ))
            elif isinstance(item, Mapping):
                placement = item.get("placement", "unknown")
                if placement not in _ALLOWED_PLACEMENTS:
                    raise ContractError(f"unsupported prop placement: {placement!r}")
                attached = item.get("attached_to")
                props.append(PropSpec(
                    _identifier(item.get("id"), "prop.id"),
                    _text(item.get("kind"), "prop.kind", limit=100),
                    placement,
                    _number(item.get("scale", 1), "prop.scale", minimum=0.1, maximum=5),
                    _identifier(attached, "prop.attached_to") if attached is not None else None,
                    _position(item.get("position"), "prop.position"),
                ))
            else:
                raise ContractError("each prop must be a name or object")
        prop_ids = [prop.id for prop in props]
        if len(prop_ids) != len(set(prop_ids)):
            raise ContractError("prop IDs must be unique")

        action_data = raw.get("actions", [])
        if not isinstance(action_data, list):
            raise ContractError("scene.actions must be a list")
        actions = []
        for item in action_data:
            if not isinstance(item, Mapping):
                raise ContractError("each action must be an object")
            actions.append(ActionSpec(
                actor_id=_identifier(item.get("actor_id"), "action.actor_id"),
                name=_text(item.get("name"), "action.name", limit=80),
                start=_number(item.get("start", 0), "action.start", minimum=0, maximum=duration),
                duration=_number(item.get("duration", duration), "action.duration", minimum=0.05, maximum=60),
                target_id=_identifier(item.get("target_id"), "action.target_id") if item.get("target_id") is not None else None,
                prop_id=_identifier(item.get("prop_id"), "action.prop_id") if item.get("prop_id") is not None else None,
            ))

        shot_data = raw.get("shots", [])
        if not isinstance(shot_data, list):
            raise ContractError("scene.shots must be a list")
        shots = []
        for item in shot_data:
            if not isinstance(item, Mapping):
                raise ContractError("each shot must be an object")
            kind = item.get("kind", "static")
            if kind not in _ALLOWED_SHOTS:
                raise ContractError(f"unsupported shot kind: {kind!r}")
            focus = item.get("focus", [])
            if isinstance(focus, str):
                focus = [focus]
            if not isinstance(focus, list):
                raise ContractError("shot.focus must be a list of IDs")
            shots.append(ShotSpec(
                start=_number(item.get("start", 0), "shot.start", minimum=0, maximum=duration),
                duration=_number(item.get("duration", duration), "shot.duration", minimum=0.05, maximum=60),
                kind=kind,
                focus=tuple(_identifier(value, "shot.focus") for value in focus),
                motivation=_text(item.get("motivation", ""), "shot.motivation", required=False, limit=240),
            ))

        plan = cls(version, scene_id, duration, location, visual, narration,
                   tuple(actors), tuple(actions), tuple(props), tuple(shots), legacy_action)
        validate_scene(plan)
        return plan


def validate_scene(scene: ScenePlan) -> None:
    """Validate cross-references and time bounds after parsing."""
    actor_ids = {actor.id for actor in scene.actors}
    prop_ids = {prop.id for prop in scene.props}
    known_ids = actor_ids | prop_ids

    for prop in scene.props:
        if prop.attached_to is not None and prop.attached_to not in actor_ids:
            raise ContractError(f"prop {prop.id!r} is attached to unknown actor {prop.attached_to!r}")

    for action in scene.actions:
        if action.actor_id not in actor_ids:
            raise ContractError(f"action references unknown actor {action.actor_id!r}")
        if action.target_id is not None and action.target_id not in known_ids:
            raise ContractError(f"action references unknown target {action.target_id!r}")
        if action.prop_id is not None and action.prop_id not in prop_ids:
            raise ContractError(f"action references unknown prop {action.prop_id!r}")
        if action.start + action.duration > scene.duration + 1e-6:
            raise ContractError(f"action for {action.actor_id!r} exceeds scene duration")

    for shot in scene.shots:
        if shot.start + shot.duration > scene.duration + 1e-6:
            raise ContractError("shot exceeds scene duration")
        if shot.kind != "static" and not shot.motivation:
            raise ContractError(f"moving shot {shot.kind!r} needs a motivation")
        missing = set(shot.focus) - known_ids
        if missing:
            raise ContractError(f"shot references unknown focus IDs: {sorted(missing)}")
