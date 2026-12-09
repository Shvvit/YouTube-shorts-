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
| `story.py` | Hook/setup/escalation/twist/payoff validation, deterministic scoring and topic deduplication | v1 prototype |
| `interactions.py` | Causal actor/prop interaction graph and stable action schedule | v1 prototype |
| `characters.py` | Immutable visual identity bible and deterministic emotion tracks | v1 prototype |
| `animation.py` | Frame-rate-independent transform/gesture channels with overlap validation | v1 prototype |
| `camera_motion.py` | Motivated smooth camera paths and explicit shot cuts | v1 prototype |
| `visual_qa.py` | Frame metric checks for blur, exposure, framing, resolution and repeated frames | v1 prototype |\n| `video_qa.py` | Samples real MP4 frames with FFmpeg and measures sharpness, exposure, clipping and perceptual hashes | v1 prototype |
| `subject_qa.py` | Validates character framing, ray-tested visibility and visible hand-to-prop contact in sampled Three.js frames | v1 prototype |\n| `story_bridge.py` | Compiles validated story beats into a typed scene without inventing motion or assets | v1 prototype |\n| `composer.py` | Cross-validates scene, world, cast and animation/camera timelines as one bundle | v1 prototype |\n| `continuity.py` | Checks character identity, prop identity and explicit location transitions across scenes | v1 prototype |\n| `repair.py` | Applies only safe descriptive whitespace cleanup before strict contract validation | v1 prototype |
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


## Story API

`StoryPlan` contains a bounded cast, locations, props and chronological beats. The validator requires an immediate visual hook, setup, escalation, twist and payoff, with no long dead gaps or invalid references. `score_story` returns transparent heuristic sub-scores and `find_duplicate` compares normalized title/premise tokens against history. This is a quality filter, not a view-count or virality predictor.

## Interaction API

`compile_interactions` validates actor/target references, visible outcomes, timeline bounds, causal dependencies and actor overlap. It topologically sorts events with deterministic time/ID tie-breaking and emits a renderer-neutral actor action schedule. It does not animate models or alter the production renderer.

## Character and animation APIs

`CharacterSpec` stores a stable silhouette, palette, outfit and signature details; emotion timelines change expression state without changing the identity fingerprint. `AnimationTimeline` evaluates numeric channels at absolute time with linear, smooth or step interpolation and rejects conflicting tracks on the same actor/channel.

## Camera motion API

`CameraMotionTimeline` evaluates smooth 3D camera position and look-target keyframes inside motivated, non-overlapping shots. Gaps are explicit errors rather than silently filled. This remains a renderer-neutral path planner.

## Visual QA API

`inspect_frames` evaluates measured frame metadata for expected resolution, sharpness, exposure, clipping, subject visibility/coverage, repeated frames and near-duplicates. It returns structured findings. It does not decode video or calculate sharpness/hash itself; a future renderer adapter must supply those measurements.

## Camera API

`plan_camera(subjects, shot, config, obstacles)` computes a deterministic
frontal camera pose for a group of subjects. It fits subject bounds into a
vertical 9:16 frame with configurable safe areas and shot scale (close,
medium, wide), then checks the camera-to-target segment against axis-aligned
obstacles. It rejects impossible framing and blocked sight lines instead of
silently clipping subjects. This is a geometry prototype, not yet connected
to the Three.js renderer; side/orbiting camera paths and animated camera
transitions remain future work.


## Story bridge and scene composition

`story_to_scene(plan)` converts validated story beats to one `ScenePlan`, retaining
beat start/end times, actor IDs, prop references and shot focus. It intentionally
uses static shot declarations and does not fabricate character transforms,
animation curves, 3D assets or camera coordinates.

`compose_scene(...)` creates a `SceneBundle` only after the scene contract,
world geometry, exact cast/placement match, character identity fingerprints,
emotion timeline durations, animation actor references and optional camera
coverage all agree. It is a hard pre-render gate, not a renderer integration.

## Continuity and conservative repair

`validate_continuity(frames)` ensures recurring characters keep the same
silhouette/palette/outfit/signature identity, recurring props keep their kind
and placement, and location changes are marked as transitions.
`normalize_scene(mapping)` trims only outer whitespace in approved descriptive
fields, reports each change, then reparses the strict scene contract. It never
changes IDs, timing, numeric values, references or story meaning.

These modules remain isolated prototypes. They do not call Groq, modify the
production generator, start workflows, or upload videos.

## Real MP4 frame QA adapter

`analyze_video(path, sample_count=8)` probes the actual MP4 with ffprobe,
extracts evenly spaced frames through FFmpeg, and measures Laplacian sharpness,
mean luminance, clipped-pixel fraction and a difference hash using Pillow.
The adapter passes those measurements into `inspect_frames` and checks source
resolution, blur, exposure, clipping and repeated/frozen frames.

Subject detection is deliberately marked unavailable: the current adapter does
not pretend that a frame contains a visible main character, and it does not
fabricate subject-coverage values. A future renderer-aware segmentation or

The production Three.js path now separately records per-second projected character
bounds and ray-tests head/torso points against the camera. `subject_qa.py`
rejects samples where no character is on-screen and not occluded at the tested
points. This is renderer geometry telemetry, not pixel segmentation or semantic
object recognition; it does not verify hand-to-prop contact.

Character expressions are inferred per actor from scene cues and can change at
reveal/payoff beats. Portable phone/book/key/ball props attach to the hand rig;
pickup and two-character handoff motions are evaluated from absolute scene time.
The QA manifest also checks the held prop's visibility and distance from the
expected palm anchor. This is a geometric contact check, not finger-level grasp
simulation or semantic verification that the correct story object was chosen.
object-mask source is required for reliable subject/framing QA. This adapter is
an opt-in prototype and is not yet called by the production upload pipeline.
