import unittest

from prepare_visuals import image_query_variants, score_match


class VisualSearchTests(unittest.TestCase):
    def test_russian_federation_has_a_common_name_alias(self):
        variants = image_query_variants(
            "Russian Federation Siberia wilderness aerial", "Siberia"
        )
        self.assertIn("Russia Siberia wilderness aerial", variants)
        self.assertIn("Siberia Russia taiga forest aerial", variants)

    def test_anchor_rejects_a_different_city_even_if_topic_words_overlap(self):
        score = score_match(
            "New York Wall Street skyline",
            "Toronto skyline from CN Tower",
            ["financial district", "city skyline"],
            "Toronto waterfront",
            "New York",
        )
        self.assertEqual(score, 0)

    def test_valid_anchor_and_location_are_scored(self):
        score = score_match(
            "Germany Frankfurt skyline",
            "Frankfurt skyline with river Main",
            ["Frankfurt", "Germany"],
            "Frankfurt city centre",
            "Frankfurt",
        )
        self.assertGreaterEqual(score, 4)


if __name__ == "__main__":
    unittest.main()
