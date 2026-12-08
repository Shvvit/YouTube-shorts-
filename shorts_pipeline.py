"""Four-stage, task-separated Groq pipeline for Shorts generation.

Each stage has a dedicated API key and strict output schema. Local validation
remains authoritative; the model reviewer cannot bypass hard constraints.
"""
import json

from llm_client import SCRIPT_SCHEMA, call_openai_compatible, extract_json_object, normalize_script_visuals
from script_constraints import count_spoken_words, build_length_repair_prompt


TOPIC_SCHEMA = {
    "type": "object",
    "properties": {
        "topic": {"type": "string"},
        "premise": {"type": "string"},
        "hook": {"type": "string"},
        "genre": {"type": "string"},
        "setting": {"type": "string"},
        "why_compelling": {"type": "string"},
    },
    "required": ["topic", "premise", "hook", "genre", "setting", "why_compelling"],
    "additionalProperties": False,
}


def _object_schema(properties, required, name):
    return {"type": "object", "properties": properties, "required": required,
            "additionalProperties": False}


def _copy_schema(value):
    return json.loads(json.dumps(value))


def build_draft_schema():
    full = _copy_schema(SCRIPT_SCHEMA)
    props = full["properties"]
    scene = props["scenes"]["items"]
    for key in ("visual", "action", "location", "time", "camera"):
        scene["properties"].pop(key, None)
        scene["required"].remove(key)
    for key in ("world", "visual_style"):
        props.pop(key, None)
        full["required"].remove(key)
    return full


def build_visual_schema():
    scene_properties = {
        "visual": {"type": "string"},
        "action": {"type": "string"},
        "location": {"type": "string"},
        "time": {"type": "string"},
        "camera": {"type": "string"},
    }
    scene_schema = _object_schema(
        scene_properties, list(scene_properties.keys()), "visual_scene"
    )
    return _object_schema({
        "world": {"type": "string"},
        "visual_style": {"type": "string"},
        "scenes": {"type": "array", "items": scene_schema},
    }, ["world", "visual_style", "scenes"], "visual_design")


DRAFT_SCHEMA = build_draft_schema()
VISUAL_SCHEMA = build_visual_schema()
REVIEW_SCHEMA = _object_schema({
    "approved": {"type": "boolean"},
    "issues": {"type": "array", "items": {"type": "string"}},
    "repair_instructions": {"type": "string"},
}, ["approved", "issues", "repair_instructions"], "quality_review")


def _call(call_task, task, prompt, schema, schema_name, max_tokens):
    raw = call_task(task, prompt, schema, schema_name, max_tokens)
    return extract_json_object(raw)


def _require_text(obj, fields, stage):
    for field in fields:
        if not isinstance(obj.get(field), str) or not obj[field].strip():
            raise ValueError(f"{stage}: missing or empty '{field}'")


def normalize_tags(data, topic):
    """Repair non-critical tag-count drift deterministically without another API call."""
    raw = data.get("tags", [])
    tags = []
    seen = set()

    def add(value):
        if not isinstance(value, str):
            return
        value = " ".join(value.strip().split())[:40].strip(" ,#")
        key = value.casefold()
        if value and key not in seen and len(tags) < 8:
            tags.append(value)
            seen.add(key)

    if isinstance(raw, list):
        for value in raw:
            add(value)

    for field in ("genre", "setting", "topic"):
        add(topic.get(field, ""))

    stop_words = {
        "the", "and", "for", "with", "from", "that", "this", "into", "what",
        "when", "where", "why", "how", "are", "was", "were", "has", "have",
        "hidden", "little", "story", "about", "under", "over", "through",
    }
    source = " ".join(str(topic.get(field, "")) for field in ("premise", "hook", "why_compelling"))
    for word in source.replace(",", " ").replace(".", " ").replace("?", " ").split():
        cleaned = word.strip(" \\t\\n:;.!?()[]{}\"'").lower()
        if len(cleaned) >= 4 and cleaned not in stop_words:
            add(cleaned)
        if len(tags) >= 5:
            break

    for fallback in ("animated short", "short story", "3D animation", "YouTube Shorts"):
        if len(tags) >= 5:
            break
        add(fallback)

    data["tags"] = tags[:8]
    return data["tags"]


