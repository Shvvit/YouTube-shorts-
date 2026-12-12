"""Safe localization helpers for source-backed Shorts.

Translation may change language, never the underlying facts, scene order, or numeric
claims. Source data and visual metadata are deliberately kept immutable.
"""
from __future__ import annotations

import json
import os
import re
from copy import deepcopy

import requests

LANGUAGES = {
    "en": {"name": "English", "piper_model": "en_US-amy-medium", "piper_lang": "en-us"},
    "ru": {"name": "Russian", "piper_model": "ru_RU-ruslan-medium", "piper_lang": "ru"},
}

API_URL = "https://api.groq.com/openai/v1/chat/completions"
NUMBER_PATTERN = re.compile(r"(?<![A-Za-z])\d+(?:[.,]\d+)?%?(?![A-Za-z])")


def language_profile(language: str) -> dict:
    """Return a supported locale profile; fail closed for unknown languages."""
    code = str(language).strip().lower()
    if code not in LANGUAGES:
        raise ValueError(f"Unsupported language: {language}")
    return dict(LANGUAGES[code])


def _numeric_tokens(value: str) -> list[str]:
    return [token.replace(",", ".") for token in NUMBER_PATTERN.findall(value)]


def validate_translation(original: dict, translated: dict) -> None:
    """Require one-to-one scene mapping and preserve all visible numeric tokens."""
    source_scenes = original.get("scenes")
    target_scenes = translated.get("scenes")
    if not isinstance(source_scenes, list) or not isinstance(target_scenes, list):
        raise ValueError("Localization requires scene arrays.")
    if len(source_scenes) != len(target_scenes):
        raise ValueError("Translation changed the number of scenes.")
    for index, (source, target) in enumerate(zip(source_scenes, target_scenes)):
        if source.get("type") != target.get("type"):
            raise ValueError(f"Translation changed scene type at index {index}.")
        for field in ("text", "title"):
            if field in source:
                value = target.get(field)
                if not isinstance(value, str) or not value.strip():
                    raise ValueError(f"Missing translated {field} at scene {index}.")
                if _numeric_tokens(source[field]) != _numeric_tokens(value):
                    raise ValueError(f"Translation changed numeric tokens in scene {index}/{field}.")
                if field == "text" and source.get("type") == "item" and len(value.split()) > 5:
                    raise ValueError(f"Translated item caption exceeds five words at scene {index}.")
        source_label = (source.get("comparison") or {}).get("label")
        target_label = (target.get("comparison") or {}).get("label")
        if source_label and (not isinstance(target_label, str) or not target_label.strip()):
            raise ValueError(f"Missing translated comparison label at scene {index}.")
        if source_label and _numeric_tokens(source_label) != _numeric_tokens(target_label):
            raise ValueError(f"Translation changed numeric tokens in comparison label at scene {index}.")
    if original.get("title"):
        title = translated.get("title")
        if not isinstance(title, str) or not title.strip() or len(title) > 100:
            raise ValueError("Missing or overlong localized video title.")
        if _numeric_tokens(original["title"]) != _numeric_tokens(title):
            raise ValueError("Translation changed numeric tokens in video title.")
    if original.get("footer"):
        footer = translated.get("footer")
        if not isinstance(footer, str) or not footer.strip():
            raise ValueError("Missing translated footer.")
        if _numeric_tokens(original["footer"]) != _numeric_tokens(footer):
            raise ValueError("Translation changed numeric tokens in footer.")


