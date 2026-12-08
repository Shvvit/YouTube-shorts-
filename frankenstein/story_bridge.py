"""Translate a validated StoryPlan into a renderer-neutral ScenePlan.

The bridge preserves beat timing and references; it deliberately does not invent
poses, assets, dialogue, camera coordinates or visual effects.
"""
from __future__ import annotations

from .contracts import ContractError, ScenePlan
from .story import StoryPlan, validate_story


def story_to_scene(plan: StoryPlan, *, scene_id: str = "story-scene") -> ScenePlan:
    """Compile story beats into one typed scene with stable IDs and exact timing."""
    validate_story(plan)
    if not isinstance(scene_id, str) or not scene_id.strip():
        raise ContractError("scene_id must be a non-empty string")

    actors = [{"id": actor_id} for actor_id in plan.idea.actors]
    props = [{"id": prop_id, "kind": prop_id.replace("-", " "),
              "placement": "unknown"} for prop_id in plan.idea.props]
    actions = []
    shots = []
    for beat in plan.beats:
        primary_prop = beat.prop_ids[0] if beat.prop_ids else None
        for actor_id in beat.actor_ids:
            actions.append({
                "actor_id": actor_id,
                "name": beat.visual_action[:80],
                "start": beat.start,
                "duration": beat.end - beat.start,
                "prop_id": primary_prop,
            })
        shots.append({
            "start": beat.start,
            "duration": beat.end - beat.start,
            "kind": "static",
            "focus": list(beat.actor_ids),
        })

    raw = {
        "version": 1, "id": scene_id.strip(), "duration": plan.duration,
        "location": plan.idea.locations[0], "visual": plan.idea.premise,
        "narration": " ".join(beat.summary for beat in plan.beats)[:500],
        "actors": actors, "actions": actions, "props": props, "shots": shots,
    }
    return ScenePlan.from_mapping(raw)
