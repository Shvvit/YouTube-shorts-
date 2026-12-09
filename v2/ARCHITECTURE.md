# Rankings & Facts Shorts — v1

## Project rule
This is a clean implementation track. Do not import or depend on the previous custom video engine, render pipeline, scene system, or validation modules. Existing branches and `main` remain untouched.

## Channel format
- Rankings and top-N lists
- Comparisons with clear measurable differences
- Broad-interest, verifiable facts
- No random topic selection and no complex fictional story production

## Candidate components to evaluate (not yet integrated)
- TrendScope AI (MIT): Google Trends RSS + YouTube topic discovery; verify country coverage and YouTube access reliability before adoption.
- Remotion Shorts Skill (MIT skill): reusable vertical kinetic-text, stat, and top-N templates. Audit Remotion's separate license before use in automated production.
- OpenReels (MIT): research/script/TTS/captions/assembly orchestration ideas. Exclude paid image/video/music providers; evaluate only reusable free/local parts.
- ShortForge (AGPL-3.0): research provenance and Wikimedia Commons asset workflow are useful references; do not copy code unless we deliberately accept AGPL obligations.

## Non-negotiable constraints
- $0 recurring cost; no trial-only services and no paid API dependencies.
- Every factual claim must have a source URL and be checked before publication.
- Every visual asset must have documented reuse rights and attribution requirements.
- Never auto-publish without explicit approval.
- Keep topic discovery, script, assets, voice, render, and quality checks modular.
- Prefer proven upstream components; write only adapters and genuinely missing functionality.

## First implementation stages
1. Compare topic-discovery tools and identify a reliable way to find broad-interest YouTube outliers.
2. Select a single simple visual format for rankings/comparisons/facts.
3. Build one end-to-end sample using free, licensed assets and a free/local voice.
4. Measure factual accuracy, visual quality, render time, and total cost before scaling.

## Decision log
- Start from the repository's `main` baseline only to create an isolated branch; do not reuse its old pipeline code.
- Branch: `rankings-facts-v1`.
