import unittest

from frankenstein.camera import (
    CameraConfig, Obstacle, Subject, plan_camera,
)
from frankenstein.contracts import ContractError


class CameraEngineTests(unittest.TestCase):
    def test_single_character_fits_vertical_safe_frame(self):
        plan = plan_camera([Subject("hero", (0, 1, 0), (1, 2, 0.5))])
        self.assertEqual(plan.aspect, 9 / 16)
        self.assertEqual(plan.visible_subjects, ("hero",))
        self.assertGreater(plan.distance, 1)

    def test_two_characters_are_both_included(self):
        plan = plan_camera([
            Subject("hero", (-0.8, 1, 0), (0.8, 2, 0.5)),
            Subject("friend", (0.8, 1, 0), (0.8, 2, 0.5)),
        ], shot="wide")
        self.assertEqual(set(plan.visible_subjects), {"hero", "friend"})

    def test_close_medium_wide_have_increasing_distance(self):
        subject = [Subject("hero", (0, 1, 0), (1, 2, 0.5))]
        close = plan_camera(subject, shot="close").distance
        medium = plan_camera(subject, shot="medium").distance
        wide = plan_camera(subject, shot="wide").distance
        self.assertLess(close, medium)
        self.assertLess(medium, wide)

    def test_blocked_camera_path_is_rejected(self):
        obstacle = Obstacle("wall", (-2, -1, 1), (2, 4, 2))
        with self.assertRaisesRegex(ContractError, "blocked by obstacle"):
            plan_camera([Subject("hero", (0, 1, 0), (1, 2, 0.5))],
                        obstacles=[obstacle])

    def test_side_obstacle_does_not_block_camera(self):
        obstacle = Obstacle("side-wall", (5, 0, 0), (6, 4, 2))
        plan = plan_camera([Subject("hero", (0, 1, 0), (1, 2, 0.5))],
                           obstacles=[obstacle])
        self.assertIn("hero", plan.visible_subjects)

    def test_rejects_empty_subjects(self):
        with self.assertRaisesRegex(ContractError, "at least one subject"):
            plan_camera([])

    def test_rejects_duplicate_subject_ids(self):
        subjects = [Subject("hero", (0, 1, 0), (1, 2, 1)),
                    Subject("hero", (1, 1, 0), (1, 2, 1))]
        with self.assertRaisesRegex(ContractError, "unique"):
            plan_camera(subjects)

    def test_rejects_unsupported_shot_type(self):
        with self.assertRaisesRegex(ContractError, "unsupported camera shot"):
            plan_camera([Subject("hero", (0, 1, 0), (1, 2, 1))], shot="orbit")

    def test_rejects_non_finite_subject_dimensions(self):
        subject = Subject("hero", (0, 1, 0), (1, float("nan"), 1))
        with self.assertRaisesRegex(ContractError, "finite number"):
            plan_camera([subject])

    def test_rejects_impossible_framing(self):
        config = CameraConfig(max_distance=2)
        with self.assertRaisesRegex(ContractError, "distance limit"):
            plan_camera([Subject("giant", (0, 1, 0), (10, 10, 2))],
                        config=config)

    def test_validates_obstacle_bounds(self):
        with self.assertRaisesRegex(ContractError, "invalid bounds"):
            plan_camera([Subject("hero", (0, 1, 0), (1, 2, 1))],
                        obstacles=[Obstacle("broken", (2, 2, 2), (1, 1, 1))])


if __name__ == "__main__":
    unittest.main()
