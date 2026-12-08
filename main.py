#!/usr/bin/env python3
"""Generator YouTube Shorts w formacie "In this town..." (GitHub Actions).

Pipeline: Gemini (scenariusz) -> edge-tts (głos + czasy słów) -> obrazy
(Pollinations, a gdy zawiodą: rysowane lokalnie klockowe postacie) -> ffmpeg
(ruch kamery, napisy słowo po słowie, muzyka) -> YouTube Data API (upload).
"""
import asyncio
import http.server
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import math
import threading
import time
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFilter
from video_quality import validate_video
from llm_client import call_openai_compatible, extract_json_object, normalize_script_visuals
from script_constraints import count_spoken_words, build_length_repair_prompt

ROOT = Path(__file__).parent
STATE_FILE = ROOT / "used_topics.json"
MUSIC_DIR = ROOT / "assets" / "music"
OUT_DIR = ROOT / "out"

LANGUAGE = os.getenv("LANGUAGE", "en").lower()  # "en" albo "pl"
VOICES = {
    "en": os.getenv("TTS_VOICE", "en-US-GuyNeural"),
    "pl": os.getenv("TTS_VOICE", "pl-PL-MarekNeural"),
}
TTS_RATE = os.getenv("TTS_RATE", "+15%")
TTS_PITCH = os.getenv("TTS_PITCH", "+6Hz")  # lekko podniesiony głos jak w oryginalnych filmach
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "groq").lower()  # groq / gemini / openai (dowolne API zgodne z OpenAI)
LLM_MODEL = os.getenv("LLM_MODEL", "")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1")
SHORTS_PER_RUN = int(os.getenv("SHORTS_PER_RUN", "1"))
DRY_RUN = os.getenv("DRY_RUN", "0") == "1"
PRIVACY = os.getenv("PRIVACY_STATUS", "public")  # public / unlisted / private
USE_AI_IMAGES = os.getenv("USE_AI_IMAGES", "1") == "1"  # awaryjnie, gdy render 3D zawiedzie
RENDERER = os.getenv("RENDERER", "three").lower()  # three (animacja 3D) / blender (stopklatki) / simple
ANIM_W = int(os.getenv("ANIM_W", "1080"))
ANIM_H = int(os.getenv("ANIM_H", "1920"))
ANIM_FPS = int(os.getenv("ANIM_FPS", "30"))
ANIM_DOF = os.getenv("ANIM_DOF", "0") == "1"  # rozmycie tła; wyłącz (0), jeśli render trwa za długo
RENDER_W = int(os.getenv("RENDER_W", "720"))
RENDER_H = int(os.getenv("RENDER_H", "1280"))
RENDER_SAMPLES = int(os.getenv("RENDER_SAMPLES", "48"))
FPS = 30
W, H = 1080, 1920

HOOK = {"en": "In this town,", "pl": "W tym mieście,"}


def log(*a):
    print(*a, flush=True)


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        raise RuntimeError(f"Błąd polecenia {' '.join(map(str, cmd[:3]))}...:\n{r.stderr[-1500:]}")
    return r.stdout


