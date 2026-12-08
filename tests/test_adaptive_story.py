import unittest

from adaptive_story import build_adaptive_prompt


class AdaptiveStoryPromptTests(unittest.TestCase):
    def test_prompt_is_not_locked_to_town_or_game_topics(self):
        prompt = build_adaptive_prompt(["Everyone wears socks on ears."], "en")
        self.assertNotIn('First spoken sentence must start exactly with "In this town', prompt)
        self.assertIn("Do not copy exact plots or force every", prompt)
        self.assertIn("real places", prompt)
        self.assertIn("fantasy", prompt)
        self.assertIn("science fiction", prompt)
        self.assertIn("Avoid repeating", prompt)

    def test_prompt_requires_visual_storytelling_and_consistency(self):
        prompt = build_adaptive_prompt([], "pl")
        self.assertIn("cause and effect", prompt)
        self.assertIn("Keep character identity", prompt)
        self.assertIn("physical verbs", prompt)
        self.assertIn("10-13 scenes", prompt)
        self.assertIn("100-140 spoken words", prompt)
        self.assertIn("location", prompt)
        self.assertIn("not just a predefined list", prompt)
        self.assertIn("- world:", prompt)
        self.assertIn("- visual_style:", prompt)
        self.assertIn("species (human, robot, animal, alien, monster, skeleton", prompt)
        self.assertIn("high visual potential", prompt)
        self.assertIn("curiosity gap", prompt)

    def test_language_selection(self):
        self.assertIn("Narration language: English", build_adaptive_prompt([], "en"))
        self.assertIn("Narration language: Polish", build_adaptive_prompt([], "pl"))


if __name__ == "__main__":
    unittest.main()
