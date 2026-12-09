#!/usr/bin/env python3
"""Fetch freely licensed Wikimedia Commons photos for each scene and wire them into Remotion."""
from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path
from urllib.parse import quote

import requests

ROOT = Path(__file__).resolve().parent
SHORT = ROOT / "short.json"
RESEARCH = ROOT / "research"
ASSETS = ROOT / "assets"
API = "https://commons.wikimedia.org/w/api.php"
HEADERS = {"User-Agent": "ShvvitShorts/2.0 (educational video generator; contact: project repository)"}
ALLOWED = re.compile(r"(CC0|Public domain|CC BY|CC-BY|CC BY-SA|CC-BY-SA|PDM)", re.I)


STOP_WORDS = {
    "a", "an", "and", "of", "the", "from", "view", "aerial", "photo",
    "photograph", "image", "dramatic", "cinematic", "beautiful", "large",
    "huge", "major", "global", "iconic", "famous", "landscape",
}


def _tokens(value: str) -> set[str]:
    return {word for word in re.findall(r"[a-z0-9]+", value.casefold()) if len(word) > 2 and word not in STOP_WORDS}


def _relevant_score(query: str, title: str, description: str) -> int:
    query_tokens = _tokens(query)
    title_tokens = _tokens(title)
    description_tokens = _tokens(description)
    return 3 * len(query_tokens & title_tokens) + len(query_tokens & description_tokens)


def find_image(query: str) -> dict | None:
    simplified = re.sub(
        r"\b(dramatic|crowded|city|skyline|aerial|satellite|view|iconic|business|district|dense|vast)\b",
        " ", query, flags=re.I,
    )
    words = query.split()
    subject = " ".join(words[:2])
    variants = [
        f"intitle:{subject} {' '.join(words[2:])}",
        query,
        simplified.strip(),
        subject,
    ]
    seen = set()
    for variant in variants:
        if not variant or variant.casefold() in seen:
            continue
        seen.add(variant.casefold())
        params = {
            "action": "query", "format": "json", "generator": "search",
            "gsrsearch": f"filetype:bitmap {variant}", "gsrnamespace": 6,
            "gsrlimit": 25, "prop": "imageinfo",
            "iiprop": "url|extmetadata|size|mime", "iiurlwidth": 1080,
        }
        response = None
        for attempt in range(3):
            response = requests.get(API, params=params, headers=HEADERS, timeout=(10, 30))
            if response.status_code != 429:
                response.raise_for_status()
                break
            time.sleep(min(2 ** attempt, 4))
        if response is None or response.status_code == 429:
            if response is not None:
                response.raise_for_status()
            continue
        pages = response.json().get("query", {}).get("pages", {})
        candidates = []
        for page in pages.values():
            info = (page.get("imageinfo") or [{}])[0]
            meta = info.get("extmetadata") or {}
            license_name = (meta.get("LicenseShortName") or {}).get("value", "")
            clean_license = re.sub(r"<[^>]+>", "", license_name)
            if not ALLOWED.search(clean_license):
                continue
            if info.get("mime") not in ("image/jpeg", "image/png", "image/webp"):
                continue
            if min(int(info.get("width", 0)), int(info.get("height", 0))) < 480:
                continue
            title = page.get("title", "")
            description = re.sub(
                r"<[^>]+>", " ",
                (meta.get("ImageDescription") or {}).get("value", ""),
            )
            score = _relevant_score(query, title, description)
            thumb = info.get("thumburl") or info.get("url")
            if thumb and score >= 6:
                candidates.append({
                    "title": title, "url": thumb, "score": score,
                    "page_url": "https://commons.wikimedia.org/wiki/" + quote(title.replace(" ", "_")),
                    "license": clean_license,
                    "artist": re.sub(r"<[^>]+>", "", (meta.get("Artist") or {}).get("value", ""))[:300],
                    "credit": re.sub(r"<[^>]+>", "", (meta.get("Credit") or {}).get("value", ""))[:300],
                })
        if candidates:
            return max(candidates, key=lambda item: item["score"])
        time.sleep(0.6)
    return None

def main() -> None:
    if not SHORT.is_file():
        raise SystemExit("short.json missing; generate.py must run first.")
    short = json.loads(SHORT.read_text(encoding="utf-8"))
    ASSETS.mkdir(parents=True, exist_ok=True)
    RESEARCH.mkdir(parents=True, exist_ok=True)
    attributions = []
    success = 0
    for index, scene in enumerate(short.get("scenes", []), start=1):
        query = scene.pop("image_query", None)
        if not query:
            continue
        try:
            item = find_image(query)
            if not item:
                print(f"WARN: no freely licensed Commons image for scene {index}: {query}")
                continue
            response = requests.get(item["url"], headers=HEADERS, timeout=(10, 45))
            response.raise_for_status()
            if not response.headers.get("Content-Type", "").startswith("image/") or len(response.content) < 12_000:
                raise ValueError("Commons thumbnail was not a valid image or was too small.")
            filename = f"scene-{index:02d}.jpg"
            (ASSETS / filename).write_bytes(response.content)
            scene["image"] = f"assets/{filename}"
            attributions.append({
                "scene": index, "query": query, "visual_subject": scene.get("visual_subject", ""),
                "relevance_score": item["score"], "file": filename,
                "title": item["title"], "source": item["page_url"],
                "license": item["license"], "artist": item["artist"], "credit": item["credit"],
            })
            success += 1
            print(f"Image {index}: {item['title']} ({item['license']})")
        except (requests.RequestException, ValueError, KeyError) as exc:
            print(f"WARN: image lookup failed for scene {index}: {exc}")
        time.sleep(0.8)
    SHORT.write_text(json.dumps(short, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (RESEARCH / "visual_assets.json").write_text(json.dumps(attributions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Visual assets ready: {success}/{len(short.get('scenes', []))} scenes have licensed photos.")
    # The upstream template darkens photos for readability. Ease that overlay so the
    # imagery is visible on a phone while preserving strong text contrast.
    source = ROOT / "renderer" / "src" / "Short.tsx"
    if source.is_file():
        code = source.read_text(encoding="utf-8")
        if "opacity: 0.66" in code:
            code = code.replace("opacity: 0.66", "opacity: 0.46", 1)
            source.write_text(code, encoding="utf-8")
        elif "opacity: 0.46" not in code:
            raise SystemExit("Could not safely locate the upstream image overlay; refusing an unverified visual patch.")
    else:
        raise SystemExit("Remotion Short.tsx missing; cannot apply visual contrast patch.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, json.JSONDecodeError, requests.RequestException) as exc:
        print(f"VISUAL ASSET ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
