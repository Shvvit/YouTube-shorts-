import unittest

from scene_director import scene_physical_issues


class ScenePhysicalRulesTests(unittest.TestCase):
    def test_car_is_rejected_inside_bedroom(self):
        scene = {
            "location": "bedroom",
            "visual": "A red car beside the bed and wardrobe",
            "action": "The driver steps out and waves",
            "props": ["car"],
        }
        issues = scene_physical_issues(scene, 1)
        self.assertTrue(any("vehicle is staged in an interior" in issue for issue in issues))

    def test_toy_car_is_allowed_inside(self):
        scene = {
            "location": "bedroom",
            "visual": "A toy car rolls beside the bed and wardrobe",
            "action": "The child pushes the miniature car forward",
            "props": ["toy car"],
        }
        self.assertEqual(scene_physical_issues(scene, 1), [])

    def test_door_requires_wall_or_frame_anchor(self):
        scene = {
            "location": "living room",
            "visual": "A wooden door stands beside the sofa and lamp",
            "action": "The hero opens the door",
            "props": ["door"],
        }
        issues = scene_physical_issues(scene, 1)
        self.assertTrue(any("door has no wall/frame/hinge placement" in issue for issue in issues))

    def test_doorframe_is_valid_anchor(self):
        scene = {
            "location": "living room",
            "visual": "A wooden door sits in a detailed doorframe beside the sofa",
            "action": "The hero opens the hinged door",
            "props": ["door"],
        }
        self.assertEqual(scene_physical_issues(scene, 1), [])

    def test_clock_requires_scale_or_mounting(self):
        scene = {
            "location": "classroom",
            "visual": "A clock hangs above the chalkboard and desks",
            "action": "The minute hand moves quickly",
            "props": ["clock"],
        }
        issues = scene_physical_issues(scene, 1)
        self.assertTrue(any("clock scale or mounting is unclear" in issue for issue in issues))

    def test_wall_clock_is_valid(self):
        scene = {
            "location": "classroom",
            "visual": "A small wall-mounted clock above the chalkboard and desks",
            "action": "The minute hand moves quickly",
            "props": ["clock"],
        }
        self.assertEqual(scene_physical_issues(scene, 1), [])


if __name__ == "__main__":
    unittest.main()
