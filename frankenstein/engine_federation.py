"""Deterministic routing between specialist engines in the Frankenstein pipeline.
This is an orchestration contract, not a claim that every engine is installed.
The browser renderer remains the production path until a benchmark winner is
explicitly promoted. All integrations are optional and have free local modes.
"""
from __future__ import annotations
from dataclasses import dataclass
from enum import Enum
from typing import Iterable
from .contracts import ContractError

class Task(str, Enum):
    SCENE_RENDER = "scene_render"
    ASSET_AUTHORING = "asset_authoring"
    PHYSICS_BAKE = "physics_bake"
    VIDEO_CAPTURE = "video_capture"
    VIDEO_ENCODE = "video_encode"
    VIDEO_QA = "video_qa"

@dataclass(frozen=True)
class Backend:
    id: str
    role: str
    tasks: frozenset[Task]
    execution: str
    free_local: bool = True

@dataclass(frozen=True)
class Route:
    task: Task
    backend: Backend
    reason: str

# Priority is intentional: Babylon is a candidate; Three remains the fallback.
BACKENDS = (
    Backend("babylon", "browser 3D scene renderer", frozenset({Task.SCENE_RENDER}), "browser"),
    Backend("three", "legacy browser 3D renderer", frozenset({Task.SCENE_RENDER}), "browser"),
    Backend("godot", "optional physics and complex animation baker", frozenset({Task.PHYSICS_BAKE}), "headless/local"),
    Backend("blender", "offline model/material/animation authoring", frozenset({Task.ASSET_AUTHORING}), "headless/local"),
    Backend("playwright", "deterministic browser capture", frozenset({Task.VIDEO_CAPTURE}), "headless browser"),
    Backend("ffmpeg", "video encoding and frame extraction", frozenset({Task.VIDEO_ENCODE, Task.VIDEO_QA}), "local CLI"),
)

def route_task(task: Task | str, *, installed: Iterable[str] | None = None) -> Route:
    """Choose the first installed specialist for a task; never silently fake it."""
    try:
        selected_task = task if isinstance(task, Task) else Task(task)
    except ValueError as exc:
        raise ContractError(f"unknown federation task: {task!r}") from exc
    available = None if installed is None else frozenset(installed)
    candidates = [item for item in BACKENDS if selected_task in item.tasks]
    if available is not None:
        candidates = [item for item in candidates if item.id in available]
    if not candidates:
        raise ContractError(f"no installed backend supports task {selected_task.value!r}")
    backend = candidates[0]
    reasons = {
        "babylon": "preferred modern browser renderer; must pass the shared scene benchmark first",
        "three": "known-good compatibility fallback while Babylon is being evaluated",
        "godot": "specialist offline physics/animation bake; not part of every frame render",
        "blender": "specialist offline asset authoring and reusable animation baking",
        "playwright": "captures the browser renderer without changing its scene semantics",
        "ffmpeg": "single local tool for deterministic encoding and MP4 frame sampling",
    }
    return Route(selected_task, backend, reasons[backend.id])

def validate_federation(*, require_free_local: bool = True) -> None:
    """Fail fast if registry IDs collide or a selected backend violates policy."""
    ids = [backend.id for backend in BACKENDS]
    if len(ids) != len(set(ids)):
        raise ContractError("federation backend IDs must be unique")
    for backend in BACKENDS:
        if not backend.id or not backend.tasks:
            raise ContractError("every backend needs an ID and at least one task")
        if require_free_local and not backend.free_local:
            raise ContractError(f"backend {backend.id!r} is not approved for free local use")