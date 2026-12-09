import unittest

from frankenstein.subject_qa import (
    SubjectVisibilityError,
    validate_character_visibility_manifest,
)


def sample(time, visible=True, expected=2):
    return {
        "time": time,
        "sceneIndex": 0,
        "expectedCharacters": expected,
        "characters": [
            {"index": index, "visible": visible if index == 0 else False,
             "inFrame": True, "coverage": 0.04 if visible and index == 0 else 0.0}
            for index in range(expected)
        ],
    }


def manifest(samples=None):
    return {
        "schema_version": 1,
        "duration": 3.0,
        "width": 1080,
        "height": 1920,
        "samples": samples if samples is not None else [sample(0), sample(1), sample(2)],
    }


class SubjectVisibilityTests(unittest.TestCase):
    def test_accepts_visible_character_in_every_sample(self):
        report = validate_character_visibility_manifest(manifest(), expected_duration=3.0)
        self.assertEqual(report.checked_samples, 3)
        self.assertEqual(report.visible_samples, 3)
        self.assertEqual(report.warning_samples, 3)

    def test_rejects_sample_with_no_visible_character(self):
        data = manifest([sample(0), sample(1, visible=False), sample(2)])
        with self.assertRaisesRegex(SubjectVisibilityError, "no measurable character"):
            validate_character_visibility_manifest(data)

    def test_rejects_character_outside_frame_even_if_visibility_flag_is_true(self):
        data = manifest()
        data["samples"][1]["characters"][0]["inFrame"] = False
        with self.assertRaisesRegex(SubjectVisibilityError, "no measurable character"):
            validate_character_visibility_manifest(data)

    def test_rejects_tiny_subject(self):
        data = manifest()
        data["samples"][1]["characters"][0]["coverage"] = 0.0001
        with self.assertRaisesRegex(SubjectVisibilityError, "no measurable character"):
            validate_character_visibility_manifest(data)

    def test_rejects_duration_mismatch(self):
        with self.assertRaisesRegex(SubjectVisibilityError, "duration"):
            validate_character_visibility_manifest(manifest(), expected_duration=8.0)

    def test_rejects_non_monotonic_sample_times(self):
        data = manifest([sample(0), sample(0), sample(2)])
        with self.assertRaisesRegex(SubjectVisibilityError, "unordered"):
            validate_character_visibility_manifest(data)

    def test_rejects_invalid_character_metadata(self):
        data = manifest()
        data["samples"][0]["characters"] = []
        with self.assertRaisesRegex(SubjectVisibilityError, "character count"):
            validate_character_visibility_manifest(data)

    def test_rejects_unsupported_manifest(self):
        data = manifest()
        data["schema_version"] = 99
        with self.assertRaisesRegex(SubjectVisibilityError, "schema"):
            validate_character_visibility_manifest(data)

    def test_accepts_visible_prop_in_contact_with_hand(self):
        data = manifest()
        for item in data["samples"]:
            item["interactions"] = [
                {"actorIndex": 0, "armIndex": 1, "visible": True,
                 "inFrame": True, "distance": 0.04}
            ]
        report = validate_character_visibility_manifest(data)
        self.assertEqual(report.checked_interactions, 3)

    def test_rejects_prop_outside_frame(self):
        data = manifest()
        data["samples"][1]["interactions"] = [
            {"actorIndex": 0, "armIndex": 1, "visible": False,
             "inFrame": False, "distance": 0.04}
        ]
        with self.assertRaisesRegex(SubjectVisibilityError, "not visible"):
            validate_character_visibility_manifest(data)

    def test_rejects_broken_hand_to_prop_contact(self):
        data = manifest()
        data["samples"][1]["interactions"] = [
            {"actorIndex": 0, "armIndex": 1, "visible": True,
             "inFrame": True, "distance": 0.8}
        ]
        with self.assertRaisesRegex(SubjectVisibilityError, "contact is broken"):
            validate_character_visibility_manifest(data)


if __name__ == "__main__":
    unittest.main()
