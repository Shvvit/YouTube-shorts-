# Shvvit Rankings & Facts — first working draft

This is an isolated implementation under v2. It does not import the previous custom pipeline or renderer.

## What runs
1. Reads Google Trends public RSS for US, UK and Canada as a weak topic signal (no API key).
2. Groq chooses only from a whitelist of data-backed topics. It writes the hook and outro, never the ranking facts.
3. The Python data adapter fetches the selected indicator from the official World Bank API, filters aggregate regions, and sorts country values numerically in code.
4. The pipeline builds the five ranking entries and per-country source URLs directly from the returned dataset.
5. The pinned MIT Remotion Shorts Skill creates review sheets, a cover and an MP4.
6. GitHub Actions saves the MP4, data report and source links as an artifact.

## Currently supported datasets
- Largest countries by surface area — World Bank indicator AG.SRF.TOTL.K2.
- Most populated countries — SP.POP.TOTL.
- Largest economies by GDP — NY.GDP.MKTP.CD.

The selected year is fixed across all countries in a ranking. If fewer than five valid country observations exist, the adapter tries the preceding year rather than mixing years country by country.

## Run
Open Actions → Rankings & Facts — draft generator → Run workflow on branch rankings-facts-v1.

Required repository secret: GROQ_SCRIPT_KEY (falls back to GROQ_TOPICS_KEY). If Groq is unavailable, the pipeline uses the safe surface-area dataset.

Draft-only: never uploads or publishes. Inspect research/review.md and research/description.txt before publishing.

## Cost and license
- Google Trends RSS: no API key or recurring fee.
- World Bank Indicators API: no API key; public data access. Cite the source links in every video description.
- Groq: existing API secret; default model is the smaller GPT-OSS 20B. Use only the account's free quota; the code does not add a paid plan.
- Remotion Shorts Skill: MIT code, pinned upstream revision. Remotion has separate licensing terms; intended for an individual creator. Check current terms before commercial/team-scale use.
- No stock-video API, paid image API, or publishing service required.

## Safety and quality gates
- The AI cannot provide ranking values or ordering.
- Aggregate regions and missing data are excluded before sorting.
- A ranking must have exactly five entries and a descending numeric order.
- Renderer warnings stop the MP4 render; no force-render bypass is used.
- Every output is a draft. Verify source links, methodology and year before publication.


## Visual and retention quality rules

- Editorial animal and invention scenes use multi-word visual anchors (for example, "wood frog" and "Antikythera mechanism"). Every word in a multi-word anchor must appear in the indexed image metadata; generic subject overlap is not enough.
- The visual pipeline rejects missing or weakly matched assets instead of rendering unrelated filler imagery.
- The renderer's single enhancement pass applies a subtle moving-photo treatment, an opening hook flash, animated comparison bars, and an impact cue before the number-one reveal.
- Ranking narration supports explicit `[PAUSE:500]` markers. The voiceover stage turns these markers into real 500 ms of silence for both Kokoro and Piper, rather than asking the TTS engine to interpret punctuation.


### Subject precision and reveal timing

- The frozen-frog story is anchored to *Rana sylvatica*; Australian wood frogs, tadpoles and larvae are excluded.
- Antikythera scenes must depict a reconstruction, replica or model of the complete mechanism, not only an unrelated ancient artifact or corroded fragment.
- Each factual item scene first searches for its own distinct licensed source image. If no fresh match exists, it may use a separately reframed crop of an already verified image for the exact same subject; the credit report records this fallback. Unrelated imagery is never substituted.
- Ranking narration's `[PAUSE:500]` marker inserts exactly 500 ms of digital silence in Kokoro and Piper paths; a unit test checks the sample count.


## Multilingual production

The documentary workflow currently builds separate English and Russian drafts for each pinned topic. English uses the Kokoro voice when available; Russian uses the local Piper `ru_RU-ruslan-medium` voice. Locale-specific scripts and narration are retained under `locales/<language-code>/`.

Localization is constrained: scene count and order remain fixed, visual anchors and source URLs are not translated, numeric tokens and exact pause markers must remain unchanged, and item captions are limited to five words. A caption that is too long gets one stricter translation retry; a second failure blocks the render. Scene durations are scaled to the translated narration, then the audio/video timing check still has to pass.

Machine translations are explicitly marked as requiring native-speaker review. They are drafts only; no workflow publishes to YouTube. New languages should be enabled only after a real voice model, pronunciation, caption fit, and complete rendered output have passed CI.
