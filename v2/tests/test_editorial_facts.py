import unittest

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
                self.assertTrue(all(len(fact["claim"].split()) <= 5 for fact in research["facts"]))
                self.assertTrue(all(scene.get("visual_anchor") for scene in short["scenes"][:-1]))
                self.assertTrue(research["sources"][0]["url"].startswith("https://"))
                self.assertTrue(all(s.get("image_query") or s.get("reuse_hook_visual")
                                    for s in short["scenes"]))
                durations = [s["seconds"] for s in short["scenes"]]
                self.assertGreaterEqual(sum(durations), 30)
                self.assertGreater(max(durations), min(durations),
                                   "slide durations should vary with narration length")
                self.assertTrue(all(value > 0 for value in durations))
                self.assertGreaterEqual(len(narration.split()), 20)

    def test_story_rotation_changes_but_stays_in_category(self):
        for topic_id, topic in EDITORIAL_TOPICS.items():
            stories = topic["stories"]
            titles = [build_editorial_output(topic_id, n, "Follow for more.", {})[1]["topic"]
                      for n in range(1, len(stories) + 1)]
            self.assertEqual(len(set(titles)), len(stories))

    def test_unknown_topic_fails_closed(self):
        with self.assertRaises(ValueError):
            build_editorial_output("made_up_topic", 1, "Follow for more.", {})


if __name__ == "__main__":
    unittest.main()
