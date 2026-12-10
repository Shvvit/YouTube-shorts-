import unittest

from fact_check import compare_claim, keywords


class WikipediaCrossCheckTests(unittest.TestCase):
    def test_keywords_ignore_common_words(self):
        self.assertEqual(keywords("This frog survives freezing in winter"), {"frog", "survives", "freezing", "winter"})

    def test_matching_article_terms_never_auto_approve_a_claim(self):
        result = compare_claim("Glucose shields cells from ice", "Glucose protects cells from freezing and ice damage.")
        self.assertEqual(result["status"], "manual_review")
        self.assertTrue(result["text_overlap_found"])
        self.assertGreaterEqual(result["overlap"], 0.35)

    def test_weak_overlap_requires_manual_review(self):
        result = compare_claim("Glucose shields cells from ice", "A frog lives in a forest and eats insects.")
        self.assertEqual(result["status"], "manual_review")
        self.assertFalse(result["text_overlap_found"])


if __name__ == "__main__":
    unittest.main()
