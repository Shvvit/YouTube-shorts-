#!/usr/bin/env python3
"""Fetch accurately matched, openly licensed images and add animated comparison bars."""
from __future__ import annotations

import json
import re
import sys
import time
from io import BytesIO
from pathlib import Path
from urllib.parse import quote

import requests
from PIL import Image, ImageFilter, ImageOps, ImageStat

ROOT = Path(__file__).resolve().parent
SHORT = ROOT / "short.json"
RESEARCH = ROOT / "research"
ASSETS = ROOT / "assets"
OPENVERSE_API = "https://api.openverse.org/v1/images/"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"
HEADERS = {
    "User-Agent": "ShvvitShorts/2.1 (free educational video generator; https://github.com/Shvvit/YouTube-shorts-)",
    "Accept": "application/json",
}
ALLOWED_LICENSES = {"by", "by-sa", "cc0", "pdm"}
MIN_RELEVANCE_SCORE = 8
STOP_WORDS = {
    "a", "an", "and", "of", "the", "from", "view", "aerial", "photo",
    "photograph", "image", "dramatic", "cinematic", "beautiful", "large",
    "huge", "major", "global", "iconic", "famous", "landscape", "city",
    "skyline", "district", "business", "financial", "urban", "night",
}


def tokens(value: str) -> set[str]:
    return {
        word for word in re.findall(r"[a-z0-9]+", value.casefold())
        if len(word) > 2 and word not in STOP_WORDS
    }


def score_match(query: str, title: str, tags: list[str], description: str = "", anchor: str = "") -> int:
    wanted = tokens(query)
    title_tokens = tokens(title)
    tag_tokens = tokens(" ".join(tags))
    description_tokens = tokens(description)
    available = title_tokens | tag_tokens | description_tokens
    anchor_tokens = tokens(anchor)
    # Exact editorial subjects must match as a complete phrase. Other anchors keep
    # their historic relaxed matching, with explicit aliases for catalog synonyms.
    anchor_key = " ".join(anchor.casefold().split())
    anchor_aliases = {
        "rana sylvatica": [("rana", "sylvatica"), ("lithobates", "sylvaticus"), ("wood", "frog")],
        "wood frog": [("wood", "frog")],
        "antikythera mechanism": [("antikythera", "mechanism", "reconstruction"), ("antikythera", "mechanism", "replica"), ("antikythera", "mechanism", "model")],
        "tardigrade": [("tardigrade",), ("water", "bear")],
        "pistol shrimp": [("pistol", "shrimp"), ("snapping", "shrimp"), ("alpheus",), ("alpheidae",)],
        "wright flyer": [("wright", "flyer"), ("wright", "brothers")],
        "water droplet": [("water", "droplet"), ("leidenfrost",)],
        "spinning top": [("spinning", "top"), ("gyroscope",)],
        "oobleck": [("oobleck",), ("cornstarch", "water"), ("non", "newtonian", "fluid")],
    }
    if anchor_key in {"wood frog", "rana sylvatica"} and ({"australian", "tadpole", "metamorph", "larva", "larvae", "egg"} & title_tokens):
        return 0
    if anchor_key in anchor_aliases:
        if not any(set(alias).issubset(available) for alias in anchor_aliases[anchor_key]):
            return 0
    elif anchor_tokens and not (anchor_tokens & available):
        # Country-name overlap alone is not enough: the actual city or landmark must match.
        return 0
    return 4 * len(wanted & title_tokens) + 2 * len(wanted & tag_tokens) + len(wanted & description_tokens)


def is_near_duplicate_title(title: str, used_titles: set[str], threshold: float = 0.40) -> bool:
    """Reject multiple frames from the same photo series, even when URLs differ."""
    current = tokens(title)
    if len(current) < 2:
        return False
    for previous in used_titles:
        other = tokens(previous)
        if len(other) < 3:
            continue
        overlap = len(current & other) / max(1, len(current | other))
        containment = len(current & other) / min(len(current), len(other))
        if overlap >= threshold or containment >= 0.82:
            return True
    return False


def assess_image_quality(image_bytes: bytes) -> dict:
    """Reject broken, tiny, nearly black/washed-out or visibly soft image assets."""
    try:
        with Image.open(BytesIO(image_bytes)) as source:
            image = ImageOps.exif_transpose(source).convert("RGB")
            width, height = image.size
            gray = image.resize((128, 128)).convert("L")
            stats = ImageStat.Stat(gray)
            edges = ImageStat.Stat(gray.filter(ImageFilter.FIND_EDGES))
            brightness = float(stats.mean[0])
            contrast = float(stats.stddev[0])
            edge_detail = float(edges.stddev[0])
            accepted = (
                min(width, height) >= 640
                and 28.0 <= brightness <= 245.0
                and contrast >= 24.0
                and edge_detail >= 6.5
            )
            return {
                "ok": accepted, "width": width, "height": height,
                "brightness": round(brightness, 2),
                "contrast": round(contrast, 2),
                "edge_detail": round(edge_detail, 2),
                "format": (source.format or "").lower(),
            }
    except (OSError, ValueError, Image.DecompressionBombError):
        return {"ok": False, "reason": "unreadable_image"}


