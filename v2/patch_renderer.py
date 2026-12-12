#!/usr/bin/env python3
"""Apply a deterministic cinematic full-bleed treatment to the pinned Remotion renderer."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "renderer" / "src"
SHORT = ROOT / "Short.tsx"
WORDS = ROOT / "Words.tsx"


def replace_once(source: str, old: str, new: str, label: str) -> str:
    if new in source:
        return source
    count = source.count(old)
    if count != 1:
        raise SystemExit(f"Renderer patch expected one {label} anchor; found {count}.")
    return source.replace(old, new, 1)


def main() -> None:
    if not SHORT.is_file() or not WORDS.is_file():
        raise SystemExit("Pinned Remotion renderer source is incomplete.")
    source = SHORT.read_text(encoding="utf-8")

    source = replace_once(
        source,
        '  const scale = interpolate(frame, [0, Math.max(1, frames)], [1.08, 1.0], CLAMP);',
        '  const drift = interpolate(frame, [0, Math.max(1, frames)], [1.025, 1.085], CLAMP);\n'
        '  const pulse = 0.012 * Math.max(0, Math.sin((frame / 30) * Math.PI * 2 / 1.4));\n'
        '  const scale = drift + pulse;',
        "slow media push-in",
    )

    source = replace_once(
        source,
        '        <AbsoluteFill style={{ background: theme.bg, opacity: 0.66 }} />',
        '        <AbsoluteFill style={{ background: "linear-gradient(180deg, rgba(0,0,0,0.10) 0%, rgba(0,0,0,0.08) 38%, rgba(0,0,0,0.82) 100%)" }} />',
        "photo contrast gradient",
    )

    safe_old = 'const Safe: React.FC<{ children: React.ReactNode; align?: "center" | "left"; footer?: Block; top?: boolean }> = ({ children, align = "center", footer, top }) => ('
    safe_new = 'const Safe: React.FC<{ children: React.ReactNode; align?: "center" | "left"; footer?: Block; top?: boolean; cinematic?: boolean }> = ({ children, align = "center", footer, top, cinematic }) => ('
    source = replace_once(source, safe_old, safe_new, "Safe component props")

    source = replace_once(
        source,
        '      left: align === "center" ? SAFE.right : SAFE.left,\n      right: SAFE.right,\n      top: SAFE.top,\n      bottom: SAFE.bottom + (footer ? footer.lines.length * footer.fontSize * 1.25 + 24 : 0),',
        '      left: cinematic ? "8%" : align === "center" ? SAFE.right : SAFE.left,\n'
        '      right: cinematic ? "8%" : SAFE.right,\n'
        '      top: cinematic ? "54%" : SAFE.top,\n'
        '      bottom: cinematic ? "10%" : SAFE.bottom + (footer ? footer.lines.length * footer.fontSize * 1.25 + 24 : 0),',
        "cinematic safe-area geometry",
    )
    source = replace_once(
        source,
        '      justifyContent: top ? "flex-start" : "center",',
        '      justifyContent: cinematic ? "flex-end" : top ? "flex-start" : "center",',
        "cinematic vertical alignment",
    )
    source = replace_once(
        source,
        '<Safe align="left" footer={footer} top>',
        '<Safe align="left" footer={undefined} top cinematic>',
        "item scene caption placement",
    )

    source = replace_once(
        source,
        '    if (i > 0) cues.push({ at: Math.max(0, l.from - 4), file: "whoosh", vol: 0.5, len: 10 });',
        '    if (i > 0) cues.push({ at: Math.max(0, l.from - 4), file: "whoosh", vol: 0.5, len: 10 });\n'
        '    if (scene.type === "item" && Number(scene.rank) === 1) cues.push({ at: Math.max(0, l.from - 15), file: "hit", vol: 0.72, len: 24 });',
        "rank-one reveal sound",
    )

    # Fit long prepared lines to the available cinematic text width.
    words = WORDS.read_text(encoding="utf-8")
    words = replace_once(words, '  letterSpacing?: string;\n};', '  letterSpacing?: string;\n  maxWidth?: number;\n};', "Words maxWidth type")
    words = replace_once(words, '  letterSpacing,\n}) => {', '  letterSpacing,\n  maxWidth,\n}) => {', "Words maxWidth prop")
    words = replace_once(words, '  const size = block.fontSize;', '  const size = block.fontSize;\n  const longestLine = Math.max(1, ...block.lines.map((line) => line.join(" ").length));\n  const fittedSize = maxWidth ? Math.min(size, maxWidth / (longestLine * 0.60)) : size;', "Words fitted font size")
    words = replace_once(words, '        fontSize: size,', '        fontSize: fittedSize,', "Words fitted style")
    WORDS.write_text(words, encoding="utf-8")

    source = replace_once(
        source,
        '<Words block={l.blocks.title} theme={theme} start={tm.textStart} stagger={tm.st} align="left" highlightStyle={hs} />',
        '<Words block={l.blocks.title} theme={theme} start={tm.textStart} stagger={tm.st} align="left" highlightStyle={hs} maxWidth={850} />',
        "item title width",
    )
    source = replace_once(
        source,
        '<Words block={l.blocks.body} theme={theme} start={tm.textStart + 6} stagger={1} align="left" small opacity={0.85} />',
        '<Words block={l.blocks.body} theme={theme} start={tm.textStart + 6} stagger={1} align="left" small opacity={0.92} maxWidth={850} />',
        "item body width",
    )

    required = (
        "const drift =",
        'background: "linear-gradient(180deg',
        'cinematic ? "8%"',
        'cinematic ? "54%"',
        'footer={undefined} top cinematic',
        "Number(scene.rank) === 1",
    )
    missing = [token for token in required if token not in source]
    if missing:
        raise SystemExit(f"Renderer cinematic treatment incomplete: {missing}")

    SHORT.write_text(source, encoding="utf-8")
    print("Applied full-bleed documentary imagery, lower cinematic captions, gentle motion, and rank reveal.")
    

if __name__ == "__main__":
    main()