def translate_short(short: dict, narration: str, language: str, *,
                    api_key: str | None = None, model: str | None = None,
                    session=requests, _short_caption_retry: int = 0) -> tuple[dict, str]:
    """Translate display copy and narration while preserving facts and scene structure."""
    profile = language_profile(language)
    if language.lower() == "en":
        return deepcopy(short), narration
    key = api_key or os.getenv("GROQ_SCRIPT_KEY") or os.getenv("GROQ_TOPICS_KEY")
    if not key:
        raise RuntimeError("GROQ_SCRIPT_KEY or GROQ_TOPICS_KEY is required for localization.")
    payload = {
        "scenes": [
            {**{field: scene[field] for field in ("text", "title") if isinstance(scene.get(field), str)},
             "scene_type": scene.get("type", ""),
             **({"comparison_label": scene["comparison"]["label"]} if scene.get("comparison", {}).get("label") else {})}
            for scene in short.get("scenes", [])
        ],
        "footer": short.get("footer", ""),
        "title": short.get("title", ""),
        "narration": narration,
    }
    prompt = (
        "Translate this YouTube Shorts copy into " + profile["name"] + ". "
        "Return JSON only with keys scenes, narration, and title when title is supplied. Keep exactly the same scene count "
        "and order. Translate only supplied text; do not add, remove, explain, or correct facts. "
        "Preserve every number, unit, named entity, and [PAUSE:...] marker exactly. "
        "Keep scene text concise and natural for a native speaker. For every item scene, keep caption text to at most 5 whitespace-separated words, preferably 2–3 short words. Captions are labels, not sentences. Never include filler words. " + (f"STRICT BREVITY RETRY {_short_caption_retry}: rewrite every item caption as the shortest natural label possible (2–3 words preferred, 5 words maximum). Remove articles, filler, explanations, and sentence structure. Never put narration into a caption." if _short_caption_retry else "") + " "
        "Translate the video title, footer, and any comparison_label too. Keep the video title under 100 characters. Each scenes entry must contain the same text/title keys as its input entry, plus comparison_label when present. "
        "Input JSON: " + json.dumps(payload, ensure_ascii=False)
    )
    request_body = {
        "model": model or os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"),
        "temperature": 0.1,
        "max_completion_tokens": 1400,
        "response_format": {"type": "json_object"},
        "include_reasoning": False,
        "reasoning_effort": "low",
        "messages": [
            {"role": "system", "content": "You are a precise audiovisual localization translator. Output valid JSON only."},
            {"role": "user", "content": prompt},
        ],
    }
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    response = session.post(API_URL, headers=headers, json=request_body, timeout=(10, 60))
    if response.status_code == 400:
        # Some Groq model deployments reject optional JSON/reasoning controls.
        # Retry once with the portable chat-completions request shape.
        fallback_body = dict(request_body)
        for optional in ("temperature", "response_format", "include_reasoning", "reasoning_effort"):
            fallback_body.pop(optional, None)
        response = session.post(API_URL, headers=headers, json=fallback_body, timeout=(10, 60))
    if response.status_code != 200:
        raise RuntimeError(f"Groq localization HTTP {response.status_code}: {response.text[:800]}")
    content = response.json()["choices"][0]["message"]["content"]
    localized = json.loads(content)
    result = deepcopy(short)
    translated_scenes = localized.get("scenes")
    if not isinstance(translated_scenes, list) or len(translated_scenes) != len(result.get("scenes", [])):
        raise ValueError("Translation returned an invalid scene list.")
    for index, translated_scene in enumerate(translated_scenes):
        if not isinstance(translated_scene, dict):
            raise ValueError(f"Invalid translated scene {index}.")
        for field in ("text", "title"):
            if field in result["scenes"][index]:
                result["scenes"][index][field] = translated_scene.get(field)
        if result["scenes"][index].get("comparison", {}).get("label"):
            result["scenes"][index]["comparison"]["label"] = translated_scene.get("comparison_label")
    if result.get("footer"):
        result["footer"] = localized.get("footer")
    if short.get("title"):
        result["title"] = localized.get("title")
    translated_narration = localized.get("narration")
    if not isinstance(translated_narration, str) or not translated_narration.strip():
        raise ValueError("Translation returned empty narration.")
    try:
        validate_translation(short, result)
    except ValueError as exc:
        if "exceeds five words" in str(exc) and _short_caption_retry < 4:
            return translate_short(short, narration, language, api_key=key, model=model, session=session, _short_caption_retry=_short_caption_retry + 1)
        raise
    if re.findall(r"\[PAUSE:\d{2,4}\]", narration) != re.findall(r"\[PAUSE:\d{2,4}\]", translated_narration):
        raise ValueError("Translation changed narration pause markers.")
    if _numeric_tokens(narration) != _numeric_tokens(translated_narration):
        raise ValueError("Translation changed numeric tokens in narration.")
    return result, translated_narration


def scale_timeline_for_translation(original: dict, translated: dict, original_narration: str,
                                  translated_narration: str) -> dict:
    """Scale scene timing to translated narration length without changing scene order."""
    clean = lambda value: re.sub(r"\[PAUSE:\d{2,4}\]", "", value)
    source_length = max(1, len(clean(original_narration)))
    target_length = len(clean(translated_narration))
    ratio = target_length / source_length
    if not 0.75 <= ratio <= 1.35:
        raise ValueError(f"Translation changes narration length too much for safe timing ({ratio:.2f}x).")
    result = deepcopy(translated)
    for scene in result.get("scenes", []):
        if isinstance(scene.get("seconds"), (int, float)):
            scene["seconds"] = round(float(scene["seconds"]) * ratio, 2)
    total = sum(float(scene.get("seconds", 0)) for scene in result.get("scenes", []))
    if not 8 <= total <= 60:
        raise ValueError(f"Localized video duration would be outside 8–60 seconds ({total:.2f}s).")
    return result


def localize_outputs(short: dict, research: dict, narration: str, language: str):
    """Build a localized draft bundle; source report and citations remain unchanged."""
    profile = language_profile(language)
    short_for_translation = deepcopy(short)
    short_for_translation["title"] = research.get("topic", "")
    localized_short, localized_narration = translate_short(short_for_translation, narration, language)
    localized_short = scale_timeline_for_translation(short, localized_short, narration, localized_narration)
    localized_research = deepcopy(research)
    if localized_short.get("title"):
        localized_research["topic"] = localized_short["title"]
    localized_research["language"] = language
    localized_research["language_name"] = profile["name"]
    localized_research["source_language"] = "en"
    localized_research["translation_status"] = "machine_translated_requires_native_review" if language != "en" else "original"
    localized_research["sources"] = deepcopy(research.get("sources", []))
    return localized_short, localized_research, localized_narration