# ----------------------------------------------------------------- stan ----
def load_state():
    if STATE_FILE.exists():
        try:
            return json.loads(STATE_FILE.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    return []


def save_state(state):
    STATE_FILE.write_text(json.dumps(state[-200:], ensure_ascii=False, indent=1), encoding="utf-8")


# ------------------------------------------------------------ scenariusz ---
def build_prompt(recent):
    """Krótki prompt: zachowuje wymagania kreatywne, ale ogranicza koszt TPM."""
    lang = "English" if LANGUAGE == "en" else "Polish"
    hook = HOOK[LANGUAGE]
    avoid = "\n".join(f"- {r}" for r in recent[-15:] if r) or "- none"
    return f"""Write one original, high-retention animated YouTube Short in the "In this town..." format.
Narration language: {lang}. First spoken sentence must start exactly with "{hook}".
Create a clear, instantly understandable strange town rule with a visible consequence.
Use a relatable first-person newcomer as hero, with an immediate personal stake.
Choose a fresh premise; do not copy or closely echo these recent rules:
{avoid}

STORY: 10-13 scenes; 85-100 spoken words total; aim for 8-10 words per scene,
never more than 13. Before returning JSON, count every spoken word in all scene text
fields and revise until the total is at least 85 and at most 100. Open with the rule
already causing a visible problem. Build a clear
cause-and-effect chain, show two distinct examples, escalate the danger or embarrassment,
place a surprising twist at 70-75%, then finish with a visual payoff that resolves the
opening problem. Each scene must change the situation; never repeat a static reaction.

VISUAL DIRECTION: premium, cinematic, colorful 3D game animation. Treat every scene as
a directed shot, not a slideshow. Use a strong foreground subject, layered midground and
recognizable background. Alternate wide establishing shots, low-angle action shots,
over-the-shoulder shots and expressive close-ups. Change location when the story moves.
Keep hero identity, face, outfit and colors consistent across all scenes; supporting
characters must look distinct. Every scene MUST include:
- visual: 8-14 words describing the exact visible composition (not narration)
- action: 5-9 words describing physical movement and its visible result
- camera: choose wide, medium, close, closeup or low to fit the action
- characters: 1-3 cast IDs with a pose and expression that match the action
- props: 0-3 specific objects that participate in the action
Avoid empty streets, identical backgrounds, characters merely standing/waving, random
decorative props, and captions-as-the-only-visual-change. No scene may reuse the same
camera framing and location for more than two consecutive scenes.

OUTPUT RULES:
- Return only the structured JSON requested. No explanations or Markdown.
- Cast: 2-3 characters, hero first. Each scene uses 1-3 cast IDs.
- Every scene has one short spoken sentence and one main visible action.
- Vary the story mechanism, emotional stake, setting, character roles and payoff.
- rule must be one short English sentence; title max 70 characters, no hashtags.
- tags: 5-8 short relevant tags.
- location: street, city, park, house, kitchen, bedroom, shop, school, beach.
- time: day, sunset, night. camera: wide, medium, close, closeup, low.
- expression: happy, laugh, shocked, angry, sad, smug, scared, confused, neutral.
- pose: idle, wave, point, arms_up, cheer, jump, facepalm, cover, shrug, run, shock, angry, dance, sad.
- props: 0-3 from crate, cone, balloon, tree, ball, car, bench, lamp, umbrella, cake,
  sign, fence, fridge, bin, table, tv, calendar.
- colors: red, blue, green, yellow, orange, purple, pink, white, black, gray, brown, teal, navy, lime.
- skin: yellow, tan, brown, pale. hat: none, cap, tophat, crown, beanie,
  hair_<color>, spiky_<color>, long_<color>.

JSON shape (all keys required):
{{
 "title":"...",
 "rule":"...",
 "description":"...",
 "tags":["..."],
 "cast":[{{"id":"hero","name":"...","shirt":"red","pants":"navy","skin":"yellow","hat":"cap","hat_color":"blue"}}],
 "scenes":[{{"text":"...","visual":"visible composition","action":"physical movement and result",
 "location":"street","time":"day","camera":"medium",
 "characters":[{{"id":"hero","expression":"shocked","pose":"arms_up"}}],"props":["cone"]}}]
}}"""


def call_llm(prompt):
    """Generuje tekst przez skonfigurowanego dostawcę LLM."""
    if LLM_PROVIDER == "gemini":
        model = LLM_MODEL or "gemini-2.5-flash"
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        body = {"contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 1.0, "maxOutputTokens": 2200,
                                     "responseMimeType": "application/json"}}
        r = requests.post(url, json=body, headers={"x-goog-api-key": os.environ["LLM_API_KEY"]}, timeout=90)
        r.raise_for_status()
        return r.json()["candidates"][0]["content"]["parts"][0]["text"]

    return call_openai_compatible(
        prompt=prompt,
        api_key=os.environ["LLM_API_KEY"],
        base_url=LLM_BASE_URL,
        model=LLM_MODEL or None,
        provider=LLM_PROVIDER,
        logger=log,
    )


def gemini_script(recent):  # nazwa historyczna: działa z każdym dostawcą
    # Groq retries rate limits inside llm_client; only one targeted repair is
    # allowed for a narration-length mismatch. Never regenerate the whole story.
    response_text = call_llm(build_prompt(recent))
    data = extract_json_object(response_text)
    normalized = normalize_script_visuals(data)
    if normalized:
        log(f"Normalizacja pól wizualnych: {normalized} wartości dopasowano do obsługiwanego zestawu.")

    # Validate structure and scene constraints first. A word-count mismatch is
    # recoverable; malformed scenes, cast IDs or visual fields are not.
    validate_script(data, check_word_count=False)
    word_count = count_spoken_words(data)
    if not 85 <= word_count <= 110:
        log(f"Scenariusz ma {word_count} słów; wykonuję jedną, ukierunkowaną korektę narracji.")
        repair_prompt = build_length_repair_prompt(data, word_count)
        repaired = extract_json_object(call_llm(repair_prompt))
        normalized = normalize_script_visuals(repaired)
        if normalized:
            log(f"Normalizacja pól wizualnych po korekcie: {normalized} wartości.")
        data = repaired

    validate_script(data)
    return data


