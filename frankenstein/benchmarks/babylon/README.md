# Babylon.js benchmark prototype

This is an isolated renderer candidate for the shared 8-second scene in
`../.. /benchmark_scene.json` (path relative to this directory).

- Babylon.js is loaded from its official free CDN; no paid account or service.
- Scene composition: two block-style characters, glowing key, door, lighting.
- The absolute-time controller is exposed as `window.__setBenchmarkTime(t)`
  so browser captures can sample identical timestamps deterministically.
- This is a benchmark prototype only. It does not replace `engine.html`,
  the production Three.js renderer, or the Blender pipeline.
- The first visual pass is deliberately procedural. Character fidelity,
  face readability, hand contact, shadows and exact beat matching still need
  frame-by-frame review against the Three.js render.

Serve the repository root over HTTP, then open
`/frankenstein/benchmarks/babylon/`. A later capture harness should request
fixed times rather than rely on wall-clock animation.
