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


def find_image(query: str) -> dict | None:
    simplified = re.sub(r"\\b(dramatic|crowded|city|skyline|aerial|satellite|view|iconic|business|district)\\b", "", query, flags=re.I)
    variants = [query, simplified.strip(), " ".join(query.split()[:2])]
    seen = set()
    for variant in variants:
        if not variant or variant.casefold() in seen:
            continue
        seen.add(variant.casefold())
        params = {
            "action": "query", "format": "json", "generator": "search",
            "gsrsearch": f"filetype:bitmap {variant}", "gsrnamespace": 6,
            "gsrlimit": 12, "prop": "imageinfo", "iiprop": "url|extmetadata",
            "iiurlwidth": 1080,
        }
        response = requests.get(API, params=params, headers=HEADERS, timeout=(10, 30))
        response.raise_for_status()
        pages = response.json().get("query", {}).get("pages", {})
        candidates = []
        for page in pages.values():
            info = (page.get("imageinfo") or [{}])[0]
            meta = info.get("extmetadata") or {}
            license_name = (meta.get("LicenseShortName") or {}).get("value", "")
            clean_license = re.sub(r"<[^>]+>", "", license_name)
            if not ALLOWED.search(clean_license):
                continue
            thumb = info.get("thumburl") or info.get("url")
            if thumb:
                candidates.append({
                    "title": page.get("title", ""),
                    "url": thumb,
                    "page_url": "https://commons.wikimedia.org/wiki/" + quote(page.get("title", "").replace(" ", "_")),
                    "license": clean_license,
                    "artist": re.sub(r"<[^>]+>", "", (meta.get("Artist") or {}).get("value", ""))[:300],
                    "credit": re.sub(r"<[^>]+>", "", (meta.get("Credit") or {}).get("value", ""))[:300],
                })
        if candidates:
            return candidates[0]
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
                "scene": index, "query": query, "file": filename,
                "title": item["title"], "source": item["page_url"],
                "license": item["license"], "artist": item["artist"], "credit": item["credit"],
            })
            success += 1
            print(f"Image {index}: {item['title']} ({item['license']})")
        except (requests.RequestException, ValueError, KeyError) as exc:
            print(f"WARN: image lookup failed for scene {index}: {exc}")
        time.sleep(0.25)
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
