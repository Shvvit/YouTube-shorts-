import json
import unittest
from unittest.mock import Mock

from llm_client import call_openai_compatible, extract_json_object


class LLMClientTests(unittest.TestCase):
    def response(self, status, payload=None, text=""):
        result = Mock()
        result.status_code = status
        result.text = text
        result.json.return_value = payload or {}
        return result

    def test_gpt_oss_disables_reasoning_and_returns_json(self):
        success = self.response(200, {"choices": [{"message": {"content": '{"ok": true}'}}]})
        post = Mock(return_value=success)
        result = call_openai_compatible("prompt", "key", "https://api.groq.com/openai/v1",
                                        post=post, logger=lambda *_: None)
        self.assertEqual(result, '{"ok": true}')
        body = post.call_args.kwargs["json"]
        self.assertEqual(body["model"], "openai/gpt-oss-20b")
        self.assertIs(body["include_reasoning"], False)
        self.assertEqual(body["response_format"], {"type": "json_object"})

    def test_json_validate_failed_retries_same_model_without_json_mode(self):
        failed = self.response(400, {"error": {"code": "json_validate_failed", "message": "invalid"}})
        success = self.response(200, {"choices": [{"message": {"content": '{"ok": true}'}}]})
        post = Mock(side_effect=[failed, success])
        result = call_openai_compatible("prompt", "key", "https://api.groq.com/openai/v1",
                                        post=post, logger=lambda *_: None)
        self.assertEqual(result, '{"ok": true}')
        self.assertEqual(post.call_count, 2)
        retry_body = post.call_args.kwargs["json"]
        self.assertNotIn("response_format", retry_body)
        self.assertIs(retry_body["include_reasoning"], False)
        self.assertIn("valid JSON object", retry_body["messages"][0]["content"])

    def test_404_moves_to_next_default_model(self):
        missing = self.response(404, {"error": {"message": "model not found"}})
        success = self.response(200, {"choices": [{"message": {"content": '{"ok": true}'}}]})
        post = Mock(side_effect=[missing, success])
        call_openai_compatible("prompt", "key", "https://api.groq.com/openai/v1",
                               post=post, logger=lambda *_: None)
        self.assertEqual(post.call_count, 2)
        self.assertEqual(post.call_args.kwargs["json"]["model"], "openai/gpt-oss-120b")

    def test_authentication_error_stops_fallback(self):
        unauthorized = self.response(401, {"error": {"message": "bad key"}})
        post = Mock(return_value=unauthorized)
        with self.assertRaisesRegex(RuntimeError, "401"):
            call_openai_compatible("prompt", "key", "https://api.groq.com/openai/v1",
                                   post=post, logger=lambda *_: None)
        self.assertEqual(post.call_count, 1)

    def test_custom_model_is_not_silently_replaced(self):
        missing = self.response(404, {"error": {"message": "model not found"}})
        post = Mock(return_value=missing)
        with self.assertRaisesRegex(RuntimeError, "my-custom-model"):
            call_openai_compatible("prompt", "key", "https://api.groq.com/openai/v1",
                                   model="my-custom-model", post=post, logger=lambda *_: None)
        self.assertEqual(post.call_count, 1)

    def test_extract_json_with_markdown_or_surrounding_text(self):
        self.assertEqual(extract_json_object('```json\n{"x": 1}\n```'), {"x": 1})
        self.assertEqual(extract_json_object('Here is the result:\n{"x": {"y": "}"}}\nDone.'), {"x": {"y": "}"}})


if __name__ == "__main__":
    unittest.main()
