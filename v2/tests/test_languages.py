import unittest
from unittest.mock import Mock

from languages import language_profile, translate_short, validate_translation


class LanguageTests(unittest.TestCase):
    def setUp(self):
        self.short = {"scenes": [
            {"type": "hook", "text": "Five planets are visible.", "seconds": 2.0},
            {"type": "item", "title": "PLANET 1", "text": "It is 150 million km away.", "rank": 1},
        ], "format": "science"}
        self.narration = "Five planets are visible. [PAUSE:500] It is 150 million km away."

    def test_supported_language_profiles(self):
        self.assertEqual(language_profile("ru")["name"], "Russian")
        self.assertEqual(language_profile("pl")["piper_model"], "pl_PL-gosia-medium")
        with self.assertRaises(ValueError):
            language_profile("xx")

    def test_validation_rejects_changed_numeric_claim(self):
        translated = {"scenes": [
            {"type": "hook", "text": "Pięć planet jest widocznych."},
            {"type": "item", "title": "PLANETA 1", "text": "Jest oddalona o 140 milionów km."},
        ]}
        with self.assertRaisesRegex(ValueError, "numeric tokens"):
            validate_translation(self.short, translated)

    def test_validation_rejects_scene_reordering(self):
        translated = {"scenes": [
            {"type": "item", "text": "Planeta."},
            {"type": "hook", "text": "Pięć planet."},
        ]}
        with self.assertRaisesRegex(ValueError, "scene type"):
            validate_translation(self.short, translated)

    def test_english_is_identity_and_does_not_call_api(self):
        result, narration = translate_short(self.short, self.narration, "en")
        self.assertEqual(result, self.short)
        self.assertEqual(narration, self.narration)

    def test_russian_translation_preserves_structure_numbers_and_pause(self):
        translated = {
            "scenes": [
                {"text": "Видно пять планет."},
                {"title": "ПЛАНЕТА 1", "text": "Она находится в 150 миллионах км."},
            ],
            "narration": "Видно пять планет. [PAUSE:500] Она находится в 150 миллионах км.",
        }
        response = Mock()
        response.raise_for_status.return_value = None
        response.json.return_value = {"choices": [{"message": {"content": __import__("json").dumps(translated, ensure_ascii=False)}}]}
        session = Mock()
        session.post.return_value = response
        result, narration = translate_short(
            self.short, self.narration, "ru", api_key="test-key", session=session
        )
        self.assertEqual(result["scenes"][1]["text"], translated["scenes"][1]["text"])
        self.assertEqual(result["scenes"][1]["seconds"], 2.0)
        self.assertIn("[PAUSE:500]", narration)
        self.assertEqual(result["format"], "science")


if __name__ == "__main__":
    unittest.main()
