import unittest

from frankenstein.animation import AnimationTimeline
from frankenstein.characters import CharacterSpec, CharacterTimeline, EmotionKey
from frankenstein.composer import compose_scene
from frankenstein.contracts import ContractError, ScenePlan
from frankenstein.world import ActorPlacement, Room, WorldPlan


def fixture():
    scene = ScenePlan.from_mapping({
        "id": "s1", "duration": 10, "location": "room", "visual": "A guard waits",
        "actors": [{"id": "guard"}], "props": [], "actions": [], "shots": [],
    })
    world = WorldPlan(Room("room", 8, 8, 4), actors=(ActorPlacement("guard", (0, 0, 0)),))
    character = CharacterSpec("guard", "blocky", (("skin", "tan"), ("top", "blue")),
                              "blue uniform", ("red cap",))
    return scene, world, character


class ComposerTests(unittest.TestCase):
    def test_valid_bundle(self):
        scene, world, character = fixture()
        self.assertEqual(compose_scene(scene, world, [character]).scene.id, "s1")

    def test_actor_placement_must_match_scene(self):
        scene, world, character = fixture()
        with self.assertRaises(ContractError):
            compose_scene(scene, WorldPlan(world.room), [character])

    def test_character_identity_must_match_scene(self):
        scene, world, character = fixture()
        wrong = CharacterSpec("other", "blocky", (("skin", "tan"), ("top", "blue")),
                              "uniform")
        with self.assertRaises(ContractError):
            compose_scene(scene, world, [wrong])

    def test_emotion_timeline_must_match_identity(self):
        scene, world, character = fixture()
        other = CharacterSpec("guard", "tall", (("skin", "tan"), ("top", "blue")),
                              "uniform")
        timeline = CharacterTimeline(other, [EmotionKey(0, "happy")], 10)
        with self.assertRaises(ContractError):
            compose_scene(scene, world, [character], emotion_timelines=[timeline])

    def test_animation_duration_must_match(self):
        scene, world, character = fixture()
        animation = AnimationTimeline([], ["guard"], 9)
        with self.assertRaises(ContractError):
            compose_scene(scene, world, [character], animation=animation)


if __name__ == "__main__":
    unittest.main()
