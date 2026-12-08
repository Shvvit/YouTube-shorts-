"""Cross-scene identity and prop continuity checks."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from .characters import CharacterSpec, identity_fingerprint
from .contracts import ContractError, ScenePlan


@dataclass(frozen=True)
class ContinuityFrame:
    scene: ScenePlan
    characters: tuple[CharacterSpec, ...]
    location_transition: bool = False


@dataclass(frozen=True)
class ContinuityReport:
    scenes_checked: int
    characters_checked: int
    props_checked: int


def validate_continuity(frames: Iterable[ContinuityFrame]) -> ContinuityReport:
    """Reject unexplained identity/prop redesigns across adjacent scenes."""
    items = tuple(frames)
    if not items:
        raise ContractError("continuity validation needs at least one scene")

    character_identity: dict[str, tuple[object, ...]] = {}
    prop_identity: dict[str, tuple[str, str]] = {}
    previous_location: str | None = None
    seen_characters: set[str] = set()
    seen_props: set[str] = set()

    for index, frame in enumerate(items):
        if not isinstance(frame.scene, ScenePlan):
            raise ContractError("continuity frame needs a ScenePlan")
        actor_ids = {actor.id for actor in frame.scene.actors}
        current_characters = {character.id: character for character in frame.characters}
        if len(current_characters) != len(frame.characters):
            raise ContractError("duplicate character identity in continuity frame")
        if set(current_characters) != actor_ids:
            raise ContractError("each scene actor needs exactly one character identity")

        if index and previous_location != frame.scene.location and not frame.location_transition:
            raise ContractError("location changed without an explicit transition")
        previous_location = frame.scene.location

        for actor_id, character in current_characters.items():
            fingerprint = identity_fingerprint(character)
            old = character_identity.get(actor_id)
            if old is not None and old != fingerprint:
                raise ContractError(f"character {actor_id!r} changed visual identity")
            character_identity[actor_id] = fingerprint
            seen_characters.add(actor_id)

        for prop in frame.scene.props:
            identity = (prop.kind, prop.placement)
            old = prop_identity.get(prop.id)
            if old is not None and old != identity:
                raise ContractError(f"prop {prop.id!r} changed kind or placement")
            prop_identity[prop.id] = identity
            seen_props.add(prop.id)

    return ContinuityReport(len(items), len(seen_characters), len(seen_props))
