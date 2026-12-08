import unittest

from frankenstein.contracts import ContractError
from frankenstein.story import (
    StoryBeat, StoryIdea, StoryPlan, find_duplicate, score_story,
    similarity, validate_story,
)


def sample():
    idea = StoryIdea("idea-1", "The missing key", "A guard locks a treasure room but the key vanishes",
                     "mystery", ("guard", "thief"), ("vault",), ("key", "chest"))
    beats = (
        StoryBeat("b1", "hook", 0, 2, "The vault door slams shut", "A key snaps in the lock", ("guard",), ("key",)),
        StoryBeat("b2", "setup", 2, 7, "The guard searches the room", "The guard checks the empty hook", ("guard",)),
        StoryBeat("b3", "escalation", 7, 14, "A shadow moves behind the chest", "The thief crawls out", ("guard", "thief"), ("chest",)),
        StoryBeat("b4", "twist", 14, 21, "The thief returns the key", "The thief reveals it was in the guard's pocket", ("guard", "thief"), ("key",)),
        StoryBeat("b5", "payoff", 21, 28, "The guard was the thief's accomplice", "They open the vault together", ("guard", "thief"), ("key",)),
    )
    return StoryPlan(idea, 30, beats)


class StoryTests(unittest.TestCase):
    def test_valid_story_scores_deterministically(self):
        plan = sample()
        self.assertEqual(score_story(plan), score_story(plan))
        self.assertGreaterEqual(score_story(plan).total, 0)

    def test_wrong_beat_order_rejected(self):
        plan = sample()
        beats = (plan.beats[1],) + plan.beats[1:]
        with self.assertRaises(ContractError):
            validate_story(StoryPlan(plan.idea, plan.duration, beats))

    def test_hook_must_start_immediately(self):
        plan = sample()
        beats = (StoryBeat("b1", "hook", 1, 4, "Late hook", "Door slams", ("guard",)),) + plan.beats[1:]
        with self.assertRaises(ContractError):
            validate_story(StoryPlan(plan.idea, plan.duration, beats))

    def test_hook_must_land_within_three_seconds(self):
        plan = sample()
        beats = (StoryBeat("b1", "hook", 0, 4, "Hook", "Door slams", ("guard",)),) + plan.beats[1:]
        with self.assertRaises(ContractError):
            validate_story(StoryPlan(plan.idea, plan.duration, beats))

    def test_gaps_rejected(self):
        plan = sample()
        beats = (plan.beats[0], StoryBeat("b2", "setup", 6, 8, "Search", "Guard searches", ("guard",))) + plan.beats[2:]
        with self.assertRaises(ContractError):
            validate_story(StoryPlan(plan.idea, plan.duration, beats))

    def test_unknown_actor_rejected(self):
        plan = sample()
        beats = (StoryBeat("b1", "hook", 0, 2, "Hook", "Action", ("ghost",)),) + plan.beats[1:]
        with self.assertRaises(ContractError):
            validate_story(StoryPlan(plan.idea, plan.duration, beats))

    def test_duplicate_beat_id_rejected(self):
        plan = sample()
        beats = (plan.beats[0],) + (plan.beats[0],) + plan.beats[2:]
        with self.assertRaises(ContractError):
            validate_story(StoryPlan(plan.idea, plan.duration, beats))

    def test_overlap_rejected(self):
        plan = sample()
        beats = (plan.beats[0], StoryBeat("b2", "setup", 1, 8, "Search", "Guard searches", ("guard",))) + plan.beats[2:]
        with self.assertRaises(ContractError):
            validate_story(StoryPlan(plan.idea, plan.duration, beats))

    def test_excessive_duration_rejected(self):
        plan = sample()
        with self.assertRaises(ContractError):
            validate_story(StoryPlan(plan.idea, 90, plan.beats))

    def test_beat_without_actor_rejected(self):
        plan = sample()
        beats = (StoryBeat("b1", "hook", 0, 2, "Hook", "Door slams"),) + plan.beats[1:]
        with self.assertRaises(ContractError):
            validate_story(StoryPlan(plan.idea, plan.duration, beats))

    def test_similarity_is_order_independent(self):
        self.assertEqual(similarity("A guard opens the vault", "vault opens guard"), 1.0)

    def test_empty_similarity_is_zero(self):
        self.assertEqual(similarity("", ""), 0.0)

    def test_duplicate_idea_detected(self):
        plan = sample()
        self.assertIsNotNone(find_duplicate(plan.idea, [plan.idea]))

    def test_different_idea_not_duplicate(self):
        plan = sample()
        other = StoryIdea("other", "Space race", "A pilot escapes a collapsing moon base", "sci-fi",
                          ("pilot",), ("moon",))
        self.assertIsNone(find_duplicate(other, [plan.idea]))

    def test_duplicate_lowers_originality(self):
        plan = sample()
        score = score_story(plan, [plan.idea])
        self.assertEqual(score.originality, 25)

    def test_maximum_cast_enforced(self):
        plan = sample()
        idea = StoryIdea("big", "Big cast", "A premise", "drama",
                         ("a", "b", "c", "d", "e"), ("room",))
        with self.assertRaises(ContractError):
            validate_story(StoryPlan(idea, plan.duration, plan.beats))


if __name__ == "__main__":
    unittest.main()
