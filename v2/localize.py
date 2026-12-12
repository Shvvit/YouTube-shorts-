#!/usr/bin/env python3
"""Create a localized render input while keeping source research immutable."""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

from languages import localize_outputs

ROOT = Path(__file__).resolve().parent
RESEARCH = ROOT / "research"


def localized_description(original: str, topic: str, language: str) -> str:
    """Localize the description heading while retaining every source and credit URL."""
    lines = original.splitlines()
    date_match = re.search(r"\((\d{4}-\d{2}-\d{2})\)", lines[0]) if lines else None
    date = date_match.group(1) if date_match else ""
    if language == "ru":
        heading = f"{topic} ({date})" if date else topic
        labels = {
            "Data source:": "Источник данных:",
            "Sources:": "Источники:",
            "Visual credits (reuse licenses):": "Авторы изображений и лицензии:",
        }
        hashtags = "#shorts #факты #наука"
    else:
        heading = f"{topic} ({date})" if date else topic
        labels = {}
        hashtags = "#shorts #facts #science"
    output = [heading, ""]
    for line in lines[2:]:
        stripped = line.strip()
        if stripped.startswith("Data source:") or stripped.startswith("Sources:") or stripped.startswith("Visual credits (reuse licenses):"):
            label = next((value for key, value in labels.items() if stripped.startswith(key)), stripped.split(":", 1)[0] + ":")
            suffix = stripped.split(":", 1)[1].strip()
            output.append(f"{label} {suffix}".rstrip())
        elif stripped.startswith("#shorts"):
            output.append(hashtags)
        else:
            output.append(line)
    return "\n".join(output).rstrip() + "\n"


def main(language: str) -> None:
    short = json.loads((ROOT / "short.json").read_text(encoding="utf-8"))
    research = json.loads((RESEARCH / "research.json").read_text(encoding="utf-8"))
    narration = (RESEARCH / "narration.txt").read_text(encoding="utf-8").strip()
    description = (RESEARCH / "description.txt").read_text(encoding="utf-8")
    localized_short, localized_research, localized_narration = localize_outputs(
        short, research, narration, language
    )
    locale_dir = ROOT / "locales" / language
    locale_dir.mkdir(parents=True, exist_ok=True)
    (locale_dir / "short.json").write_text(
        json.dumps(localized_short, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (locale_dir / "research.json").write_text(
        json.dumps(localized_research, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (locale_dir / "narration.txt").write_text(localized_narration + "\n", encoding="utf-8")
    (locale_dir / "description.txt").write_text(
        localized_description(description, localized_research.get("topic", ""), language),
        encoding="utf-8",
    )
    # The renderer and voice stage consume these locale-specific files.
    (ROOT / "short.json").write_text(
        json.dumps(localized_short, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (RESEARCH / "narration.txt").write_text(localized_narration + "\n", encoding="utf-8")
    (RESEARCH / "localized_research.json").write_text(
        json.dumps(localized_research, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Localized draft ready: {language} ({localized_research['language_name']})")
    print("Source URLs, factual data, scene order, and visual anchors retained unchanged.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python localize.py <language-code>")
    try:
        main(sys.argv[1])
    except Exception as exc:
        print(f"LOCALIZATION ERROR: {exc}", file=sys.stderr)
        raise SystemExit(1)
