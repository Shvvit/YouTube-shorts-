# Frankenstein Shorts Engine — architecture v1

This package is a clean-room integration layer built alongside the existing
Shorts generator. The current production path is not replaced until this engine
passes unit tests, deterministic browser renders, and a real dry-run comparison.

## Design principle

Borrow proven ideas, not whole applications:

- **Idea to 3D (MIT):** deterministic timeline evaluation, actor actions, prop
  attachment, motivated camera shots, contact-sheet and cinematography QA.
  Port the useful semantics into the existing Three.js + Playwright stack;
  do not add Puppeteer as a second browser driver.
- **Shortube (MIT):** topic deduplication, bounded retries, resumable stages,
  narration timing and analytics patterns. Keep Groq-only operation and the
  existing free quota; no paid fallback.
- **Claude Animated Shorts (MIT):** visual bible, shot planning, consistent
  characters, lighting/depth and frame-by-frame review principles. Do not copy
  protected scripts, videos, character designs or reference media.
- **Existing Shvvit renderer:** preserve Roblox-like avatars, Three.js,
  Playwright/Chromium, FFmpeg and the 1080x1920 / 30 FPS production target.
- **Existing scene director:** retain current high-confidence physical
  plausibility checks as one validation layer, then expand them with explicit
  typed scene data and rendered-frame QA.

## Modules planned

| Module | Responsibility | Status |
|---|---|---|
| `contracts.py` | Versioned scene contract + legacy adapter + hard reference/time checks | v1 prototype |
| `story/` | Topic scoring, story causality, hook/payoff and continuity | planned |
| `director/` | Deterministic actor timelines, action clips, turns and interactions | planned |
| `world/` | Environment graph, prop scale/placement, room/road/door constraints | planned |
| `camera/` | Motivated shots, subject framing, visibility and camera collision checks | planned |
| `render/` | Existing Three.js renderer, Playwright capture and FFmpeg output | reuse, then adapt |
| `qa/` | Static contract checks, browser console checks, contact sheets and video validation | planned |
| `orchestration/` | Checkpoints, retries, resumability and stage reports | planned |

## Safety and quality gates

1. No paid APIs, model credits, rendering services or hidden account dependencies.
2. Keep the existing Groq secrets; never print or copy secret values.
3. No automatic upload from prototype workflows.
4. Every scene must pass schema, reference, timing and physical-plausibility checks.
5. Every animation update must be a deterministic function of timeline time.
6. Render at least one test scene with a door, clock, car and two interacting
   characters; inspect both the contact sheet and actual MP4.
7. Keep all new code and assets on `frankenstein/engine-v1`; do not merge to
   the integration branch or `main` without explicit approval.
8. Record licenses for every reused source file and bundled asset.
9. No promise of zero defects: require reproducible tests, strict failure
   behavior, and a verified render before promoting any component.

## Current legacy adapter

`ScenePlan.from_mapping` accepts the current per-scene keys
(`location`, `visual`, `action`, `text`, `characters`, `props`) and
normalizes them into the new contract without mutating the source dictionary.
New scenes can declare actor-specific actions, timed props and camera shots.
