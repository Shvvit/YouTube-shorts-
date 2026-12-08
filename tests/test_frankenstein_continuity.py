import unittest

from frankenstein.characters import CharacterSpec
from frankenstein.continuity import ContinuityFrame, validate_continuity
from frankenstein.contracts import ContractError, ScenePlan


def scene(scene_id, location="room", prop_kind="key"):
    return ScenePlan.from_mapping({
        "id": scene_id, "duration": 5, "location": location, "visual": "Action",
        "actors": [{"id": "guard"}], "props": [{"id": "key", "kind": prop_kind}],
        "actions": [], "shots": [],
    })


def character(outfit="blue uniform"):
    return CharacterSpec("guard", "blocky", (("skin", "tan"), ("top", "blue")),
                         outfit, ("red cap",))


class ContinuityTests(unittest.TestCase):
    def test_stable_identity_and_props(self):
        report = validate_continuity([
            ContinuityFrame(scene("one"), (character(),)),
            ContinuityFrame(scene("two"), (character(),)),
        ])
        self.assertEqual((report.scenes_checked, report.characters_checked, report.props_checked),
                         (2, 1, 1))

    def test_character_redesign_rejected(self):
        with self.assertRaises(ContractError):
            validate_continuity([
                ContinuityFrame(scene("one"), (character(),)),
                ContinuityFrame(scene("two"), (character("green suit"),)),
            ])

    def test_prop_kind_change_rejected(self):
        with self.assertRaises(ContractError):
            validate_continuity([
                ContinuityFrame(scene("one"), (character(),)),
                ContinuityFrame(scene("two", prop_kind="phone"), (character(),)),
            ])

    def test_location_change_requires_transition(self):
        with self.assertRaises(ContractError):
            validate_continuity([
                ContinuityFrame(scene("one"), (character(),)),
                ContinuityFrame(scene("two", location="street"), (character(),)),
            ])

    def test_explicit_location_transition_allowed(self):
        report = validate_continuity([
            ContinuityFrame(scene("one"), (character(),)),
            ContinuityFrame(scene("two", location="street"), (character(),), True),
        ])
        self.assertEqual(report.scenes_checked, 2)

    def test_empty_sequence_rejected(self):
        with self.assertRaises(ContractError):
            validate_continuity([])


if __name__ == "__main__":
    unittest.main()
