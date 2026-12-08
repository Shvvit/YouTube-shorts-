"""Conservative, semantics-preserving cleanup for generated scene mappings.

This is intentionally not an automatic story editor. It only trims accidental
outer whitespace from approved descriptive fields and never changes IDs,
numbers, timing, references, or action meaning.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from .contracts import ContractError, ScenePlan


_TEXT_FIELDS = {
    "location", "visual", "description", "narration", "text", "action",
    "role", "kind", "motivation", "name",
}


@dataclass(frozen=True)
class RepairChange:
    path: str
    before: str
    after: str


@dataclass(frozen=True)
class RepairResult:
    scene: ScenePlan
    changes: tuple[RepairChange, ...]


def normalize_scene(raw: Mapping[str, Any]) -> RepairResult:
    """Trim outer whitespace in descriptive fields, then validate the result."""
    if not isinstance(raw, Mapping):
        raise ContractError("scene must be a mapping")
    changes: list[RepairChange] = []

    def walk(value: Any, path: str = "") -> Any:
        if isinstance(value, Mapping):
            return {key: walk(item, f"{path}.{key}" if path else str(key))
                    for key, item in value.items()}
        if isinstance(value, list):
            return [walk(item, f"{path}[{index}]") for index, item in enumerate(value)]
        if isinstance(value, tuple):
            return tuple(walk(item, f"{path}[{index}]") for index, item in enumerate(value))
        key = path.rsplit(".", 1)[-1].split("[", 1)[0]
        if key in _TEXT_FIELDS and isinstance(value, str):
            cleaned = value.strip()
            if cleaned != value:
                changes.append(RepairChange(path, value, cleaned))
            return cleaned
        return value

    cleaned = walk(raw)
    scene = ScenePlan.from_mapping(cleaned)
    return RepairResult(scene, tuple(changes))
