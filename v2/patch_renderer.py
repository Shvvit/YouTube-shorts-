#!/usr/bin/env python3
"""Apply Shvvit's visual-motion layer to the pinned Remotion renderer."""
from pathlib import Path

SHORT = Path(__file__).resolve().parent / "renderer" / "src" / "Short.tsx"


def main() -> None:
    if not SHORT.is_file():
        raise SystemExit(f"Renderer source missing: {SHORT}")
    source = SHORT.read_text(encoding="utf-8")

    if "const drift =" not in source:
        old_media = """  const frame = useCurrentFrame();
  const scale = interpolate(frame, [0, Math.max(1, frames)], [1.08, 1.0], CLAMP);
  const style: React.CSSProperties = { width: "100%", height: "100%", objectFit: "cover", transform: `scale(${scale})` };"""
        new_media = """  const frame = useCurrentFrame();
  // Slow push-in plus restrained periodic punch-ins keep each B-roll scene alive.
  const drift = interpolate(frame, [0, Math.max(1, frames)], [1.025, 1.075], CLAMP);
  const pulse = 0.014 * Math.max(0, Math.sin((frame / 30) * Math.PI * 2 / 1.35));
  const scale = drift + pulse;
  const style: React.CSSProperties = { width: "100%", height: "100%", objectFit: "cover", transform: `scale(${scale})` };"""
        if old_media not in source:
            raise SystemExit("Expected upstream Media animation not found.")
        source = source.replace(old_media, new_media, 1)

    if 'background: "#ffffff"' not in source:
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
            raise SystemExit("Expected upstream SceneView backdrop not found.")
        source = source.replace(old_backdrop, new_backdrop, 1)

    if "Number(scene.rank) === 1" not in source:
        old_reveal = '    if (i > 0) cues.push({ at: Math.max(0, l.from - 4), file: "whoosh", vol: 0.5, len: 10 });'
        new_reveal = old_reveal + chr(10) + '    if (scene.type === "item" && Number(scene.rank) === 1) cues.push({ at: Math.max(0, l.from - 15), file: "hit", vol: 0.82, len: 24 });'
        if old_reveal not in source:
            raise SystemExit("Expected upstream SFX transition block not found.")
        source = source.replace(old_reveal, new_reveal, 1)

    required = ("const drift =", 'background: "#ffffff"', "Number(scene.rank) === 1")
    missing = [item for item in required if item not in source]
    if missing:
        raise SystemExit(f"Renderer motion patch incomplete: {missing}")
    SHORT.write_text(source, encoding="utf-8")
    print("Applied moving B-roll, opening flash, and number-one impact cue.")


if __name__ == "__main__":
    main()
