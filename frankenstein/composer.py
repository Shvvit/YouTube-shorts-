"""Cross-module scene composition and hard validation gate."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from .animation import AnimationTimeline
from .camera_motion import CameraMotionTimeline
from .characters import CharacterSpec, CharacterTimeline, identity_fingerprint
from .contracts import ContractError, ScenePlan, validate_scene
from .world import WorldPlan, validate_world


@dataclass(frozen=True)
class SceneBundle:
    scene: ScenePlan
    world: WorldPlan
    characters: tuple[CharacterSpec, ...]
    emotion_timelines: tuple[CharacterTimeline, ...] = ()
    animation: AnimationTimeline | None = None
    camera: CameraMotionTimeline | None = None


def validate_bundle(bundle: SceneBundle) -> None:
    """Ensure every subsystem describes the same cast and scene duration."""
    validate_scene(bundle.scene)
    validate_world(bundle.world)

    scene_actor_ids = {actor.id for actor in bundle.scene.actors}
    character_ids = [character.id for character in bundle.characters]
    if len(character_ids) != len(set(character_ids)):
        raise ContractError("bundle contains duplicate character identities")
    if set(character_ids) != scene_actor_ids:
        raise ContractError("character identities must match the scene actor IDs exactly")
    for character in bundle.characters:
        identity_fingerprint(character)

    placements = {actor.actor_id for actor in bundle.world.actors}
    if placements != scene_actor_ids:
        raise ContractError("world actor placements must match the scene actor IDs exactly")

    emotion_ids = [timeline.character.id for timeline in bundle.emotion_timelines]
    if len(emotion_ids) != len(set(emotion_ids)):
        raise ContractError("bundle contains duplicate emotion timelines")
    if set(emotion_ids) - scene_actor_ids:
        raise ContractError("emotion timeline references an actor outside the scene")
    if any(abs(timeline.duration - bundle.scene.duration) > 1e-6
           for timeline in bundle.emotion_timelines):
        raise ContractError("emotion timeline duration differs from scene duration")
    for timeline in bundle.emotion_timelines:
        matching = next(item for item in bundle.characters if item.id == timeline.character.id)
        if timeline.fingerprint != identity_fingerprint(matching):
            raise ContractError("emotion timeline character identity differs from bundle identity")

    if bundle.animation is not None:
        if abs(bundle.animation.duration - bundle.scene.duration) > 1e-6:
            raise ContractError("animation duration differs from scene duration")
        if {track.actor_id for track in bundle.animation.tracks} - scene_actor_ids:
            raise ContractError("animation references an actor outside the scene")

    if bundle.camera is not None:
        if abs(bundle.camera.duration - bundle.scene.duration) > 1e-6:
            raise ContractError("camera duration differs from scene duration")
        shots = bundle.camera.shots
        if abs(shots[0].start) > 1e-6 or abs(shots[-1].end - bundle.scene.duration) > 1e-6:
            raise ContractError("camera timeline must cover the complete scene")
        for left, right in zip(shots, shots[1:]):
            if abs(left.end - right.start) > 1e-6:
                raise ContractError("camera timeline contains an uncovered gap")


def compose_scene(scene: ScenePlan, world: WorldPlan, characters: Iterable[CharacterSpec],
                  *, emotion_timelines: Iterable[CharacterTimeline] = (),
                  animation: AnimationTimeline | None = None,
                  camera: CameraMotionTimeline | None = None) -> SceneBundle:
    """Create an immutable package only after all cross-module gates pass."""
    bundle = SceneBundle(scene, world, tuple(characters), tuple(emotion_timelines),
                         animation, camera)
    validate_bundle(bundle)
    return bundle
