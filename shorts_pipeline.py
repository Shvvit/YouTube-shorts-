"""Four-stage, task-separated Groq pipeline for Shorts generation.

Each stage has a dedicated API key and strict output schema. Local validation
remains authoritative; the model reviewer cannot bypass hard constraints.
"""
import json

from llm_client import SCRIPT_SCHEMA, call_openai_compatible, extract_json_object, normalize_script_visuals
from script_constraints import count_spoken_words
from scene_director import scene_physical_issues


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
    # Keep this contract minimal: Groq models sometimes omit metadata even when
    # strict schema marks it required. Visual/action are the only model-owned fields;
    # location and time are inferred/fallback-filled locally after parsing.
    scene_properties = {
        "visual": {"type": "string"},
        "action": {"type": "string"},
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
}, ["approved", "issues"], "quality_review")

LENGTH_REPAIR_SCHEMA = _object_schema({
    "scene_texts": {"type": "array", "items": {"type": "string"}},
}, ["scene_texts"], "narration_repair")

SCENE_COUNT_REPAIR_SCHEMA = _object_schema({
    "scenes": {"type": "array", "items": _copy_schema(DRAFT_SCHEMA["properties"]["scenes"]["items"])},
}, ["scenes"], "scene_count_repair")


def pad_slightly_short_narration(draft, minimum=100, maximum=140):
    """Fill modest narration shortfalls locally, without another fragile LLM call."""
    scenes = draft.get("scenes", [])
    missing = minimum - count_spoken_words(draft)
    # A model occasionally returns a noticeably short draft despite the 110-125
    # word instruction. Repair up to 24 words locally; larger gaps still use LLM.
    if missing <= 0 or missing > 24:
        return False
    phrases = [
        "before anyone could react",  # 4
        "as the lights flickered",    # 4
        "for one brief moment",       # 4
        "while everyone watched",     # 3
        "as silence fell",            # 3
        "in the fading light",        # 4
        "without warning",            # 2
        "just beyond them",           # 3
        "for a moment",               # 3
        "just then",                  # 2
        "nearby",                     # 1
    ]
    used = set()
    while missing > 0:
        choices = []
        for phrase in phrases:
            count = len(phrase.split())
            if count > missing:
                continue
            for index, scene in enumerate(scenes):
                if index in used or not isinstance(scene.get("text"), str) or not scene["text"].strip():
                    continue
                if len(scene["text"].split()) + count <= 16:
                    choices.append((count, len(scene["text"].split()), index, phrase))
        if not choices:
            return False
        # Prefer the largest useful phrase and a scene with room, spreading
        # additions across distinct beats instead of bloating one caption.
        count, _, index, phrase = max(choices, key=lambda item: (item[0], item[1]))
        scene = scenes[index]
        scene["text"] = scene["text"].rstrip().rstrip(".!?") + ", " + phrase + "."
        used.add(index)
        missing -= count
    return minimum <= count_spoken_words(draft) <= maximum and all(
        len(scene.get("text", "").split()) <= 16 for scene in scenes
    )


