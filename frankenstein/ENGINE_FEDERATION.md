# Frankenstein Engine Federation

## Goal

Use the strongest free, local-capable parts of several tools without forcing
all of them into every frame render. A shared scene contract is the source of
truth; specialist tools are adapters around it.

## Proposed division of work

| Tool | Responsibility | Integration boundary |
|---|---|---|
| Babylon.js | First alternative candidate for browser 3D scene rendering | Browser renderer adapter; must beat Three.js in the same benchmark |
| Three.js | Existing renderer and compatibility fallback | Kept intact until a replacement passes visual, speed and CI gates |
| Blender | Create/refine reusable models, materials, rigs and baked animation | Offline asset pipeline; export interoperable assets (prefer glTF/GLB) |
| Godot | Optional physics-heavy or complex animation simulation | Offline bake/export only when it offers a measurable advantage |
| Playwright | Launch and capture the browser renderer | Existing headless Chromium workflow |
| FFmpeg | Encode final vertical video and sample frames for QA | Existing local CLI pipeline |

These are complementary roles, not a proposal to run four renderers for every
frame. Blender and Godot should not become mandatory dependencies for routine
Shorts generation. Their outputs must be reusable by the browser renderer.

## Data flow

1. Existing Groq configuration proposes topic/script/visual intent.
2. The Frankenstein scene contract validates actors, props, actions, timing,
   identity, animation and camera.
3. Blender may author reusable assets; Godot may bake a specialist simulation.
4. Babylon.js renders the assembled scene in the browser. Three.js remains
   available until Babylon passes the benchmark.
5. Playwright captures deterministic frames; FFmpeg encodes 1080x1920, 30 FPS.
6. Video QA samples the real MP4 and blocks measurable defects.

No new paid APIs, cloud render services or secret keys are introduced.

## Benchmark before migration

The shared scene is stored in frankenstein/benchmark_scene.json. Each renderer
must reproduce the same character identities, prop positions, action beats,
camera shots, vertical composition and lighting intent. Compare visual fidelity
to the Roblox-like target, character consistency, causal interactions,
sharpness, shadows, depth, exact output resolution/FPS, render time, memory
use, repeatability and GitHub Actions stability.

A renderer is not a winner because its demo looks good. It must render this
same scene, produce a real MP4, pass frame QA, and be inspected visually.
The current production renderer is not changed by this registry or benchmark.

## Rollout order

1. Lock the shared benchmark scene and deterministic routing contract.
2. Build an isolated Babylon.js prototype using the existing browser capture
   environment; keep the Three.js path untouched.
3. Compare Babylon and Three using the same scene and camera requirements.
4. Add Blender asset authoring only after the browser scene contract is stable.
5. Add Godot physics/animation baking only for a concrete missing capability.
6. Promote one adapter at a time after tests and a dry-run visual comparison.

All code remains on frankenstein/engine-v1. No merge or production switch
occurs without explicit approval.