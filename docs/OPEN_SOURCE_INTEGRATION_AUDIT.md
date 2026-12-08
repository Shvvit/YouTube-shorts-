# Open-source integration audit — 2026-12-08

Branch: `integration/open-source-components`
Base: `7418344a974c4d8d7ca4ecc87dc8fad5c6c82ac6`
Policy: free-only, no paid API, no paid rendering, no subscription, no hidden credits. Do not modify `main`.

## Existing project: keep as the foundation

The current repository already has:
- a Three.js renderer in `engine.html`;
- a Python production pipeline in `shorts_pipeline.py` / `main.py`;
- Groq integration and task separation in `llm_client.py`;
- video validation in `video_quality.py`;
- tests for story, prompts, pipeline and output quality;
- GitHub Actions rendering with FFmpeg + Playwright/Chromium.

Decision: preserve the existing renderer and pipeline initially. Replace or adapt modules only after a measurable comparison. Keep output quality at 1080x1920, 30 FPS, H.264 CRF 18 and AAC 192k. Do not enable automatic publishing as part of this integration.

## Candidate assessment

### 1. mromidev/claude-animated-shorts — borrow visual production methods
- MIT license.
- Three.js inside Remotion; 2D characters in a 3D world.
- Valuable ideas: style bible based on reference-frame analysis, shot/camera choreography, consistent character design, lighting/depth/ink/post effects, contact sheets and frame-by-frame QA.
- Constraints: it is a skill/template rather than a drop-in autonomous service; requires Node/Remotion and a large public asset folder (~1.3 GB according to its README). Its particular cartoon look is not identical to our Roblox-like target.
- Decision: reuse design/QA principles and inspect reusable code paths; do not copy private reference media or scripts, and do not replace the current engine wholesale.

### 2. alimaandev/shortube — borrow orchestration patterns
- MIT license.
- Python pipeline with topic discovery, LLM script validation/retries, Edge TTS word timing, Remotion assembly, topic history, resumable stages and analytics.
- Groq supported, but README explicitly notes API usage may cost money; we will use only our existing free Groq quota and stop rather than silently fall back to paid providers.
- Its generic template/stock-media style does not solve our 3D character animation problem.
- Decision: inspect validation, retry/resume, topic deduplication and analytics patterns; do not import desktop GUI, auto-upload or replace our rendering engine.

### 3. DvaitAI-tech/anim-studio — useful scene-schema ideas, not a direct dependency
- MIT license.
- Blender + Python, YAML scene schema, named character positions, semantic actions, camera framing, shot-level rendering.
- Limitations: Blender 4.5+, external rigged character/motion/HDRI assets, two Python environments for voice components, and the sample is Hindi/Hinglish-oriented. README describes an early M2 state; lip-sync is not complete.
- Decision: borrow the declarative scene/action schema ideas only if they fit our current Three.js renderer. Avoid introducing Blender into the hosted workflow for now.

### 4. AgenticsWorld/VideoAgents — exclude from runtime
- GPL-3.0.
- Large multi-agent production studio; its README advertises about $3 per minute and lists multiple paid providers.
- Decision: do not integrate. Paid production costs violate our hard constraint; GPL-3.0 also requires additional license/compliance review for derivative distribution. At most, use high-level workflow ideas.

### 5. mne03005-png/OpenVideoStudio — exclude from current hosted pipeline
- Apache-2.0.
- Local-first pipeline with Ollama + ComfyUI, per-scene checkpoints and review gates.
- README discloses Edge TTS as a network service; model downloads are multi-gigabyte. It targets a local NVIDIA GPU with NVENC; the project states 6GB+ VRAM is verified, but our production currently renders on GitHub Actions.
- Decision: do not migrate to it. Its checkpointing, storyboard approval and QC ideas are useful; local diffusion generation is not a fit for our zero-cost GitHub Actions setup.

