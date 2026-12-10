#!/usr/bin/env python3
"""Data-first rankings Short generator: Trends -> Groq topic choice -> World Bank facts -> Remotion JSON."""
from __future__ import annotations

import html
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests

from editorial_facts import EDITORIAL_TOPICS, build_editorial_output

ROOT = Path(__file__).resolve().parent
MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
WORLD_BANK = "https://api.worldbank.org/v2"
FALLBACK_TOPIC = "surface_area"

TOPICS = {
    "surface_area": {
        "category": "geography",
        "format": "top_five_ranking",
        "visual_profile": "geography_ranking",
        "title": "Largest countries by total area",
        "indicator": "AG.SRF.TOTL.K2",
        "year": "2024",
        "unit": "area",
        "hook_default": "These countries are unbelievably huge",
        "source_name": "World Bank API / FAO",
        "reason": "A universal geography ranking with directly comparable public data.",
    },
    "population": {
        "category": "geography",
        "format": "top_five_ranking",
        "visual_profile": "geography_ranking",
        "title": "Most populated countries",
        "indicator": "SP.POP.TOTL",
        "year": "2024",
        "unit": "population",
        "hook_default": "Billions live in just a few countries",
        "source_name": "World Bank API",
        "reason": "A broad-interest ranking based on official population estimates.",
    },
    "gdp": {
        "category": "business_economy",
        "format": "top_five_ranking",
        "visual_profile": "data_comparison",
        "title": "Largest economies by GDP",
        "indicator": "NY.GDP.MKTP.CD",
        "year": "2024",
        "unit": "gdp",
        "hook_default": "These economies dwarf the rest",
        "source_name": "World Bank API",
        "reason": "A broad-interest comparison using published GDP data.",
    },
    "nasa_apod": {
        "category": "science_space", "format": "surprising_fact", "visual_profile": "space_scale",
        "title": "A surprising view of the universe", "provider": "nasa_apod", "unit": "editorial",
        "hook_default": "NASA captured something extraordinary",
        "source_name": "NASA Astronomy Picture of the Day",
        "reason": "A daily astronomy feature with a NASA-published explanation and original source link.",
        "image_query": "NASA space telescope nebula galaxy deep space",
    },
    "earthquakes": {
        "category": "science_space",
        "format": "top_five_ranking",
        "visual_profile": "scientific_diagram",
        "title": "Strongest earthquakes recorded in the last 24 hours",
        "provider": "usgs",
        "unit": "magnitude",
        "hook_default": "The ground shook in these places today",
        "source_name": "USGS Earthquake Hazards Program",
        "reason": "A live science ranking computed from the USGS earthquake GeoJSON feed; magnitude and event links come directly from USGS.",
    },
    "animal_survival": {"category":"animals_nature","format":"animal_fact_story","visual_profile":"nature_explainer","title":"Animals with unbelievable survival abilities","provider":"editorial","unit":"editorial","hook_default":"Nature has some unbelievable survival tricks","source_name":"Curated zoology sources","reason":"Source-backed animal adaptations."},
    "forgotten_inventions": {"category":"history_technology","format":"historical_technology_story","visual_profile":"cinematic_history","title":"Inventions centuries ahead of their time","provider":"editorial","unit":"editorial","hook_default":"These inventions were ahead of their time","source_name":"Museum and research sources","reason":"Source-backed history of technology."},
    "counterintuitive_physics": {"category":"science_space","format":"physics_explainer","visual_profile":"scientific_diagram","title":"Physics that looks impossible","provider":"editorial","unit":"editorial","hook_default":"Physics is stranger than it looks","source_name":"University physics sources","reason":"Source-backed visual physics explainers."},
    "life_expectancy": {"category":"human_body","format":"top_five_ranking","visual_profile":"data_comparison","title":"Countries with the highest life expectancy","indicator":"SP.DYN.LE00.IN","year":"2023","unit":"years","hook_default":"Where do people live the longest?","source_name":"World Bank API","reason":"Comparable national life expectancy estimates.","image_query":"elderly people active healthy longevity"},
    "co2_per_capita": {"category":"environment","format":"top_five_ranking","visual_profile":"animated_chart","title":"Countries with the highest CO2 emissions per person","indicator":"EN.ATM.CO2E.PC","year":"2023","unit":"co2","hook_default":"Who emits the most carbon per person?","source_name":"World Bank API","reason":"Per-capita CO2 emissions from a comparable international dataset.","image_query":"industrial smokestacks city air pollution"},
    "internet_users": {"category":"technology_ai","format":"top_five_ranking","visual_profile":"data_comparison","title":"Countries where the most people use the internet","indicator":"IT.NET.USER.ZS","year":"2023","unit":"percent","hook_default":"Which countries are almost fully online?","source_name":"World Bank API","reason":"Share of the population using the internet.","image_query":"global internet network digital connectivity"},
    "renewable_energy": {"category":"environment","format":"top_five_ranking","visual_profile":"animated_chart","title":"Countries with the highest renewable share of total energy use","indicator":"EG.FEC.RNEW.ZS","year":"2023","unit":"percent","hook_default":"Where do renewables dominate total energy use?","source_name":"World Bank API","reason":"Renewables as a share of total final energy consumption.","image_query":"renewable energy biomass hydropower wind turbines solar panels"},
    "forest_area": {"category":"animals_nature","format":"top_five_ranking","visual_profile":"nature_explainer","title":"Countries with the largest forest share","indicator":"AG.LND.FRST.ZS","year":"2023","unit":"percent","hook_default":"Which countries are covered by forests?","source_name":"World Bank API","reason":"Forest area as a share of national land area.","image_query":"vast tropical rainforest aerial canopy"},
    "urban_population": {"category":"geography","format":"top_five_ranking","visual_profile":"animated_chart","title":"Countries with the highest urban population share","indicator":"SP.URB.TOTL.IN.ZS","year":"2023","unit":"percent","hook_default":"Where does almost everyone live in cities?","source_name":"World Bank API","reason":"Paused until five distinct, relevant licensed city visuals can be sourced.","image_query":"dense megacity skyline aerial","enabled":False},
    "population_density": {"category":"geography","format":"top_five_ranking","visual_profile":"geography_ranking","title":"Most densely populated countries","indicator":"EN.POP.DNST","year":"2023","unit":"density","hook_default":"Where are people packed closest together?","source_name":"World Bank API","reason":"Paused until reliable country-specific visuals can be sourced for the ranked microstates.","image_query":"extremely dense city aerial crowded buildings","enabled":False},
    "unemployment": {"category":"business_economy","format":"top_five_ranking","visual_profile":"animated_chart","title":"Countries with the highest unemployment rates","indicator":"SL.UEM.TOTL.ZS","year":"2023","unit":"percent","hook_default":"Where is finding a job hardest?","source_name":"World Bank API / ILO","reason":"Internationally comparable modelled unemployment rates.","image_query":"busy job center city workers"},
    "child_mortality": {"category":"human_body","format":"top_five_ranking","visual_profile":"data_comparison","title":"Countries with the highest under-five mortality rates","indicator":"SH.DYN.MORT","year":"2023","unit":"mortality","hook_default":"The global child survival gap is huge","source_name":"World Bank API / UN IGME","reason":"Temporarily paused: reliable country-specific visual evidence is not consistently available.","image_query":"public health pediatric care hospital","enabled":False},
    "electricity_access": {"category":"technology_ai","format":"top_five_ranking","visual_profile":"animated_chart","title":"Countries with the lowest access to electricity","indicator":"EG.ELC.ACCS.ZS","year":"2023","unit":"percent","hook_default":"Millions still live without electricity","source_name":"World Bank API","reason":"Share of population with access to electricity; lowest values ranked first.","image_query":"rural village electricity power lines at dusk","ascending": True},
    "air_pollution": {"category":"environment","format":"top_five_ranking","visual_profile":"scientific_diagram","title":"Countries with the highest fine-particle air pollution","indicator":"EN.ATM.PM25.MC.M3","year":"2023","unit":"pm25","hook_default":"Which countries breathe the dirtiest air?","source_name":"World Bank API","reason":"Population-weighted annual mean PM2.5 concentration.","image_query":"smog air pollution city skyline haze"},
    "exports": {"category":"business_economy","format":"top_five_ranking","visual_profile":"data_comparison","title":"World's largest exporters of goods and services","indicator":"NE.EXP.GNFS.CD","year":"2023","unit":"usd","hook_default":"These countries sell the most to the world","source_name":"World Bank API","reason":"Exports of goods and services in current US dollars.","image_query":"container port cargo ships global trade aerial"},
}

