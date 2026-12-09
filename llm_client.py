"""Reliable, token-conscious Groq/OpenAI-compatible chat completions."""
import json
import re
import time


DEFAULT_GROQ_MODELS = (
    "openai/gpt-oss-20b",
    "openai/gpt-oss-120b",
)

# GPT-OSS supports strict structured outputs on Groq. All fields are required
# and every object rejects unknown keys, as required by strict mode.
SCRIPT_SCHEMA = {
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "rule": {"type": "string"},
        "description": {"type": "string"},
        "world": {"type": "string"},
        "visual_style": {"type": "string"},
        "tags": {"type": "array", "items": {"type": "string"}},
        "cast": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "name": {"type": "string"},
                    "species": {"type": "string"},
                    "shirt": {"type": "string"},
                    "pants": {"type": "string"},
                    "skin": {"type": "string"},
                    "hat": {"type": "string"},
                    "hat_color": {"type": "string"},
                },
                "required": ["id", "name", "species", "shirt", "pants", "skin", "hat", "hat_color"],
                "additionalProperties": False,
            },
        },
        "scenes": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "text": {"type": "string"},
                    "visual": {"type": "string"},
                    "action": {"type": "string"},
                    "location": {"type": "string"},
                    "time": {"type": "string"},
                    "camera": {"type": "string"},
                    "characters": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "id": {"type": "string"},
                                "expression": {"type": "string"},
                                "pose": {"type": "string"},
                            },
                            "required": ["id", "expression", "pose"],
                            "additionalProperties": False,
                        },
                    },
                    "props": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["text", "visual", "action", "location", "time", "camera", "characters", "props"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["title", "rule", "description", "world", "visual_style", "tags", "cast", "scenes"],
    "additionalProperties": False,
}


def _error_description(response):
    try:
        payload = response.json()
    except (ValueError, json.JSONDecodeError):
        return str(getattr(response, "text", ""))[:1000], ""
    error = payload.get("error", {}) if isinstance(payload, dict) else {}
    if isinstance(error, dict):
        code = str(error.get("code") or error.get("type") or "")
        message = str(error.get("message") or payload)
        failed = error.get("failed_generation")
        if failed:
            message += " | failed_generation: " + str(failed)
    else:
        code, message = "", str(error or payload)
    return message[:1500], code.lower()


def _duration_seconds(value):
    """Parse Groq reset durations such as '3.4s', '1m2.5s', or numeric seconds."""
    if value is None:
        return None
    raw = str(value).strip().lower()
    try:
        return max(0.0, float(raw))
    except ValueError:
        pass
    match = re.fullmatch(r"(?:(\d+(?:\.\d+)?)m)?(?:(\d+(?:\.\d+)?)s)?", raw)
    if not match or not any(match.groups()):
        return None
    return float(match.group(1) or 0) * 60 + float(match.group(2) or 0)


def _rate_limit_wait(response, message):
    headers = getattr(response, "headers", {}) or {}
    for key in ("retry-after", "x-ratelimit-reset-tokens", "x-ratelimit-reset-requests"):
        value = next((v for k, v in headers.items() if k.lower() == key), None)
        seconds = _duration_seconds(value)
        if seconds is not None:
            return seconds + 3.0
    match = re.search(r"try again in\s+([0-9.]+)s", message, re.IGNORECASE)
    return float(match.group(1)) + 3.0 if match else 12.0


