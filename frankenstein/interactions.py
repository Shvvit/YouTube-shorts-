"""Causal interaction graph for deterministic actor/prop story beats."""
from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Iterable

from .contracts import ContractError


@dataclass(frozen=True)
class Interaction:
    id: str
    actor_id: str
    verb: str
    target_id: str
    start: float
    duration: float
    outcome: str
    requires: tuple[str, ...] = ()


@dataclass(frozen=True)
class InteractionSchedule:
    ordered: tuple[Interaction, ...]
    actor_actions: tuple[tuple[str, float, float, str], ...]


def compile_interactions(interactions: Iterable[Interaction], *,
                         actor_ids: Iterable[str], target_ids: Iterable[str],
                         duration: float) -> InteractionSchedule:
    """Validate references, causal dependencies and actor overlap; return stable order."""
    items = tuple(interactions)
    actors, targets = set(actor_ids), set(target_ids)
    if not math.isfinite(duration) or duration <= 0:
        raise ContractError("interaction timeline duration must be positive and finite")
    by_id: dict[str, Interaction] = {}
    for item in items:
        if not item.id or not item.actor_id or not item.verb or not item.target_id:
            raise ContractError("interaction IDs, actor, verb and target are required")
        if item.id in by_id:
            raise ContractError(f"duplicate interaction ID {item.id!r}")
        if item.actor_id not in actors:
            raise ContractError(f"unknown interaction actor {item.actor_id!r}")
        if item.target_id not in targets and item.target_id not in actors:
            raise ContractError(f"unknown interaction target {item.target_id!r}")
        if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
                   for v in (item.start, item.duration)):
            raise ContractError("interaction times must be finite numbers")
        if item.start < 0 or item.duration <= 0 or item.start + item.duration > duration + 1e-8:
            raise ContractError(f"interaction {item.id!r} exceeds timeline bounds")
        if not item.outcome.strip():
            raise ContractError(f"interaction {item.id!r} needs a visible outcome")
        if len(item.requires) != len(set(item.requires)):
            raise ContractError(f"interaction {item.id!r} repeats a dependency")
        by_id[item.id] = item

    for item in items:
        for dependency in item.requires:
            if dependency not in by_id:
                raise ContractError(f"interaction {item.id!r} requires unknown event {dependency!r}")
            parent = by_id[dependency]
            if parent.id == item.id:
                raise ContractError("interaction cannot depend on itself")
            if parent.start + parent.duration > item.start + 1e-8:
                raise ContractError(f"dependency {dependency!r} does not finish before {item.id!r}")

    # Kahn topological sort with time/id tie-breaks for reproducible output.
    incoming = {item.id: set(item.requires) for item in items}
    ordered: list[Interaction] = []
    while incoming:
        ready = sorted((by_id[key] for key, deps in incoming.items() if not deps),
                       key=lambda event: (event.start, event.id))
        if not ready:
            raise ContractError("interaction dependency graph contains a cycle")
        for event in ready:
            ordered.append(event)
            incoming.pop(event.id)
        completed = {event.id for event in ready}
        for deps in incoming.values():
            deps.difference_update(completed)

    actions = []
    per_actor: dict[str, list[Interaction]] = {}
    for event in ordered:
        per_actor.setdefault(event.actor_id, []).append(event)
    for actor, events in per_actor.items():
        events.sort(key=lambda event: (event.start, event.id))
        for left, right in zip(events, events[1:]):
            if left.start + left.duration > right.start + 1e-8:
                raise ContractError(f"actor {actor!r} has overlapping interactions")
        actions.extend((actor, event.start, event.duration, event.verb) for event in events)
    actions.sort(key=lambda action: (action[1], action[0], action[3]))
    return InteractionSchedule(tuple(ordered), tuple(actions))