def repair_scene_count(draft, call_task, language, logger=print):
    """Repair a model draft that violates the hard 10-13 scene contract."""
    scenes = draft.get("scenes", [])
    if isinstance(scenes, list) and 10 <= len(scenes) <= 13:
        return draft
    original_count = len(scenes) if isinstance(scenes, list) else 0
    target_count = 10
    lang = "English" if str(language).lower() == "en" else "Polish"
    prompt = f"""Repair the scene structure of this Short in {lang}.
Return exactly {target_count} scenes in the required JSON schema.
Preserve the same premise, characters, core events, cause-and-effect and ending.
If there are too few scenes, split the existing story into additional meaningful
visual beats (setup, reaction, consequence, discovery); do not add unrelated events.
If there are too many, combine only redundant beats without losing story information.
Each scene needs 1-3 existing cast character IDs, 0-3 relevant props, and one
spoken narration string of at most 16 words. Keep the full narration between
100 and 140 words; aim for 110-125. Keep a strong first-scene hook and a clear
final reveal. Do not write visual/action/location fields.
Current scene count: {original_count}. Story to repair:
{json.dumps({k: draft.get(k) for k in ("title", "rule", "description", "cast", "scenes")}, ensure_ascii=False)}
Return only JSON matching the scene-count repair schema."""
    repaired = _call(call_task, "script", prompt, SCENE_COUNT_REPAIR_SCHEMA,
                     "shorts_scene_count_repair", 1500)
    repaired_scenes = repaired.get("scenes") if isinstance(repaired, dict) else None
    if not isinstance(repaired_scenes, list) or not 10 <= len(repaired_scenes) <= 13:
        raise ValueError(
            f"Naprawa liczby scen nie powiodła się: oczekiwano 10-13, "
            f"otrzymano {len(repaired_scenes) if isinstance(repaired_scenes, list) else 'brak'}."
        )
    for index, scene in enumerate(repaired_scenes, 1):
        if not isinstance(scene, dict) or not isinstance(scene.get("text"), str) or not scene["text"].strip():
            raise ValueError(f"Naprawa liczby scen: scena {index} nie ma tekstu.")
        if len(scene["text"].split()) > 16:
            raise ValueError(f"Naprawa liczby scen: scena {index} przekracza 16 słów.")
        if not isinstance(scene.get("characters"), list) or not 1 <= len(scene["characters"]) <= 3:
            raise ValueError(f"Naprawa liczby scen: scena {index} ma nieprawidłową obsadę.")
        if not isinstance(scene.get("props"), list) or len(scene["props"]) > 3:
            raise ValueError(f"Naprawa liczby scen: scena {index} ma nieprawidłowe rekwizyty.")
    draft["scenes"] = repaired_scenes
    logger(f"Naprawiono strukturę scen: {original_count} -> {len(repaired_scenes)}.")
    return draft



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


def complete_visual_scene(scene, visual_scene, fallback_location, fallback_time="day"):
    """Merge required visual/action and infer nonessential metadata locally."""
    for key in ("visual", "action"):
        value = visual_scene.get(key)
        if isinstance(value, str) and value.strip():
            scene[key] = value.strip()
    # Location/time are deliberately not part of the LLM schema: omissions must
    # never abort a render. Preserve script metadata, otherwise use safe defaults.
    if not str(scene.get("location", "")).strip() or scene.get("location") == "unspecified":
        scene["location"] = fallback_location or "town street"
    if not str(scene.get("time", "")).strip():
        description = (str(scene.get("visual", "")) + " " + str(scene.get("action", ""))).lower()
        if any(word in description for word in ("midnight", "nighttime", "at night", "moonlight", "moonlit", "dark sky", "evening")):
            scene["time"] = "night"
        elif any(word in description for word in ("sunset", "dusk", "golden hour")):
            scene["time"] = "sunset"
        else:
            scene["time"] = fallback_time
    scene["camera"] = choose_camera(visual_scene, 1)


def choose_camera(visual_scene, index):
    """Choose a supported shot locally; never depend on the LLM emitting camera metadata."""
    candidate = str(visual_scene.get("camera", "")).strip().lower()
    if candidate in {"wide", "medium", "close", "closeup", "low"}:
        return candidate
    visual = str(visual_scene.get("visual", "")).lower()
    tokens = {word.strip(".,:;()[]{}") for word in visual.split()}
    for shot in ("closeup", "medium", "wide", "close", "low"):
        if shot in tokens:
            return shot
    fallback = ("medium", "close", "medium", "wide", "medium", "closeup")
    return fallback[(index - 1) % len(fallback)]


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
        issues.extend(scene_physical_issues(scene, index))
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



def repair_physical_staging_locally(data):
    """Apply deterministic placement fixes for doors and clocks."""
    for scene in data.get("scenes", []):
        issues = scene_physical_issues(scene, 0)
        visual = str(scene.get("visual", "")).strip()
        if not visual:
            continue
        if any("door has no wall/frame/hinge placement" in issue for issue in issues):
            words = visual.split()
            scene["visual"] = " ".join(words[:15]).rstrip(".,;:") + ", door set into a wall with visible frame and hinges."
        elif any("clock scale or mounting is unclear" in issue for issue in issues):
            words = visual.split()
            scene["visual"] = " ".join(words[:23]).rstrip(".,;:") + ", small wall-mounted clock."
    return data


