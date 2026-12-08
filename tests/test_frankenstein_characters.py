import unittest
from frankenstein.contracts import ContractError
from frankenstein.characters import CharacterSpec, EmotionKey, CharacterTimeline, identity_fingerprint

class CharacterTests(unittest.TestCase):
    def character(self):
        return CharacterSpec("hero", "blocky", (("skin","tan"),("top","blue"),("bottom","black")), "blue jacket", ("red cap",))
    def test_identity_fingerprint_stable(self):
        self.assertEqual(identity_fingerprint(self.character()), identity_fingerprint(self.character()))
    def test_emotion_changes_without_identity_change(self):
        timeline = CharacterTimeline(self.character(), [EmotionKey(0,"neutral"), EmotionKey(2,"surprised",.8)], 4)
        state = timeline.evaluate(3)
        self.assertEqual(state.emotion, "surprised")
        self.assertEqual(state.identity_fingerprint, identity_fingerprint(self.character()))
    def test_unknown_emotion_rejected(self):
        with self.assertRaises(ContractError):
            CharacterTimeline(self.character(), [EmotionKey(0,"rage")], 4)
    def test_duplicate_palette_slot_rejected(self):
        bad = CharacterSpec("x","shape",(("skin","tan"),("skin","red")),"coat")
        with self.assertRaises(ContractError): identity_fingerprint(bad)
    def test_unsorted_duplicate_time_rejected(self):
        with self.assertRaises(ContractError):
            CharacterTimeline(self.character(), [EmotionKey(1,"happy"),EmotionKey(1,"sad")], 4)
    def test_time_bounds(self):
        timeline = CharacterTimeline(self.character(), [], 4)
        with self.assertRaises(ContractError): timeline.evaluate(5)