def validate_script(d, check_word_count=True):
    if not isinstance(d, dict):
        raise ValueError("scenariusz musi być obiektem JSON")
    for key in ("title", "rule", "description", "tags", "cast", "scenes"):
        if key not in d:
            raise ValueError(f"brak pola {key}")
    if not isinstance(d["title"], str) or not d["title"].strip() or len(d["title"]) > 70:
        raise ValueError("tytuł musi mieć 1-70 znaków")
    for key in ("rule", "description"):
        if not isinstance(d[key], str) or not d[key].strip():
            raise ValueError(f"pole {key} musi być niepustym tekstem")
    if not isinstance(d["tags"], list) or not 5 <= len(d["tags"]) <= 8:
        raise ValueError("scenariusz musi mieć 5-8 tagów")
    if not isinstance(d["cast"], list) or not 2 <= len(d["cast"]) <= 3:
        raise ValueError("obsada musi mieć 2-3 postacie")
    cast_ids = {str(c.get("id", "")) for c in d["cast"] if isinstance(c, dict)}
    if len(cast_ids) != len(d["cast"]) or "" in cast_ids:
        raise ValueError("obsada ma nieprawidłowe lub powtórzone identyfikatory")
    if not isinstance(d["scenes"], list) or not 10 <= len(d["scenes"]) <= 13:
        raise ValueError("scenariusz musi mieć 10-13 scen")

    spoken = []
    for index, scene in enumerate(d["scenes"], 1):
        if not isinstance(scene, dict) or not isinstance(scene.get("text"), str) or not scene["text"].strip():
            raise ValueError(f"scena {index}: brak tekstu")
        words = scene["text"].split()
        if len(words) > 13:
            raise ValueError(f"scena {index}: zdanie jest za długie (maks. 13 słów)")
        spoken.extend(words)
        characters = scene.get("characters")
        if not isinstance(characters, list) or not 1 <= len(characters) <= 3:
            raise ValueError(f"scena {index}: wymaga 1-3 postaci")
        for character in characters:
            if not isinstance(character, dict) or character.get("id") not in cast_ids:
                raise ValueError(f"scena {index}: postać nie należy do obsady")
        props = scene.get("props")
        if not isinstance(props, list) or len(props) > 3:
            raise ValueError(f"scena {index}: maksymalnie 3 rekwizyty")
        for field in ("visual", "action"):
            value = scene.get(field)
            if not isinstance(value, str) or not value.strip() or len(value) > 600:
                raise ValueError(f"scena {index}: wymagane jest niepuste, krótkie pole {field}")
    if check_word_count and not 85 <= len(spoken) <= 110:
        raise ValueError(f"scenariusz musi mieć 85-110 słów, ma {len(spoken)}")
    if not d["scenes"][0]["text"].lower().startswith(HOOK[LANGUAGE].lower().rstrip(",")):
        raise ValueError("scena 1 nie zaczyna się od hooka")


# ------------------------------------------------------------------ głos ---
async def tts_scene(text, voice, out):
    import edge_tts

    try:
        comm = edge_tts.Communicate(text, voice, rate=TTS_RATE, pitch=TTS_PITCH, boundary="WordBoundary")
    except TypeError:  # starsza wersja biblioteki (domyślnie word boundary)
        comm = edge_tts.Communicate(text, voice, rate=TTS_RATE, pitch=TTS_PITCH)
    words = []
    with open(out, "wb") as f:
        async for ch in comm.stream():
            if ch["type"] == "audio":
                f.write(ch["data"])
            elif ch["type"] == "WordBoundary":
                words.append((ch["offset"] / 1e7, ch["duration"] / 1e7, ch["text"]))
    return words


def audio_duration(path):
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
               "-of", "default=nw=1:nk=1", str(path)])
    return float(out.strip())


def make_voice(scenes, work):
    """Zwraca listę (plik_mp3, czas_trwania, słowa[(start, dur, tekst)])."""
    voice = VOICES[LANGUAGE]
    result = []
    for i, sc in enumerate(scenes):
        mp3 = work / f"voice_{i}.mp3"
        words = []
        for attempt in range(3):
            try:
                words = asyncio.run(tts_scene(sc["text"], voice, mp3))
                if mp3.exists() and mp3.stat().st_size > 1000:
                    break
            except Exception as e:  # noqa: BLE001
                log(f"edge-tts próba {attempt + 1} nieudana: {e}")
                time.sleep(3)
        else:
            raise RuntimeError("edge-tts nie działa")
        dur = audio_duration(mp3)
        if not words:  # brak znaczników -> rozłóż słowa równomiernie
            toks = sc["text"].split()
            step = dur / max(len(toks), 1)
            words = [(k * step, step, t) for k, t in enumerate(toks)]
        result.append((mp3, dur, words))
    return result


# ---------------------------------------------------------------- napisy ---
def ass_time(t):
    t = max(t, 0)
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def build_ass(voice_parts, path):
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,DejaVu Sans,118,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,1,0,0,0,100,100,0,0,1,9,2,2,60,60,470,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = []
    offset = 0.0
    for _, dur, words in voice_parts:
        cleaned = []
        for start, wdur, text in words:
            token = re.sub(r"[^\w'\-]", "", text, flags=re.UNICODE).upper()
            if token:
                cleaned.append([offset + start, offset + start + wdur, token])
        # słowo wisi do startu następnego (bez migania), ostatnie do końca sceny
        for k, w in enumerate(cleaned):
            w[1] = cleaned[k + 1][0] if k + 1 < len(cleaned) else offset + dur
        for s, e, token in cleaned:
            pop = r"{\t(0,90,\fscx112\fscy112)\t(90,180,\fscx100\fscy100)}"
            lines.append(f"Dialogue: 0,{ass_time(s)},{ass_time(e)},Default,,0,0,0,,{pop}{token}")
        offset += dur
    Path(path).write_text(header + "\n".join(lines) + "\n", encoding="utf-8")


# ------------------------------------------------------- twarze i render 3D ---
EXPRESSIONS = ["happy", "laugh", "shocked", "angry", "sad", "smug", "scared", "confused", "neutral"]


