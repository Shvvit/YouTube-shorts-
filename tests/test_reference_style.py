import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class ReferenceStyleContractTests(unittest.TestCase):
    def test_story_pipeline_targets_reference_style_and_current_word_range(self):
        source = (ROOT / "shorts_pipeline.py").read_text(encoding="utf-8")
        self.assertIn("Roblox gameplay-style", source)
        self.assertIn("100-140 spoken words total", source)
        self.assertIn("target 110-125 words", source)
        self.assertIn("first scene must show the central anomaly", source)

    def test_renderer_does_not_add_unrelated_generic_orb(self):
        source = (ROOT / "engine.html").read_text(encoding="utf-8")
        self.assertNotIn("const glow=sph(storyGroup", source)
        self.assertIn("No unrelated placeholder object", source)
        self.assertIn("return null;", source)
        self.assertNotIn("return 'generic';", source)

    def test_renderer_supports_common_story_critical_props(self):
        source = (ROOT / "engine.html").read_text(encoding="utf-8")
        for kind in ("phone", "clock", "door"):
            self.assertIn("kind==='%s'" % kind, source)
            self.assertIn("%s:'%s'" % (kind, kind), source)

    def test_scene_actions_drive_avatar_poses_and_walk_motion(self):
        source = (ROOT / "engine.html").read_text(encoding="utf-8")
        self.assertIn("if(k===0&&ch.pose==='idle')", source)
        self.assertIn("ch.pose='run'", source)
        self.assertIn("ch.pose='jump'", source)
        self.assertIn("ch.pose='wave'", source)
        self.assertIn("walk|walks|walking|approach", source)
        self.assertIn("back away|retreat|retreats", source)

    def test_action_animation_regexes_use_real_word_boundaries(self):
        source = (ROOT / "engine.html").read_text(encoding="utf-8")
        self.assertNotIn(r")\\b/.test", source)
        self.assertGreaterEqual(source.count(r")\b/.test"), 9)


if __name__ == "__main__":
    unittest.main()
