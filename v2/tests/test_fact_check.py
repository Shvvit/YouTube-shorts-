import unittest

from fact_check import compare_claim, keywords


class WikipediaCrossCheckTests(unittest.TestCase):
    def test_keywords_ignore_common_words(self):
        self.assertEqual(keywords("This frog survives freezing in winter"), {"frog", "survives", "freezing", "winter"})

    def test_matching_article_terms_are_only_a_corroboration_signal(self):
        result = compare_claim("Glucose shields cells from ice", "Glucose protects cells from freezing and ice damage.")
        self.assertEqual(result["status"], "corroborated")
        self.assertGreaterEqual(result["overlap"], 0.35)

    def test_weak_overlap_requires_manual_review(self):
        result = compare_claim("Glucose shields cells from ice", "A frog lives in a forest and eats insects.")
        self.assertEqual(result["status"], "manual_review")


if __name__ == "__main__":
    unittest.main()