### 6. givemotion/givemotion — promising renderer/QA experiment
- MIT license.
- Agent-oriented HTML/CSS/JS-to-video engine, MP4 rendering and frame inspection; no per-video service fee and no account according to its project page.
- Not yet verified against our exact Roblox-like character/scene needs or GitHub Actions resource/time limits.
- Decision: audit its renderer and frame-review workflow next. Do not replace Three.js until a controlled A/B test proves a clear gain.

## Recommended integration map

| Need | Candidate source | Planned treatment |
|---|---|---|
| Story/shot visual bible, camera beats, frame comparisons | claude-animated-shorts | Adapt concepts, keep original stories/assets |
| Topic validation, retry/resume, deduplication, analytics | shortube | Port selected patterns into existing Python modules |
| Semantic scene schema and action names | anim-studio | Adapt schema to existing Three.js renderer |
| Frame-by-frame visual self-check | givemotion | Prototype separately; benchmark before adoption |
| Multi-agent orchestration | VideoAgents | Excluded (cost/licensing mismatch) |
| Local diffusion video generation | OpenVideoStudio | Excluded from current GitHub Actions pipeline |

## Hard constraints / acceptance gates

1. No paid API, paid model credits, paid cloud render, subscription or account-gated runtime dependency.
2. Keep existing Groq secrets; never expose or copy their values.
3. No automatic YouTube upload without explicit approval.
4. Preserve current output quality and existing tests.
5. Every adopted component must have its license recorded and its transitive dependencies reviewed.
6. Each change must pass CI and a manual dry-run render; inspect the actual MP4/contact sheet before proceeding.
7. Do not add large model weights or large media assets to Git.
8. Do not copy reference-channel videos, scripts, characters or other protected assets; use references only to derive broad visual principles.

## Next technical stage

Inspect the exact source files and licenses for givemotion, then compare its deterministic frame rendering / visual QA against our current Playwright + Three.js pipeline. In parallel, extract only the useful topic/script validation and resumability patterns from Shortube. No runtime changes until this audit is complete.


## Existing-file cleanup audit

Compared with the base commit, this branch contains no unrelated legacy files imported from the candidate projects. Its only branch-specific file is this audit document.

| File | Current status | Action |
|---|---|---|
| `engine.html` | Active Three.js renderer, loaded by `main.py` | Keep |
| `shorts_pipeline.py`, `llm_client.py`, `script_constraints.py`, `video_quality.py` | Active production pipeline / validation | Keep |
| `Render3d.py` | Optional Blender renderer, reached only when `RENDERER=blender`; default is `three`, and the current workflow does not install Blender | Keep for now; remove only if the optional Blender mode is deliberately retired |
| `get_refresh_tocken.py` | Manual YouTube OAuth refresh-token helper; not part of video generation, but may be useful for credential setup | Keep; do not rename/delete without checking the setup procedure |
| `adaptive_story.py` + `tests/test_adaptive_story.py` | Prompt module is not imported or called by `main.py` or `shorts_pipeline.py`; tests only test this disconnected module | Remove as dead code |
| `README.md` | Only contains the repository title | Replace with a useful project overview and safe workflow instructions |
| `used_topics.json` | Runtime topic-deduplication state read/written by the bot | Keep |

The current production path is Three.js + Playwright/Chromium + FFmpeg. The optional Blender renderer is not automatically stale merely because the hosted workflow does not install Blender; its mode remains explicitly selectable in code. The disconnected adaptive prompt is the only confirmed dead Python module in this pass.


## Second research pass — stronger 3D/action candidates

