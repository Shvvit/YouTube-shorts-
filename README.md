# YouTube Shorts generator

A free-first automated YouTube Shorts production pipeline.

## Pipeline

1. Groq generates and validates a short story and scene plan.
2. Edge TTS creates narration.
3. Three.js renders animated 3D scenes in Chromium through Playwright.
4. FFmpeg assembles the vertical video and audio.
5. The video validator checks the finished MP4.
6. A sampled-frame visual QA gate checks blur, frozen frames and exposure before preview/upload.
6. GitHub Actions stores a preview artifact when running in dry-run mode.

## Run safely

The `Generate and upload Short` GitHub Actions workflow defaults to dry-run mode. Keep `dry_run=true` and `confirm_upload=false` to generate a preview without publishing it.

## Required GitHub secrets

- `GROQ_TOPICS_KEY`
- `GROQ_SCRIPT_KEY`
- `GROQ_VISUALS_KEY`
- `GROQ_REVIEW_KEY`

YouTube OAuth secrets are only needed if you intentionally configure and confirm publishing.

## Local requirements

- Python 3.12
- FFmpeg
- Node.js/npm (for Three.js)
- Playwright Chromium

The production pipeline still uses the established Three.js renderer. Babylon.js remains an isolated benchmark candidate until it passes a real browser render comparison. Sampled-frame QA does not yet detect characters or judge story quality.

Install Python packages with `pip install -r requirements.txt`, install Three.js with `npm install three@0.170.0`, and install Chromium with `python -m playwright install chromium`.

## Free-use policy

The production workflow must not silently switch to paid model APIs or paid rendering services. Keep API keys in GitHub Secrets; never commit secrets, OAuth files, generated videos, or large model assets.
