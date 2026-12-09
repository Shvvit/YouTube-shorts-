#!/usr/bin/env python3
"""Google Trends + Groq ranking draft generator. Standard library only; never uploads."""
from __future__ import annotations
import html, json, os, sys, urllib.error, urllib.parse, urllib.request
import requests
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent
MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
FALLBACK_TOPICS = [
    "largest countries by total area", "most visited countries in the world",
    "largest animals on Earth", "tallest mountains in the world",
    "most powerful natural phenomena", "most expensive everyday objects",
    "biggest companies by market value", "fastest production cars",
]
ALLOWED_DOMAINS = {
    "nasa.gov", "noaa.gov", "usgs.gov", "britannica.com", "worldbank.org",
    "data.worldbank.org", "un.org", "ourworldindata.org", "nationalgeographic.com",
    "who.int", "cdc.gov", "gov.uk", "science.org", "nature.com", "si.edu",
    "guinnessworldrecords.com", "gc.ca", "canada.ca", "wmo.int",
}

def fetch_trends(geo: str, limit: int = 12) -> list[str]:
    url = f"https://trends.google.com/trending/rss?geo={urllib.parse.quote(geo)}"
    req = urllib.request.Request(url, headers={"User-Agent": "RankingsFactsBot/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=12) as response:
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
    return {"trends": trends[:24], "evergreen_fallbacks": FALLBACK_TOPICS,
            "trend_feed_available": bool(trends)}

def is_allowed_source(url: str) -> bool:
    parsed = urlparse(url.strip())
    if parsed.scheme != "https" or not parsed.hostname:
        return False
    host = parsed.hostname.lower().removeprefix("www.")
    return any(host == d or host.endswith("." + d) for d in ALLOWED_DOMAINS)

def validate_payload(payload):
    if not isinstance(payload, dict) or not isinstance(payload.get("short"), dict) or not isinstance(payload.get("research"), dict):
        raise ValueError("AI response must contain short and research JSON objects")
    short, research = payload["short"], payload["research"]
    scenes = short.get("scenes")
    if not isinstance(scenes, list) or not 7 <= len(scenes) <= 9:
        raise ValueError("Short must have 7–9 scenes")
    if scenes[0].get("type") != "hook" or scenes[-1].get("type") != "end":
        raise ValueError("First scene must be hook and last scene must be end")
    items = [s for s in scenes if s.get("type") == "item"]
    if [int(s.get("rank", -1)) for s in items] != [5, 4, 3, 2, 1]:
        raise ValueError("Ranking must contain exactly five items, #5 through #1")
    for n, item in enumerate(items, 1):
        if not str(item.get("title", "")).strip() or len(str(item["title"])) > 68:
            raise ValueError(f"Item {n} needs a title of at most 68 characters")
        detail = str(item.get("text", "")).strip()
        if not detail or len(detail.split()) > 6 or len(detail) > 46:
            raise ValueError(f"Item {n} explanation must contain at most 6 short words (46 characters)")
    sources = research.get("sources")
    if not isinstance(sources, list) or len(sources) < 5:
        raise ValueError("Research must contain at least five sources")
    for source in sources:
        if not isinstance(source, dict) or not source.get("claim") or not source.get("url"):
            raise ValueError("Every source needs a claim and URL")
        if not is_allowed_source(str(source["url"])):
            raise ValueError(f"Unapproved or non-HTTPS source: {source.get('url')}")
    if not str(research.get("topic", "")).strip():
        raise ValueError("Research topic is missing")
    short.setdefault("theme", "volt")
    short.setdefault("font", "Poppins")
    short.setdefault("highlightStyle", "box")
    short.setdefault("progress", True)
    short.setdefault("sfx", True)
    short.setdefault("handle", "@Shvvit")
    short.setdefault("footer", "Sources listed in the video description")
    return short, research

def groq_generate(candidates):
    key = os.getenv("GROQ_SCRIPT_KEY") or os.getenv("GROQ_TOPICS_KEY")
    if not key:
        raise RuntimeError("Missing GROQ_SCRIPT_KEY (or GROQ_TOPICS_KEY) repository secret")
    context = {
        "trend_candidates": candidates["trends"],
        "evergreen_fallbacks": candidates["evergreen_fallbacks"],
        "trend_feed_available": candidates["trend_feed_available"],
        "audience": "broad English-speaking YouTube Shorts audience",
        "instruction": (
             "Choose ONE mainstream evergreen topic, preferably supported by trends; otherwise choose an evergreen fallback. Use trends only as signals for broad topic families, not as prompts to make a one-off news story. For example, a weather trend can inspire a ranking of extreme weather facts, not a local weather incident. "
            "Avoid gossip, tragedy, politics, medical advice, dangerous stunts and unverified claims. Create a factual "
            "Top 5 countdown. Return JSON only with keys short and research. short must have theme volt, font Poppins, "
            "progress true, handle @Shvvit, footer, and scenes: one hook (<=10 words), exactly five item scenes "
            "(rank 5,4,3,2,1; each title <=68 chars and text <=6 words (<=46 characters)), one end scene. research must contain "
            "topic, reason, trend_basis, and sources: five objects each with rank, claim, source_name, url. "
            "Use HTTPS URLs only from nasa.gov, noaa.gov, usgs.gov, britannica.com, worldbank.org, "
            "data.worldbank.org, un.org, ourworldindata.org, nationalgeographic.com, who.int, cdc.gov, "
            "gov.uk, science.org, nature.com, si.edu, guinnessworldrecords.com, gc.ca, canada.ca or wmo.int. Do not invent figures or citations."
        )
    }
    body = {
        "model": MODEL,
        "temperature": 0.3,
        "max_completion_tokens": 2200,
        "response_format": {"type": "json_object"},
        "include_reasoning": False,
        "reasoning_effort": "low",
        "messages": [
            {"role": "system", "content": "You are a cautious research editor. Never invent statistics, rankings or citations."},
            {"role": "user", "content": json.dumps(context, ensure_ascii=False)},
        ],
    }
    try:
        response = requests.post(
            GROQ_URL,
            json=body,
            headers={"Authorization": f"Bearer {key}", "User-Agent": "OpenAI/Python Shvvit-Rankings/1.0"},
            timeout=(15, 90),
        )
    except requests.RequestException as exc:
        raise RuntimeError(f"Groq network request failed: {exc}") from exc
    if response.status_code != 200:
        detail = response.text[:1200]
        if response.status_code == 403 and "1010" in detail:
            raise RuntimeError("Groq edge security returned HTTP 403 (Cloudflare 1010). This is a network/IP block, not a script-format error; the workflow cannot reach Groq from this runner.")
        raise RuntimeError(f"Groq HTTP {response.status_code}: {detail}")
    try:
        result = response.json()
        content = result["choices"][0]["message"]["content"]
        payload = json.loads(content)
    except (ValueError, KeyError, IndexError, TypeError) as exc:
        raise RuntimeError("Groq returned invalid or incomplete JSON") from exc
    return validate_payload(payload)

def main():
    candidates = collect_topic_candidates()
    short, research = groq_generate(candidates)
    out = ROOT / "out"
    review = ROOT / "research"
    out.mkdir(exist_ok=True)
    review.mkdir(exist_ok=True)
    (ROOT / "short.json").write_text(json.dumps(short, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    research.update({
        "trend_feed_available": candidates["trend_feed_available"],
        "trend_candidates_used": candidates["trends"][:12],
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "review_status": "DRAFT — verify every claim against its source before publication",
    })
    (review / "research.json").write_text(json.dumps(research, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    lines = [f"# Draft research: {research['topic']}", "", f"Why selected: {research.get('reason', 'Not provided')}", "",
             "## Sources to review manually", ""]
    lines += [f"- #{s.get('rank', '?')} — {s['claim']} — [{s.get('source_name', 'Source')}]({s['url']})" for s in research["sources"]]
    lines += ["", "> Draft only. Domain and schema checks do not prove factual accuracy. Verify every claim before publishing."]
    (review / "review.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Draft created: {research['topic']}; {len(short['scenes'])} scenes; {len(research['sources'])} sources.")
    print("Human fact-check required. No upload is performed.")

if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