def generate_visual_design(call_task, visual_prompt, visual_input, logger=print):
    """Generate scene visuals in bounded batches, shrinking only failed batches.

    The first batch establishes the canonical world/style. Later batches receive
    those exact values so splitting requests does not fragment visual continuity.
    """
    prefix = visual_prompt.rsplit("Input:\n", 1)[0]
    scenes = visual_input.get("scenes", [])
    if not isinstance(scenes, list) or not scenes:
        raise ValueError("visual stage: no scenes supplied")

    world = None
    visual_style = None
    merged_scenes = []

    def request_batch(batch, start_index):
        nonlocal world, visual_style
        payload = dict(visual_input)
        payload["scenes"] = batch
        if world and visual_style:
            payload["world_and_style_requirements"] = (
                "Continue the exact established world and style. Do not redesign them. "
                f"Canonical world: {world}. Canonical visual style: {visual_style}."
            )
        prompt = (
            prefix + "Input:\n"
            + json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
            + "\nReturn only JSON matching the visual schema."
        )
        # Five-scene batches stay comfortably below the previous 1800-token
        # truncation point; retries get progressively smaller output budgets.
        token_budget = {1: 650, 2: 800, 3: 950, 4: 1100, 5: 1250}.get(len(batch), 1250)
        try:
            result = _call(
                call_task, "visuals", prompt, VISUAL_SCHEMA,
                "shorts_visuals", token_budget,
            )
            _require_text(result, ["world", "visual_style"], "visuals")
            returned = result.get("scenes")
            if not isinstance(returned, list) or len(returned) != len(batch):
                raise ValueError(
                    f"visual stage: batch {start_index + 1} expected {len(batch)} scenes, "
                    f"received {len(returned) if isinstance(returned, list) else 'invalid'}"
                )
            for offset, scene in enumerate(returned):
                _require_text(scene, ["visual", "action"], f"visual scene {start_index + offset + 1}")
        except (RuntimeError, ValueError) as exc:
            truncated = "ucięta" in str(exc).lower() or "limit tokenów" in str(exc).lower()
            malformed_batch = "expected" in str(exc).lower() and "received" in str(exc).lower()
            malformed_scene = "missing or empty" in str(exc).lower()
            if len(batch) > 1 and (truncated or malformed_batch or malformed_scene):
                midpoint = len(batch) // 2
                logger(
                    f"Partia wizualna {start_index + 1}-{start_index + len(batch)} "
                    f"nie zmieściła się lub miała zły rozmiar; dzielę ją na mniejsze części."
                )
                request_batch(batch[:midpoint], start_index)
                request_batch(batch[midpoint:], start_index + midpoint)
                return
            raise

        if world is None:
            world = result["world"].strip()
            visual_style = result["visual_style"].strip()
        merged_scenes.extend(returned)

    # Two bounded requests for the normal 10-scene story; larger stories are
    # handled in the same fixed-size batches without one oversized completion.
    for start in range(0, len(scenes), 5):
        request_batch(scenes[start:start + 5], start)

    if len(merged_scenes) != len(scenes):
        raise ValueError("visual stage: merged scene count does not match story")
    return {"world": world, "visual_style": visual_style, "scenes": merged_scenes}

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
Create an original high-retention Roblox-style story Short. Use the reference format:
a strange rule or premise, a protagonist who experiences it, escalating consequences,
a surprising but logical twist and a satisfying final reveal. Do not force every story
to be set in a town; choose the setting that best serves the premise. The first spoken
line must create immediate curiosity and the first scene must show the central anomaly.
Include 5-8 relevant distinct lowercase YouTube tags, no # symbol. Use 10-13 scenes
and 100-140 spoken words total; target 110-125 words, usually 9-13 words per scene,
never more than 16. Every scene must add a new visible event, consequence or discovery.
Use 2-3 visually distinct, consistent Roblox-proportioned characters, protagonist first.
Scene characters must reference cast IDs. In dialogue scenes, list the speaking character first and the reacting listener second in that scene's characters array. In a scene where a portable object is explicitly handed over, list the giver first and the receiver second, and include that object in props. Props must be concrete, relevant and recognizable by the renderer; use common supported objects such as keys, books, crates, cars, phones, doors, clocks, food, furniture or vehicles.
Do NOT write visual descriptions, world design, camera, time or location; those belong
to the next dedicated stage. Return only JSON matching the draft schema."""
    draft = _call(call_task, "script", draft_prompt, DRAFT_SCHEMA, "shorts_story", 3000)
    _require_text(draft, ["title", "rule", "description"], "script")
    draft = repair_scene_count(draft, call_task, language, logger)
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
    visual_prompt = f"""Direct this story as a polished Roblox gameplay-style animated Short, matching the
