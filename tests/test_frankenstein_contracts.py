import unittest

from frankenstein.contracts import ContractError, ScenePlan


class SceneContractTests(unittest.TestCase):
    def test_legacy_scene_is_accepted_without_rewriting_it(self):
        raw = {
            "location": "bedroom",
            "visual": "A character finds a small key",
            "action": "The character looks surprised",
            "text": "The key was not supposed to be there.",
            "characters": [{"id": "hero"}, {"id": "friend"}],
            "props": ["key"],
        }
        plan = ScenePlan.from_mapping(raw)
        self.assertEqual(plan.id, "scene-1")
        self.assertEqual([actor.id for actor in plan.actors], ["hero", "friend"])
        self.assertEqual(plan.props[0].kind, "key")
        self.assertEqual(plan.legacy_action, raw["action"])
        self.assertEqual(raw["location"], "bedroom")

    def test_new_scene_accepts_valid_actions_props_and_motivated_camera(self):
        plan = ScenePlan.from_mapping({
            "version": 1, "id": "hallway-reveal", "duration": 5,
            "location": "school hallway",
            "visual": "The hero notices a key on a bench",
            "narration": "Nobody else sees it.",
            "actors": [{"id": "hero", "role": "protagonist"}],
            "props": [{"id": "key", "kind": "key", "placement": "table", "scale": 0.3}],
            "actions": [{"actor_id": "hero", "name": "reach", "start": 1,
                         "duration": 2, "prop_id": "key"}],
            "shots": [{"start": 0, "duration": 5, "kind": "track",
                       "focus": ["hero", "key"], "motivation": "Follow the hero discovering the key"}],
        })
        self.assertEqual(plan.actions[0].name, "reach")
        self.assertEqual(plan.shots[0].kind, "track")

    def test_unknown_actor_reference_is_rejected(self):
        with self.assertRaisesRegex(ContractError, "unknown actor"):
            ScenePlan.from_mapping({
                "location": "street", "visual": "A car passes",
                "actors": [{"id": "hero"}],
                "actions": [{"actor_id": "villain", "name": "run", "start": 0, "duration": 1}],
            })

    def test_action_cannot_extend_beyond_scene(self):
        with self.assertRaisesRegex(ContractError, "exceeds scene duration"):
            ScenePlan.from_mapping({
                "duration": 2, "location": "street", "visual": "A character runs",
                "actors": [{"id": "hero"}],
                "actions": [{"actor_id": "hero", "name": "run", "start": 1, "duration": 2}],
            })

    def test_moving_shot_requires_motivation(self):
        with self.assertRaisesRegex(ContractError, "needs a motivation"):
            ScenePlan.from_mapping({
                "duration": 3, "location": "street", "visual": "A character looks around",
                "actors": [{"id": "hero"}],
                "shots": [{"start": 0, "duration": 3, "kind": "orbit", "focus": ["hero"]}],
            })

    def test_invalid_prop_scale_is_rejected(self):
        with self.assertRaisesRegex(ContractError, "prop.scale"):
            ScenePlan.from_mapping({
                "location": "room", "visual": "A clock hangs on the wall",
                "props": [{"id": "clock", "kind": "clock", "placement": "wall", "scale": 12}],
            })

    def test_duplicate_actor_ids_are_rejected(self):
        with self.assertRaisesRegex(ContractError, "unique"):
            ScenePlan.from_mapping({
                "location": "room", "visual": "Two characters stand together",
                "actors": [{"id": "hero"}, {"id": "hero"}],
            })

    def test_prop_cannot_be_attached_to_missing_actor(self):
        with self.assertRaisesRegex(ContractError, "unknown actor"):
            ScenePlan.from_mapping({
                "location": "room", "visual": "A character holds a key",
                "actors": [{"id": "hero"}],
                "props": [{"id": "key", "kind": "key", "placement": "hand", "attached_to": "ghost"}],
            })


if __name__ == "__main__":
    unittest.main()
