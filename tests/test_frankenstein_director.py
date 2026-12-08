import math
import unittest
from frankenstein.contracts import ContractError, ScenePlan
from frankenstein.director import DirectorTimeline

def scene(**extra):
    raw = {
        "duration": 4, "location": "test room", "visual": "Two characters meet",
        "actors": [{"id": "hero"}, {"id": "friend"}],
        "actions": [
            {"actor_id": "hero", "name": "walk", "start": 0, "duration": 2},
            {"actor_id": "hero", "name": "wave", "start": 2, "duration": 1}],
        "props": [{"id": "key", "kind": "key", "placement": "hand",
                   "attached_to": "hero", "scale": 0.25}],
    }
    raw.update(extra)
    return ScenePlan.from_mapping(raw)

class DirectorTimelineTests(unittest.TestCase):
    def test_interpolates_position_at_arbitrary_time(self):
        timeline = DirectorTimeline(scene(), {"hero": [
            {"time": 0, "position": [0, 0, 0]},
            {"time": 2, "position": [4, 2, -2]}]})
        hero = next(a for a in timeline.evaluate(1).actors if a.actor_id == "hero")
        self.assertEqual(hero.position, (2.0, 1.0, -1.0))

    def test_action_intervals_are_start_inclusive_end_exclusive(self):
        timeline = DirectorTimeline(scene())
        hero = lambda t: next(a for a in timeline.evaluate(t).actors if a.actor_id == "hero").action
        self.assertEqual(hero(0), "walk")
        self.assertEqual(hero(1.999), "walk")
        self.assertEqual(hero(2), "wave")
        self.assertEqual(hero(3), "idle")

    def test_evaluation_is_deterministic(self):
        timeline = DirectorTimeline(scene(), {"hero": [
            {"time": 0, "position": [1, 0, 0]}, {"time": 4, "position": [5, 0, 0]}]})
        first = timeline.evaluate(2)
        timeline.evaluate(3)
        self.assertEqual(first, timeline.evaluate(2))

    def test_angle_uses_shortest_rotation_path(self):
        timeline = DirectorTimeline(scene(), {"hero": [
            {"time": 0, "position": [0, 0, 0], "yaw": math.radians(179)},
            {"time": 4, "position": [0, 0, 0], "yaw": math.radians(-179)}]})
        yaw = next(a for a in timeline.evaluate(2).actors if a.actor_id == "hero").yaw
        self.assertAlmostEqual(abs(yaw), math.pi, places=5)

    def test_missing_path_produces_stationary_actor(self):
        actor = DirectorTimeline(scene()).evaluate(1).actors[0]
        self.assertEqual(actor.position, (0.0, 0.0, 0.0))
        self.assertEqual(actor.action, "idle")

    def test_unknown_actor_path_is_rejected(self):
        with self.assertRaisesRegex(ContractError, "unknown actors"):
            DirectorTimeline(scene(), {"ghost": [{"time": 0, "position": [0, 0, 0]}]})

    def test_non_increasing_keyframe_times_are_rejected(self):
        with self.assertRaisesRegex(ContractError, "strictly increasing"):
            DirectorTimeline(scene(), {"hero": [
                {"time": 1, "position": [0, 0, 0]},
                {"time": 1, "position": [1, 0, 0]}]})

    def test_non_finite_keyframe_is_rejected(self):
        with self.assertRaisesRegex(ContractError, "finite number"):
            DirectorTimeline(scene(), {"hero": [{"time": float("nan"), "position": [0, 0, 0]}]})

    def test_time_outside_scene_is_rejected(self):
        with self.assertRaisesRegex(ContractError, "between 0 and 4"):
            DirectorTimeline(scene()).evaluate(4.01)

    def test_overlapping_actor_actions_fail_at_overlap_time(self):
        plan = scene(actions=[
            {"actor_id": "hero", "name": "walk", "start": 0, "duration": 2},
            {"actor_id": "hero", "name": "wave", "start": 1, "duration": 2}])
        with self.assertRaisesRegex(ContractError, "overlapping actions"):
            DirectorTimeline(plan).evaluate(1.5)

    def test_props_are_exposed_in_snapshot(self):
        prop = DirectorTimeline(scene()).evaluate(1).props[0]
        self.assertEqual((prop.prop_id, prop.attached_to, prop.scale), ("key", "hero", 0.25))

if __name__ == "__main__":
    unittest.main()
