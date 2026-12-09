# Shvvit Rankings & Facts — first working draft

This is an isolated implementation under v2. It does not import the previous custom pipeline or renderer.

## What runs
1. Reads Google Trends public RSS for US, UK and Canada (no API key).
2. Uses the existing Groq secret to choose a broad-interest topic and create a five-item ranking with source URLs.
3. Validates structure, countdown order, text lengths (six words max per list caption) and source HTTPS/domain allowlist.
4. Uses the MIT Remotion Shorts Skill template at a pinned commit to create review sheets, a cover and an MP4.
5. Saves the MP4 and research report as a GitHub Actions artifact.

## Run
Open Actions → Rankings & Facts — draft generator → Run workflow on branch rankings-facts-v1.

Required repository secret: GROQ_SCRIPT_KEY (falls back to GROQ_TOPICS_KEY).

Draft-only: never uploads or publishes. Inspect research/review.md and verify every claim before publishing.

## Cost and license
- Google Trends RSS: no API key or recurring fee.
- Groq: existing API secret; default model is the smaller GPT-OSS 20B. Use only the account's free quota; the code does not add a paid plan.
- Remotion Shorts Skill: MIT code, pinned upstream revision. Remotion has separate licensing terms; intended for an individual creator. Check current terms before commercial/team-scale use.
- No stock-video API, paid image API, or publishing service required.

## Limits
The source allowlist and schema checks do not prove a claim is true. Every output is labelled a draft requiring manual fact-checking. The first format is kinetic-text Top 5; voiceover and visual assets are later upgrades.
