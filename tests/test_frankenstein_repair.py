import unittest

from frankenstein.repair import normalize_scene


class RepairTests(unittest.TestCase):
    def test_trims_descriptive_whitespace(self):
        result = normalize_scene({"id": "s1", "duration": 5, "location": " room ",
                                  "visual": "  A guard waits  ", "action": "  walks ",
                                  "actors": ["guard"]})
        self.assertEqual(result.scene.location, "room")
        self.assertEqual(result.scene.visual, "A guard waits")
        self.assertEqual(result.changes[0].path, "location")

    def test_does_not_change_ids_or_timing(self):
        result = normalize_scene({"id": "s1", "duration": 5, "location": "room",
                                  "visual": "Action", "actors": ["guard"],
                                  "actions": [{"actor_id": "guard", "name": "walk",
                                               "start": 1, "duration": 2}]})
        self.assertEqual(result.scene.actions[0].start, 1)
        self.assertEqual(result.scene.actions[0].duration, 2)

    def test_does_not_mutate_input(self):
        raw = {"id": "s1", "duration": 5, "location": " room ", "visual": "Action"}
        before = dict(raw)
        normalize_scene(raw)
        self.assertEqual(raw, before)

    def test_invalid_scene_stays_invalid(self):
        with self.assertRaises(ValueError):
            normalize_scene({"id": "s1", "duration": 5, "location": "room",
                             "visual": "Action", "actors": [{"id": "missing"}],
                             "actions": [{"actor_id": "ghost", "name": "walk",
                                          "start": 0, "duration": 1}]})


if __name__ == "__main__":
    unittest.main()