def make_face(expr, path):
    """Rysuje twarz (przezroczyste PNG) w stylu klockowych postaci."""
    S = 1024
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    K, Wh, R, B = (25, 20, 20, 255), (255, 255, 255, 255), (170, 40, 50, 255), (90, 170, 255, 255)

    def oval(cx, cy, rx, ry, fill=K, outline=None, width=0):
        d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=fill, outline=outline, width=width)

    def brow(x1, y1, x2, y2):
        d.line([(x1, y1), (x2, y2)], fill=K, width=34)
        oval(x1, y1, 17, 17)
        oval(x2, y2, 17, 17)

    LX, RX, EY = 330, 694, 420
    if expr == "laugh":
        for cx in (LX, RX):
            d.arc([cx - 75, EY - 50, cx + 75, EY + 50], 200, 340, fill=K, width=32)
        d.chord([290, 520, 734, 880], 0, 180, fill=R, outline=K, width=22)
        d.rectangle([330, 530, 694, 585], fill=Wh)
    elif expr in ("shocked", "scared"):
        for cx in (LX, RX):
            oval(cx, EY, 78, 92, Wh, K, 14)
            oval(cx, EY + (6 if expr == "shocked" else 0), 26 if expr == "shocked" else 16, 34 if expr == "shocked" else 22)
        if expr == "shocked":
            oval(512, 720, 62, 88)
            brow(250, 270, 410, 255)
            brow(614, 255, 774, 270)
        else:
            d.chord([330, 600, 694, 860], 0, 180, fill=K)
            d.rectangle([380, 600, 644, 640], fill=Wh)
            brow(250, 330, 410, 270)
            brow(614, 270, 774, 330)
            d.polygon([(810, 300), (780, 380), (840, 380)], fill=B)
            oval(810, 385, 31, 31, B)
    elif expr == "angry":
        for cx in (LX, RX):
            oval(cx, EY + 15, 36, 58)
        brow(240, 300, 430, 390)
        brow(594, 390, 784, 300)
        d.arc([330, 640, 694, 860], 205, 335, fill=K, width=30)
    elif expr == "sad":
        for cx in (LX, RX):
            oval(cx, EY, 38, 66)
        brow(250, 390, 430, 320)
        brow(594, 320, 774, 390)
        d.arc([340, 660, 684, 860], 205, 335, fill=K, width=30)
        oval(LX - 30, EY + 125, 22, 34, B)
    elif expr == "smug":
        for cx in (LX, RX):
            d.chord([cx - 55, EY - 65, cx + 55, EY + 65], 0, 180, fill=K)
            d.line([(cx - 62, EY), (cx + 62, EY)], fill=K, width=22)
        brow(250, 335, 420, 345)
        brow(604, 285, 774, 330)
        d.arc([330, 560, 720, 770], 15, 100, fill=K, width=28)
    elif expr == "confused":
        oval(LX, EY, 34, 58)
        oval(RX, EY - 5, 48, 76)
        brow(250, 340, 420, 300)
        brow(604, 260, 774, 285)
        pts = [(340 + i * 22, 700 + 22 * math.sin(i * 0.9)) for i in range(0, 17)]
        d.line(pts, fill=K, width=26)
    elif expr == "neutral":
        for cx in (LX, RX):
            oval(cx, EY, 36, 64)
        d.line([(380, 690), (644, 690)], fill=K, width=28)
    else:  # happy
        for cx in (LX, RX):
            oval(cx, EY, 38, 70)
        d.arc([290, 500, 734, 830], 20, 160, fill=K, width=30)
    img.resize((512, 512), Image.LANCZOS).save(path)


def blender_cmd():
    return shutil.which("blender")


def safe_choice(value, allowed, default):
    v = str(value or "").lower().strip().replace(" ", "_")
    return v if v in allowed else default


def build_scene_specs(data, work, seed, with_faces=True):
    """Zamienia scenariusz z LLM na specyfikacje dla render3d.py (z bezpiecznymi domyślnymi)."""
    fdir = work / "faces"
    fdir.mkdir(exist_ok=True)
    faces = {}

    def face(expr):
        expr = safe_choice(expr, EXPRESSIONS, "happy")
        if not with_faces:
            return expr
        if expr not in faces:
            make_face(expr, fdir / f"{expr}.png")
            faces[expr] = str(fdir / f"{expr}.png")
        return faces[expr]

    cast = [c for c in data.get("cast", []) if isinstance(c, dict)] or [
        {"id": "hero", "name": "Hero", "shirt": "red", "pants": "navy", "skin": "yellow", "hat": "hair_brown"}]
    by_key = {}
    for c in cast:
        for k in (c.get("id"), c.get("name")):
            if k:
                by_key[str(k).lower()] = c
    if with_faces:
        face("happy")
    specs, last_loc = [], "street"
    for i, sc in enumerate(data["scenes"]):
        chars = []
        raw = sc.get("characters") or [{"id": str(cast[0].get("id", "hero"))}]
        for ch in raw[:3]:
            if isinstance(ch, str):
                ch = {"id": ch}
            base = by_key.get(str(ch.get("id", ch.get("name", ""))).lower(), cast[0])
            c = dict(base)
            c["pose"] = ch.get("pose", "idle")
            c["face"] = face(ch.get("expression", "happy"))
            c["expression"] = safe_choice(ch.get("expression", "happy"), EXPRESSIONS, "happy")
            chars.append(c)
        loc = str(sc.get("location") or last_loc).lower()
        last_loc = loc
        specs.append({
            "location": loc,
            "time": safe_choice(sc.get("time"), ["day", "sunset", "night"], safe_choice(data.get("time"), ["day", "sunset", "night"], "day")),
            "camera": safe_choice(sc.get("camera"), ["wide", "medium", "close", "closeup", "low"], "medium"),
            "characters": chars,
            "props": [str(p) for p in (sc.get("props") or [])][:4],
            "visual": str(sc.get("visual") or sc.get("text") or "")[:500],
            "action": str(sc.get("action") or sc.get("visual") or sc.get("text") or "")[:300],
            "faces": {"happy": faces["happy"]} if with_faces else {},
            # Unique deterministic environment per scene, even when the story stays in one place.
            "seed": (seed + i * 7919 + sum(ord(ch) for ch in loc)) % 1_000_000,
            "out": str(work / f"r3d_{i}.png"),
        })
    return specs


