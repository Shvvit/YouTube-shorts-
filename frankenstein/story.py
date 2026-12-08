"""Deterministic story structure, quality scoring and novelty checks.

This module scores supplied ideas; it does not claim to predict views or virality.
No network, model API, random state or third-party dependency is used.
"""
from __future__ import annotations

from dataclasses import dataclass
import re
import math
from typing import Iterable

from .contracts import ContractError

_ROLES = ("hook", "setup", "escalation", "twist", "payoff")
_WORDS = re.compile(r"[a-z0-9]+", re.IGNORECASE)
_STOPWORDS = {"the", "and", "for", "with", "that", "this", "from", "was", "were", "are", "you", "your", "a", "an"}


def _clean(value: object, field: str, limit: int = 500) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ContractError(f"{field} must be a non-empty string")
    value = value.strip()
    if len(value) > limit:
        raise ContractError(f"{field} exceeds {limit} characters")
    return value


def _ids(values: Iterable[str], field: str, maximum: int) -> tuple[str, ...]:
    if isinstance(values, (str, bytes)):
        raise ContractError(f"{field} must be a collection of IDs")
    try:
        result = tuple(values)
    except TypeError as exc:
        raise ContractError(f"{field} must be a collection of IDs") from exc
    if len(result) > maximum or len(result) != len(set(result)):
        raise ContractError(f"{field} must contain unique IDs (max {maximum})")
    if any(not isinstance(item, str) or not item.strip() for item in result):
        raise ContractError(f"{field} contains an invalid ID")
    return result


@dataclass(frozen=True)
class StoryIdea:
    id: str
    title: str
    premise: str
    genre: str
    actors: tuple[str, ...]
    locations: tuple[str, ...]
    props: tuple[str, ...] = ()


@dataclass(frozen=True)
class StoryBeat:
    id: str
    role: str
    start: float
    end: float
    summary: str
    visual_action: str
    actor_ids: tuple[str, ...] = ()
    prop_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class StoryPlan:
    idea: StoryIdea
    duration: float
    beats: tuple[StoryBeat, ...]


@dataclass(frozen=True)
class StoryScore:
    total: int
    hook: int
    clarity: int
    pacing: int
    visualizability: int
    originality: int
    reasons: tuple[str, ...]


@dataclass(frozen=True)
class StoryLimits:
    min_duration: float = 15.0
    max_duration: float = 60.0
    max_actors: int = 4
    max_locations: int = 2
    max_props: int = 8
    max_beats: int = 9
    max_gap: float = 3.0
    duplicate_threshold: float = 0.82


def validate_idea(idea: StoryIdea, limits: StoryLimits = StoryLimits()) -> None:
    _clean(idea.id, "idea.id", 64)
    _clean(idea.title, "idea.title", 120)
    _clean(idea.premise, "idea.premise", 500)
    _clean(idea.genre, "idea.genre", 60)
    _ids(idea.actors, "idea.actors", limits.max_actors)
    _ids(idea.locations, "idea.locations", limits.max_locations)
    _ids(idea.props, "idea.props", limits.max_props)
    if not idea.actors or not idea.locations:
        raise ContractError("a story needs at least one actor and one location")