def _response_content(response, model_id, logger):
    payload = response.json()
    choices = payload.get("choices") or []
    if not choices:
        raise RuntimeError(f"{model_id}: API nie zwróciło żadnego wyboru.")
    choice = choices[0]
    finish_reason = choice.get("finish_reason")
    usage = payload.get("usage") or {}
    if usage:
        logger(
            "Zużycie tokenów:",
            f"prompt={usage.get('prompt_tokens', '?')}",
            f"completion={usage.get('completion_tokens', '?')}",
            f"total={usage.get('total_tokens', '?')}",
            f"finish_reason={finish_reason or '?'}",
        )
    if finish_reason == "length":
        raise RuntimeError(
            f"{model_id}: odpowiedź ucięta przez limit tokenów "
            f"(completion_tokens={usage.get('completion_tokens', '?')})."
        )
    message = choice.get("message") or {}
    content = message.get("content")
    if not isinstance(content, str) or not content.strip():
        raise RuntimeError(f"{model_id}: API zwróciło pustą odpowiedź.")
    return content


def call_openai_compatible(prompt, api_key, base_url, model=None, provider="groq",
                           logger=print, post=None, sleep_fn=None, max_rate_retries=3,
                           schema=None, schema_name="short_script", max_completion_tokens=2200):
    """Call a compatible endpoint with strict JSON schema and bounded rate-limit retries."""
    if post is None:
        import requests
        post = requests.post
    sleep_fn = sleep_fn or time.sleep

    if model:
        models = [model]
    elif provider.lower() == "groq":
        models = list(DEFAULT_GROQ_MODELS)
    else:
        raise ValueError("LLM_MODEL musi być ustawiony dla dostawcy innego niż Groq.")

    endpoint = base_url.rstrip("/") + "/chat/completions"
    headers = {"Authorization": f"Bearer {api_key}"}
    last_error = "Brak dostępnych modeli."

    for model_id in models:
        body = {
            "model": model_id,
            "temperature": 1.0,
            "max_completion_tokens": max_completion_tokens,
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": schema_name,
                    "strict": True,
                    "schema": schema or SCRIPT_SCHEMA,
                },
            },
            "messages": [
                {"role": "system", "content": "You write concise, original, high-retention animated Shorts scripts. Return only the requested structured data."},
                {"role": "user", "content": prompt},
            ],
        }
        if model_id.startswith("openai/gpt-oss-"):
            body["include_reasoning"] = False
            body["reasoning_effort"] = "low"

        rate_attempt = 0
        json_retry_attempt = 0
        while True:
            try:
                response = post(endpoint, json=body, headers=headers, timeout=90)
            except Exception as exc:
                raise RuntimeError(f"Błąd połączenia z API ({model_id}): {exc}") from exc

            if response.status_code == 200:
                logger(f"Model: {model_id}")
                return _response_content(response, model_id, logger)

            message, code = _error_description(response)
            last_error = f"{response.status_code} dla modelu {model_id}: {message}"
            logger("Błąd API:", last_error)

            if response.status_code == 429:
                if rate_attempt >= max_rate_retries:
                    raise RuntimeError(
                        last_error + " | Wyczerpano ograniczone ponowienia limitu; "
                        "nie przełączam modelu, aby nie zużywać kolejnych tokenów."
                    )
                wait = _rate_limit_wait(response, message)
                if wait > 60:
                    raise RuntimeError(
                        last_error + f" | API wymaga oczekiwania {wait:.1f}s; "
                        "zatrzymuję próbę zamiast wykonywać kolejne kosztowne żądania."
                    )
                rate_attempt += 1
                logger(f"Limit Groq (429): czekam {wait:.1f}s i ponawiam ten sam model "
                       f"({rate_attempt}/{max_rate_retries}).")
                sleep_fn(wait)
                continue

            # Groq can occasionally fail while serializing an otherwise valid
            # strict-schema response. Retry that specific generation failure once
            # with a stricter JSON-only reminder; do not retry schema validation,
            # authentication, quota, or unrelated 400 errors.
            failed_json_generation = (
                response.status_code == 400
                and "failed to generate json" in message.lower()
            )
            narration_schema_validation = (
                response.status_code == 400
                and schema_name == "shorts_narration_repair"
                and (
                    "failed to validate json" in message.lower()
                    or code == "json_validate_failed"
                )
            )
            visual_schema_validation = (
                response.status_code == 400
                and schema_name == "shorts_visuals"
                and (
                    "does not match the expected schema" in message.lower()
                    or "jsonschema:" in message.lower()
                    or code == "json_validate_failed"
                )
            )
            if (failed_json_generation or narration_schema_validation or visual_schema_validation) and json_retry_attempt < 1:
                json_retry_attempt += 1
                body["temperature"] = 0.2
                if narration_schema_validation:
                    # Groq can reject otherwise valid output during strict-schema
                    # validation for this small repair task. Fall back to JSON
                    # object mode and enforce the exact shape/count locally.
                    body["response_format"] = {"type": "json_object"}
                    count_match = re.search(r"exactly\s+(\d+)\s+strings", prompt, re.IGNORECASE)
                    expected_scene_texts = count_match.group(1) if count_match else "the same number as the input scenes"
                    retry_system = (
                        "Return exactly one valid JSON object matching the strict schema. "
                        "The object must contain only the key scene_texts. Its value must be "
                        f"an array of exactly {expected_scene_texts} plain strings. No objects, "
                        "numbers, nulls, Markdown or commentary. Each string must be at most "
                        "16 words. The combined strings must contain 100 to 140 spoken words."
                    )
                    retry_prompt = (
                        prompt + "\\n\\nRETRY: The previous narration repair failed schema validation. "
                        f"Regenerate the entire scene_texts array from scratch with exactly "
                        f"{expected_scene_texts} short strings, one for each existing scene, "
                        "with 100-140 words total. Keep every string at 16 words or fewer. "
                        "Use ordinary text only; do not include quotation marks inside the "
                        "narration. Output one JSON object."
                    )
                elif visual_schema_validation:
                    # Retry a missing visual/action field without strict-schema mode.
                    # The caller still validates the exact shape before rendering.
                    body["response_format"] = {"type": "json_object"}
                    expected_scenes = "the same number as the input scenes"
                    try:
                        input_json = prompt.split("Input:\\n", 1)[1].split(
                            "\\nReturn only JSON", 1
                        )[0]
                        input_payload = json.loads(input_json)
                        expected_scenes = str(len(input_payload.get("scenes", [])))
                    except (IndexError, TypeError, ValueError):
                        pass
                    retry_system = (
                        "Return one JSON object with exactly three top-level keys: world, "
                        "visual_style, scenes. scenes must be an array of exactly "
                        f"{expected_scenes} objects. EVERY scene MUST contain BOTH non-empty "
                        "string fields: visual and action. Never omit action. No extra keys, "
                        "nulls, Markdown or commentary."
                    )
                    retry_prompt = (
                        prompt + "\\n\\nRETRY: The previous visual response omitted a required "
                        "scene field. Regenerate the complete visual_design object from scratch. "
                        f"Return exactly {expected_scenes} scene objects in original order. "
                        "For every scene, provide a distinct visual description AND a concrete "
                        "visible action. Verify every scene has both fields before answering. "
                        "Preserve the established world and style. Output JSON only."
                    )
                else:
                    retry_system = (
                        "Return exactly one valid JSON object matching the supplied strict JSON schema. "
                        "Use double quotes for every key and string. Escape quotes inside strings. "
                        "Never omit commas, closing quotes, braces, or required fields. "
                        "Do not include Markdown or commentary."
                    )
                    retry_prompt = (
                        prompt + "\\n\\nRETRY: The previous response was not valid JSON. "
                        "Regenerate the complete object from the beginning. Check every quote, comma, "
                        "array and closing brace. Follow the exact schema; do not truncate or explain."
                    )
                body["messages"] = [
                    {"role": "system", "content": retry_system},
                    {"role": "user", "content": retry_prompt},
                ]
                logger(f"Groq zwrócił niepoprawny JSON dla {schema_name} ({model_id}); "
                       "ponawiam raz z prostszą instrukcją.")
                continue

            # A 404 means this model is unavailable. Only then try the next
            # configured GPT-OSS model. Validation errors and other failures
            # must not trigger additional large prompt submissions.
            if response.status_code == 404:
                break
            raise RuntimeError(last_error)

    raise RuntimeError(last_error)



