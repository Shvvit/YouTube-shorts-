import unittest

from prepare_visuals import image_query_variants, score_match


class VisualSearchTests(unittest.TestCase):
    def test_russian_federation_has_a_common_name_alias(self):
        variants = image_query_variants(
            "Russian Federation Siberia wilderness aerial", "Siberia"
        )
        self.assertIn("Russia Siberia wilderness aerial", variants)
        self.assertIn("Siberia Russia taiga forest aerial", variants)

    def test_city_anchors_have_searchable_fallbacks(self):
        karachi = image_query_variants("Pakistan Karachi skyline crowded streets", "Karachi")
        shanghai = image_query_variants("China Shanghai skyline aerial", "Shanghai")
        self.assertIn("Karachi Pakistan city skyline aerial", karachi)
        self.assertIn("Shanghai China Pudong skyline at night", shanghai)

    def test_new_topic_families_have_broad_image_fallbacks(self):
        electricity = image_query_variants(
            "Central African Republic rural village electricity power lines at dusk"
        )
        pollution = image_query_variants("India countries with highest fine-particle air pollution")
        renewables = image_query_variants("Denmark countries powered most by renewable energy")
        self.assertIn("electricity pylons power lines electrical grid", electricity)
        self.assertIn("air pollution smog haze industrial emissions", pollution)
        self.assertIn("wind turbines solar panels hydroelectric dam", renewables)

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
