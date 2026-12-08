"""Character identity bible and deterministic emotion tracks."""
from __future__ import annotations
from dataclasses import dataclass
import math
from typing import Iterable
from .contracts import ContractError

_EMOTIONS = {"neutral", "happy", "sad", "angry", "afraid", "surprised", "confident", "disgusted"}
_COLORS = {"skin", "hair", "top", "bottom", "accessory", "accent"}

@dataclass(frozen=True)
class CharacterSpec:
    id: str
    silhouette: str
    palette: tuple[tuple[str, str], ...]
    outfit: str
    signature: tuple[str, ...] = ()
    voice_profile: str = ""

@dataclass(frozen=True)
class EmotionKey:
    time: float
    emotion: str
    intensity: float = 1.0

@dataclass(frozen=True)
class CharacterState:
    actor_id: str
    emotion: str
    intensity: float
    identity_fingerprint: tuple[object, ...]

def validate_character(character: CharacterSpec) -> None:
    if not character.id.strip() or not character.silhouette.strip() or not character.outfit.strip():
        raise ContractError("character needs ID, silhouette and outfit")
    if len(character.id) > 64 or len(character.silhouette) > 120 or len(character.outfit) > 240:
        raise ContractError("character identity field exceeds its length limit")
    if len(character.palette) < 2 or len(character.palette) > len(_COLORS):
        raise ContractError("character palette must define 2 to 6 color slots")
    slots = [slot for slot, color in character.palette]
    if len(slots) != len(set(slots)) or any(slot not in _COLORS for slot in slots):
        raise ContractError("character palette has duplicate or unsupported slots")
    if any(not color.strip() or len(color) > 40 for _, color in character.palette):
        raise ContractError("character palette contains an invalid color")
    if len(character.signature) > 8 or any(not item.strip() for item in character.signature):
        raise ContractError("character signature details must be non-empty (max 8)")
    if len(set(character.signature)) != len(character.signature):
        raise ContractError("character signature details must be unique")

def identity_fingerprint(character: CharacterSpec) -> tuple[object, ...]:
    validate_character(character)
    return (character.silhouette, tuple(sorted(character.palette)), character.outfit,
            tuple(sorted(character.signature)), character.voice_profile)

class CharacterTimeline:
    """Absolute-time emotion lookup; identity fields are immutable across every state."""
    def __init__(self, character: CharacterSpec, keys: Iterable[EmotionKey], duration: float):
        validate_character(character)
        if isinstance(duration, bool) or not isinstance(duration, (int, float)) or not math.isfinite(duration) or duration <= 0:
            raise ContractError("character timeline duration must be positive and finite")
        self.character = character
        self.duration = float(duration)
        self.fingerprint = identity_fingerprint(character)
        self.keys = tuple(sorted(keys, key=lambda key: key.time))
        previous = -1.0
        for key in self.keys:
            if key.emotion not in _EMOTIONS:
                raise ContractError(f"unsupported emotion {key.emotion!r}")
            if not math.isfinite(key.time) or not 0 <= key.time <= self.duration or key.time <= previous:
                raise ContractError("emotion key times must be unique, increasing and in bounds")
            if not math.isfinite(key.intensity) or not 0 <= key.intensity <= 1:
                raise ContractError("emotion intensity must be between 0 and 1")
            previous = key.time

    def evaluate(self, time: float) -> CharacterState:
        if isinstance(time, bool) or not isinstance(time, (int, float)) or not math.isfinite(time) or not 0 <= time <= self.duration:
            raise ContractError("character evaluation time is outside the timeline")
        active = [key for key in self.keys if key.time <= time]
        key = active[-1] if active else EmotionKey(0, "neutral", 0.0)
        return CharacterState(self.character.id, key.emotion, key.intensity, self.fingerprint)
