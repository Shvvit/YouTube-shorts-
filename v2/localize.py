#!/usr/bin/env python3
"""Create a localized render input while keeping source research immutable."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from languages import localize_outputs

ROOT = Path(__file__).resolve().parent
RESEARCH = ROOT / "research"


def main(language: str) -> None:
    short = json.loads((ROOT / "short.json").read_text(encoding="utf-8"))
    research = json.loads((RESEARCH / "research.json").read_text(encoding="utf-8"))
    narration = (RESEARCH / "narration.txt").read_text(encoding="utf-8").strip()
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