def normalize_script_visuals(data):
    """Keep strict JSON structure while safely normalizing model-generated visual labels."""
    if not isinstance(data, dict):
        return 0
    changed = 0

    def choice(obj, key, allowed, default, aliases=None):
        nonlocal changed
        raw = obj.get(key)
        value = str(raw or "").strip().lower().replace(" ", "_").replace("-", "_")
        value = (aliases or {}).get(value, value)
        if value not in allowed:
            value = default
        if raw != value:
            changed += 1
        obj[key] = value

    # Location is deliberately open-vocabulary: never collapse an unfamiliar
    # story world (space station, castle, hospital, underwater base, etc.) to "street".
    scene_choices = {
        "time": ({"day", "sunset", "night"}, "day",
                 {"morning": "day", "afternoon": "day", "evening": "sunset", "dusk": "sunset"}),
        "camera": ({"wide", "medium", "close", "closeup", "low"}, "medium",
                   {"close_up": "closeup", "extreme_closeup": "closeup", "extreme_close_up": "closeup"}),
    }
    expressions = {"happy", "laugh", "shocked", "angry", "sad", "smug", "scared", "confused", "neutral"}
    poses = {"idle", "wave", "point", "arms_up", "cheer", "jump", "facepalm", "cover", "shrug", "run", "shock", "angry", "dance", "sad"}
    expression_aliases = {"surprised": "shocked", "surprise": "shocked", "astonished": "shocked",
                          "laughing": "laugh", "smiling": "happy", "worried": "scared", "thinking": "confused"}
    pose_aliases = {"standing": "idle", "stand": "idle", "waving": "wave", "pointing": "point",
                    "running": "run", "walking": "run", "jumping": "jump", "dancing": "dance",
                    "celebrate": "cheer", "celebrating": "cheer", "surprised": "shock",
                    "surprise": "shock", "scared": "shock", "panic": "shock", "thinking": "facepalm"}
    for scene in data.get("scenes", []) if isinstance(data.get("scenes"), list) else []:
        if not isinstance(scene, dict):
            continue
        raw_location = scene.get("location")
        location = str(raw_location or "unspecified location").strip().lower()
        if raw_location != location:
            changed += 1
        scene["location"] = location[:100]
        for key, (allowed, default, aliases) in scene_choices.items():
            choice(scene, key, allowed, default, aliases)
        for character in scene.get("characters", []) if isinstance(scene.get("characters"), list) else []:
            if not isinstance(character, dict):
                continue
            choice(character, "expression", expressions, "happy", expression_aliases)
            choice(character, "pose", poses, "idle", pose_aliases)
    return changed


def extract_json_object(text):
    """Parse JSON directly, from a Markdown fence, or from surrounding prose."""
    if not isinstance(text, str):
        raise ValueError("Odpowiedź modelu nie jest tekstem.")
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.split("\n", 1)[-1]
        if cleaned.rstrip().endswith("```"):
            cleaned = cleaned.rstrip()[:-3].strip()
    try:
        value = json.loads(cleaned)
        if isinstance(value, dict):
            return value
    except json.JSONDecodeError:
        pass

    start = cleaned.find("{")
    if start < 0:
        raise ValueError("Odpowiedź modelu nie zawiera obiektu JSON.")
    depth = 0
    in_string = False
    escaped = False
    for index in range(start, len(cleaned)):
        char = cleaned[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                value = json.loads(cleaned[start:index + 1])
                if isinstance(value, dict):
                    return value
                break
    raise ValueError("Nie udało się znaleźć poprawnego obiektu JSON w odpowiedzi modelu.")