### 7. jackywest/idea-to-3d — strongest match for action and visual QA
- Repository: https://github.com/jackywest/idea-to-3d
- Code licence: MIT. Bundled Kenney and RobotExpressive models are separately documented as CC0 1.0 in `skills/idea-to-3d/assets/NOTICE.md`.
- Its v0.2 uses a Three.js Director with timeline-based actor paths, walk/run/body actions, turns, held props, tosses, falls, camera shots, and deterministic evaluation as a pure function of time.
- The cinematography audit samples the timeline and flags subject framing/size/visibility, camera inside geometry, body intersections, abrupt or unmotivated camera moves, and static scenes. It creates a contact sheet and an MP4 preview for review.
- It includes a small CC0 asset pack (README reports 33 models / 3.7 MB) with characters, cars, buildings, roads, trees, a robot and sci-fi props.
- Critical limitation: the project explicitly says it does **not** export the finished production video; its MP4 is a QA preview. Its look is low-poly cartoon, not the current Roblox-like avatar style. It has no physics engine or lip-sync, and its audit cannot judge humour, story clarity or beauty.
- The QA script uses Puppeteer/Puppeteer-core. Our project already has Playwright + Chromium, so port the checks to Playwright rather than adding a second browser driver.
- Decision: highest-priority source to adapt selectively. First port the objective scene/camera/action QA ideas and test them against our current scenes. Then consider a small, license-tracked CC0 prop/environment subset. Do not replace the current renderer or characters wholesale.

### 8. heygen-com/hyperframes — mature HTML-to-video framework, but not a character solution
- Repository: https://github.com/heygen-com/hyperframes
- Apache-2.0. Large and actively developed; README describes deterministic HTML/CSS/JS-to-MP4 rendering and adapters for Three.js and other animation libraries.
- Studio includes optional free-account features and paid credits/models; those hosted features are not acceptable runtime dependencies for this project. The local open-source framework can be evaluated separately.
- It overlaps with our existing Chromium + FFmpeg rendering path and does not provide the character acting, world-building or prop semantics we need.
- Decision: do not migrate now. Revisit only if the existing renderer's frame timing, audio mixing or render orchestration becomes a measured bottleneck.

### 9. vawe-hq/vawe — capable alternative renderer, low incremental value
- Repository: https://github.com/vawe-hq/vawe
- Apache-2.0. Deterministic HTML/Three.js-to-MP4 renderer with frame/shot inspection, critique gates, audio tooling and a command-line workflow.
- Current package requires Node.js >=22 and brings a larger CLI/tooling stack. It overlaps with the existing Playwright + FFmpeg pipeline and is not a 3D character-animation system.
- Decision: borrow QA/critique concepts only if useful; do not replace the current renderer without a benchmark showing a clear quality or speed gain.

### 10. HaD0Yun/CozyClay — powerful previs, unsuitable for this runtime
- Repository: https://github.com/HaD0Yun/CozyClay
- AGPL-3.0. Browser-based 3D scene blocking, character posing, timeline motion, props, camera paths and cuts; strong visual previs workflow.
- Its intended AI-video handoff may rely on external video models, which violates our no-paid-runtime constraint. AGPL-3.0 also makes code reuse a poor fit for this repository without a deliberate licensing review.
- Decision: exclude from code integration. At most, use its stage/move/shoot workflow as a design reference.

## Updated priority

1. **Idea to 3D:** adapt Director/action semantics and cinematography QA into our current Three.js + Playwright renderer. It most directly addresses characters not reacting, props not following actions, bad camera framing and static shots.
2. **Existing engine remains production renderer:** keep the current Roblox-like visual style, 1080x1920 output, FFmpeg encoding, Groq-only script generation and current workflow.
3. **HyperFrames / Vawe / GiveMotion:** do not migrate. They mainly improve code-driven video authoring/rendering; they do not solve the key character/action defects, and the published GiveMotion 3D showcase takes 45.4 minutes for 12 seconds.
4. **Assets:** test only a few CC0 props/environment assets first. Do not replace the existing avatars with a different art style before visual A/B approval.

## Next controlled experiment

Create an isolated prototype on this branch:
- keep current production files unchanged;
- adapt a minimal Director subset for actor path/turn/act, prop attach/toss/fall, and deterministic time evaluation;
- add objective checks for missing motion, subject outside frame, camera through walls, and prop/actor intersections;
- use existing Playwright + Chromium for contact sheets and sampled-frame checks;
- test on 2–3 existing story scenes, including a room with a door/clock and an exterior car scene;
- measure render time and inspect the resulting contact sheets/MP4 manually before any production integration.

No candidate should enter the production workflow until this prototype proves better scene correctness without increasing generation time unacceptably.