def visual_quality_issues(data):
    """Cheap deterministic checks for common low-quality or incomplete scene data."""
    issues = []
    scenes = data.get("scenes", []) if isinstance(data, dict) else []
    seen_visuals, cameras = set(), []
    for index, scene in enumerate(scenes, 1):
        visual = str(scene.get("visual", "")).strip()
        action = str(scene.get("action", "")).strip()
        location = str(scene.get("location", "")).strip().lower()
        camera = str(scene.get("camera", "")).strip().lower()
        visual_words = len(visual.split())
        action_words = len(action.split())
        if not 6 <= visual_words <= 26:
            issues.append(f"Scene {index}: visual description length is {visual_words} words; target 8-20.")
        if not 3 <= action_words <= 16:
            issues.append(f"Scene {index}: action description length is {action_words} words; target 5-12.")
        if not location:
            issues.append(f"Scene {index}: location is empty.")
        if visual:
            normalized_visual = visual.casefold()
            if normalized_visual in seen_visuals:
                issues.append(f"Scene {index}: visual description duplicates another scene.")
            seen_visuals.add(normalized_visual)
        if camera:
            cameras.append(camera)
        if index > 1:
            previous = scenes[index - 2]
            if action and action.casefold() == str(previous.get("action", "")).strip().casefold():
                issues.append(f"Scene {index}: action exactly repeats the previous scene.")
    if len(scenes) >= 8 and len(set(cameras)) < 2:
        issues.append("Camera framing never changes; use at least two suitable shot types.")
    return issues


