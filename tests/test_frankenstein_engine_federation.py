import unittest
from frankenstein.contracts import ContractError
from frankenstein.engine_federation import BACKENDS, Task, route_task, validate_federation

class FederationRegistryTests(unittest.TestCase):
    def test_registry_is_valid_and_free_local(self):
        validate_federation()
        self.assertTrue(all(item.free_local for item in BACKENDS))

    def test_babylon_is_candidate_and_three_is_fallback(self):
        self.assertEqual(route_task(Task.SCENE_RENDER).backend.id, "babylon")
        self.assertEqual(route_task(Task.SCENE_RENDER, installed={"three"}).backend.id, "three")

    def test_never_selects_missing_backend(self):
        with self.assertRaises(ContractError):
            route_task(Task.SCENE_RENDER, installed={"blender"})

    def test_specialist_tasks_are_separated(self):
        self.assertEqual(route_task(Task.ASSET_AUTHORING).backend.id, "blender")
        self.assertEqual(route_task(Task.PHYSICS_BAKE).backend.id, "godot")
        self.assertEqual(route_task(Task.VIDEO_CAPTURE).backend.id, "playwright")
        self.assertEqual(route_task(Task.VIDEO_ENCODE).backend.id, "ffmpeg")
        self.assertEqual(route_task(Task.VIDEO_QA).backend.id, "ffmpeg")

    def test_unknown_task_is_rejected(self):
        with self.assertRaises(ContractError):
            route_task("magic_render")

    def test_backend_choice_is_deterministic(self):
        for _ in range(10):
            self.assertEqual(route_task(Task.SCENE_RENDER).backend.id, "babylon")

if __name__ == "__main__":
    unittest.main()