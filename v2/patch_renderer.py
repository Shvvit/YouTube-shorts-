#!/usr/bin/env python3
"""Apply a small, tested Shvvit motion pass to the pinned Remotion renderer."""
from pathlib import Path

SHORT = Path(__file__).resolve().parent / "renderer" / "src" / "Short.tsx"


def main() -> None:
    if not SHORT.is_file():
        raise SystemExit(f"Renderer source missing: {SHORT}")
    source = SHORT.read_text(encoding="utf-8")
    old_media = """  const frame = useCurrentFrame();
  const scale = interpolate(frame, [0, Math.max(1, frames)], [1.08, 1.0], CLAMP);
  const style: React.CSSProperties = { width: "100%", height: "100%", objectFit: "cover", transform: `scale(${scale})` };"""
    new_media = """  const frame = useCurrentFrame();
  const progress = frame / Math.max(1, frames);
  // A slow push-in plus restrained periodic punch-ins keeps B-roll alive without jitter.
  const drift = interpolate(frame, [0, Math.max(1, frames)], [1.025, 1.075], CLAMP);
  const pulse = 0.014 * Math.max(0, Math.sin((frame / 30) * Math.PI * 2 / 1.35));
  const scale = drift + pulse;
  const style: React.CSSProperties = { width: "100%", height: "100%", objectFit: "cover", transform: `scale(${scale})` };"""
    if old_media not in source:
        raise SystemExit("Expected Media animation block not found; refusing a partial renderer patch.")
    source = source.replace(old_media, new_media, 1)
    old_backdrop = """      {scene.image || !props.background ? <Backdrop theme={theme} src={scene.image} frames={l.frames} seed={seed} /> : null}
      <AbsoluteFill style={{ transform: `scale(${punch})`, transformOrigin: scene.type === "item" || scene.type === "quote" ? ORIGIN_LEFT : ORIGIN_CENTER }}>"""
    new_backdrop = """      {scene.image || !props.background ? <Backdrop theme={theme} src={scene.image} frames={l.frames} seed={seed} /> : null}
      {first ? (
        <AbsoluteFill
          style={{
            background: "#ffffff",
            opacity: interpolate(frame, [0, 1, 5, 9], [0.72, 0.28, 0.04, 0], CLAMP),
            pointerEvents: "none",
          }}
        />
      ) : null}
      <AbsoluteFill style={{ transform: `scale(${punch})`, transformOrigin: scene.type === "item" || scene.type === "quote" ? ORIGIN_LEFT : ORIGIN_CENTER }}>"""
    if old_backdrop not in source:
        raise SystemExit("Expected SceneView backdrop block not found; refusing a partial renderer patch.")
    source = source.replace(old_backdrop, new_backdrop, 1)
    old_reveal = '    if (i > 0) cues.push({ at: Math.max(0, l.from - 4), file: "whoosh", vol: 0.5, len: 10 });'
    new_reveal = old_reveal + '\\n    if (scene.type === "item" && Number(scene.rank) === 1) cues.push({ at: Math.max(0, l.from - 15), file: "hit", vol: 0.82, len: 24 });'
    if old_reveal not in source:
        raise SystemExit("Expected SFX transition block not found; refusing a partial reveal patch.")
    source = source.replace(old_reveal, new_reveal, 1)
    SHORT.write_text(source, encoding="utf-8")
    print("Applied Shvvit motion pass: periodic B-roll punch-ins and a brief opening flash.")


if __name__ == "__main__":
    main()
