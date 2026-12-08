"""Small, deterministic helpers for script narration constraints."""
import json


MIN_SPOKEN_WORDS = 100
MAX_SPOKEN_WORDS = 140
MAX_WORDS_PER_SCENE = 16


def count_spoken_words(data):
    """Count narration words only; visual directions and metadata are excluded."""
    scenes = data.get("scenes", []) if isinstance(data, dict) else []
    return sum(
        len(scene.get("text", "").split())
        for scene in scenes
        if isinstance(scene, dict) and isinstance(scene.get("text"), str)
    )


def build_length_repair_prompt(data, current_count):
    """Ask the model to repair only narration length while preserving the story."""
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return f"""Repair the narration length of this existing animated Short.

The current narration has {current_count} words. It MUST contain 100-140 spoken
words after your edit. Keep the existing 10-13 scenes and keep every scene's
spoken sentence at 16 words or fewer. Aim for 10-13 words per scene, adding
meaningful story information rather than filler.

CRITICAL PRESERVATION RULES:
- Keep the same title, rule, premise, characters, scene order and ending.
- Keep the first scene's opening hook exactly as it is.
- Keep every scene's visual, action, location, time, camera, characters and props
  exactly unchanged. Edit ONLY the "text" values.
- Expand short narration with concrete cause/effect, reactions and escalation.
  Do not repeat ideas or add unrelated events.
- Do not remove scenes or add scenes.
- Return the complete valid JSON object only, matching the same schema.
- Count spoken words across all scene text fields before returning.

Existing script:
{payload}"""
