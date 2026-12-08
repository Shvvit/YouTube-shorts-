import unittest

from frankenstein.contracts import ContractError
from frankenstein.interactions import Interaction, compile_interactions


def event(id, actor, target, start, duration, requires=()):
    return Interaction(id, actor, "use", target, start, duration, "visible change", requires)


class InteractionTests(unittest.TestCase):
    def test_stable_causal_order(self):
        events = [event("b", "guard", "key", 2, 1, ("a",)), event("a", "guard", "key", 0, 1)]
        result = compile_interactions(events, actor_ids=["guard"], target_ids=["key"], duration=5)
        self.assertEqual([item.id for item in result.ordered], ["a", "b"])

    def test_unknown_actor_rejected(self):
        with self.assertRaises(ContractError):
            compile_interactions([event("a", "ghost", "key", 0, 1)],
                                 actor_ids=["guard"], target_ids=["key"], duration=5)

    def test_unknown_target_rejected(self):
        with self.assertRaises(ContractError):
            compile_interactions([event("a", "guard", "ghost", 0, 1)],
                                 actor_ids=["guard"], target_ids=["key"], duration=5)

    def test_duplicate_id_rejected(self):
        with self.assertRaises(ContractError):
            compile_interactions([event("a", "guard", "key", 0, 1)] * 2,
                                 actor_ids=["guard"], target_ids=["key"], duration=5)

    def test_dependency_must_exist(self):
        with self.assertRaises(ContractError):
            compile_interactions([event("a", "guard", "key", 2, 1, ("missing",))],
                                 actor_ids=["guard"], target_ids=["key"], duration=5)

    def test_dependency_must_finish_before_child(self):
        events = [event("a", "guard", "key", 0, 2), event("b", "guard", "key", 1, 1, ("a",))]
        with self.assertRaises(ContractError):
            compile_interactions(events, actor_ids=["guard"], target_ids=["key"], duration=5)

    def test_actor_overlap_rejected(self):
        events = [event("a", "guard", "key", 0, 2), event("b", "guard", "key", 1, 1)]
        with self.assertRaises(ContractError):
            compile_interactions(events, actor_ids=["guard"], target_ids=["key"], duration=5)

    def test_cycle_rejected(self):
        events = [event("a", "guard", "key", 0, 1, ("b",)), event("b", "guard", "key", 1, 1, ("a",))]
        with self.assertRaises(ContractError):
            compile_interactions(events, actor_ids=["guard"], target_ids=["key"], duration=5)

    def test_out_of_bounds_rejected(self):
        with self.assertRaises(ContractError):
            compile_interactions([event("a", "guard", "key", 4, 2)],
                                 actor_ids=["guard"], target_ids=["key"], duration=5)

    def test_missing_visible_outcome_rejected(self):
        item = Interaction("a", "guard", "touch", "key", 0, 1, " ")
        with self.assertRaises(ContractError):
            compile_interactions([item], actor_ids=["guard"], target_ids=["key"], duration=5)

    def test_two_actors_can_act_at_same_time(self):
        events = [event("a", "guard", "key", 0, 2), event("b", "thief", "door", 0, 2)]
        result = compile_interactions(events, actor_ids=["guard", "thief"],
                                      target_ids=["key", "door"], duration=5)
        self.assertEqual(len(result.ordered), 2)

    def test_schedule_contains_actor_actions(self):
        result = compile_interactions([event("a", "guard", "key", 0, 1)],
                                      actor_ids=["guard"], target_ids=["key"], duration=5)
        self.assertEqual(result.actor_actions, (("guard", 0, 1, "use"),))


if __name__ == "__main__":
    unittest.main()