def render_3d(data, work, seed):
    """Zwraca {indeks_sceny: ścieżka_png} dla scen wyrenderowanych w Blenderze."""
    if RENDERER != "blender" or not blender_cmd():
        log("Blender niedostępny - pomijam render 3D.")
        return {}
    specs = build_scene_specs(data, work, seed)
    spec_path = work / "spec.json"
    spec_path.write_text(json.dumps({"width": RENDER_W, "height": RENDER_H, "samples": RENDER_SAMPLES,
                                     "scenes": specs}), encoding="utf-8")
    # GitHub Actions runs on Linux: filenames are case-sensitive.
    renderer_script = ROOT / "Render3d.py"
    if not renderer_script.is_file():
        raise FileNotFoundError(f"Brak skryptu renderera Blender: {renderer_script}")
    cmd = [blender_cmd(), "-b", "--factory-startup", "-noaudio", "-P", str(renderer_script),
           "--", str(spec_path)]
    log("Render 3D w Blenderze...")
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=1500)
    for line in r.stdout.splitlines():
        if line.startswith("RENDER_"):
            log(line)
    if r.returncode != 0:
        log("Blender zakończył się błędem:", r.stderr[-800:])
    done = {}
    for i, sp in enumerate(specs):
        p = Path(sp["out"])
        if p.exists() and p.stat().st_size > 1000:
            done[i] = p
    return done


# ---------------------------------------------------------------- obrazy ---
def fit_image(src, dst, smooth=False):
    img = Image.open(src).convert("RGB")
    if smooth:  # lekkie wygładzenie ziarna z renderu (brak denoisera w Blenderze z apt)
        img = img.filter(ImageFilter.MedianFilter(3))
    scale = max(W / img.width, H / img.height)
    img = img.resize((int(img.width * scale) + 1, int(img.height * scale) + 1), Image.LANCZOS)
    left, top = (img.width - W) // 2, (img.height - H) // 2
    img.crop((left, top, left + W, top + H)).save(dst)


def ai_image(prompt, seed, dst):
    full = (f"{prompt}. Colorful toy-like blocky 3D characters with cube heads and simple limbs, "
            "bright plastic look, cheerful toy town, vertical composition, no text, no logo, no watermark")
    url = ("https://image.pollinations.ai/prompt/" + urllib.parse.quote(full)
           + f"?width=720&height=1280&nologo=true&seed={seed}&model=flux")
    for attempt in range(3):
        try:
            r = requests.get(url, timeout=120)
            if r.status_code == 200 and r.headers.get("content-type", "").startswith("image"):
                tmp = Path(str(dst) + ".raw")
                tmp.write_bytes(r.content)
                fit_image(tmp, dst)
                tmp.unlink(missing_ok=True)
                return True
            log(f"Obraz: HTTP {r.status_code}")
        except Exception as e:  # noqa: BLE001
            log(f"Obraz próba {attempt + 1} nieudana: {e}")
        time.sleep(4 * (attempt + 1))
        seed += 1
    return False


