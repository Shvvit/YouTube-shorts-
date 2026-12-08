# Frankenstein Shorts Engine — architecture v1

A clean-room integration layer built alongside the existing Shorts generator.
Production is not replaced until tests, deterministic browser renders and a
real dry-run comparison pass.

## Design principle

- **Idea to 3D (MIT):** deterministic timeline evaluation, actor actions, prop
  attachment, motivated camera shots, contact-sheet and cinematography QA.
  Port useful semantics into existing Three.js + Playwright; no Puppeteer.
- **Shortube (MIT):** topic deduplication, bounded retries, resumable stages,
  narration timing and analytics patterns. Keep Groq-only; no paid fallback.
- **Claude Animated Shorts (MIT):** visual bible, shot planning, consistent
  characters, lighting/depth and frame review. Do not copy protected works.
- **Shvvit renderer:** preserve Roblox-like avatars, Three.js, Playwright,
  Chromium, FFmpeg and 1080x1920 / 30 FPS.
- **Existing scene director:** retain physical plausibility checks and expand
  with typed scene data and rendered-frame QA.

## Modules

| Module | Responsibility | Status |
|---|---|---|
| `contracts.py` | Versioned scene contract + legacy adapter + hard reference/time checks | v1 prototype |
| `director.py` | Pure timeline evaluation, actor transforms, action states, prop snapshots | v1 prototype |
| `story/` | Topic scoring, causality, hook/payoff and continuity | planned |
| `world/` | Environment graph, prop scale/placement, room/road/door constraints | planned |
| `camera.py` | Deterministic 9:16 framing, safe-area checks, subject visibility and camera-path obstruction checks | v1 prototype |
| `render/` | Existing Three.js renderer, Playwright capture and FFmpeg output | reuse, then adapt |
| `qa/` | Static contract checks, browser console, contact sheets and video validation | planned |
| `orchestration/` | Checkpoints, retries, resumability and stage reports | planned |

## Quality gates

1. No paid APIs, rendering services or hidden account dependencies.
2. Keep Groq secrets private; no automatic prototype uploads.
3. Validate references, timing and physical plausibility before rendering.
4. Animation state must be a deterministic function of absolute timeline time.
5. Test door, clock, car and two interacting characters; inspect contact sheet
   and actual MP4 before promoting components.
6. Keep new code/assets on `frankenstein/engine-v1`; never merge without approval.
7. Record licenses for every reused source file and bundled asset.
8. No promise of zero defects: require reproducible tests and strict failure.

## Legacy adapter

`ScenePlan.from_mapping` accepts existing scene keys (`location`, `visual`,
`action`, `text`, `characters`, `props`) and normalizes them without
mutating the source dictionary.

## Director API

`DirectorTimeline(scene, paths).evaluate(t)` returns an immutable snapshot.
Actors have world position, yaw in radians and active action label. Paths are
strictly increasing absolute-time keyframes. Position is linearly interpolated;
yaw follows the shortest angular route. Missing paths are stationary. The
director has no playback clock, random state, renderer dependency or external
package. Action intervals are start-inclusive/end-exclusive. Overlapping
actions for one actor fail at evaluation time instead of silently choosing one.


## Camera API

`plan_camera(subjects, shot, config, obstacles)` computes a deterministic
frontal camera pose for a group of subjects. It fits subject bounds into a
vertical 9:16 frame with configurable safe areas and shot scale (close,
medium, wide), then checks the camera-to-target segment against axis-aligned
obstacles. It rejects impossible framing and blocked sight lines instead of
silently clipping subjects. This is a geometry prototype, not yet connected
to the Three.js renderer; side/orbiting camera paths and animated camera
transitions remain future work.
