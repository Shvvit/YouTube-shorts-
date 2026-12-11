import unittest
from unittest.mock import patch

from editorial_facts import EDITORIAL_TOPICS, build_editorial_output


class EditorialFactTests(unittest.TestCase):
    def test_every_editorial_category_builds_complete_story(self):
        trends = {"trend_feed_available": True, "trends": ["science"]}
        for topic_id, topic in EDITORIAL_TOPICS.items():
            with self.subTest(topic=topic_id):
                short, research, narration = build_editorial_output(
                    topic_id, 1, "Follow for more.", trends
                )
                self.assertEqual(short["category"], topic["category"])
                self.assertEqual(short["format"], topic["format"])
                self.assertEqual([s["type"] for s in short["scenes"]],
                                 ["hook", "item", "item", "item", "end"])
                self.assertEqual(len(research["facts"]), 3)
                self.assertTrue(all(6 <= len(fact["claim"].split()) <= 11 for fact in research["facts"]))
                self.assertTrue(all(len(scene["text"].split()) <= 5 for scene in short["scenes"] if scene["type"] == "item"))
                self.assertTrue(all(scene.get("visual_anchor") for scene in short["scenes"][:-1]))
                self.assertTrue(research["sources"][0]["url"].startswith("https://"))
                self.assertTrue(all(
                    scene.get("image_query") or scene.get("reuse_hook_visual") or scene.get("type") == "end"
                    for scene in short["scenes"]
                ))
                self.assertFalse(short["scenes"][-1].get("reuse_hook_visual"))
                self.assertFalse(short["scenes"][-1].get("image_query"))
                durations = [s["seconds"] for s in short["scenes"]]
                self.assertGreaterEqual(sum(durations), 8)
                self.assertLessEqual(sum(durations), 24)
                self.assertAlmostEqual(sum(durations), sum(s["seconds"] for s in short["scenes"]), places=2)
                self.assertLess(durations[0], 4.0, "hook should reveal the premise quickly")
                self.assertLess(durations[-1], 3.0, "outro should not linger")
                self.assertGreater(max(durations), min(durations),
                                   "slide durations should vary with narration length")
                self.assertTrue(all(value > 0 for value in durations))
                self.assertGreaterEqual(len(narration.split()), 28)

    def test_every_story_has_specific_slide_titles_not_generic_fact_labels(self):
        for topic_id, topic in EDITORIAL_TOPICS.items():
            for story in topic["stories"]:
                self.assertEqual(len(story.get("fact_titles", [])), 3)
                self.assertTrue(all(title and title.upper() != "FACT" for title in story["fact_titles"]))
                short, _, _ = build_editorial_output(topic_id, topic["stories"].index(story) + 1,
                                                     "Follow for more.", {})
                item_titles = [scene["title"] for scene in short["scenes"] if scene["type"] == "item"]
                self.assertEqual(item_titles, story["fact_titles"])

    def test_story_rotation_changes_but_stays_in_category(self):
        for topic_id, topic in EDITORIAL_TOPICS.items():
            stories = topic["stories"]
            titles = [build_editorial_output(topic_id, n, "Follow for more.", {})[1]["topic"]
                      for n in range(1, len(stories) + 1)]
            self.assertEqual(len(set(titles)), len(stories))

    def test_airplane_window_story_uses_smithsonian_source(self):
        story = next(
            story for story in EDITORIAL_TOPICS["forgotten_inventions"]["stories"]
            if story["title"] == "Why airplane windows are rounded"
        )
        self.assertIn("rounded", story["hook"].casefold())
        self.assertIn("smithsonian", story["source_name"].casefold())
        self.assertIn("howthingsfly.si.edu", story["url"])
        self.assertEqual(len(story["facts"]), 3)

    def test_story_override_selects_verified_jacquard_story(self):
        with patch.dict("os.environ", {"EDITORIAL_STORY_OVERRIDE": "jacquard_computing"}):
            short, research, narration = build_editorial_output(
                "forgotten_inventions", 99, "Follow for more.", {}
            )
        self.assertIn("loom", research["topic"].casefold())
        self.assertEqual(short["scenes"][0]["text"], "A loom helped inspire the computer")
        claims = [scene["text"] for scene in short["scenes"] if scene["type"] == "item"]
        self.assertEqual(claims, [
            "Holes in cards lifted selected threads.",
            "One card set the pattern for one row.",
            "Babbage proposed cards for his Analytical Engine.",
        ])
        self.assertIn("Babbage later proposed cards", narration)

    def test_unknown_topic_fails_closed(self):
        with self.assertRaises(ValueError):
            build_editorial_output("made_up_topic", 1, "Follow for more.", {})

    def test_story_specific_hook_visual_is_not_copied_from_first_fact(self):
        for topic_id, topic in EDITORIAL_TOPICS.items():
            for story in topic["stories"]:
                self.assertTrue(story.get("hook_image_query"), f"{topic_id}/{story['title']} needs a distinct hook photo query")
                if story.get("hook_image_query"):
                    short, _, _ = build_editorial_output(
                        topic_id, topic["stories"].index(story) + 1, "Which fact surprised you?", {}
                    )
                    self.assertEqual(short["scenes"][0]["image_query"], story["hook_image_query"])
                    self.assertNotEqual(
                        short["scenes"][0]["image_query"],
                        short["scenes"][1]["image_query"],
                    )


if __name__ == "__main__":
    unittest.main()