def quality_checked_candidate(candidates: list[dict], limit: int = 12) -> dict | None:
    """Choose the best relevant candidate that also passes a real pixel-quality check."""
    for item in sorted(candidates, key=lambda candidate: candidate["score"], reverse=True)[:limit]:
        try:
            response = requests.get(item["url"], headers=HEADERS, timeout=(5, 12))
            response.raise_for_status()
            quality = assess_image_quality(response.content)
            if not quality.get("ok"):
                print(f"WARN: rejecting weak image asset {item.get('title') or item['url']} (quality={quality})")
                continue
            item["image_bytes"] = response.content
            item["image_extension"] = {"jpeg": "jpg", "png": "png", "webp": "webp"}.get(
                quality.get("format"), item.get("filetype", "jpg")
            )
            item["quality"] = quality
            return item
        except (requests.RequestException, ValueError) as exc:
            print(f"WARN: candidate image could not be inspected: {exc}")
    return None


def get_json_with_backoff(url: str, params: dict, attempts: int = 4) -> dict:
    """Retry transient catalog outages and rate limits before falling back to Commons."""
    last_error: Exception | None = None
    for attempt in range(attempts):
        try:
            response = requests.get(url, params=params, headers=HEADERS, timeout=(5, 15))
            if response.status_code == 429:
                retry_after = response.headers.get("Retry-After", "")
                try:
                    delay = min(20, max(2, int(retry_after)))
                except ValueError:
                    delay = min(20, 2 * (2 ** attempt))
                last_error = requests.HTTPError(f"HTTP 429 from {url}")
                print(f"Rate limited by {url}; retrying in {delay}s.")
                time.sleep(delay)
                continue
            if response.status_code in {500, 502, 503, 504}:
                last_error = requests.HTTPError(f"HTTP {response.status_code} from {url}")
                delay = min(12, 2 * (2 ** attempt))
                print(f"Temporary catalog error ({response.status_code}) from {url}; retrying in {delay}s.")
                time.sleep(delay)
                continue
            response.raise_for_status()
            return response.json()
        except (requests.Timeout, requests.ConnectionError) as exc:
            last_error = exc
            if attempt + 1 >= attempts:
                break
            delay = min(12, 2 * (2 ** attempt))
            print(f"Temporary network failure from {url}: {exc}; retrying in {delay}s.")
            time.sleep(delay)
    raise requests.RequestException(
        f"Catalog unavailable after {attempts} attempts: {url}: {last_error}"
    )


def is_excluded_title(title: str, used_titles: set[str] | None = None) -> bool:
    """Reject the exact same source title regardless of case or whitespace."""
    normalized = " ".join(str(title).casefold().split())
    excluded = {" ".join(str(value).casefold().split()) for value in (used_titles or set())}
    return bool(normalized and normalized in excluded)


def find_openverse_image(query: str, anchor: str = "", exclude_urls: set[str] | None = None, exclude_titles: set[str] | None = None) -> dict | None:
    common = {
        "license_type": "commercial",
        "license": "by,by-sa,cc0,pdm",
        "extension": "jpg,png,webp",
        "category": "photograph",
        "size": "large",
        "page_size": 20,
    }
    # Openverse full-text search heavily weights titles. A second tag-only query
    # finds photographs whose useful subject terms are indexed as tags instead.
    tag_aliases = {
        "pistol shrimp": "pistol shrimp,snapping shrimp,Alpheus,Alpheidae",
        "spinning top": "spinning top,gyroscope,angular momentum,precession",
        "wood frog": "wood frog,Rana sylvatica",
        "tardigrade": "tardigrade,water bear",
        "antikythera mechanism": "Antikythera mechanism,Antikythera",
    }
    searches = [
        {**common, "q": query},
        {**common, "tags": tag_aliases.get(anchor.casefold(), anchor or query)},
    ]
    payloads = []
    seen_ids = set()
    for params in searches:
        try:
            payload = get_json_with_backoff(OPENVERSE_API, params)
        except requests.RequestException:
            if not payloads:
                raise
            continue
        for result in payload.get("results", []):
            identity = result.get("id") or result.get("url")
            if identity and identity not in seen_ids:
                seen_ids.add(identity)
                payloads.append(result)
    candidates = []
    excluded_pages = exclude_urls or set()
    for item in payloads:
        license_name = str(item.get("license", "")).casefold()
        if license_name not in ALLOWED_LICENSES:
            continue
        if min(int(item.get("width") or 0), int(item.get("height") or 0)) < 720:
            continue
        title = str(item.get("title") or "")
        if is_excluded_title(title, exclude_titles):
            continue
        if re.search(r"\b(logo|icon|clipart|vector|illustration|diagram|poster)\b", title, re.I):
            continue
        tags = [str(tag.get("name", "")) for tag in item.get("tags", []) if isinstance(tag, dict)]
        description = str(item.get("attribution") or "")
        match_score = score_match(query, title, tags, description, anchor)
        image_url = item.get("url")
        page_url = item.get("foreign_landing_url") or item.get("detail_url") or ""
        if image_url and page_url not in excluded_pages and match_score >= MIN_RELEVANCE_SCORE:
            candidates.append({
                "provider": "Openverse",
                "title": title,
                "url": image_url,
                "page_url": page_url,
                "license": f"{license_name} {item.get('license_version') or ''}".strip(),
                "license_url": item.get("license_url") or "",
                "artist": str(item.get("creator") or "Unknown creator"),
                "credit": str(item.get("attribution") or ""),
                "score": match_score,
                "filetype": str(item.get("filetype") or "jpg").casefold(),
            })
    # Without this return, valid Openverse results were silently discarded and
    # every successful lookup fell through to Commons.
    return quality_checked_candidate(candidates)


