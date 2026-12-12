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

    # Editorial composition: item scenes use a clean ambient canvas, a left text column,
    # and a separate framed photo panel on the right instead of a full-screen photo wash.
    safe_old = 'const Safe: React.FC<{ children: React.ReactNode; align?: "center" | "left"; footer?: Block; top?: boolean }> = ({ children, align = "center", footer, top }) => ('
    safe_new = 'const Safe: React.FC<{ children: React.ReactNode; align?: "center" | "left"; footer?: Block; top?: boolean; compact?: boolean; stacked?: boolean; cinematic?: boolean }> = ({ children, align = "center", footer, top, compact, stacked, cinematic }) => ('
    if safe_old in source:
        source = source.replace(safe_old, safe_new, 1)
    source = source.replace(
        '      left: align === "center" ? SAFE.right : SAFE.left,\n      right: compact ? "44%" : SAFE.right,\n      top: SAFE.top,\n      bottom: SAFE.bottom + (footer ? footer.lines.length * footer.fontSize * 1.25 + 24 : 0),',
        '      left: cinematic ? "8%" : align === "center" ? SAFE.right : SAFE.left,\n      right: cinematic ? "8%" : compact ? "44%" : SAFE.right,\n      top: cinematic ? "54%" : SAFE.top,\n      bottom: cinematic ? "10%" : stacked ? "42%" : SAFE.bottom + (footer ? footer.lines.length * footer.fontSize * 1.25 + 24 : 0),',
        1,
    )
    source = source.replace('justifyContent: top ? "flex-start" : "center",', 'justifyContent: cinematic ? "flex-end" : top ? "flex-start" : "center",', 1)
    source = source.replace('<Safe align="left" footer={footer} top>', '<Safe align={scene.type === "item" ? "center" : "left"} footer={scene.type === "item" ? undefined : footer} top compact={(scene as any).visualLayout === "side"} stacked={(scene as any).visualLayout === "bottom"} cinematic={scene.type === "item"}>', 1)
    source = source.replace('{scene.image || !props.background ? <Backdrop theme={theme} src={scene.type === "item" ? undefined : scene.image} frames={l.frames} seed={seed} /> : null}', '{scene.image || !props.background ? <Backdrop theme={theme} src={scene.image} frames={l.frames} seed={seed} /> : null}', 1)
    panel = '''      {scene.type === "item" && scene.image && (scene as any).visualLayout !== "none" ? (
        <div
          style={{
            position: "absolute",
            ...((scene as any).visualLayout === "bottom"
              ? { left: "16%", top: "60%", width: "68%", height: "25%" }
              : { right: "6%", top: "27%", width: "42%", height: "30%" }),
            overflow: "hidden",
            borderRadius: 30,
            border: "3px solid rgba(255,255,255,0.22)",
            boxShadow: "0 24px 70px rgba(0,0,0,0.42)",
            background: theme.bg,
            transform: `translateY(${interpolate(frame, [0, 16], [34, 0], CLAMP)}px) scale(${interpolate(frame, [0, 18], [0.94, 1], CLAMP)})`,
            opacity: interpolate(frame, [0, 10], [0, 1], CLAMP),
          }}
        >
          <Media src={scene.image} frames={l.frames} />
        </div>
      ) : null}
'''
    marker = '      <AbsoluteFill style={{ transform: `scale(${punch})`, transformOrigin: scene.type === "item" || scene.type === "quote" ? ORIGIN_LEFT : ORIGIN_CENTER }}>'
    if 'right: "6%"' not in source:
        if marker not in source:
            raise SystemExit("Could not locate SceneView content layer for photo-panel composition.")
        source = source.replace(marker, marker, 1)
    required = ['compact?: boolean', 'stacked?: boolean', 'cinematic?: boolean', 'cinematic ? "8%"', 'cinematic ? "54%"', 'justifyContent: cinematic ? "flex-end"']
    missing = [item for item in required if item not in source]
    if missing:
        raise SystemExit(f"Editorial photo-panel composition incomplete: {missing}")

    SHORT.write_text(source, encoding="utf-8")

    # The upstream word renderer keeps each prepared line nowrap. Fit those lines
    # to the reserved text column instead of letting long headings spill into photos.
    words_path = SHORT.with_name("Words.tsx")
    words = words_path.read_text(encoding="utf-8")
    if "maxWidth?: number;" not in words:
        words = words.replace("  letterSpacing?: string;\n};", "  letterSpacing?: string;\n  maxWidth?: number;\n};", 1)
        words = words.replace("  letterSpacing,\n}) => {", "  letterSpacing,\n  maxWidth,\n}) => {", 1)
        words = words.replace("  const size = block.fontSize;", "  const size = block.fontSize;\n  const longestLine = Math.max(1, ...block.lines.map((line) => line.join(' ').length));\n  const fittedSize = maxWidth ? Math.min(size, maxWidth / (longestLine * 0.60)) : size;", 1)
        words = words.replace("        fontSize: size,", "        fontSize: fittedSize,", 1)
        words_path.write_text(words, encoding="utf-8")
    if 'maxWidth={(scene as any).visualLayout === "bottom" ? 850 : 470}' not in source:
        source = source.replace(
            '<Words block={l.blocks.title} theme={theme} start={tm.textStart} stagger={tm.st} align={scene.type === "item" ? "center" : "left"} highlightStyle={hs} />',
            '<Words block={l.blocks.title} theme={theme} start={tm.textStart} stagger={tm.st} align="left" highlightStyle={hs} maxWidth={scene.type === "item" ? 850 : 410} />',
            1,
        )
        source = source.replace(
            '<Words block={l.blocks.body} theme={theme} start={tm.textStart + 6} stagger={1} align={scene.type === "item" ? "center" : "left"} small opacity={0.92} />',
            '<Words block={l.blocks.body} theme={theme} start={tm.textStart + 6} stagger={1} align="left" small opacity={0.85} maxWidth={470} />',
            1,
        )
        SHORT.write_text(source, encoding="utf-8")
    source = source.replace('background: theme.bg, opacity: 0.66', 'background: "linear-gradient(180deg, rgba(0,0,0,0.12) 0%, rgba(0,0,0,0.04) 35%, rgba(0,0,0,0.84) 100%)", opacity: 1', 1)
    SHORT.write_text(source, encoding="utf-8")
    print("Applied full-bleed documentary imagery, cinematic caption zones, and motion.")


if __name__ == "__main__":
    main()