def generate_short(recent, language, call_task, validate_script, logger=print):
    """Run topic -> story -> visuals -> reviewer; one bounded repair at most."""
    lang = "English" if str(language).lower() == "en" else "Polish"
    recent_text = "\n".join(f"- {item}" for item in (recent or [])[-20:]) or "- none"

    topic_prompt = f"""Choose ONE fresh, highly visual YouTube Shorts idea.
Narration language: {lang}. Be broad: real places, science, history, mystery,
animals, fantasy, comedy, survival, school, sports, games or unusual everyday
situations. Do not lock into one genre, town format or game aesthetic.
Avoid these recent topics:
{recent_text}
Choose a simple premise with immediate stakes, a curiosity gap and a visual payoff.
Return only JSON matching the topic schema."""
    topic = _call(call_task, "topics", topic_prompt, TOPIC_SCHEMA, "shorts_topic", 500)
    _require_text(topic, ["topic", "premise", "hook", "genre", "setting", "why_compelling"], "topic")
    if len(topic["premise"]) > 500 or len(topic["hook"]) > 240:
        raise ValueError("topic stage: premise or hook exceeds safe length")
    logger(f"Temat wybrany: {topic['topic']} ({topic['genre']}, {topic['setting']})")

    draft_prompt = f"""Write the complete spoken story and cast for this selected idea.
Language: {lang}
TOPIC: {json.dumps(topic, ensure_ascii=False)}
Create an original high-retention animated Short: immediate hook, clear protagonist
goal, escalating obstacles, logical twist and satisfying ending. Include 5-8 relevant,
distinct YouTube tags (short lowercase phrases, no # symbol). 10-13 scenes;
110-130 spoken words total; 10-13 per scene when practical, max 16 words each.
Every scene advances the story. Use 2-3 distinct consistent characters, protagonist
first. Scene characters must reference cast IDs. Props must be concrete and relevant.
Do NOT write visual descriptions, world design, camera, time or location; those belong
to the next dedicated stage. Return only JSON matching the draft schema."""
    draft = _call(call_task, "script", draft_prompt, DRAFT_SCHEMA, "shorts_story", 1800)
    _require_text(draft, ["title", "rule", "description"], "script")
    original_tag_count = len(draft.get("tags", [])) if isinstance(draft.get("tags"), list) else 0
    normalize_tags(draft, topic)
    if len(draft["tags"]) != original_tag_count:
        logger(f"Automatycznie naprawiono liczbę tagów: {original_tag_count} -> {len(draft['tags'])}.")
    draft["world"] = "Pending dedicated visual design."
    draft["visual_style"] = "Pending dedicated visual design."
    for scene in draft.get("scenes", []):
        scene.update({"visual": "Pending visual design.", "action": "Pending visual design.",
                      "location": "unspecified", "time": "day", "camera": "medium"})

    visual_input = {
        "topic": topic,
        "world_and_style_requirements": "Build a coherent world and specific consistent visual style suited to this topic.",
        "cast": draft.get("cast", []),
        "scenes": [{"text": s.get("text", ""), "characters": s.get("characters", []),
                    "props": s.get("props", [])} for s in draft.get("scenes", [])],
    }
    visual_prompt = f"""Design the visual direction for this exact story. Do not change its plot,
spoken words, cast, scene order or props. Use the story-specific setting and style;
avoid generic town backdrops. Keep character appearances consistent and give each
scene a distinct readable composition, concrete physical action and useful environment.
Vary camera framing and location where the story supports it. Visual descriptions:
8-20 words each; action: 5-12 words. Use time day/sunset/night and camera
wide/medium/close/closeup/low. Return world, visual_style and exactly one visual
scene object per input scene, in the same order. Input:
{json.dumps(visual_input, ensure_ascii=False)}
Return only JSON matching the visual schema."""
    visual = _call(call_task, "visuals", visual_prompt, VISUAL_SCHEMA, "shorts_visuals", 1800)
    _require_text(visual, ["world", "visual_style"], "visuals")
    if len(visual.get("scenes", [])) != len(draft.get("scenes", [])):
        raise ValueError("visual stage: scene count does not match story")
    draft["world"] = visual["world"]
    draft["visual_style"] = visual["visual_style"]
    for index, (scene, visual_scene) in enumerate(zip(draft["scenes"], visual["scenes"]), 1):
        _require_text(visual_scene, ["visual", "action", "location", "time", "camera"], f"visual scene {index}")
        scene.update(visual_scene)

    normalize_script_visuals(draft)
    validate_script(draft, check_word_count=False)
    word_count = count_spoken_words(draft)
    if not 100 <= word_count <= 140:
        logger(f"Scenariusz ma {word_count} słów; jedna korekta długości.")
        repaired = _call(
            call_task, "review", build_length_repair_prompt(draft, word_count),
            SCRIPT_SCHEMA, "shorts_length_repair", 2200,
        )
        normalize_script_visuals(repaired)
        draft = repaired

    validate_script(draft)
    review_prompt = f"""Audit this completed YouTube Short before rendering.
Check: immediate understandable hook; coherent cause/effect; no plot contradictions;
scene progression and non-repetition; narration 100-140 words and <=16 words per
scene; all scene character IDs exist; world/style match topic; each visual/action
is concrete and renderable; camera/location variation; no empty or vague scenes.
Do not invent problems. Approve only if it is render-ready. If not, list concise,
specific issues and give minimal repair instructions. Do not rewrite the story.
SCRIPT:
{json.dumps(draft, ensure_ascii=False)}
Return only JSON matching the review schema."""
    review = _call(call_task, "review", review_prompt, REVIEW_SCHEMA, "shorts_quality_review", 700)
    if not isinstance(review.get("approved"), bool) or not isinstance(review.get("issues"), list):
        raise ValueError("review stage: malformed audit result")
    local_issues = visual_quality_issues(draft)
    if local_issues:
        logger("Lokalna kontrola wizualna wykryła problemy: " + "; ".join(local_issues[:5]))
        review["approved"] = False
        review["issues"] = list(review.get("issues", [])) + local_issues
        if not str(review.get("repair_instructions", "")).strip():
            review["repair_instructions"] = "Fix every listed deterministic visual-quality issue with minimal changes."
    if not review["approved"]:
        instructions = str(review.get("repair_instructions", "")).strip()
        if not instructions:
            raise ValueError("Kontrola jakości odrzuciła scenariusz bez instrukcji poprawy.")
        repair_prompt = f"""Repair this script using only the listed quality findings.
Preserve the topic and core story. Make the smallest necessary changes. Maintain
the exact required schema, 10-13 scenes, 100-140 spoken words, <=16 words per scene,
2-3 cast members and valid scene references. Keep world-specific visuals concrete.
Findings: {json.dumps(review.get("issues", []), ensure_ascii=False)}
Instructions: {instructions}
Current script: {json.dumps(draft, ensure_ascii=False)}
Return the complete corrected script JSON only."""
        repaired = _call(call_task, "review", repair_prompt, SCRIPT_SCHEMA, "shorts_quality_repair", 2200)
        normalize_script_visuals(repaired)
        validate_script(repaired)
        remaining = visual_quality_issues(repaired)
        if remaining:
            raise ValueError("Scenariusz nadal nie przechodzi lokalnej kontroli wizualnej: " + "; ".join(remaining[:5]))
        logger("Kontrola jakości: wykonano jedną ograniczoną poprawkę.")
        return repaired

    logger("Kontrola jakości Groq: zaakceptowano.")
    return draft
