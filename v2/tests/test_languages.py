import unittest
from unittest.mock import Mock

from languages import language_profile, scale_timeline_for_translation, translate_short, validate_translation
from localize import localized_description


class LanguageTests(unittest.TestCase):
    def setUp(self):
        self.short = {"scenes": [
            {"type": "hook", "text": "Five planets are visible.", "seconds": 2.0},
            {"type": "item", "title": "PLANET 1", "text": "It is 150 million km away.", "rank": 1, "seconds": 2.0},
        ], "format": "science"}
        self.narration = "Five planets are visible. [PAUSE:500] It is 150 million km away."

    def test_russian_description_localizes_headings_and_keeps_source_urls(self):
        original = (
            "The frog that freezes solid (2026-12-12)\n\n"
            "Data source: Curated zoology sources.\n\n"
            "Sources:\n#1 NPS: https://www.nps.gov/kova/learn/nature/wood-frog.htm\n\n"
            "Visual credits (reuse licenses):\n- Photo — CC0 — https://example.org/photo\n"
            "#shorts #facts #ranking\n"
        )
        result = localized_description(original, "Лягушка, которая замерзает", "ru")
        self.assertIn("Лягушка, которая замерзает (2026-12-12)", result)
        self.assertIn("Источник данных:", result)
        self.assertIn("Источники:", result)
        self.assertIn("https://www.nps.gov/kova/learn/nature/wood-frog.htm", result)
        self.assertIn("https://example.org/photo", result)
        self.assertIn("#shorts #факты #наука", result)

    def test_supported_language_profiles(self):
        self.assertEqual(language_profile("ru")["name"], "Russian")
        with self.assertRaises(ValueError):
            language_profile("xx")

    def test_video_title_is_localized_and_numeric_tokens_are_preserved(self):
        concise_scenes = [
            {"type": "hook", "text": "Five planets visible.", "seconds": 2.0},
            {"type": "item", "title": "PLANET 1", "text": "150 million km away.", "rank": 1, "seconds": 2.0},
        ]
        original = {"title": "The frog that freezes solid", "scenes": concise_scenes}
        valid = {"title": "Лягушка, которая замерзает", "scenes": concise_scenes}
        validate_translation(original, valid)
        invalid = {"title": "Лягушка номер 2", "scenes": concise_scenes}
        with self.assertRaisesRegex(ValueError, "video title"):
            validate_translation(original, invalid)

    def test_validation_rejects_changed_numeric_claim(self):
        translated = {"scenes": [
            {"type": "hook", "text": "Pięć planet jest widocznych."},
            {"type": "item", "title": "PLANETA 1", "text": "Jest oddalona o 140 milionów km."},
        ]}
        with self.assertRaisesRegex(ValueError, "numeric tokens"):
            validate_translation(self.short, translated)

    def test_validation_rejects_long_localized_item_caption(self):
        translated = {"scenes": [
            {"type": "hook", "text": "Pięć planet jest widocznych."},
            {"type": "item", "title": "PLANETA 1", "text": "To jest 150 bardzo daleko od naszej planety."},
        ]}
        with self.assertRaisesRegex(ValueError, "exceeds five words"):
            validate_translation(self.short, translated)

    def test_validation_rejects_scene_reordering(self):
        translated = {"scenes": [
            {"type": "item", "text": "Planeta."},
            {"type": "hook", "text": "Pięć planet."},
        ]}
        with self.assertRaisesRegex(ValueError, "scene type"):
            validate_translation(self.short, translated)

    def test_timeline_scales_with_translation_length_and_keeps_pause_out_of_ratio(self):
        translated = {"scenes": [
            {"type": "hook", "text": "Короткий хук", "seconds": 5.0},
            {"type": "end", "text": "Подписывайтесь", "seconds": 6.0},
        ]}
        result = scale_timeline_for_translation(
            {"scenes": [{"seconds": 5.0}, {"seconds": 6.0}]},
            translated,
            "Hello. [PAUSE:500] Goodbye.",
            "Привет. [PAUSE:500] Пока.",
        )
        self.assertLess(sum(s["seconds"] for s in result["scenes"]), 11.0)
        self.assertGreater(sum(s["seconds"] for s in result["scenes"]), 8.0)
        self.assertEqual(translated["scenes"][0]["seconds"], 5.0)

    def test_timeline_rejects_extreme_translation_expansion(self):
        with self.assertRaisesRegex(ValueError, "too much"):
            scale_timeline_for_translation(
                {"scenes": [{"seconds": 10.0}]},
                {"scenes": [{"seconds": 10.0}]},
                "A short line.",
                "Это чрезвычайно длинный перевод, который намного длиннее исходного текста и не поместится.",
            )

    def test_english_is_identity_and_does_not_call_api(self):
        result, narration = translate_short(self.short, self.narration, "en")
        self.assertEqual(result, self.short)
        self.assertEqual(narration, self.narration)

    def test_api_retries_without_optional_controls_after_bad_request(self):
        translated = {
            "scenes": [
                {"text": "Видно пять планет."},
                {"title": "ПЛАНЕТА 1", "text": "Она в 150 миллионах км."},
            ],
            "narration": "Видно пять планет. [PAUSE:500] Она в 150 миллионах км.",
        }
        rejected = Mock()
        rejected.status_code = 400
        rejected.text = "unsupported response format"
        accepted = Mock()
        accepted.status_code = 200
        accepted.json.return_value = {"choices": [{"message": {"content": __import__("json").dumps(translated, ensure_ascii=False)}}]}
        session = Mock()
        session.post.side_effect = [rejected, accepted]
        result, _ = translate_short(self.short, self.narration, "ru", api_key="test-key", session=session)
        self.assertEqual(result["scenes"][1]["text"], translated["scenes"][1]["text"])
        self.assertEqual(session.post.call_count, 2)
        fallback_body = session.post.call_args.kwargs["json"]
        self.assertNotIn("response_format", fallback_body)

    def test_long_caption_gets_one_stricter_translation_retry(self):
        def mock_response(text):
            payload = {
                "scenes": [
                    {"text": "Видно пять планет."},
                    {"title": "ПЛАНЕТА 1", "text": text},
                ],
                "narration": "Видно пять планет. [PAUSE:500] Она в 150 миллионах км.",
            }
            response = Mock()
            response.status_code = 200
            response.json.return_value = {"choices": [{"message": {"content": __import__("json").dumps(payload, ensure_ascii=False)}}]}
            return response
        session = Mock()
        session.post.side_effect = [
            mock_response("Она находится в 150 миллионах километров от нас."),
            mock_response("Она в 150 миллионах км."),
        ]
        result, _ = translate_short(self.short, self.narration, "ru", api_key="test-key", session=session)
        self.assertEqual(result["scenes"][1]["text"], "Она в 150 миллионах км.")
        self.assertEqual(session.post.call_count, 2)

    def test_translation_rejects_changed_pause_duration(self):
        translated = {
            "scenes": [
                {"text": "Видно пять планет."},
                {"title": "ПЛАНЕТА 1", "text": "Она в 150 миллионах км."},
            ],
            "narration": "Видно пять планет. [PAUSE:300] Она в 150 миллионах км.",
        }
        response = Mock()
        response.status_code = 200
        response.json.return_value = {"choices": [{"message": {"content": __import__("json").dumps(translated, ensure_ascii=False)}}]}
        session = Mock()
        session.post.return_value = response
        with self.assertRaisesRegex(ValueError, "pause markers"):
            translate_short(self.short, self.narration, "ru", api_key="test-key", session=session)

    def test_footer_and_comparison_label_are_localized(self):
        source = {
            "footer": "Sources in description 2026",
            "scenes": [
                {"type": "item", "title": "PLANET 1", "text": "150 million km",
                 "comparison": {"label": "SHARE OF #1", "valueLabel": "50%", "ratio": 0.5}},
            ],
        }
        localized = {
            "footer": "Источники в описании 2026",
            "scenes": [
                {"title": "ПЛАНЕТА 1", "text": "150 миллионов км", "comparison_label": "ДОЛЯ ОТ #1"},
            ],
            "narration": "Планета находится в 150 миллионах км.",
        }
        response = Mock()
        response.status_code = 200
        response.json.return_value = {"choices": [{"message": {"content": __import__("json").dumps(localized, ensure_ascii=False)}}]}
        session = Mock()
        session.post.return_value = response
        result, _ = translate_short(source, "Planet is 150 million km away.", "ru", api_key="test-key", session=session)
        self.assertEqual(result["footer"], localized["footer"])
        self.assertEqual(result["scenes"][0]["comparison"]["label"], "ДОЛЯ ОТ #1")
        self.assertEqual(result["scenes"][0]["comparison"]["valueLabel"], "50%")

    def test_long_caption_retries_at_most_four_times_then_fails_closed(self):
        def response(text):
            payload = {
                "scenes": [
                    {"text": "Видно пять планет."},
                    {"title": "ПЛАНЕТА 1", "text": text},
                ],
                "narration": "Видно пять планет. [PAUSE:500] Она в 150 миллионах км.",
            }
            item = Mock()
            item.status_code = 200
            item.json.return_value = {"choices": [{"message": {"content": __import__("json").dumps(payload, ensure_ascii=False)}}]}
            return item
        session = Mock()
        session.post.side_effect = [
            response("Она находится в 150 миллионах километров от нас."),
            response("Она находится в 150 миллионах километров от нас."),
            response("Она находится в 150 миллионах километров от нас."),
            response("Она находится в 150 миллионах километров от нас."),
            response("Она находится в 150 миллионах километров от нас."),
        ]
        with self.assertRaisesRegex(ValueError, "exceeds five words"):
            translate_short(self.short, self.narration, "ru", api_key="test-key", session=session)
        self.assertEqual(session.post.call_count, 5)

    def test_russian_translation_preserves_structure_numbers_and_pause(self):
        translated = {
            "scenes": [
                {"text": "Видно пять планет."},
                {"title": "ПЛАНЕТА 1", "text": "Она в 150 миллионах км."},
            ],
            "narration": "Видно пять планет. [PAUSE:500] Она в 150 миллионах км.",
        }
        response = Mock()
        response.status_code = 200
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