def _char(d, cx, base_y, s, rnd):
    skin = rnd.choice([(255, 220, 120), (240, 190, 140), (200, 150, 110), (255, 205, 160)])
    shirt = rnd.choice([(230, 60, 60), (60, 120, 230), (250, 170, 40), (150, 80, 220), (40, 180, 120)])
    pants = rnd.choice([(40, 50, 90), (60, 60, 60), (90, 60, 40)])
    lw, lh = int(60 * s), int(170 * s)
    tw, th = int(190 * s), int(220 * s)
    hs = int(170 * s)
    aw, ah = int(55 * s), int(200 * s)
    y_leg = base_y - lh
    y_torso = y_leg - th
    y_head = y_torso - hs - 6
    d.rectangle([cx - lw - 4, y_leg, cx - 4, base_y], fill=pants)
    d.rectangle([cx + 4, y_leg, cx + lw + 4, base_y], fill=pants)
    d.rectangle([cx - tw // 2, y_torso, cx + tw // 2, y_leg], fill=shirt)
    lift = rnd.randint(0, 1)  # jedna ręka w górze = gestykulacja
    d.rectangle([cx - tw // 2 - aw, y_torso - (ah // 2 if lift else 0), cx - tw // 2,
                 y_torso + ah - (ah // 2 if lift else 0)], fill=skin)
    d.rectangle([cx + tw // 2, y_torso, cx + tw // 2 + aw, y_torso + ah], fill=skin)
    d.rectangle([cx - hs // 2, y_head, cx + hs // 2, y_head + hs], fill=skin, outline=(40, 30, 20), width=4)
    ey = y_head + hs // 3
    for ex in (cx - hs // 4, cx + hs // 4):
        d.ellipse([ex - 12, ey - 14, ex + 12, ey + 14], fill=(255, 255, 255), outline=(0, 0, 0), width=3)
        d.ellipse([ex - 5, ey - 5, ex + 5, ey + 7], fill=(0, 0, 0))
    my = y_head + int(hs * 0.72)
    if rnd.random() < 0.5:
        d.ellipse([cx - 22, my - 14, cx + 22, my + 24], fill=(120, 20, 30), outline=(0, 0, 0), width=3)
    else:
        d.arc([cx - 32, my - 22, cx + 32, my + 20], 20, 160, fill=(0, 0, 0), width=6)


def fallback_image(dst, idx, seed):
    """Lokalnie rysowana klockowa scenka - gdy generator obrazów nie działa."""
    rnd = random.Random(seed * 1000 + idx)
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    top = rnd.choice([(110, 190, 255), (255, 180, 120), (170, 150, 255), (120, 220, 200)])
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(top[i] * (1 - t) + 245 * t) for i in range(3)))
    horizon = 1180
    d.rectangle([0, horizon, W, H], fill=(105, 195, 95))
    d.rectangle([0, 1480, W, 1760], fill=(95, 95, 110))
    for x in range(0, W, 140):
        d.rectangle([x, 1610, x + 70, 1626], fill=(240, 240, 240))
    x = -60
    while x < W:
        w, h = rnd.randint(230, 320), rnd.randint(300, 560)
        col = rnd.choice([(250, 120, 120), (250, 200, 90), (120, 200, 250), (170, 130, 240), (255, 160, 200)])
        roof = rnd.choice([(150, 60, 60), (80, 80, 150), (60, 120, 80)])
        d.rectangle([x, horizon - h, x + w, horizon], fill=col, outline=(60, 40, 40), width=5)
        d.polygon([(x - 18, horizon - h), (x + w // 2, horizon - h - 120), (x + w + 18, horizon - h)], fill=roof)
        for wy in range(horizon - h + 50, horizon - 90, 130):
            for wx in range(x + 35, x + w - 70, 95):
                d.rectangle([wx, wy, wx + 55, wy + 70], fill=(255, 250, 210), outline=(60, 40, 40), width=4)
        x += w + rnd.randint(10, 60)
    n = rnd.randint(1, 3)
    spots = {1: [W // 2], 2: [W // 3, 2 * W // 3], 3: [W // 4, W // 2, 3 * W // 4]}[n]
    for cx in spots:
        _char(d, cx, 1700 + rnd.randint(-30, 30), rnd.uniform(1.0, 1.35), rnd)
    img.save(dst)


def make_images(data, work, seed):
    paths = []
    try:
        rendered = render_3d(data, work, seed)
    except Exception as e:  # noqa: BLE001
        log(f"Render 3D nieudany: {e}")
        rendered = {}
    ai_ok = USE_AI_IMAGES and len(rendered) < len(data["scenes"])
    for i, sc in enumerate(data["scenes"]):
        dst = work / f"img_{i}.png"
        if i in rendered:
            fit_image(rendered[i], dst, smooth=True)
            paths.append(dst)
            continue
        prompt = f"{sc.get('visual', sc['text'])}. Main character: {data.get('hero_look', '')}"
        if not (ai_ok and ai_image(prompt, seed, dst)):
            if ai_ok:
                log("Generator obrazów niedostępny - przełączam na tryb awaryjny dla reszty scen.")
            ai_ok = False
            fallback_image(dst, i, seed)
        paths.append(dst)
        time.sleep(1.0 if ai_ok else 0)
    return paths


def render_animation(data, voice_parts, work, seed):
    """Renderuje klatki PNG bezstratnie; przesyła je z Chromium lokalnym HTTP zamiast base64 przez Playwright."""
    if RENDERER != "three":
        return None
    try:
        from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
        from playwright.sync_api import sync_playwright
    except ImportError:
        log("Brak playwright - pomijam animację 3D.")
        return None
    if not (ROOT / "engine.html").exists() or not (ROOT / "node_modules" / "three").exists():
        log("Brak engine.html lub node_modules/three - pomijam animację 3D.")
        return None

    specs = build_scene_specs(data, work, seed, with_faces=False)
    t = 0.0
    for sp, (_, dur, _) in zip(specs, voice_parts):
        sp["t0"], sp["t1"] = t, t + dur
        t += dur
    total = t
    timeline = {"w": ANIM_W, "h": ANIM_H, "fps": ANIM_FPS, "dof": ANIM_DOF, "scenes": specs}
    out = work / "video.mp4"
    ff = None
    received = {"frames": 0}
    frames = int(math.ceil(total * ANIM_FPS))

    class FrameHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(ROOT), **kwargs)

        def log_message(self, *_args):
            pass

        def do_POST(self):
            if self.path != "/__frame":
                self.send_error(404)
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if length <= 0 or length > 20_000_000:
                    self.send_error(413, "Invalid frame size")
                    return
                payload = self.rfile.read(length)
                if len(payload) != length:
                    self.send_error(400, "Incomplete frame")
                    return
                if ff is None or ff.stdin is None or ff.poll() is not None:
                    self.send_error(503, "FFmpeg is not accepting frames")
                    return
                ff.stdin.write(payload)
                received["frames"] += 1
                if received["frames"] % 150 == 0:
                    log(f"  klatka {received['frames']}/{frames}")
                self.send_response(204)
                self.end_headers()
            except (BrokenPipeError, OSError, ValueError) as exc:
                log(f"Błąd przesyłania klatki: {exc}")
                try:
                    self.send_error(500, "Frame transfer failed")
                except OSError:
                    pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), FrameHandler)
    server_thread = threading.Thread(target=server.serve_forever, daemon=True)
    server_thread.start()
    port = server.server_address[1]
    try:
        args = ["--use-angle=swiftshader", "--use-gl=angle", "--enable-unsafe-swiftshader",
                "--ignore-gpu-blocklist", "--no-sandbox"]
        with sync_playwright() as p:
            browser = p.chromium.launch(args=args)
            try:
                page = browser.new_page(viewport={"width": ANIM_W, "height": ANIM_H})
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto(f"http://127.0.0.1:{port}/engine.html", wait_until="networkidle")
                page.wait_for_function("window.__ready===true", timeout=60000)
                page.evaluate("tl => setup(tl)", timeline)

                ff_log_path = work / "ffmpeg-render.log"
                with ff_log_path.open("w+b") as ff_log:
                    ff = subprocess.Popen(
                        ["ffmpeg", "-y", "-f", "image2pipe", "-framerate", str(ANIM_FPS), "-vcodec", "png", "-i", "-",
                         "-vf", f"scale={W}:{H}:flags=lanczos,setsar=1,format=yuv420p", "-c:v", "libx264",
                         "-preset", "medium", "-crf", "18", "-r", str(ANIM_FPS), "-movflags", "+faststart", str(out)],
                        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=ff_log)
                    log(f"Render animacji 3D: {frames} klatek ({ANIM_W}x{ANIM_H}), bezstratny PNG; transfer bez base64...")
                    sent = page.evaluate("""async ({frames, fps}) => {
                        const canvas = document.querySelector('canvas');
                        if (!canvas) throw new Error('Nie znaleziono canvas renderera');
                        for (let f = 0; f < frames; f++) {
                            frame(f / fps);
                            const blob = await new Promise(resolve => canvas.toBlob(resolve, 'image/png'));
                            if (!blob) throw new Error('Nie udało się zakodować klatki PNG: ' + f);
                            const response = await fetch('/__frame', {method: 'POST', body: blob});
                            if (!response.ok) throw new Error('Odbiór klatki nieudany: ' + response.status);
                        }
                        return frames;
                    }""", {"frames": frames, "fps": ANIM_FPS})
                    if sent != frames or received["frames"] != frames:
                        raise RuntimeError(f"Niepełny render: wysłano {sent}, odebrano {received['frames']} z {frames} klatek.")
                    ff.stdin.close()
                    try:
                        ff.wait(timeout=900)
                    except subprocess.TimeoutExpired:
                        ff.kill()
                        ff.wait(timeout=10)
                        raise RuntimeError("FFmpeg przekroczył limit 15 minut podczas kodowania animacji.")
                    ff_log.seek(0)
                    ff_stderr = ff_log.read().decode("utf-8", errors="replace")
                    if ff.returncode != 0:
                        raise RuntimeError(f"FFmpeg render zakończył się kodem {ff.returncode}: {ff_stderr[-2500:]}")
                if errors:
                    raise RuntimeError("Błędy JavaScript w renderze: " + " | ".join(errors[:5]))
            finally:
                browser.close()
        if out.exists() and out.stat().st_size > 10000:
            return out
    except Exception as e:  # noqa: BLE001
        log(f"Animacja 3D nieudana: {e}")
    finally:
        if ff and ff.poll() is None:
            ff.kill()
            try:
                ff.wait(timeout=10)
            except subprocess.TimeoutExpired:
                log("Nie udało się szybko zamknąć procesu FFmpeg.")
        server.shutdown()
        server.server_close()
        server_thread.join(timeout=5)
    return None

# ---------------------------------------------------------------- montaż ---
def make_clip(img, dur, out, idx):
    frames = int(dur * FPS) + 2
    z = "min(1+0.0009*on,1.2)" if idx % 2 == 0 else "max(1.2-0.0009*on,1.0)"
    vf = (f"scale=1620:2880,zoompan=z='{z}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
          f":d={frames}:s={W}x{H}:fps={FPS},format=yuv420p")
    run(["ffmpeg", "-y", "-i", str(img), "-vf", vf, "-frames:v", str(frames),
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", str(out)])


def assemble(voice_parts, images, work, out_path, video=None):
    total = sum(d for _, d, _ in voice_parts)
    (work / "alist.txt").write_text("".join(f"file '{p.name}'\n" for p, _, _ in voice_parts))
    if video is None:
        clips = []
        for i, ((_, dur, _), img) in enumerate(zip(voice_parts, images)):
            c = work / f"clip_{i}.mp4"
            make_clip(img, dur, c, i)
            clips.append(c)
        (work / "vlist.txt").write_text("".join(f"file '{c.name}'\n" for c in clips))
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "vlist.txt", "-c", "copy", "video.mp4"], cwd=work)
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "alist.txt",
         "-ar", "44100", "-ac", "2", "voice.wav"], cwd=work)
    build_ass(voice_parts, work / "subs.ass")

    tracks = sorted(MUSIC_DIR.glob("*.mp3")) + sorted(MUSIC_DIR.glob("*.m4a")) + sorted(MUSIC_DIR.glob("*.wav"))
    cmd = ["ffmpeg", "-y", "-i", "video.mp4", "-i", "voice.wav"]
    if tracks:
        track = random.choice(tracks)
        log(f"Muzyka: {track.name}")
        cmd += ["-stream_loop", "-1", "-i", str(track.resolve())]
        fc = ("[1:a]volume=1.0[v];[2:a]volume=0.13[m];"
              "[v][m]amix=inputs=2:duration=first:dropout_transition=0:normalize=0[a]")
    else:
        fc = "[1:a]anull[a]"
    cmd += ["-filter_complex", fc, "-vf", "ass=subs.ass", "-map", "0:v", "-map", "[a]",
            "-t", f"{total:.2f}", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-profile:v", "high", "-pix_fmt", "yuv420p", "-r", str(FPS), "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart", str(out_path.resolve())]
    run(cmd, cwd=work)
    return total


# ---------------------------------------------------------------- YouTube --
def upload(path, data):
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload

    creds = Credentials(
        None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        scopes=["https://www.googleapis.com/auth/youtube.upload"],
    )
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
    title = data["title"][:90].rstrip() + " #shorts"
    desc = (data["description"].strip() + "\n\n#shorts #story #funny\n"
            "Wideo wygenerowane z pomocą AI (scenariusz, głos i obrazy)." if LANGUAGE == "pl" else
            data["description"].strip() + "\n\n#shorts #story #funny\n"
            "Made with AI (script, voice and visuals).")
    body = {
        "snippet": {"title": title, "description": desc, "tags": data["tags"][:10],
                    "categoryId": "24", "defaultLanguage": LANGUAGE, "defaultAudioLanguage": LANGUAGE},
        "status": {"privacyStatus": PRIVACY, "selfDeclaredMadeForKids": False,
                   "containsSyntheticMedia": True},
    }

    def attempt(b):
        media = MediaFileUpload(str(path), mimetype="video/mp4", chunksize=-1, resumable=True)
        req = yt.videos().insert(part="snippet,status", body=b, media_body=media)
        resp = None
        while resp is None:
            _, resp = req.next_chunk()
        return resp

    try:
        resp = attempt(body)
    except HttpError as e:
        if e.resp.status == 400 and "containsSyntheticMedia" in str(e):
            body["status"].pop("containsSyntheticMedia")
            resp = attempt(body)
        else:
            raise
    return resp["id"]


# ------------------------------------------------------------------ main ---
def make_one(state):
    recent = [s.get("rule", "") for s in state]
    data = gemini_script(recent)
    log(f"Scenariusz: {data['title']} | reguła: {data['rule']}")
    seed = random.randint(1, 10_000_000)
    OUT_DIR.mkdir(exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    out_path = OUT_DIR / f"short-{stamp}.mp4"
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        voice_parts = make_voice(data["scenes"], work)
        video = render_animation(data, voice_parts, work, seed)
        images = [] if video else make_images(data, work, seed)
        total = assemble(voice_parts, images, work, out_path, video=video)
    validate_video(out_path, expected_duration=total)
    log(f"Kontrola jakości MP4: OK (1080x1920, H.264/AAC, {total:.1f}s, pełne dekodowanie)")
    log(f"Wideo gotowe: {out_path} ({total:.1f}s)")
    if DRY_RUN:
        log("DRY_RUN - pomijam upload.")
        return
    vid = upload(out_path, data)
    log(f"Wysłano: https://youtube.com/shorts/{vid}")
    state.append({"date": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                  "title": data["title"], "rule": data["rule"], "video_id": vid})
    save_state(state)
    out_path.unlink(missing_ok=True)


def main():
    if not shutil.which("ffmpeg"):
        sys.exit("Brak ffmpeg w PATH.")
    state = load_state()
    for _ in range(SHORTS_PER_RUN):
        make_one(state)


if __name__ == "__main__":
    main()