def validate_story(plan: StoryPlan, limits: StoryLimits = StoryLimits()) -> None:
    validate_idea(plan.idea, limits)
    if (isinstance(plan.duration, bool) or not isinstance(plan.duration, (int, float))
            or not math.isfinite(plan.duration)):
        raise ContractError("story duration must be a finite number")
    if not limits.min_duration <= plan.duration <= limits.max_duration:
        raise ContractError("story duration is outside configured Shorts limits")
    if not 5 <= len(plan.beats) <= limits.max_beats:
        raise ContractError("story must contain 5 to max_beats beats")
    seen: set[str] = set()
    previous_end = 0.0
    expected = list(_ROLES)
    roles = [beat.role for beat in plan.beats]
    if roles[:5] != expected:
        raise ContractError("story must start with hook, setup, escalation, twist and payoff")
    if any(role not in {"setup", "escalation"} for role in roles[5:]):
        raise ContractError("optional beats may only extend setup or escalation")
    actor_ids, prop_ids = set(plan.idea.actors), set(plan.idea.props)
    for index, beat in enumerate(plan.beats):
        _clean(beat.id, "beat.id", 64)
        if beat.id in seen:
            raise ContractError(f"duplicate beat ID {beat.id!r}")
        seen.add(beat.id)
        if beat.role not in _ROLES:
            raise ContractError(f"unsupported beat role {beat.role!r}")
        _clean(beat.summary, f"beat {beat.id} summary", 240)
        _clean(beat.visual_action, f"beat {beat.id} visual_action", 240)
        for value, field in ((beat.start, "start"), (beat.end, "end")):
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ContractError(f"beat {beat.id} {field} must be numeric")
        if beat.start < 0 or beat.end <= beat.start or beat.end > plan.duration:
            raise ContractError(f"beat {beat.id!r} has invalid time bounds")
        if beat.start < previous_end:
            raise ContractError("story beats must be chronological and non-overlapping")
        if beat.start - previous_end > limits.max_gap:
            raise ContractError("story contains an excessive pacing gap")
        previous_end = beat.end
        if set(beat.actor_ids) - actor_ids or set(beat.prop_ids) - prop_ids:
            raise ContractError(f"beat {beat.id!r} references an unknown actor or prop")
        if not beat.actor_ids:
            raise ContractError(f"beat {beat.id!r} needs a visible actor")
    if plan.beats[0].start > 0.25 or plan.beats[0].end > 3.0:
        raise ContractError("the visual hook must begin immediately and land within 3 seconds")
    if plan.beats[-1].role != "payoff" or plan.beats[-1].end < plan.duration * 0.75:
        raise ContractError("payoff must resolve the story near its ending")


def _tokens(text: str) -> set[str]:
    return {token.lower() for token in _WORDS.findall(text)
            if len(token) > 2 and token.lower() not in _STOPWORDS}


def similarity(first: str, second: str) -> float:
    """Jaccard similarity over normalized words; empty inputs are never duplicates."""
    a, b = _tokens(first), _tokens(second)
    return len(a & b) / len(a | b) if a and b else 0.0


def find_duplicate(idea: StoryIdea, history: Iterable[StoryIdea],
                   threshold: float = 0.82) -> tuple[str, float] | None:
    if not 0 <= threshold <= 1:
        raise ContractError("duplicate threshold must be between 0 and 1")
    candidate = idea.title + " " + idea.premise
    best: tuple[str, float] | None = None
    for previous in history:
        score = similarity(candidate, previous.title + " " + previous.premise)
        if score >= threshold and (best is None or score > best[1]):
            best = (previous.id, score)
    return best


def score_story(plan: StoryPlan, history: Iterable[StoryIdea] = (),
                limits: StoryLimits = StoryLimits()) -> StoryScore:
    validate_story(plan, limits)
    beats = plan.beats
    hook_words = len(_tokens(beats[0].summary + " " + beats[0].visual_action))
    hook = min(100, 35 + hook_words * 9)
    clarity = min(100, 45 + len(_tokens(plan.idea.premise)) * 4)
    visual = min(100, 40 + sum(bool(b.actor_ids) + bool(b.prop_ids) for b in beats) * 5)
    gaps = sum(1 for a, b in zip(beats, beats[1:]) if b.start - a.end > 1.5)
    pacing = max(0, 100 - gaps * 18 - max(0, len(beats) - 7) * 8)
    duplicate = find_duplicate(plan.idea, history, limits.duplicate_threshold)
    originality = 25 if duplicate else 85
    reasons = []
    if hook < 65:
        reasons.append("hook is visually or verbally weak")
    if clarity < 65:
        reasons.append("premise may need a clearer central question")
    if visual < 65:
        reasons.append("add concrete prop interactions or visible actions")
    if duplicate:
        reasons.append(f"too similar to previous idea {duplicate[0]}")
    total = round(hook * .25 + clarity * .20 + pacing * .15 +
                  visual * .20 + originality * .20)
    return StoryScore(total, hook, clarity, pacing, visual, originality, tuple(reasons))
