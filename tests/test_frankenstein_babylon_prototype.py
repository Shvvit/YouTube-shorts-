import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "frankenstein" / "benchmark_scene.json"
HTML = ROOT / "frankenstein" / "benchmarks" / "babylon" / "index.html"


class BabylonPrototypeTests(unittest.TestCase):
    def test_benchmark_contract_is_vertical_and_timed(self):
        data = json.loads(BENCH.read_text(encoding="utf-8"))
        self.assertEqual(data["duration_seconds"], 8)
        self.assertEqual(data["fps"], 30)
        self.assertEqual(data["resolution"], [1080, 1920])
        self.assertEqual({c["id"] for c in data["characters"]}, {"hero", "friend"})

    def test_prototype_has_babylon_runtime_and_deterministic_time_api(self):
        source = HTML.read_text(encoding="utf-8")
        self.assertIn("https://cdn.babylonjs.com/babylon.js", source)
        self.assertIn("window.__setBenchmarkTime", source)
        self.assertIn("window.__ready=true", source)
        self.assertIn('fetch("../../benchmark_scene.json")', source)
        self.assertIn('beatStart("interaction")', source)
        self.assertIn("new B.Engine", source)

    def test_prototype_covers_all_benchmark_story_objects(self):
        source = HTML.read_text(encoding="utf-8")
        for token in ("hero", "friend", "key-root", "door", "roomGlow"):
            self.assertIn(token, source)

    def test_timeline_uses_shared_story_beat_boundaries(self):
        source = HTML.read_text(encoding="utf-8")
        for event in ("reaction", "interaction", "payoff_setup", "reveal"):
            self.assertIn(f'beatStart("{event}")', source)
        self.assertIn("const duration=benchmark.duration_seconds", source)


if __name__ == "__main__":
    unittest.main()