TOPIC_POPULARITY_WEIGHTS = {
    # Recent public Shorts samples favor science/physics, engineering and animals.
    # These are weak editorial priors, not promises of reach; all other topics remain eligible.
    "counterintuitive_physics": 3,
    "animal_survival": 3,
    "nasa_apod": 2,
    "earthquakes": 2,
    "forgotten_inventions": 2,
}
TOPIC_TREND_TERMS = {
    "counterintuitive_physics": ("physics", "science experiment", "weird science", "fluid", "gravity", "heat"),
    "animal_survival": ("animal", "animals", "wildlife", "pets", "nature", "frog", "shark", "octopus"),
    "forgotten_inventions": ("engineering", "invention", "inventions", "technology", "machine", "computer", "ancient history", "airplane", "aircraft", "aviation", "jet"),
    "nasa_apod": ("space", "nasa", "astronomy", "moon", "mars", "planet", "galaxy", "telescope"),
    "earthquakes": ("earthquake", "earthquakes", "quake", "seismic", "volcano"),
    "forest_area": ("forest", "forests", "rainforest", "wildlife", "nature", "climate"),
    "renewable_energy": ("renewable", "solar", "wind energy", "hydropower", "clean energy"),
    "internet_users": ("internet", "technology", "online", "digital"),
    "life_expectancy": ("health", "longevity", "life expectancy"),
    "air_pollution": ("pollution", "air quality", "smog"),
}

