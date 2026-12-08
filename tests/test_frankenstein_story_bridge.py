import unittest

from frankenstein.story import StoryBeat, StoryIdea, StoryPlan
from frankenstein.story_bridge import story_to_scene


def sample_story():
    idea = StoryIdea("idea", "The key vanished", "A guard finds a locked vault with no key",
                     "mystery", ("guard", "thief"), ("vault",), ("key", "door"))
    beats = (
        StoryBeat("b1", "hook", 0, 2, "The lock snaps", "The key breaks", ("guard",), ("key",)),
        StoryBeat("b2", "setup", 2, 6, "The guard searches", "The guard searches the desk", ("guard",)),
        StoryBeat("b3", "escalation", 6, 12, "A shadow appears", "The thief emerges", ("guard", "thief"), ("door",)),
        StoryBeat("b4", "twist", 12, 19, "The thief has the key", "The thief reveals the key", ("thief",), ("key",)),
        StoryBeat("b5", "payoff", 19, 25, "The vault opens", "They open the vault", ("guard", "thief"), ("key",)),
    )
    return StoryPlan(idea, 25, beats)


class StoryBridgeTests(unittest.TestCase):
    def test_compiles_story_with_exact_duration_and_cast(self):
        scene = story_to_scene(sample_story())
        self.assertEqual(scene.duration, 25)
        self.assertEqual({actor.id for actor in scene.actors}, {"guard", "thief"})
        self.assertEqual(len(scene.shots), 5)

    def test_preserves_beat_times_and_props(self):
        scene = story_to_scene(sample_story())
        self.assertEqual((scene.actions[0].start, scene.actions[0].duration), (0, 2))
        self.assertEqual({prop.id for prop in scene.props}, {"key", "door"})

    def test_deterministic_output(self):
        self.assertEqual(story_to_scene(sample_story()), story_to_scene(sample_story()))

    def test_invalid_story_is_rejected(self):
        story = sample_story()
        invalid = StoryPlan(story.idea, 25, story.beats[:-1])
        with self.assertRaises(ValueError):
            story_to_scene(invalid)


if __name__ == "__main__":
    unittest.main()
