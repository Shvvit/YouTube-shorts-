"""Robust OpenAI-compatible LLM calls used by the Shorts generator."""
import json



DEFAULT_GROQ_MODELS = (
    "openai/gpt-oss-20b",
    "openai/gpt-oss-120b",
    "llama-3.3-70b-versatile",
    "llama-3.1-8b-instant",
)


def _error_description(response):
    try:
        payload = response.json()
    except (ValueError, json.JSONDecodeError):
        return response.text[:500], ""
    error = payload.get("error", {}) if isinstance(payload, dict) else {}
    if isinstance(error, dict):
        code = str(error.get("code") or error.get("type") or "")
        message = str(error.get("message") or payload)
    else:
        code, message = "", str(error or payload)
    return message[:500], code.lower()


def call_openai_compatible(prompt, api_key, base_url, model=None, provider="groq",
                           logger=print, post=None):
    """Call a chat-completions endpoint with model-aware JSON compatibility.

    GPT-OSS requires include_reasoning=false when only the final JSON payload
    is wanted. If a provider rejects JSON mode with json_validate_failed,
    retry that same model once with an explicit JSON-only prompt.
    """
    if post is None:
        import requests
        post = requests.post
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
            "response_format": {"type": "json_object"},
            "messages": [{"role": "user", "content": prompt}],
        }
        if model_id.startswith("openai/gpt-oss-"):
            body["include_reasoning"] = False

        response = post(endpoint, json=body, headers=headers, timeout=90)
        if response.status_code == 200:
            logger(f"Model: {model_id}")
            content = response.json()["choices"][0]["message"].get("content")
            if not isinstance(content, str) or not content.strip():
                last_error = f"{model_id}: API zwróciło pustą odpowiedź."
                logger(last_error)
                continue
            return content

        message, code = _error_description(response)
        last_error = f"{response.status_code} dla modelu {model_id}: {message}"
        logger("Błąd API:", last_error)

        # Groq can reject JSON-constrained generation for a particular model.
        # Retry once without response_format instead of discarding the model.
        if response.status_code == 400 and (
            code == "json_validate_failed" or "json_validate_failed" in message.lower()
        ):
            fallback = dict(body)
            fallback.pop("response_format", None)
            fallback["messages"] = [{
                "role": "user",
                "content": prompt + (
                    "\n\nReturn exactly one valid JSON object. Do not use Markdown fences, "
                    "comments, or any text before or after the JSON."
                ),
            }]
            retry = post(endpoint, json=fallback, headers=headers, timeout=90)
            if retry.status_code == 200:
                logger(f"Model: {model_id} (tryb zgodności JSON)")
                content = retry.json()["choices"][0]["message"].get("content")
                if isinstance(content, str) and content.strip():
                    return content
                last_error = f"{model_id}: ponowna próba zwróciła pustą odpowiedź."
            else:
                retry_message, _ = _error_description(retry)
                last_error = f"{retry.status_code} dla modelu {model_id} (ponowna próba): {retry_message}"
                logger("Błąd API:", last_error)

        # Authentication, quota and server errors are not fixed by changing model.
        if response.status_code not in (400, 404):
            break

    raise RuntimeError(last_error)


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

    # Find the first complete top-level object while respecting quoted braces.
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