def find_commons_image(query: str, anchor: str = "", exclude_urls: set[str] | None = None, exclude_titles: set[str] | None = None) -> dict | None:
    params = {
        "action": "query", "format": "json", "generator": "search",
        "gsrsearch": f"filetype:bitmap {query}", "gsrnamespace": 6,
        "gsrlimit": 30, "prop": "imageinfo|categories", "cllimit": "max",
        "iiprop": "url|extmetadata|size|mime", "iiurlwidth": 1080,
    }
    payload = get_json_with_backoff(COMMONS_API, params, attempts=2)
    candidates = []
    pages = payload.get("query", {}).get("pages", {})
    for page in pages.values():
        info = (page.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata") or {}
        license_name = re.sub(r"<[^>]+>", "", (meta.get("LicenseShortName") or {}).get("value", ""))
        if not re.search(r"(CC0|Public domain|CC BY|CC-BY|CC BY-SA|CC-BY-SA|PDM)", license_name, re.I):
            continue
        if info.get("mime") not in ("image/jpeg", "image/png", "image/webp"):
            continue
        if min(int(info.get("width") or 0), int(info.get("height") or 0)) < 640:
            continue
        title = page.get("title", "")
        if is_excluded_title(title, exclude_titles):
            continue
        if re.search(r"\b(logo|icon|clipart|vector|illustration|diagram|poster)\b", title, re.I):
            continue
        description = re.sub(r"<[^>]+>", " ", (meta.get("ImageDescription") or {}).get("value", ""))
        tags = [str(x) for x in (page.get("categories") or [])]
        match_score = score_match(query, title, tags, description, anchor)
        page_url = "https://commons.wikimedia.org/wiki/" + quote(title.replace(" ", "_"))
        thumb = info.get("thumburl") or info.get("url")
        if thumb and page_url not in (exclude_urls or set()) and match_score >= MIN_RELEVANCE_SCORE:
            candidates.append({
                "provider": "Wikimedia Commons",
                "title": title,
                "url": thumb,
                "page_url": page_url,
                "license": license_name,
                "license_url": "",
                "artist": re.sub(r"<[^>]+>", "", (meta.get("Artist") or {}).get("value", ""))[:300],
                "credit": re.sub(r"<[^>]+>", "", (meta.get("Credit") or {}).get("value", ""))[:300],
                "score": match_score,
                "filetype": "jpg" if info.get("mime") == "image/jpeg" else "png",
            })
    return quality_checked_candidate(candidates) if candidates else None


def validate_reused_visual_count(attributions: list[dict], maximum: int = 1) -> None:
    """Reject Shorts that rely on too many reframed copies instead of distinct photos."""
    reused_crops = [
        item for item in attributions
        if item.get("reused") and item.get("note", "").startswith("Distinct reframed crop")
    ]
    if len(reused_crops) > maximum:
        scenes = [str(item.get("scene")) for item in reused_crops]
        raise SystemExit(
            f"Too many repeated visual crops ({len(reused_crops)}); "
            f"maximum allowed is {maximum}. Scenes: {', '.join(scenes)}. "
            "Find more distinct licensed photographs before rendering."
        )


def image_query_variants(query: str, anchor: str = "") -> list[str]:
    """Small, explicit aliases for names that are indexed differently across open-media catalogs."""
    variants = [query]
    folded = query.casefold()
    if "russian federation" in folded:
        variants.append(re.sub(r"russian federation", "Russia", query, flags=re.I))
    # Fact-specific Antikythera searches avoid filling every scene with the same museum case.
    if "antikythera" in folded and any(term in folded for term in ("wreck", "diver", "shipwreck")):
        variants.extend([
            "Antikythera shipwreck sponge divers underwater archaeology",
            "Greek sponge divers Antikythera shipwreck historical photograph",
            "Antikythera shipwreck underwater diver sea archaeology",
            "Antikythera shipwreck seabed archaeological excavation",
            "Antikythera wreck amphorae underwater archaeology",
        ])
    elif "antikythera" in folded and any(term in folded for term in ("gear", "x ray", "x-ray", "tomograph")):
        variants.extend([
            "Antikythera mechanism X ray tomography gear fragments",
            "Antikythera mechanism CT scan internal gears research",
            "Antikythera mechanism gear train reconstruction close up",
            "Antikythera mechanism bronze gear wheel macro",
            "Antikythera mechanism computed tomography scan",
        ])
    elif "antikythera" in folded and any(term in folded for term in ("dial", "celestial", "astronomical", "cycle")):
        variants.extend([
            "Antikythera mechanism front dial astronomical calendar reconstruction",
            "Antikythera mechanism zodiac dial lunar calendar replica",
            "Antikythera mechanism planetary cycles gear model",
            "Antikythera mechanism astronomical computer working reconstruction",
            "Antikythera mechanism dial scale inscriptions close up",
        ])
    # Topic-level aliases keep searches broad enough for Commons/Openverse while
    # retaining the country-specific first query as the preferred result.
    topic_aliases = [
        (("wood frog",), [
            "Wood frog",
            "adult wood frog",
            "adult Rana sylvatica",
            "wood frog adult full body",
            "wood frog adult in snow",
            "Wood frog Rana sylvatica",
            "Rana sylvatica wood frog",
            "wood frog Rana sylvatica full body wildlife photograph",
            "Rana sylvatica wood frog complete amphibian body",
        ]),
        (("tardigrade",), [
            "tardigrade",
            "tardigrade scanning electron microscope",
            "tardigrade scanning electron micrograph",
            "water bear SEM micrograph",
            "tardigrade under microscope macro",
            "tardigrade moss micrograph",
            "Hypsibius dujardini microscope",
            "Milnesium tardigradum microscope",
            "tardigrade cryptobiosis micrograph",
            "tardigrade space experiment exposure",
            "water bear rehydration microscope",
            "tardigrade active crawling microscope",
        ]),
        (("pistol shrimp",), [
            "pistol shrimp",
            "snapping shrimp",
            "Alpheus snapping shrimp underwater",
            "Alpheus heterochaelis pistol shrimp",
            "pistol shrimp close up underwater coral",
            "snapping shrimp claw macro underwater",
            "snapping shrimp cavitation bubble high speed",
            "Alpheus bellulus shrimp underwater photograph",
            "Alpheus randalli pistol shrimp aquarium",
            "Alpheidae snapping shrimp underwater macro",
            "snapping shrimp reef aquarium close up",
            "pistol shrimp coral reef photograph",
            "Alpheus shrimp claw macro photography",
        ]),
        (("antikythera",), [
            "Antikythera mechanism",
            "Antikythera mechanism reconstruction",
            "Antikythera mechanism complete bronze astronomical computer artifact",
            "Antikythera astronomical computer",
            "Antikythera mechanism bronze fragments shipwreck",
            "Antikythera mechanism gears x ray CT scan",
            "Antikythera mechanism front dial back dial museum",
            "Antikythera mechanism museum exhibition close up",
            "Antikythera mechanism research project gears",
        ]),
        (("de havilland comet",), [
            "de Havilland Comet 1 square passenger windows",
            "de Havilland Comet fuselage pressure tank fatigue test",
            "de Havilland Comet jetliner museum exterior",
            "Comet airliner square cabin windows historical photograph",
        ]),
        (("aircraft passenger windows",), [
            "modern aircraft oval passenger window close up",
            "airplane cabin oval window close up",
            "aircraft passenger window rounded corners",
        ]),
        (("jacquard",), ["Jacquard loom", "Jacquard weaving loom"]),
        (("wright flyer",), [
            "Wright Flyer",
            "Wright brothers airplane",
            "Wright brothers first flight 1903 Kitty Hawk aircraft",
            "1903 Wright Flyer original photograph",
            "Wright brothers 1903 airplane in flight",
            "Wright Flyer Smithsonian museum aircraft",
            "Wright brothers aircraft historical photograph",
        ]),
        (("leidenfrost",), [
            "Leidenfrost effect",
            "Leidenfrost droplet",
            "water drops on hot metal surface Leidenfrost effect",
            "water droplet levitating on hot plate experiment",
            "dancing water droplets hot pan Leidenfrost phenomenon",
            "Leidenfrost effect hot plate water drops science experiment",
            "water drops skittering on hot surface",
            "Leidenfrost effect boiling water droplet macro photography",
        ]),
        (("gyroscope",), [
            "gyroscope",
            "gyroscope precession",
            "gyroscope precession tabletop physics experiment",
            "toy gyroscope spinning demonstration",
            "spinning top angular momentum experiment",
            "spinning top rotating physics demonstration",
            "gyroscope spinning top in hand close up",
            "gyroscope precession slow motion demonstration",
        ]),
        (("oobleck",), ["oobleck", "non Newtonian fluid"]),
        (("earthquake", "seismic"), [
            "earthquake damage collapsed buildings rubble",
            "tectonic fault line earthquake seismic waves",
            "seismograph earthquake monitoring instrument",
        ]),
        (("electricity", "power lines"), ["electricity pylons power lines electrical grid", "power station electric grid rural electrification"]),
        (("smokestacks",), ["industrial smokestacks coal power plant", "factory smoke stacks industrial emissions", "coal fired power station chimneys"]),
        (("air pollution",), ["air pollution smog haze industrial emissions", "city smog particulate matter pollution"]),
        (("life expectancy",), ["healthy ageing elderly people longevity", "older adults active healthy lifestyle"]),
        (("longevity",), ["healthy ageing elderly people longevity", "older adults active healthy lifestyle"]),
        (("elderly",), ["healthy ageing elderly people longevity", "older adults active healthy lifestyle"]),
        (("co2 emissions",), ["carbon emissions smokestacks coal power plant", "industrial greenhouse gas emissions"]),
        (("internet",), ["data center server racks", "fiber optic internet cables", "submarine internet cable landing station", "internet exchange point network cables"]),
        (("renewable energy",), [
            "solar farm photovoltaic panels",
            "wind farm wind turbines",
            "hydroelectric dam reservoir",
            "biomass power plant",
            "renewable energy biomass hydroelectric dam",
            "wind farm solar power biomass energy use",
        ]),
        (("forest share",), ["tropical rainforest forest canopy aerial", "dense forest aerial woodland"]),
        (("rainforest",), ["tropical rainforest canopy", "rainforest aerial forest canopy", "tropical forest aerial landscape", "dense tropical forest canopy"]),
        (("urban population",), ["megacity dense skyline aerial", "urban city buildings aerial panorama"]),
        (("megacity",), ["megacity skyline dense city buildings", "high-rise city skyline aerial", "dense urban skyline panorama"]),
        (("population density",), ["crowded city high density apartment buildings", "dense urban housing aerial"]),
        (("extremely dense",), ["crowded city apartment buildings aerial", "high-density residential towers", "dense urban housing aerial"]),
        (("unemployment",), ["job seekers employment office workers", "people searching for jobs career center"]),
        (("job center",), [
            "job seekers employment office",
            "career center job search workers",
            "employment office waiting room",
            "job interview office",
            "job fair recruitment event",
            "career fair employment",
            "factory workers employment",
        ]),
        (("under-five mortality",), ["children healthcare pediatric hospital", "pediatric care child health clinic"]),
        (("pediatric",), ["pediatric hospital care", "child health clinic pediatric care", "children healthcare hospital"]),
        (("exporters",), ["container port shipping cargo logistics", "cargo ships shipping containers global trade"]),
        (("container port",), ["container port cargo ships", "shipping containers cargo port", "freight container terminal global trade"]),
    ]
    for needles, aliases in topic_aliases:
        if all(term in folded for term in needles):
            variants.extend(aliases)
            break
    if anchor.casefold() == "siberia":
        variants.extend(["Siberia Russia taiga forest aerial", "Siberian wilderness Russia landscape"])
    elif anchor.casefold() == "amazon":
        variants.append("Amazon rainforest Brazil aerial")
    elif anchor.casefold() == "rockies":
        variants.append("Canadian Rockies mountain lakes aerial")
    elif anchor.casefold() == "tibet":
        variants.append("Tibet China plateau mountains aerial")
    elif anchor.casefold() == "alaska":
        variants.append("Alaska USA wilderness aerial")
    elif anchor.casefold() == "karachi":
        variants.extend(["Karachi Pakistan city skyline aerial", "Karachi city Pakistan aerial view"])
    elif anchor.casefold() == "shanghai":
        variants.extend(["Shanghai China Pudong skyline at night", "Shanghai China city skyline aerial"])
    elif anchor.casefold() == "jakarta":
        variants.extend(["Jakarta Indonesia city skyline aerial", "Jakarta central business district skyline", "Jakarta city aerial view Indonesia", "Monas Jakarta skyline Indonesia"])
    elif anchor.casefold() == "mumbai":
        variants.extend(["Mumbai India city skyline aerial", "Mumbai Marine Drive skyline India", "Gateway of India Mumbai waterfront", "Mumbai city aerial view India"])
    elif anchor.casefold() == "tokyo":
        variants.append("Tokyo Japan city skyline at night")
    elif anchor.casefold() == "frankfurt":
        variants.append("Frankfurt Germany skyline river Main")
    elif anchor.casefold() == "marseille":
        variants.extend(["Marseille France container port aerial", "Port of Marseille France cargo ships"])
    elif anchor.casefold() == "felixstowe":
        variants.extend(["Felixstowe United Kingdom container port", "Port of Felixstowe England cargo terminal"])
    elif anchor.casefold() == "hamburg":
        variants.extend(["Hamburg Germany container port aerial", "Port of Hamburg Germany cargo terminal"])
    elif anchor.casefold() == "los angeles":
        variants.extend(["Port of Los Angeles container terminal aerial", "Los Angeles USA cargo port shipping containers"])
    elif anchor.casefold() == "new york":
        variants.append("Manhattan New York City skyline aerial")
    elif anchor.casefold() == "monaco":
        variants.extend(["Monte Carlo Monaco harbor coastline aerial", "Monaco old town Mediterranean coast"])
    elif anchor.casefold() == "san marino":
        variants.extend(["San Marino old town Mount Titano", "San Marino historic center towers"])
    elif anchor.casefold() == "hong kong":
        variants.extend(["Hong Kong Victoria Harbour skyline", "Hong Kong city skyline harbor"])
    elif anchor.casefold() == "vaduz":
        variants.extend(["Vaduz Liechtenstein castle alpine town", "Liechtenstein Vaduz town Alps"])
    elif anchor.casefold() == "gibraltar":
        variants.extend(["Gibraltar Rock town aerial view", "Gibraltar densely built town Rock of Gibraltar"])
    elif anchor.casefold() == "singapore":
        variants.extend(["Singapore Marina Bay skyline aerial", "Singapore high rise city skyline"])
    elif anchor.casefold() == "macau":
        variants.extend(["Macau Cotai skyline aerial", "Macao high rise towers Cotai"])
    # Keep order and avoid duplicate requests.
    return list(dict.fromkeys(" ".join(item.split()) for item in variants if item.strip()))


def fallback_anchor(anchor: str, variant_index: int) -> str:
    """Relax only known regional aliases after the exact-location search fails."""
    aliases = {
        "siberia": "Russia", "amazon": "Brazil", "rockies": "Canada",
        "tibet": "China", "alaska": "United States",
    }
    if variant_index > 0:
        return aliases.get(anchor.casefold(), anchor)
    return anchor


def find_image(query: str, anchor: str = "", exclude_urls: set[str] | None = None, exclude_titles: set[str] | None = None) -> dict | None:
    # Bound lookup time: ten targeted queries are enough before we fail closed.
    variants = image_query_variants(query, anchor)[:18]
    for index, variant in enumerate(variants):
        variant_anchor = fallback_anchor(anchor, index)
        if index:
            print(f"INFO: retrying visual search with grounded alias: {variant} (anchor: {variant_anchor or 'none'})")
        try:
            item = find_openverse_image(variant, variant_anchor, exclude_urls, exclude_titles)
            if item:
                return item
            print(f"WARN: Openverse found no strong match for: {variant}; trying Commons.")
        except (requests.RequestException, ValueError, KeyError) as exc:
            print(f"WARN: Openverse lookup failed for '{variant}': {exc}; trying Commons.")
        try:
            item = find_commons_image(variant, variant_anchor, exclude_urls, exclude_titles)
            if item:
                return item
        except (requests.RequestException, ValueError, KeyError) as exc:
            print(f"WARN: Commons lookup failed for '{variant}': {exc}")
    return None


def download_image(item: dict, index: int) -> str:
    content = item.get("image_bytes")
    if content is None:
        response = requests.get(item["url"], headers=HEADERS, timeout=(5, 15))
        response.raise_for_status()
        content = response.content
    quality = assess_image_quality(content)
    if not quality.get("ok") or len(content) < 12_000:
        raise ValueError(f"Downloaded asset failed image quality checks: {quality}, {len(content)} bytes.")
    extension = item.get("image_extension") or {"jpeg": "jpg", "png": "png", "webp": "webp"}.get(quality.get("format"))
    if extension not in {"jpg", "png", "webp"}:
        raise ValueError(f"Unsupported image format: {quality.get('format')}")
    filename = f"scene-{index:02d}.{extension}"
    (ASSETS / filename).write_bytes(content)
    return filename


def choose_visual_layout(scene: dict, scene_index: int, previous_layout: str | None = None) -> str:
    """Choose a readable composition while deliberately varying consecutive item scenes."""
    copy = " ".join((str(scene.get("title") or ""), str(scene.get("text") or ""))).strip()
    if not scene.get("image") or len(copy) > 145:
        return "none"
    image_path = ROOT / str(scene["image"])
    try:
        with Image.open(image_path) as image:
            width, height = image.size
        landscape = width / max(1, height) >= 1.22
    except (OSError, ValueError):
        landscape = False
    # Short facts keep the image level with the text, regardless of source-photo
    # orientation. Only genuinely dense copy moves the image below the text.
    if len(copy) > 82:
        return "bottom"
    return "side"


def create_visual_variant(source_filename: str, scene_index: int) -> str:
    """Create a distinct licensed crop when only one exact-subject photo is available."""
    source_path = ASSETS / source_filename
    with Image.open(source_path) as original:
        image = ImageOps.exif_transpose(original).convert("RGB")
        width, height = image.size
        scale = 0.78 if scene_index % 2 else 0.68
        crop_w, crop_h = int(width * scale), int(height * scale)
        positions = [(0.50, 0.48), (0.38, 0.42), (0.62, 0.56), (0.50, 0.36)]
        fx, fy = positions[(scene_index - 1) % len(positions)]
        left = max(0, min(width - crop_w, int((width - crop_w) * fx)))
        top = max(0, min(height - crop_h, int((height - crop_h) * fy)))
        crop = image.crop((left, top, left + crop_w, top + crop_h))
        filename = f"scene-{scene_index:02d}-detail.jpg"
        crop = ImageOps.fit(crop, (width, height), method=Image.Resampling.LANCZOS)
        crop.save(ASSETS / filename, quality=92, optimize=True)
    return filename


def patch_renderer() -> None:
    source = ROOT / "renderer" / "src" / "Short.tsx"
    types = ROOT / "renderer" / "src" / "types.ts"
    if not source.is_file() or not types.is_file():
        raise SystemExit("Remotion Short.tsx or types.ts missing; refusing an unverified renderer patch.")

    type_code = types.read_text(encoding="utf-8")
    comparison_type = '  comparison?: { label: string; valueLabel: string; ratio: number };'
    if comparison_type not in type_code:
        marker = '  /** Override the computed on-screen time. */\n  seconds?: number;'
        if marker not in type_code:
            raise SystemExit("Could not safely locate Scene.seconds in upstream types.ts.")
        type_code = type_code.replace(marker, marker + "\n  /** Optional data comparison bar shown below an item value. */\n" + comparison_type, 1)
        types.write_text(type_code, encoding="utf-8")

    code = source.read_text(encoding="utf-8")
    code = code.replace("opacity: 0.66", "opacity: 0.40", 1)
    # Locate the body block by its stable JSX boundary, not by the full Words props.
    body_start = code.find("          {l.blocks.body ? (")
    body_end_marker = "          ) : null}"
    body_end = code.find(body_end_marker, body_start)
    if body_start < 0 or body_end < 0:
        raise SystemExit("Could not safely locate the item body JSX block in upstream Short.tsx.")
    body_end += len(body_end_marker)
    comparison_block = """
          {scene.comparison ? (
            <div style={{ marginTop: 42, width: "100%", maxWidth: 620 }}>
              <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 14, fontFamily: SMALL.family, fontSize: 30, fontWeight: 700, color: theme.fg, letterSpacing: "0.02em" }}>
                <span>{scene.comparison.label}</span>
                <span style={{ color: theme.accent }}>{scene.comparison.valueLabel}</span>
              </div>
              <div style={{ width: "100%", height: 18, background: "rgba(255,255,255,0.22)", borderRadius: 999, overflow: "hidden" }}>
                <div style={{ height: "100%", width: (interpolate(frame, [0, 20], [0, Math.max(0, Math.min(1, scene.comparison.ratio)) * 100], CLAMP)).toFixed(2) + "%", background: theme.accent, borderRadius: 999 }} />
              </div>
            </div>
          ) : null}"""
    if "scene.comparison.label" not in code:
        code = code[:body_end] + comparison_block + code[body_end:]
    # Motion, opening flash and winner SFX are verified by patch_renderer.py before this step.
    # Here we verify only the data comparison overlay and background wash.
    has_photo_treatment = "opacity: 0.40" in code or "linear-gradient(180deg" in code
    if "scene.comparison.label" not in code or not has_photo_treatment:
        raise SystemExit("Comparison overlay or background treatment was not applied; refusing to render.")
    source.write_text(code, encoding="utf-8")
    print("Renderer enhanced: brighter moving photos and animated data comparison bars.")


def main() -> None:
    if not SHORT.is_file():
        raise SystemExit("short.json missing; generate.py must run first.")
    short = json.loads(SHORT.read_text(encoding="utf-8"))
    scenes = short.get("scenes", [])
    ASSETS.mkdir(parents=True, exist_ok=True)
    RESEARCH.mkdir(parents=True, exist_ok=True)
    attributions = []
    assigned = 0
    hook_asset = None
    hook_image_url = None
    asset_cache: dict[str, dict] = {}
    used_source_urls: set[str] = set()
    used_source_titles: set[str] = set()
    subject_cache: dict[str, dict] = {}
    pending_missing: list[tuple[int, dict, str]] = []
    pending_hook_reuse: list[tuple[int, dict]] = []

    for index, scene in enumerate(scenes, start=1):
        if scene.get("reuse_hook_visual"):
            if hook_asset:
                scene["image"] = hook_asset
                assigned += 1
                attributions.append({
                    "scene": index, "reused": True, "file": hook_asset, "image_url": hook_image_url,
                    "visual_subject": scene.get("visual_subject", ""),
                    "note": "Reuses the matching opening hero image for a clean loop.",
                })
            else:
                pending_hook_reuse.append((index, scene))
            continue

        query = scene.pop("image_query", None)
        if not query:
            if scene.get("type") == "item":
                raise SystemExit(f"Scene {index} is missing an image query.")
            continue
        cache_key = " ".join(query.casefold().split())
        # Give each live earthquake event its own illustrative visual.
        if short.get("category") == "science_space" and short.get("format") == "top_five_ranking" and scene.get("type") == "item":
            cache_key += "|" + " ".join(str(scene.get("visual_subject") or scene.get("title") or "").casefold().split())
        # Each factual slide searches by its own visual query, not one shared story anchor.
        # This encourages distinct licensed views of different aspects of the same subject.
        anchor = str(scene.get("visual_anchor") or "")
        cached = asset_cache.get(cache_key)
        # Item scenes always search for a distinct source image; only non-item
        # scenes may reuse the same verified visual query (for example, the hook loop).
        if cached and scene.get("type") != "item":
            scene["image"] = cached["image"]
            assigned += 1
            if scene.get("type") == "hook":
                hook_asset = scene["image"]
            attributions.append({
                "scene": index, "query": query, "reused": True,
                "visual_subject": scene.get("visual_subject", ""),
                "file": cached["filename"], "image_url": cached["item"]["url"], "source": cached["item"]["page_url"],
                "title": cached["item"]["title"], "license": cached["item"]["license"],
                "artist": cached["item"]["artist"], "provider": cached["item"]["provider"],
                "note": "Reuses a verified image for the same visual query.",
            })
            print(f"Image {index}: reusing verified match for {query}")
            continue
        item = find_image(query, anchor, used_source_urls, used_source_titles)
        if not item:
            subject_key = " ".join(str(scene.get("visual_anchor") or scene.get("visual_subject") or "").casefold().split())
            fallback = subject_cache.get(subject_key)
            if scene.get("type") == "item" and fallback:
                filename = create_visual_variant(fallback["filename"], index)
                scene["image"] = f"assets/{filename}"
                attributions.append({
                    "scene": index, "query": query, "reused": True,
                    "visual_subject": scene.get("visual_subject", ""),
                    "visual_anchor": scene.get("visual_anchor", ""),
                    "file": filename, "image_url": fallback["item"]["url"],
                    "source": fallback["item"]["page_url"],
                    "title": fallback["item"]["title"], "license": fallback["item"]["license"],
                    "artist": fallback["item"]["artist"], "provider": fallback["item"]["provider"],
                    "note": "Distinct reframed crop of an already verified licensed image for the exact same subject; used only after new-image search failed.",
                })
                assigned += 1
                print(f"WARN: scene {index} uses a distinct crop of the verified same-subject image after all fresh-image searches failed.")
                continue
            pending_missing.append((index, scene, query))
            print(f"WARN: scene {index} has no fresh image yet; will retry with an exact-subject crop after all scene searches.")
            continue
        try:
            filename = download_image(item, index)
            scene["image"] = f"assets/{filename}"
            cached_subject = {"image": scene["image"], "filename": filename, "item": item}
            asset_cache[cache_key] = cached_subject
            subject_key = " ".join(str(scene.get("visual_anchor") or scene.get("visual_subject") or "").casefold().split())
            if subject_key:
                subject_cache[subject_key] = cached_subject
            if item.get("page_url"):
                used_source_urls.add(item["page_url"])
            if item.get("title"):
                used_source_titles.add(item["title"])
            if scene.get("type") == "hook":
                hook_asset = scene["image"]
                hook_image_url = item["url"]
            attributions.append({
                "scene": index, "query": query, "visual_subject": scene.get("visual_subject", ""),
                "image_url": item["url"],
                "visual_anchor": anchor, "relevance_score": item["score"], "provider": item["provider"],
                "file": filename, "title": item["title"], "source": item["page_url"],
                "license": item["license"], "license_url": item["license_url"],
                "artist": item["artist"], "credit": item["credit"],
                "image_quality": item.get("quality", {}),
            })
            assigned += 1
            print(f"Image {index}: {item['title']} ({item['license']}; match {item['score']})")
        except (requests.RequestException, ValueError, KeyError) as exc:
            print(f"ERROR: image download failed for scene {index}: {exc}")
        time.sleep(1.0)

    # Resolve scenes that had no fresh image only after all searches have run.
    # This lets an early hook reuse a verified same-subject item image, and vice versa.
    for index, scene, query in pending_missing:
        subject_key = " ".join(str(scene.get("visual_anchor") or scene.get("visual_subject") or "").casefold().split())
        fallback = subject_cache.get(subject_key)
        if scene.get("type") in {"hook", "item"} and fallback:
            filename = create_visual_variant(fallback["filename"], index)
            scene["image"] = f"assets/{filename}"
            attributions.append({
                "scene": index, "query": query, "reused": True,
                "visual_subject": scene.get("visual_subject", ""),
                "visual_anchor": scene.get("visual_anchor", ""),
                "file": filename, "image_url": fallback["item"]["url"],
                "source": fallback["item"]["page_url"],
                "title": fallback["item"]["title"], "license": fallback["item"]["license"],
                "artist": fallback["item"]["artist"], "provider": fallback["item"]["provider"],
                "note": "Distinct reframed crop of an already verified licensed image for the exact same subject; used only after new-image search failed.",
            })
            if scene.get("type") == "hook":
                hook_asset = scene["image"]
                hook_image_url = fallback["item"]["url"]
            assigned += 1
            print(f"WARN: scene {index} uses a distinct crop of the verified same-subject image after all fresh-image searches failed.")
        else:
            print(f"ERROR: no distinct strongly matched licensed image for scene {index}: {query}")

    for index, scene in pending_hook_reuse:
        if hook_asset:
            scene["image"] = hook_asset
            assigned += 1
            attributions.append({
                "scene": index, "reused": True, "file": hook_asset, "image_url": hook_image_url,
                "visual_subject": scene.get("visual_subject", ""),
                "note": "Reuses the matching opening hero image for a clean loop.",
            })
        else:
            print(f"ERROR: no hook visual available to reuse for scene {index}.")

    validate_reused_visual_count(attributions, maximum=1)

    # Every item searches for its own licensed photo (the hook may loop at the end).
    # Prefer different source files; a reframed crop is only a last resort when the
    # catalog has no second exact-subject photograph.
    previous_layout = None
    for scene_index, scene in enumerate(scenes, start=1):
        if scene.get("type") == "item":
            scene["visualLayout"] = choose_visual_layout(scene, scene_index, previous_layout)
            previous_layout = scene["visualLayout"]
            print(f"Scene layout: {scene.get('title', 'item')} -> {scene['visualLayout']}")
    visual_files = [str(scene.get("image") or "") for scene in scenes if scene.get("image")]
    if len(visual_files) != len(set(visual_files)):
        print("WARN: at least one scene reuses an image file; inspect visual_assets.json for crop/source notes.")
    # Fresh source images are preferred. A distinct crop of the exact same
    # subject is allowed only as the last resort and is documented in credits.
    SHORT.write_text(json.dumps(short, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (RESEARCH / "visual_assets.json").write_text(json.dumps(attributions, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    # Include creator, source page and license in the actual YouTube description.
    credit_lines = [
        f"- {asset.get('title', 'Untitled image')} — {asset.get('artist', 'Unknown creator')} — "
        f"{asset.get('license', 'License not stated')} — {asset.get('source', '')}"
        for asset in attributions
    ]
    description_path = RESEARCH / "description.txt"
    if description_path.exists() and credit_lines:
        description = description_path.read_text(encoding="utf-8").rstrip()
        if "Visual credits (reuse licenses):" not in description:
            description += "\n\nVisual credits (reuse licenses):\n" + "\n".join(credit_lines) + "\n"
            description_path.write_text(description, encoding="utf-8")
    review_path = RESEARCH / "review.md"
    if review_path.exists() and credit_lines:
        review = review_path.read_text(encoding="utf-8").rstrip()
        if "## Visual credits" not in review:
            review += "\n\n## Visual credits\n\n" + "\n".join(credit_lines) + "\n"
            review_path.write_text(review, encoding="utf-8")
    required_visuals = sum(
        1 for scene in scenes
        if scene.get("type") != "end" or scene.get("reuse_hook_visual") or scene.get("image_query")
    )
    print(f"Visual assets ready: {assigned}/{required_visuals} required scenes have licensed photos.")
    if assigned != required_visuals:
        raise SystemExit(
            f"Refusing to render a short with blank or unrelated required scenes: "
            f"{assigned}/{required_visuals} scenes have verified visual assets."
        )
    patch_renderer()


if __name__ == "__main__":
    try:
        main()
    except (OSError, json.JSONDecodeError, requests.RequestException) as exc:
        print(f"VISUAL ASSET ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
