# Rankings & Facts Shorts — architecture

## Product direction
Create repeatable, broad-interest YouTube Shorts built around rankings, comparisons and surprising facts. Avoid random trivia, fictional story production and complex character animation.

## Current pipeline
1. Google Trends public RSS (US, GB, CA) supplies weak topic signals.
2. Groq chooses one topic ID from a strict whitelist and writes only the hook/outro.
3. World Bank Indicators API supplies the underlying numeric data.
4. Python filters aggregate regions, excludes missing values and sorts records numerically.
5. Python generates exactly five ranked scenes and item-level source URLs.
6. The MIT Remotion Shorts Skill renders the MP4, review sheet, cut sheet and cover.
7. GitHub Actions stores the draft and research as an artifact. No auto-upload or publishing.

## Supported data topics
- Largest countries by total area — AG.SRF.TOTL.K2.
- Most populated countries — SP.POP.TOTL.
- Largest economies by GDP — NY.GDP.MKTP.CD.

## Why AI does not write ranking facts
An earlier test exposed a serious failure mode: the model could return plausible values and source links but sort the ranking incorrectly or choose entries that did not belong in the top five. Ranking order and values are now derived deterministically from the source dataset. AI only chooses a supported dataset and writes non-factual copy.

## Open-source reuse
- Remotion Shorts Skill: MIT-licensed template, pinned to upstream commit 6a09634c4f81cd011568543fac5960083714bfee.
- Remotion: separate license terms apply; see upstream docs before team/commercial scale.
- Groq: existing API account, no new paid service configured.
- World Bank API: public, no API key.
- Google Trends RSS: public feed, no API key.

## Quality gates
- Unit tests cover ranking order, aggregate exclusion, formatting and scene generation.
- AI output cannot change the data order.
- Exactly five numeric observations are required.
- The renderer stops on text-fit warnings; no force-render bypass.
- Every run is draft-only and requires human source review.
- Main and all previous experimental branches remain untouched.

## Next upgrades after first stable render
1. Add a voiceover component from a free/open-source TTS workflow.
2. Add visual assets (flags/maps/charts) without paid stock APIs.
3. Add more structured datasets and topic categories.
4. Add performance feedback from YouTube analytics after the manual publishing workflow is approved.
