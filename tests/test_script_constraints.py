import unittest

from script_constraints import (
    build_length_repair_prompt,
    count_spoken_words,
)


class ScriptConstraintTests(unittest.TestCase):
    def test_counts_only_spoken_scene_text(self):
        script = {
            "title": "Ignored title",
            "scenes": [
                {"text": "In this town, doors whisper at night."},
                {"text": "Nobody knows why."},
                {"visual": "A very long visual description is not narration."},
            ],
        }
        self.assertEqual(count_spoken_words(script), 10)

    def test_length_repair_prompt_preserves_visuals_and_targets_safe_range(self):
        script = {
            "title": "Whispering Doors",
            "rule": "Doors whisper at night.",
            "scenes": [
                {
                    "text": "In this town, doors whisper at night.",
                    "visual": "A close view of a wooden door.",
                    "action": "The door slowly swings open.",
                    "location": "house",
                    "time": "night",
                    "camera": "close",
                    "characters": [{"id": "hero", "expression": "scared", "pose": "shock"}],
                    "props": ["lamp"],
                }
            ],
        }
        prompt = build_length_repair_prompt(script, 8)
        self.assertIn("100-140 spoken", prompt)
        self.assertIn("16 words or fewer", prompt)
        self.assertIn('"visual":"A close view of a wooden door."', prompt)
        self.assertIn("Edit ONLY the \"text\" values", prompt)
        self.assertIn('"title":"Whispering Doors"', prompt)


if __name__ == "__main__":
    unittest.main()