visual language of the reference compilation. Do not switch to photorealism, generic
toy animation or abstract fantasy shapes. Use block-proportioned Roblox avatars with
readable faces, recognizable outfits and consistent identities; build recognizable
Roblox-like environments with layered foreground, midground and background.
Choose a concrete, recognizable location for each scene (for example: a furnished
living room, a bedroom with a bed, a classroom with desks and a board, a grocery
store with stocked shelves, a cafe counter, a hospital corridor, or a suburban street).
Avoid vague labels such as "somewhere", "indoors" or "outside" when the story gives
enough context. Use the same canonical location wording for scenes that remain in
the same place; change it only when the story actually moves.
Do not change plot, spoken words, cast, scene order or props. Use only recognizable objects with clear 3D equivalents; never invent a text-labelled placeholder. Treat the input scenes as a numbered shot list. For scene N, design ONLY
the event described by that same scene's spoken text; never borrow an event from
the previous or next scene. Preserve the exact character IDs and props supplied
for that scene. Specify the character performing the narrated verb, the target
object or person, the visible result, and the story-relevant location. The visual
description must name the key object when one is involved; the action must show
the same physical event as the narration. If narration is internal or dialogue-only,
For every speaking or reacting character, explicitly choose a fitting readable
facial emotion and a simple physical gesture (for example: shocked + hands raised,
confused + shrug, sad + head lowered, angry + pointing, laughing + leaning back).
Keep expressions and gestures consistent with the exact scene beat; do not give every
character the same happy face. If narration is internal or dialogue-only, show the
speaker's readable expression and the relevant listener or object rather than
inventing an unrelated action.
Do not add a dramatic set-piece that is not
present in the narration. Avoid empty backdrops, decorative filler and repeated
mountain/landscape shots. Physical placement rules are mandatory: never place a full-size car, bus or truck inside a bedroom, classroom, shop or other ordinary room; vehicles belong on roads, driveways, parking areas or in a clearly described garage/showroom. A normal door must be built into a wall with a visible frame and hinge side, never standing alone in the middle of a room. Clocks must have believable scale: a small wall-mounted clock above furniture, a compact desk clock, or a wristwatch; never a giant free-standing clock. If a scene intentionally breaks these rules (for example a toy car or magical portal), make that exception explicit in the visual description.\nUse close shots for reactions, medium shots for interactions and wide\nshots only to establish locations or reveal scale. Keep the primary character or
story-critical object in the central vertical safe area with head and hands visible;
do not crop faces, feet during movement, or the object being handled. For a scene with exactly two characters in a conversation, stage them facing one another at natural conversational distance, not looking away from each other. Keep both faces and upper bodies readable in a stable medium shot. The first listed character is the speaker/primary actor and should make a small natural speaking gesture; the second is the listener and should visibly attend to the speaker with a distinct fitting reaction (subtle nod, head turn, surprised look, confusion or concern as appropriate). Keep their positions and identities consistent throughout that scene; do not make both characters perform the same gesture or expression.
Use close/closeup only when one reaction or detail is the point of the scene. Avoid
unmotivated dutch angles, excessive camera shake, drifting away from the action and
empty space above the characters. When a character picks up or grabs a listed portable prop, show a clear reach-down then lift motion and make the prop appear in the hand after contact. When the narration explicitly says a character gives, hands over or passes a listed phone, book, key or ball to another character, animate one continuous handoff: the giver extends the object, it visibly travels from the giver's hand to the receiver's hand, and the receiver keeps holding it afterward. The first listed character is the giver and the second is the receiver. Keep both hands and the object in frame, do not duplicate the prop, and do not invent a handoff when the narration does not say one. When a character opens or closes a listed door, animate the door panel around its hinge in the matching direction; knocking should produce a small visible door reaction. Do not animate an interaction unless the narration/action explicitly calls for it. Keep the interacted object and the acting hand visible in frame.
Every consecutive scene should change the action
or composition.
Visual descriptions: 8-20 concrete words; action: 5-12 physical words. Each
visual must name a visible environmental landmark plus at least two set details
(material, furniture, signs, windows, shelves, trees, street fixtures, machinery,
terrain or practical lights). Build depth with a foreground edge, readable
midground action area and detailed background; avoid large empty dark walls or
blank skies behind actors. Night scenes must remain clearly lit by motivated
windows, lamps, signs, moonlight or practical fixtures, with faces and story props
readable. Keep set details specific to the location; do not add unrelated objects.
Describe time-of-day naturally inside the visual description when it matters; do not output separate location or time fields. Shot framing may be hinted in the visual description
using wide/medium/close/closeup/low, but do NOT output a separate camera field;
the renderer assigns camera metadata deterministically. Set visual_style to a concise,
specific Roblox game-cinematic direction. Return world, visual_style and exactly one visual scene object per input scene,
containing only visual and action, in the same order. Input:
{json.dumps(visual_input, ensure_ascii=False)}
Return only JSON matching the visual schema."""
    visual = generate_visual_design(call_task, visual_prompt, visual_input, logger)
    if len(visual.get("scenes", [])) != len(draft.get("scenes", [])):
        raise ValueError("visual stage: scene count does not match story")
    draft["world"] = visual["world"]
    draft["visual_style"] = visual["visual_style"]
    fallback_location = str(topic.get("setting") or "town street").strip()
    fallback_time = "night" if any(word in fallback_location.lower() for word in ("night", "midnight", "dark", "evening")) else "day"
    for index, (scene, visual_scene) in enumerate(zip(draft["scenes"], visual["scenes"]), 1):
        _require_text(visual_scene, ["visual", "action"], f"visual scene {index}")
        complete_visual_scene(scene, visual_scene, fallback_location, fallback_time)
        # Keep shot variation deterministic and local.
        scene["camera"] = choose_camera(visual_scene, index)

    normalize_script_visuals(draft)
    validate_script(draft, check_word_count=False)
    word_count = count_spoken_words(draft)
    if not 100 <= word_count <= 140:
        if pad_slightly_short_narration(draft):
            word_count = count_spoken_words(draft)
            logger(f"Scenariusz był krótszy o kilka słów; lokalnie uzupełniono narrację do {word_count} słów.")
        else:
            logger(f"Scenariusz ma {word_count} słów; jedna lekka korekta samej narracji.")
            repair_input = {
                "title": draft.get("title", ""),
                "rule": draft.get("rule", ""),
                "scene_texts": [scene.get("text", "") for scene in draft.get("scenes", [])],
            }
            repair_prompt = f"""Edit ONLY the spoken narration strings for this Short.
    Return JSON with one key, scene_texts: an array with exactly {len(draft.get("scenes", []))} strings.
    The total must be 100-140 words. Each string must contain at most 16 words.
    Keep all scene order and the same story, hook, characters, events and ending.
    Do not add/remove/merge scenes. Do not add explanations or any other fields.
    Current count: {word_count}. Current narration:
    {json.dumps(repair_input, ensure_ascii=False, separators=(",", ":"))}"""
            repaired_texts = _call(
                call_task, "review", repair_prompt, LENGTH_REPAIR_SCHEMA,
                "shorts_narration_repair", 500,
            ).get("scene_texts")
            if not isinstance(repaired_texts, list) or len(repaired_texts) != len(draft.get("scenes", [])):
                raise ValueError("Korekta narracji zwróciła nieprawidłową liczbę scen.")
            for scene, repaired_text in zip(draft["scenes"], repaired_texts):
                if not isinstance(repaired_text, str) or not repaired_text.strip():
                    raise ValueError("Korekta narracji zwróciła pusty tekst sceny.")
                scene["text"] = repaired_text.strip()
            repaired_count = count_spoken_words(draft)
            if not 100 <= repaired_count <= 140 or any(
                len(scene["text"].split()) > 16 for scene in draft["scenes"]
            ):
                raise ValueError(
                    f"Korekta narracji nie spełniła limitów: {repaired_count} słów."
                )

    validate_script(draft)
    # The local validator owns hard counts. The reviewer receives a compact
    # quality-only view, so it cannot waste tokens disputing validated limits.
    review_input = {
        "title": draft.get("title", ""),
        "rule": draft.get("rule", ""),
        "world": draft.get("world", ""),
        "visual_style": draft.get("visual_style", ""),
        "cast": [{"id": c.get("id"), "name": c.get("name"), "species": c.get("species")}
                 for c in draft.get("cast", [])],
        "scenes": [{
            "text": s.get("text", ""), "visual": s.get("visual", ""),
            "action": s.get("action", ""), "location": s.get("location", ""),
            "camera": s.get("camera", ""), "props": s.get("props", []),
            "characters": [{"id": c.get("id")} for c in s.get("characters", [])],
        } for s in draft.get("scenes", [])],
    }
    # Keep the reviewer payload compact: hard counts and field validity have
    # already been checked locally. The model only audits story/visual alignment.
    review_prompt = f"""Audit this animated Short for concrete story-to-visual mismatches.
