import unittest
from generate import collect_topic_candidates, is_allowed_source, validate_payload

def payload():
    return {
        "short": {"scenes": [
            {"type": "hook", "text": "Five places bigger than you think"},
            *[{"type": "item", "rank": rank, "title": f"Place {rank}", "text": "A concise verified detail."} for rank in (5,4,3,2,1)],
            {"type": "end", "text": "Which one surprised you?", "sub": "Follow for more comparisons"}
        ]},
        "research": {"topic": "Example ranking", "sources": [
            {"rank": i, "claim": f"Claim {i}", "url": "https://www.britannica.com/", "source_name": "Britannica"}
            for i in range(1,6)
        ]}
    }

class ValidationTests(unittest.TestCase):
    def test_valid_payload_gets_safe_defaults(self):
        short, research = validate_payload(payload())
        self.assertEqual(short["theme"], "volt")
        self.assertTrue(short["progress"])
        self.assertEqual(len(research["sources"]), 5)

    def test_rejects_wrong_countdown(self):
        data = payload()
        data["short"]["scenes"][1]["rank"] = 4
        with self.assertRaisesRegex(ValueError, "Ranking"):
            validate_payload(data)

    def test_rejects_unapproved_sources(self):
        self.assertFalse(is_allowed_source("http://britannica.com/a"))
        self.assertFalse(is_allowed_source("https://random-blog.example/a"))
        self.assertTrue(is_allowed_source("https://www.britannica.com/place/example"))

    def test_rejects_long_item_explanation(self):
        data = payload()
        data["short"]["scenes"][1]["text"] = "This explanation has far too many words and should be rejected because it is not concise enough."
        with self.assertRaisesRegex(ValueError, "6 short words"):
            validate_payload(data)

    def test_fallback_topics_always_exist(self):
        self.assertEqual(len(collect_topic_candidates()["evergreen_fallbacks"]), 8)

if __name__ == "__main__":
    unittest.main()