def fetch_trends(geo: str, limit: int = 12) -> list[str]:
    url = f"https://trends.google.com/trending/rss?geo={urllib.parse.quote(geo)}"
    req = urllib.request.Request(url, headers={"User-Agent": "RankingsFactsBot/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=10) as response:
            root = ET.fromstring(response.read(1_500_000))
        found = []
        for item in root.findall(".//item"):
            title = html.unescape(item.findtext("title", default="").strip())
            if title and title not in found:
                found.append(title)
            if len(found) >= limit:
                break
        return found
    except (OSError, ET.ParseError, urllib.error.URLError, TimeoutError):
        return []

def collect_topic_candidates() -> dict:
    trends = []
    for geo in ("US", "GB", "CA"):
        for term in fetch_trends(geo):
            if term.casefold() not in {x.casefold() for x in trends}:
                trends.append(term)
    return {
        "trends": trends[:24],
        "available_topics": {key: value["title"] for key, value in TOPICS.items() if value.get("enabled", True)},
        "trend_feed_available": bool(trends),
    }

def topic_trend_score(topic_id: str, trend_candidates: list[str] | None = None) -> int:
    """Count explicit topic-keyword matches in the current Google Trends RSS sample."""
    terms = TOPIC_TREND_TERMS.get(topic_id, ())
    trends = [str(value).casefold() for value in (trend_candidates or [])]
    return sum(1 for term in terms if any(term in trend for trend in trends))


def select_topic_for_run(
    run_number: int | None,
    run_attempt: int = 1,
    trend_candidates: list[str] | None = None,
) -> str:
    """Use explicit live trend matches first, then a popularity-weighted rotation."""
    topic_ids = [key for key, value in TOPICS.items() if value.get("enabled", True)]
    if not topic_ids:
        raise RuntimeError("No enabled topics are configured.")
    if run_number is None or run_number < 1:
        return FALLBACK_TOPIC
    attempt = max(1, int(run_attempt))

    scores = {topic_id: topic_trend_score(topic_id, trend_candidates) for topic_id in topic_ids}
    best_score = max(scores.values(), default=0)
    if best_score > 0:
        matched = [topic_id for topic_id in topic_ids if scores[topic_id] == best_score]
        max_weight = max(TOPIC_POPULARITY_WEIGHTS.get(topic_id, 1) for topic_id in matched)
        cycle = [topic_id for level in range(max_weight, 0, -1) for topic_id in matched
                 if TOPIC_POPULARITY_WEIGHTS.get(topic_id, 1) >= level]
        return cycle[(int(run_number) + attempt - 2) % len(cycle)]

    # Keep every enabled subject in rotation, but sample-supported niches appear more often.
    max_weight = max(TOPIC_POPULARITY_WEIGHTS.get(topic_id, 1) for topic_id in topic_ids)
    cycle = [topic_id for level in range(max_weight, 0, -1) for topic_id in topic_ids
             if TOPIC_POPULARITY_WEIGHTS.get(topic_id, 1) >= level]
    return cycle[(int(run_number) + attempt - 2) % len(cycle)]


def resolve_topic_for_run(
    run_number: int | None,
    run_attempt: int = 1,
    override: str = "",
    trend_candidates: list[str] | None = None,
) -> str:
    """Honor a validated one-run override before trend-aware weighted selection."""
    if override:
        if override not in TOPICS or not TOPICS[override].get("enabled", True):
            raise ValueError(f"Unknown or disabled topic override: {override}")
        return override
    return select_topic_for_run(run_number, run_attempt, trend_candidates)


def choose_topic(candidates: dict) -> tuple[str, str, str]:
    """Select a run-specific whitelisted topic; AI may write copy, not override selection."""
    topic_id = candidates.get("rotation_topic_id") or FALLBACK_TOPIC
    if topic_id not in TOPICS or not TOPICS[topic_id].get("enabled", True):
        topic_id = FALLBACK_TOPIC
    topic = TOPICS[topic_id]
    default_outro = "Which fact surprised you?"
    key = os.getenv("GROQ_SCRIPT_KEY") or os.getenv("GROQ_TOPICS_KEY")
    if not key:
        print(f"WARN: no Groq key; using rotated topic: {topic_id}.")
        return topic_id, topic["hook_default"], default_outro
    body = {
        "model": MODEL,
        "temperature": 0.35,
        "max_completion_tokens": 300,
        "response_format": {"type": "json_object"},
        "include_reasoning": False,
        "reasoning_effort": "low",
        "messages": [
            {
                "role": "system",
                "content": (
                    "Write a high-retention YouTube Shorts hook and outro for the exact supplied topic. "
                    "Do not change the topic, invent facts, values, rankings, countries or sources. "
                    "Avoid generic intros, school-report language and clickbait lies. Create an open loop. Return JSON only with hook and outro. Hook <=6 words; outro <=5 words. Outro should invite a comment, not ask a question whose answer was already shown."
                ),
            },
            {
                "role": "user",
                "content": json.dumps({
                    "topic_id": topic_id,
                    "topic_title": topic["title"],
                    "trend_candidates": candidates.get("trends", [])[:12],
                    "instruction": "Keep the copy accurate, intriguing and suitable for a YouTube Short.",
                }, ensure_ascii=False),
            },
        ],
    }
    try:
        response = requests.post(
            GROQ_URL,
            json=body,
            headers={"Authorization": f"Bearer {key}", "User-Agent": "OpenAI/Python Shvvit-Rankings/1.0"},
            timeout=(15, 60),
        )
        if response.status_code != 200:
            raise RuntimeError(f"Groq HTTP {response.status_code}: {response.text[:500]}")
        result = json.loads(response.json()["choices"][0]["message"]["content"])
        hook = str(result.get("hook") or topic["hook_default"]).strip()
        outro = str(result.get("outro") or default_outro).strip()
        if not 2 <= len(hook.split()) <= 6:
            hook = topic["hook_default"]
        if not 2 <= len(outro.split()) <= 5:
            outro = default_outro
        return topic_id, hook, outro
    except (requests.RequestException, ValueError, KeyError, IndexError, TypeError, RuntimeError) as exc:
        print(f"WARN: Groq copy generation unavailable ({exc}); keeping rotated topic {topic_id}.")
        return topic_id, topic["hook_default"], default_outro

def is_allowed_source(url: str) -> bool:
    parsed = urlparse(url.strip())
    return parsed.scheme == "https" and parsed.hostname == "api.worldbank.org"

def _get_world_bank_json(url: str):
    response = requests.get(
        url,
        headers={"User-Agent": "ShvvitRankingsBot/1.0", "Accept": "application/json"},
        timeout=(15, 60),
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, list) or len(payload) < 2 or not isinstance(payload[1], list):
        raise RuntimeError(f"Unexpected World Bank response from {url}")
    return payload

def country_name_map(countries: list[dict]) -> dict[str, str]:
    result = {}
    for country in countries:
        iso3 = country.get("id")
        region = country.get("region") or {}
        name = country.get("name")
        if iso3 and name and region.get("id") not in (None, "", "NA"):
            result[iso3] = name
    return result

def fetch_country_metadata() -> dict[str, str]:
    url = f"{WORLD_BANK}/country?format=json&per_page=400"
    _, countries = _get_world_bank_json(url)
    result = country_name_map(countries)
    if len(result) < 100:
        raise RuntimeError(f"World Bank country metadata unexpectedly small: {len(result)}")
    return result

def fetch_indicator_rows(indicator: str, year: str) -> list[dict]:
    url = f"{WORLD_BANK}/country/all/indicator/{indicator}?format=json&per_page=400&date={year}"
    _, rows = _get_world_bank_json(url)
    return rows

def rank_records(rows: list[dict], countries: dict[str, str], limit: int = 5, ascending: bool = False) -> list[dict]:
    values = []
    for row in rows:
        code = str(row.get("countryiso3code") or "")
        value = row.get("value")
        if code not in countries or value is None:
            continue
        try:
            numeric = float(value)
        except (TypeError, ValueError):
            continue
        if numeric <= 0:
            continue
        values.append({
            "iso3": code,
            "country": countries[code],
            "value": numeric,
            "year": str(row.get("date") or ""),
        })
    values.sort(key=lambda item: ((item["value"] if ascending else -item["value"]), item["country"].casefold()))
    if len(values) < limit:
        raise RuntimeError(f"Only {len(values)} valid country records; need {limit}.")
    return values[:limit]

def fetch_earthquake_rows() -> list[dict]:
    """Fetch the official USGS all-day GeoJSON feed; no API key required."""
    url = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_day.geojson"
    response = requests.get(url, headers={"User-Agent": "ShvvitScienceShorts/1.0"}, timeout=(15, 45))
    response.raise_for_status()
    payload = response.json()
    if payload.get("type") != "FeatureCollection" or not isinstance(payload.get("features"), list):
        raise RuntimeError("USGS returned an unexpected earthquake feed format.")
    return payload["features"]



def fetch_nasa_apod() -> dict:
    """Fetch a recent NASA APOD image post from the current official WordPress API."""
    url = "https://science.nasa.gov/wp-json/wp/v2/apod-basic"
    response = requests.get(url, params={"count": 10},
        headers={"User-Agent": "ShvvitScienceShorts/1.0", "Accept": "application/json"},
        timeout=(15, 45))
    response.raise_for_status()
    payload = response.json()
    items = payload if isinstance(payload, list) else [payload]
    for item in items:
        if not isinstance(item, dict) or item.get("media_type") != "image":
            continue
        title = html.unescape(str(item.get("title") or "")).strip()
        explanation = str(item.get("explanation") or "").strip()
        permalink = str(item.get("permalink") or item.get("url") or "").strip()
        image_url = str(item.get("hdurl") or item.get("image_url") or "").strip()
        if title and explanation and permalink.startswith("https://science.nasa.gov/") and image_url.startswith("https://"):
            return {"title": title, "explanation": explanation, "url": permalink,
                "image_url": image_url, "date": str(item.get("date") or ""),
                "copyright": str(item.get("copyright") or "").strip()}
    raise RuntimeError("NASA APOD returned no usable image posts; video/iframe posts are skipped.")


def apod_caption_excerpt(explanation: str, max_words: int = 20) -> str:
    """Keep only a short attributed source excerpt; never turn a long article into narration."""
    clean = html.unescape(re.sub(r"<[^>]+>", " ", str(explanation)))
    clean = re.sub(r"[ \t\r\n]+", " ", clean).strip()
    first_sentence = re.split(r"(?<=[.!?])\s+", clean, maxsplit=1)[0]
    words = first_sentence.split()
    if not words:
        raise ValueError("NASA APOD explanation is empty after cleanup.")
    return " ".join(words[:max_words]).rstrip(" ,;:")


def build_nasa_apod_output(item: dict, outro: str, trends: dict):
    """Build a short astronomy discovery with NASA's title, short excerpt and source link."""
    title = item["title"].strip()
    excerpt = apod_caption_excerpt(item["explanation"])
    date = item.get("date") or "latest NASA feature"
    hook = "Look what NASA captured today"
    visual_query = f"{title} space astronomy telescope"
    scenes = [
        {"type": "hook", "text": hook, "seconds": 3.0, "visual_subject": "NASA astronomy discovery",
         "image_query": visual_query, "highlight": ["NASA", "captured"]},
        {"type": "item", "rank": 1, "title": title, "text": excerpt, "seconds": 7.5,
         "visual_subject": title, "image_query": visual_query, "highlight": title.split()[:3]},
        {"type": "end", "text": outro, "seconds": 3.0, "visual_subject": "Deep space stars and galaxies",
         "reuse_hook_visual": True, "highlight": outro.split()[:2]},
    ]
    narration = f"{hook}. NASA's Astronomy Picture of the Day: {title}. {excerpt}. {outro.rstrip('.!?')}!"
    source = {"rank": 1, "claim": f"{title} ({date})",
        "source_name": "NASA Astronomy Picture of the Day", "url": item["url"], "date": date}
    research = {
        "topic": title, "category": "science_space", "format": "surprising_fact",
        "visual_profile": "space_scale", "reason": TOPICS["nasa_apod"]["reason"],
        "source_name": "NASA Astronomy Picture of the Day", "time_window": date,
        "sources": [source], "source_excerpt": excerpt, "image_url": item.get("image_url"),
        "image_credit": item.get("copyright") or "NASA APOD; see original post for image credit",
        "trend_basis": "Google Trends is a weak topic signal only; topic and source text come from NASA.",
        "trend_feed_available": trends["trend_feed_available"], "trend_candidates_used": trends["trends"][:12],
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "review_status": "DRAFT — verify NASA post, image credit and excerpt before publication",
    }
    short = {"theme": "volt", "category": "science_space", "format": "surprising_fact",
        "visualProfile": "space_scale", "font": "Poppins", "progress": True, "handle": "@Shvvit",
        "footer": "Source: NASA APOD", "highlightStyle": "box",
        "sfx": True, "scenes": scenes}
    return short, research, narration


def rank_earthquakes(features: list[dict], limit: int = 5) -> list[dict]:
    events = []
    seen = set()
    for feature in features:
        props = feature.get("properties") or {}
        place = str(props.get("place") or "").strip()
        url = str(props.get("url") or "").strip()
        try:
            magnitude = float(props.get("mag"))
            timestamp = int(props.get("time"))
        except (TypeError, ValueError):
            continue
        if not place or not url.startswith("https://earthquake.usgs.gov/") or magnitude < 0:
            continue
        event_id = str(feature.get("id") or url)
        if event_id in seen:
            continue
        seen.add(event_id)
        events.append({
            "place": place,
            "magnitude": magnitude,
            "time": timestamp,
            "url": url,
            "depth_km": (feature.get("geometry") or {}).get("coordinates", [None, None, None])[2],
        })
    events.sort(key=lambda item: (-item["magnitude"], -item["time"], item["place"].casefold()))
    if len(events) < limit:
        raise RuntimeError(f"USGS returned only {len(events)} usable earthquake records; need {limit}.")
    return events[:limit]


def build_earthquake_output(hook: str, outro: str, ranked: list[dict], trends: dict):
    """Build a verified, time-bounded science ranking without AI-generated measurements."""
    top = ranked[0]
    hook_text = f"These were the strongest earthquakes in the last 24 hours"
    scenes = [{
        "type": "hook", "text": hook_text, "seconds": 3.2,
        "visual_subject": "Earthquake science and seismic activity",
        "image_query": "earthquake seismic waves seismograph scientific visualization",
        "highlight": ["strongest", "earthquakes"],
    }]
    narration = [hook_text + "."]
    sources = []
    leader = top["magnitude"]
    for rank, event in zip(range(5, 0, -1), reversed(ranked)):
        magnitude = event["magnitude"]
        scenes.append({
            "type": "item", "rank": rank, "title": event["place"],
            "text": f"Magnitude {magnitude:.1f}", "seconds": 4.8 if rank > 1 else 5.2,
            "visual_subject": f"Earthquake event: {event['place']}",
            "image_query": "seismograph earthquake seismic waves tectonic fault",
            "highlight": event["place"],
            "comparison": {
                "label": "MAGNITUDE VS TOP EVENT",
                "valueLabel": f"{magnitude:.1f}",
                "ratio": round(max(0.0, min(1.0, magnitude / leader)), 4),
            },
        })
        narration.append({
            5: f"At number five, {event['place']}, magnitude {magnitude:.1f}.",
            4: f"Next, {event['place']}, magnitude {magnitude:.1f}.",
            3: f"Third, {event['place']}, magnitude {magnitude:.1f}.",
            2: f"Second, {event['place']}, magnitude {magnitude:.1f}.",
            1: f"The strongest in this feed: {event['place']}, magnitude {magnitude:.1f}.",
        }[rank])
    for rank, event in enumerate(ranked, start=1):
        sources.append({
            "rank": rank,
            "claim": f"{event['place']}: magnitude {event['magnitude']:.1f}",
            "source_name": "USGS Earthquake Hazards Program",
            "url": event["url"],
            "timestamp_ms": event["time"],
        })
    scenes.append({
        "type": "end", "text": outro, "seconds": 3.0,
        "visual_subject": "Earthquake science and seismic activity",
        "reuse_hook_visual": True,
        "highlight": outro.split()[:2],
    })
    narration.append(outro.rstrip(".!?") + "!")
    short = {
        "theme": "volt", "category": "science_space",
        "format": "top_five_ranking", "visualProfile": "scientific_diagram",
        "font": "Poppins", "progress": True, "handle": "@Shvvit",
        "footer": "Data: USGS Earthquake Hazards Program · past 24 hours",
        "highlightStyle": "box", "sfx": True, "scenes": scenes,
    }
    research = {
        "topic": "Strongest earthquakes recorded in the last 24 hours",
        "category": "science_space", "format": "top_five_ranking",
        "visual_profile": "scientific_diagram",
        "reason": TOPICS["earthquakes"]["reason"],
        "source_name": "USGS Earthquake Hazards Program",
        "time_window": "past 24 hours", "sources": sources,
        "trend_basis": "Google Trends is a weak topic signal only; all magnitudes and event links come from USGS.",
        "trend_feed_available": trends["trend_feed_available"],
        "trend_candidates_used": trends["trends"][:12],
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "review_status": "DRAFT — verify live event list and time window before publication",
    }
    return short, research, " ".join(narration)


def format_value(value: float, unit: str) -> str:
    if unit == "area":
        return f"{value / 1_000_000:.4g} million km²"
    if unit == "population":
        if value >= 1_000_000_000:
            return f"{value / 1_000_000_000:.3g} billion people"
        return f"{value / 1_000_000:.3g} million people"
    if unit in ("gdp", "usd"):
        if value >= 1_000_000_000_000: return "USD " + f"{value / 1_000_000_000_000:.3g} trillion"
        return "USD " + f"{value / 1_000_000_000:.3g} billion"
    if unit == "years": return f"{value:.1f} years"
    if unit == "percent": return f"{value:.1f}%"
    if unit == "co2": return f"{value:.2f} tonnes CO2 per person"
    if unit == "density": return f"{value:,.1f} people per km²"
    if unit == "mortality": return f"{value:.1f} deaths per 1,000 births"
    if unit == "pm25": return f"{value:.1f} µg/m³"
    raise ValueError(f"Unknown value unit: {unit}")

def spoken_value(value: float, unit: str) -> str:
    """Compact, TTS-friendly value wording; avoid symbols and long decimal strings."""
    if unit == "area":
        return f"{value / 1_000_000:.3g} million square kilometers"
    if unit == "population":
        if value >= 1_000_000_000:
            return f"{value / 1_000_000_000:.3g} billion people"
        return f"{value / 1_000_000:.3g} million people"
    if unit in ("gdp", "usd"):
        if value >= 1_000_000_000_000: return f"{value / 1_000_000_000_000:.3g} trillion dollars"
        return f"{value / 1_000_000_000:.3g} billion dollars"
    if unit == "years": return f"{value:.1f} years"
    if unit == "percent": return f"{value:.1f} percent"
    if unit == "co2": return f"{value:.2f} tonnes of carbon dioxide per person"
    if unit == "density": return f"{value:.1f} people per square kilometer"
    if unit == "mortality": return f"{value:.1f} deaths per one thousand births"
    if unit == "pm25": return f"{value:.1f} micrograms per cubic meter"
    raise ValueError(f"Unknown value unit: {unit}")


def build_output(topic_id: str, hook: str, outro: str, ranked: list[dict], year: str, trends: dict):
    topic = TOPICS[topic_id]
    top = ranked[0]
    second = ranked[1]
    third = ranked[2]

    # Derive the opening claim from the same verified data used for the ranking.
    # This avoids generic AI hooks and guarantees that the curiosity gap is factual.
    hook_text = hook
    if topic["unit"] == "gdp" and top["value"] > second["value"] + third["value"]:
        hook_text = "America beats the next two combined" if top["country"] == "United States" else f"{top['country']} beats the next two combined"
    elif topic["unit"] == "area" and second["value"] > 0:
        difference = round((top["value"] / second["value"] - 1) * 100)
        hook_text = f"{top['country']} is {difference}% bigger than {second['country']}"
    elif topic["unit"] == "population":
        amount = spoken_value(top["value"], "population")
        hook_text = f"{top['country']} has over {amount}"

    hook_visuals = {
        "surface_area": {
            "Russia": "Siberia wilderness aerial",
            "Russian Federation": "Siberia wilderness aerial",
            "Canada": "Canadian Rockies lakes",
            "China": "Tibet plateau aerial",
            "United States": "Alaska wilderness aerial",
            "Brazil": "Amazon rainforest aerial",
        }.get(top["country"], "wilderness aerial landscape"),
        "population": {
            "India": "Mumbai skyline",
            "China": "Shanghai skyline",
            "United States": "New York City skyline",
            "Indonesia": "Jakarta skyline",
            "Pakistan": "Karachi skyline",
        }.get(top["country"], "megacity skyline aerial"),
        "gdp": "New York Wall Street skyline",
        "life_expectancy": {
            "Monaco": "Monaco Monte Carlo harbor coastline aerial",
            "San Marino": "San Marino historic old town Mount Titano",
            "Hong Kong SAR, China": "Hong Kong Victoria Harbour skyline",
            "Liechtenstein": "Vaduz Liechtenstein castle alpine town",
            "Switzerland": "Swiss Alps mountain village Switzerland",
        }.get(top["country"], f"{top['country']} scenic landscape"),
        "population_density": {
            "Gibraltar": "Gibraltar town Rock of Gibraltar aerial",
            "Hong Kong SAR, China": "Hong Kong high rise apartment towers aerial",
            "Singapore": "Singapore Marina Bay skyline aerial",
            "Monaco": "Monaco Monte Carlo densely built coastline aerial",
            "Macao SAR, China": "Macau Cotai skyline high rise towers aerial",
        }.get(top["country"], "dense city skyline aerial"),
    }
    hook_anchors = {
        "surface_area": {
            "Russia": "Siberia", "Russian Federation": "Siberia", "Canada": "Rockies",
            "China": "Tibet", "United States": "Alaska", "Brazil": "Amazon",
        },
        "population": {
            "India": "Mumbai", "China": "Shanghai", "United States": "New York",
            "Indonesia": "Jakarta", "Pakistan": "Karachi",
        },
        "gdp": {"United States": "New York"},
        "life_expectancy": {
            "Monaco": "Monaco", "San Marino": "San Marino",
            "Hong Kong SAR, China": "Hong Kong", "Liechtenstein": "Vaduz",
            "Switzerland": "Switzerland",
        },
        "population_density": {
            "Gibraltar": "Gibraltar", "Hong Kong SAR, China": "Hong Kong",
            "Singapore": "Singapore", "Monaco": "Monaco",
            "Macao SAR, China": "Macau",
        },
    }
    hook_visual = hook_visuals.get(topic_id, topic.get("image_query", "science and data visualization"))
    hook_anchor = hook_anchors.get(topic_id, {}).get(top["country"], "")
    scenes = [{
        "type": "hook", "text": hook_text, "seconds": 3.2,
        "visual_subject": topic["title"],
        "visual_anchor": hook_anchor,
        "image_query": hook_visual,
        "highlight": hook_text.split()[-2:],
    }]
    sources = []
    narration = [hook_text.rstrip(".!?") + "."]
    leader_value = top["value"]
    ascending = bool(topic.get("ascending"))
    rank_words = {1: "first", 2: "second", 3: "third", 4: "fourth", 5: "fifth"}
    for record in reversed(ranked):
        better_count = sum(
            1 for other in ranked
            if (other["value"] < record["value"] if ascending else other["value"] > record["value"])
        )
        rank = better_count + 1
        tie_count = sum(1 for other in ranked if other["value"] == record["value"])
        value_text = format_value(record["value"], topic["unit"])
        country = record["country"]
        area_landmarks = {
            "Brazil": "Amazon rainforest aerial",
            "Canada": "Canadian Rockies lakes",
            "Russia": "Siberia wilderness aerial",
            "Russian Federation": "Siberia wilderness aerial",
            "China": "Tibet plateau mountains",
            "United States": "Alaska wilderness aerial",
        }
        population_cities = {
            "India": "Mumbai skyline crowded streets",
            "China": "Shanghai skyline aerial",
            "United States": "New York City skyline",
            "Indonesia": "Jakarta traffic skyline",
            "Pakistan": "Karachi skyline crowded streets",
        }
        gdp_cities = {
            "United States": "New York Wall Street skyline",
            "China": "Shanghai Pudong skyline",
            "Germany": "Frankfurt skyline",
            "Japan": "Tokyo skyline",
            "India": "Mumbai skyline",
            "United Kingdom": "London skyline financial district",
        }
        life_expectancy_places = {
            "Monaco": "Monaco Monte Carlo harbor coastline aerial",
            "San Marino": "San Marino historic old town Mount Titano",
            "Hong Kong SAR, China": "Hong Kong Victoria Harbour skyline",
            "Liechtenstein": "Vaduz Liechtenstein castle alpine town",
            "Switzerland": "Swiss Alps mountain village Switzerland",
        }
        life_expectancy_anchors = {
            "Monaco": "Monaco", "San Marino": "San Marino",
            "Hong Kong SAR, China": "Hong Kong", "Liechtenstein": "Vaduz",
            "Switzerland": "Switzerland",
        }
        density_places = {
            "Gibraltar": "Gibraltar town Rock of Gibraltar aerial",
            "Hong Kong SAR, China": "Hong Kong high rise apartment towers aerial",
            "Singapore": "Singapore Marina Bay skyline aerial",
            "Monaco": "Monaco Monte Carlo densely built coastline aerial",
            "Macao SAR, China": "Macau Cotai skyline high rise towers aerial",
        }
        density_anchors = {
            "Gibraltar": "Gibraltar", "Hong Kong SAR, China": "Hong Kong",
            "Singapore": "Singapore", "Monaco": "Monaco",
            "Macao SAR, China": "Macau",
        }
        exports_places = {
            "France": "Marseille France container port aerial",
            "United Kingdom": "Felixstowe United Kingdom container port",
            "Germany": "Hamburg Germany container port aerial",
            "United States": "Port of Los Angeles container terminal aerial",
            "China": "Shanghai China container port aerial",
        }
        exports_anchors = {
            "France": "Marseille", "United Kingdom": "Felixstowe",
            "Germany": "Hamburg", "United States": "Los Angeles",
            "China": "Shanghai",
        }
        area_anchors = {
            "Brazil": "Amazon", "Canada": "Rockies", "Russia": "Siberia",
            "Russian Federation": "Siberia", "China": "Tibet", "United States": "Alaska",
        }
        population_anchors = {
            "India": "Mumbai", "China": "Shanghai", "United States": "New York",
            "Indonesia": "Jakarta", "Pakistan": "Karachi",
        }
        gdp_anchors = {
            "United States": "New York", "China": "Shanghai", "Germany": "Frankfurt",
            "Japan": "Tokyo", "India": "Mumbai", "United Kingdom": "London",
        }
        if topic["unit"] == "area":
            detail = area_landmarks.get(country, "wilderness aerial landscape")
            visual_anchor = area_anchors.get(country, "")
        elif topic["unit"] == "population":
            detail = population_cities.get(country, "megacity skyline aerial")
            visual_anchor = population_anchors.get(country, "")
        elif topic["unit"] == "gdp":
            detail = gdp_cities.get(country, "financial city skyline")
            visual_anchor = gdp_anchors.get(country, "")
        elif topic_id == "life_expectancy":
            detail = life_expectancy_places.get(country, f"{country} scenic landscape")
            visual_anchor = life_expectancy_anchors.get(country, country)
        elif topic_id == "population_density":
            detail = density_places.get(country, f"{country} dense city skyline aerial")
            visual_anchor = density_anchors.get(country, country)
        elif topic_id == "exports":
            detail = exports_places.get(country, f"{country} major seaport container terminal")
            visual_anchor = exports_anchors.get(country, country)
        else:
            detail = topic.get("image_query", "science data visualization")
            visual_anchor = country if topic_id == "child_mortality" else ""
        visual_query = f"{country} {detail}"
        ratio_value = (leader_value / record["value"]) if topic.get("ascending") and record["value"] > 0 else (record["value"] / leader_value if leader_value > 0 else 0.0)
        ratio = max(0.0, min(1.0, ratio_value))
        scenes.append({
            "type": "item", "rank": rank, "title": country,
            "text": value_text, "seconds": 4.8 if rank > 1 else 5.7,
            "visual_subject": f"{country}: {topic['title']}",
            "visual_anchor": visual_anchor,
            "image_query": visual_query, "highlight": country,
            "comparison": {
                "label": "SHARE OF #1",
                "valueLabel": f"{round(ratio * 100)}%",
                "ratio": round(ratio, 4),
            },
        })
        value_spoken = spoken_value(record["value"], topic["unit"])
        if rank != 5:
            for repeated_unit in (" square kilometers", " people", " dollars", " years", " percent", " tonnes of carbon dioxide per person", " people per square kilometer", " deaths per one thousand births", " micrograms per cubic meter"):
                value_spoken = value_spoken.replace(repeated_unit, "")
        spoken_country = "the United States" if record["country"] == "United States" else record["country"]
        if tie_count > 1:
            narration_line = (
                f"{spoken_country} is tied for {rank_words[rank]} place, at {value_spoken}."
            )
        elif rank == 5:
            narration_line = f"At number five, {spoken_country}: {value_spoken}."
        elif rank == 1:
            narration_line = f"And the winner is... [PAUSE:500] {spoken_country}, at {value_spoken}."
        else:
            narration_line = f"{rank_words[rank].capitalize()} place goes to {spoken_country}, at {value_spoken}."
        narration.append(narration_line)
    if topic["unit"] == "gdp" and top["value"] > second["value"] + third["value"]:
        narration.append(f"That's more than {second['country']} and {third['country']} combined.")
    for rank, record in enumerate(ranked, start=1):
        url = f"{WORLD_BANK}/country/{record['iso3']}/indicator/{topic['indicator']}?format=json&date={year}"
        sources.append({
            "rank": rank,
            "claim": f"{record['country']}: {format_value(record['value'], topic['unit'])}",
            "source_name": topic["source_name"],
            "url": url,
            "iso3": record["iso3"],
            "year": year,
            "raw_value": record["value"],
        })
    scenes.append({
        "type": "end", "text": outro, "seconds": 3.0,
        "visual_subject": topic["title"],
        "reuse_hook_visual": True,
        "highlight": outro.split()[:2],
    })
    narration.append(outro.rstrip(".!?") + "!")
    short = {
        "theme": "volt",
        "category": topic["category"],
        "format": topic["format"],
        "visualProfile": topic["visual_profile"],
        "font": "Poppins",
        "progress": True,
        "handle": "@Shvvit",
        "footer": f"Data: World Bank, {year}",
        "highlightStyle": "box",
        "sfx": True,
        "scenes": scenes,
    }
    research = {
        "topic": topic["title"],
        "category": topic["category"],
        "format": topic["format"],
        "visual_profile": topic["visual_profile"],
        "reason": topic["reason"],
        "trend_basis": "Google Trends used only as a weak topic signal; ranking values are from the World Bank API.",
        "indicator": topic["indicator"],
        "year": year,
        "source_name": topic["source_name"],
        "sources": sources,
        "trend_feed_available": trends["trend_feed_available"],
        "trend_candidates_used": trends["trends"][:12],
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "review_status": "DRAFT — inspect sources and data year before publication",
    }
    return short, research, " ".join(narration)

def main():
    candidates = collect_topic_candidates()
    run_number = os.getenv("GITHUB_RUN_NUMBER")
    run_attempt = os.getenv("GITHUB_RUN_ATTEMPT", "1")
    override_file = ROOT / "next_topic.txt"
    topic_override = os.getenv("EDITORIAL_TOPIC_OVERRIDE", "").strip() or (override_file.read_text(encoding="utf-8").strip() if override_file.is_file() else "")
    selected = resolve_topic_for_run(
        int(run_number) if run_number and run_number.isdigit() else None,
        int(run_attempt) if run_attempt.isdigit() else 1,
        topic_override,
        candidates.get("trends", []),
    )
    candidates["rotation_topic_id"] = selected
    topic_id, hook, outro = choose_topic(candidates)
    print(f"Topic rotation: run={run_number or 'local'} attempt={run_attempt}; selected={topic_id}")
    topic = TOPICS[topic_id]
    if topic.get("provider") == "editorial":
        short, research, narration = build_editorial_output(topic_id, int(run_number or 1), outro, candidates)
        year = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    elif topic.get("provider") == "usgs":
        ranked = rank_earthquakes(fetch_earthquake_rows())
        year = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        short, research, narration = build_earthquake_output(hook, outro, ranked, candidates)
    elif topic.get("provider") == "nasa_apod":
        item = fetch_nasa_apod()
        year = item.get("date") or datetime.now(timezone.utc).strftime("%Y-%m-%d")
        short, research, narration = build_nasa_apod_output(item, outro, candidates)
    else:
        countries = fetch_country_metadata()
        year = topic["year"]
        rows = fetch_indicator_rows(topic["indicator"], year)
        try:
            ranked = rank_records(rows, countries, ascending=bool(topic.get("ascending")))
        except RuntimeError:
            year = str(int(year) - 1)
            rows = fetch_indicator_rows(topic["indicator"], year)
            ranked = rank_records(rows, countries, ascending=bool(topic.get("ascending")))
        short, research, narration = build_output(topic_id, hook, outro, ranked, year, candidates)

    selected_trend_score = topic_trend_score(topic_id, candidates.get("trends", []))
    research["topic_selection"] = {
        "method": "live_google_trends_match" if selected_trend_score else "popularity_weighted_rotation",
        "trend_match_score": selected_trend_score,
        "editorial_weight": TOPIC_POPULARITY_WEIGHTS.get(topic_id, 1),
        "trend_candidates": candidates.get("trends", [])[:12],
        "note": "Google Trends is a weak signal; popularity weights are based on recent public Shorts samples and do not predict views.",
    }

    out = ROOT / "out"
    review = ROOT / "research"
    out.mkdir(exist_ok=True)
    review.mkdir(exist_ok=True)
    (ROOT / "short.json").write_text(json.dumps(short, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (review / "narration.txt").write_text(narration + "\n", encoding="utf-8")
    (review / "research.json").write_text(json.dumps(research, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = [
        f"# Draft research: {research['topic']}",
        "",
        f"**Dataset:** {research.get('source_name', 'World Bank API')} · {research.get('indicator', 'live source feed')} · {research.get('time_window', year)}",
        f"**Selection reason:** {research['reason']}",
        "",
        "## Facts and source links",
        "",
    ]
    lines += [f"- #{s['rank']} — {s['claim']} — [{s['source_name']}]({s['url']})" for s in research["sources"]]
    lines += ["", "> Draft only. Verify each claim, source page, date and visual credit before publication."]
    (review / "review.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    description = [
        f"{research['topic']} ({year})", "",
        f"Data source: {research.get('source_name', 'World Bank API / World Development Indicators')}.", "", "Sources:",
    ] + [f"#{s['rank']} {s['claim']}: {s['url']}" for s in research["sources"]]
    description += ["", "#shorts #facts #ranking"]
    (review / "description.txt").write_text("\n".join(description) + "\n", encoding="utf-8")

    print(f"Draft created: {research['topic']} ({year})")
    print(f"Data source: {research['source_name']} / {research.get('indicator', research.get('time_window', 'source feed'))}")
    for source in research["sources"]:
        print(f"#{source['rank']}: {source['claim']}")
    print("Ranking is computed from source data, not generated by AI. Human review still required.")

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