Check each scene's narration against its visual/action, actor IDs and props.
Reject only clear contradictions, missing story-critical objects, wrong actors,
repeated beats or broken cause/effect. Do not reject subjective style choices.
The scene count is intentional. If acceptable return approved=true and issues=[].
Otherwise return approved=false and at most 4 short, actionable issue strings.
Do not rewrite anything. Output only the required JSON object.
SHORT:
{json.dumps(review_input, ensure_ascii=False, separators=(",", ":"))}"""
    review = _call(call_task, "review", review_prompt, REVIEW_SCHEMA, "shorts_quality_review", 900)
    if not isinstance(review.get("approved"), bool) or not isinstance(review.get("issues"), list):
        raise ValueError("review stage: malformed audit result")
    local_issues = visual_quality_issues(draft)
    if local_issues:
        logger("Lokalna kontrola wizualna wykryła problemy: " + "; ".join(local_issues[:5]))
        review["approved"] = False
        review["issues"] = list(review.get("issues", [])) + local_issues
    if not review["approved"]:
        findings = [str(issue) for issue in review.get("issues", []) if str(issue).strip()]
        if not findings:
            raise ValueError("Kontrola jakości odrzuciła scenariusz bez konkretnych uwag.")
        # Repair only visual metadata. Re-generating the entire script here can
        # exceed Groq's completion budget and risks changing validated narration,
        # cast, props or scene structure. Keep those fields immutable locally.
        repair_input = {
            "world": draft.get("world", ""),
            "visual_style": draft.get("visual_style", ""),
            "scenes": [{
                "text": scene.get("text", ""),
                "visual": scene.get("visual", ""),
                "action": scene.get("action", ""),
                "location": scene.get("location", ""),
                "time": scene.get("time", ""),
                "characters": [c.get("id") for c in scene.get("characters", [])],
                "props": scene.get("props", []),
            } for scene in draft.get("scenes", [])],
        }
        repair_prompt = f"""Make minimal visual-only corrections for these quality findings:
{json.dumps(findings, ensure_ascii=False)}
Keep the exact same story, narration, character identities, props and scene order.
Return the same number of scene objects as the input (10-13), in the same order.
For every scene, provide ONLY two string fields: "visual" and "action".
Each scene object must contain exactly those two keys — no "location", no "time",
no "camera", no "characters", no "props", and no other fields. The top-level object
must contain exactly "world", "visual_style", and "scenes". Do not add metadata.
Location and time are filled by local code after parsing. Align every shot exactly
with its own narration. Keep world and visual_style consistent. Return only JSON
that strictly matches this exact key structure.
Current validated Short:
{json.dumps(repair_input, ensure_ascii=False, separators=(",", ":"))}"""
        repaired_visuals = _call(
            call_task, "review", repair_prompt, VISUAL_SCHEMA,
            "shorts_quality_visual_repair", 1800,
        )
        _require_text(repaired_visuals, ["world", "visual_style"], "quality visual repair")
        repaired_scenes = repaired_visuals.get("scenes")
        if not isinstance(repaired_scenes, list) or len(repaired_scenes) != len(draft["scenes"]):
            raise ValueError("Naprawa wizualna zmieniła liczbę scen.")
        repaired = _copy_schema(draft)
        repaired["world"] = repaired_visuals["world"]
        repaired["visual_style"] = repaired_visuals["visual_style"]
        for index, (scene, visual_scene) in enumerate(zip(repaired["scenes"], repaired_scenes), 1):
            _require_text(visual_scene, ["visual", "action"], f"quality visual repair scene {index}")
            complete_visual_scene(scene, visual_scene, scene.get("location") or topic.get("setting") or "town street",
                                  scene.get("time") or "day")
            scene["camera"] = choose_camera(visual_scene, index)
        normalize_script_visuals(repaired)
        validate_script(repaired)
        repair_physical_staging_locally(repaired)
        remaining = visual_quality_issues(repaired)
        if remaining:
            raise ValueError("Scenariusz nadal nie przechodzi lokalnej kontroli wizualnej: " + "; ".join(remaining[:5]))
        logger("Kontrola jakości: wykonano jedną ograniczoną poprawkę wizualną; narracja i obsada pozostały bez zmian.")
        return repaired

    logger("Kontrola jakości Groq: zaakceptowano.")
    return draft
