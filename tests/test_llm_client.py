import unittest
from unittest.mock import Mock

from llm_client import (
    DEFAULT_GROQ_MODELS,
    SCRIPT_SCHEMA,
    call_openai_compatible,
    extract_json_object,
    normalize_script_visuals,
)


class LLMClientTests(unittest.TestCase):
    def response(self, status, payload=None, text="", headers=None):
        result = Mock()
        result.status_code = status
        result.text = text
        result.headers = headers or {}
        result.json.return_value = payload or {}
        return result

    def success(self, content='{"ok": true}', finish_reason="stop", usage=None):
        return self.response(200, {
            "choices": [{"finish_reason": finish_reason, "message": {"content": content}}],
            "usage": usage or {"prompt_tokens": 900, "completion_tokens": 500, "total_tokens": 1400},
        })

    def test_groq_defaults_to_supported_gpt_oss_only(self):
        self.assertEqual(DEFAULT_GROQ_MODELS, ("openai/gpt-oss-20b", "openai/gpt-oss-120b"))
        self.assertEqual(SCRIPT_SCHEMA["required"], [
            "title", "rule", "description", "world", "visual_style", "tags", "cast", "scenes"
        ])
        cast_item = SCRIPT_SCHEMA["properties"]["cast"]["items"]
        self.assertIn("species", cast_item["properties"])
        self.assertIn("species", cast_item["required"])
        self.assertIs(SCRIPT_SCHEMA["additionalProperties"], False)

    def test_gpt_oss_uses_strict_schema_and_bounded_completion(self):
        success = self.success()
        post = Mock(return_value=success)
        logs = []
        result = call_openai_compatible(
            "short prompt", "key", "https://api.groq.com/openai/v1",
            post=post, logger=lambda *args: logs.append(args), sleep_fn=lambda _: None,
        )
        self.assertEqual(result, '{"ok": true}')
        body = post.call_args.kwargs["json"]
        self.assertEqual(body["model"], "openai/gpt-oss-20b")
        self.assertIs(body["include_reasoning"], False)
        self.assertEqual(body["reasoning_effort"], "low")
        self.assertEqual(body["max_completion_tokens"], 2200)
        self.assertEqual(body["response_format"]["type"], "json_schema")
        self.assertIs(body["response_format"]["json_schema"]["strict"], True)
        self.assertTrue(any("prompt=900" in " ".join(map(str, entry)) for entry in logs))


    def test_task_specific_schema_and_token_budget_are_forwarded(self):
        custom_schema = {"type": "object", "properties": {"topic": {"type": "string"}},
                         "required": ["topic"], "additionalProperties": False}
        post = Mock(return_value=self.success('{"topic":"test"}'))
        call_openai_compatible(
            "topic prompt", "topic-key", "https://api.groq.com/openai/v1",
            post=post, logger=lambda *_: None, sleep_fn=lambda _: None,
            schema=custom_schema, schema_name="shorts_topic", max_completion_tokens=500,
        )
        body = post.call_args.kwargs["json"]
        self.assertEqual(body["response_format"]["json_schema"]["name"], "shorts_topic")
        self.assertEqual(body["response_format"]["json_schema"]["schema"], custom_schema)
        self.assertEqual(body["max_completion_tokens"], 500)
        self.assertEqual(post.call_args.kwargs["headers"]["Authorization"], "Bearer topic-key")

    def test_visual_schema_uses_strings_and_normalizes_unknown_labels(self):
        scene_props = SCRIPT_SCHEMA["properties"]["scenes"]["items"]["properties"]
        self.assertNotIn("enum", scene_props["location"])
        self.assertNotIn("enum", scene_props["time"])
        self.assertNotIn("enum", scene_props["camera"])
        self.assertEqual(scene_props["visual"]["type"], "string")
        self.assertEqual(scene_props["action"]["type"], "string")
        self.assertIn("visual", SCRIPT_SCHEMA["properties"]["scenes"]["items"]["required"])
        self.assertIn("action", SCRIPT_SCHEMA["properties"]["scenes"]["items"]["required"])
        character_props = scene_props["characters"]["items"]["properties"]
        self.assertNotIn("enum", character_props["expression"])
        self.assertNotIn("enum", character_props["pose"])

        script = {"scenes": [{
            "location": "downtown", "time": "morning", "camera": "close-up",
            "characters": [{"expression": "astonished", "pose": "walking"}],
        }]}
        changed = normalize_script_visuals(script)
        self.assertEqual(changed, 4)
        scene = script["scenes"][0]
        self.assertEqual(scene["location"], "downtown")
        self.assertEqual(scene["time"], "day")
        self.assertEqual(scene["camera"], "closeup")
        self.assertEqual(scene["characters"][0]["expression"], "shocked")
        self.assertEqual(scene["characters"][0]["pose"], "run")

    def test_unknown_visual_labels_fall_back_safely(self):
        script = {"scenes": [{
            "location": "moonbase", "time": "midnight-ish", "camera": "drone_orbit",
            "characters": [{"expression": "astonished_mega", "pose": "teleport"}],
        }]}
        normalize_script_visuals(script)
        scene = script["scenes"][0]
        self.assertEqual(scene["location"], "moonbase")
        self.assertEqual(scene["time"], "day")
        self.assertEqual(scene["camera"], "medium")
        self.assertEqual(scene["characters"][0]["expression"], "happy")
        self.assertEqual(scene["characters"][0]["pose"], "idle")

    def test_429_waits_and_retries_same_model(self):
        limited = self.response(429, {
            "error": {"message": "Rate limit reached. Please try again in 3.465s."}
        })
        success = self.success()
        post = Mock(side_effect=[limited, success])
        waits = []
        result = call_openai_compatible(
            "prompt", "key", "https://api.groq.com/openai/v1",
            post=post, logger=lambda *_: None, sleep_fn=waits.append,
        )
        self.assertEqual(result, '{"ok": true}')
        self.assertEqual(post.call_count, 2)
        self.assertAlmostEqual(waits[0], 6.465, places=3)
        self.assertEqual(post.call_args_list[0].kwargs["json"]["model"], "openai/gpt-oss-20b")
        self.assertEqual(post.call_args_list[1].kwargs["json"]["model"], "openai/gpt-oss-20b")

    def test_429_header_takes_priority(self):
        limited = self.response(429, {"error": {"message": "rate limited"}},
                                headers={"retry-after": "5"})
        success = self.success()
        post = Mock(side_effect=[limited, success])
        waits = []
        call_openai_compatible(
            "prompt", "key", "https://api.groq.com/openai/v1",
            post=post, logger=lambda *_: None, sleep_fn=waits.append,
        )
        self.assertEqual(waits, [8.0])

    def test_repeated_429_stops_without_switching_models(self):
        limited = self.response(429, {
            "error": {"message": "Rate limit. Please try again in 1s."}
        })
        post = Mock(return_value=limited)
        with self.assertRaisesRegex(RuntimeError, "Wyczerpano ograniczone ponowienia"):
            call_openai_compatible(
                "prompt", "key", "https://api.groq.com/openai/v1",
                post=post, logger=lambda *_: None, sleep_fn=lambda _: None,
                max_rate_retries=1,
            )
        self.assertEqual(post.call_count, 2)
        self.assertTrue(all(c.kwargs["json"]["model"] == "openai/gpt-oss-20b"
                            for c in post.call_args_list))

    def test_404_moves_to_next_gpt_oss_model(self):
        missing = self.response(404, {"error": {"message": "model not found"}})
        post = Mock(side_effect=[missing, self.success()])
        call_openai_compatible(
            "prompt", "key", "https://api.groq.com/openai/v1",
            post=post, logger=lambda *_: None, sleep_fn=lambda _: None,
        )
        self.assertEqual(post.call_count, 2)
        self.assertEqual(post.call_args.kwargs["json"]["model"], "openai/gpt-oss-120b")

    def test_malformed_json_generation_retries_once_with_stricter_prompt(self):
        malformed = self.response(400, {
            "error": {
                "code": "json_validate_failed",
                "message": "Failed to generate JSON. Please adjust your prompt.",
                "failed_generation": '{"scenes":[{"text":"broken}]',
            }
        })
        success = self.success('{"ok": true}')
        post = Mock(side_effect=[malformed, success])
        logs = []
        result = call_openai_compatible(
            "original story prompt", "key", "https://api.groq.com/openai/v1",
            post=post, logger=lambda *args: logs.append(args), sleep_fn=lambda _: None,
        )
        self.assertEqual(result, '{"ok": true}')
        self.assertEqual(post.call_count, 2)
        first = post.call_args_list[0].kwargs["json"]
        second = post.call_args_list[1].kwargs["json"]
        self.assertEqual(first["model"], second["model"])
        self.assertEqual(second["temperature"], 0.2)
        self.assertIn("RETRY:", second["messages"][1]["content"])
        self.assertIn("valid JSON object", second["messages"][0]["content"])
        self.assertTrue(any("ponawiam raz" in " ".join(map(str, entry)) for entry in logs))

    def test_narration_schema_validation_retries_once_with_scene_count(self):
        invalid = self.response(400, {
            "error": {
                "code": "json_validate_failed",
                "message": "Failed to validate JSON",
                "failed_generation": '{"scene_texts":["too short"]}',
            }
        })
        success = self.success('{"scene_texts":["one","two","three","four","five","six","seven","eight","nine","ten"]}')
        post = Mock(side_effect=[invalid, success])
        prompt = "Return JSON with one key, scene_texts: an array with exactly 10 strings. Total 100-140 words."
        result = call_openai_compatible(
            prompt, "key", "https://api.groq.com/openai/v1",
            post=post, logger=lambda *_: None, sleep_fn=lambda _: None,
            schema={"type": "object", "properties": {"scene_texts": {
                "type": "array", "items": {"type": "string"}}},
                "required": ["scene_texts"], "additionalProperties": False},
            schema_name="shorts_narration_repair", max_completion_tokens=500,
        )
        self.assertEqual(result, '{"scene_texts":["one","two","three","four","five","six","seven","eight","nine","ten"]}')
        self.assertEqual(post.call_count, 2)
        retry = post.call_args_list[1].kwargs["json"]
        self.assertEqual(retry["model"], "openai/gpt-oss-20b")
        self.assertEqual(retry["temperature"], 0.2)
        self.assertEqual(retry["response_format"], {"type": "json_object"})
        self.assertIn("exactly 10 plain strings", retry["messages"][0]["content"])
        self.assertIn("exactly 10 short strings", retry["messages"][1]["content"])

    def test_narration_schema_validation_retry_preserves_non_ten_scene_count(self):
        invalid = self.response(400, {
            "error": {"code": "json_validate_failed", "message": "Failed to validate JSON"}
        })
        success = self.success('{"scene_texts":["a","b"]}')
        post = Mock(side_effect=[invalid, success])
        call_openai_compatible(
            "Return JSON with one key, scene_texts: an array with exactly 12 strings.", "key",
            "https://api.groq.com/openai/v1", post=post,
            logger=lambda *_: None, sleep_fn=lambda _: None,
            schema_name="shorts_narration_repair",
        )
        retry = post.call_args_list[1].kwargs["json"]
        self.assertEqual(retry["response_format"], {"type": "json_object"})
        self.assertIn("exactly 12 plain strings", retry["messages"][0]["content"])
        self.assertIn("exactly 12 short strings", retry["messages"][1]["content"])

    def test_visual_schema_validation_retries_in_json_object_mode(self):
        invalid = self.response(400, {
            "error": {
                "code": "json_validate_failed",
                "message": "Generated JSON does not match the expected schema. jsonschema: '/scenes/1' missing properties: 'action'",
                "failed_generation": '{"scenes":[{"visual":"one","action":"run"},{"visual":"two"}]}',
            }
        })
        success = self.success(
            '{"world":"stormy cliff","visual_style":"Roblox cinematic","scenes":'
            '[{"visual":"wide cliff and lighthouse","action":"Alex runs to the door"},'
            '{"visual":"lantern closeup above rocks","action":"Alex grabs the lantern"}]}'
        )
        post = Mock(side_effect=[invalid, success])
        prompt = (
            'Direct the story.\\nInput:\\n'
            '{"topic":{"topic":"test"},"scenes":[{"text":"beat one"},{"text":"beat two"}]}'
            '\\nReturn only JSON matching the visual schema.'
        )
        result = call_openai_compatible(
            prompt, "visual-key", "https://api.groq.com/openai/v1",
            post=post, logger=lambda *_: None, sleep_fn=lambda _: None,
            schema={"type": "object", "properties": {"world": {"type": "string"}}},
            schema_name="shorts_visuals", max_completion_tokens=800,
        )
        self.assertIn('"action":"Alex grabs the lantern"', result)
        self.assertEqual(post.call_count, 2)
        retry = post.call_args_list[1].kwargs["json"]
        self.assertEqual(retry["response_format"], {"type": "json_object"})
        self.assertIn("exactly 2 objects", retry["messages"][0]["content"])
        self.assertIn("Never omit action", retry["messages"][0]["content"])
        self.assertIn("distinct visual description AND a concrete visible action",
                      retry["messages"][1]["content"])

    def test_schema_error_stops_without_repeating_large_prompt(self):
        invalid = self.response(400, {
            "error": {
                "code": "json_validate_failed",
                "message": "Failed to validate JSON",
                "failed_generation": "truncated output",
            }
        })
        post = Mock(return_value=invalid)
        with self.assertRaisesRegex(RuntimeError, "failed_generation"):
            call_openai_compatible(
                "large prompt", "key", "https://api.groq.com/openai/v1",
                post=post, logger=lambda *_: None, sleep_fn=lambda _: None,
            )
        self.assertEqual(post.call_count, 1)

    def test_authentication_error_stops_fallback(self):
        unauthorized = self.response(401, {"error": {"message": "bad key"}})
        post = Mock(return_value=unauthorized)
        with self.assertRaisesRegex(RuntimeError, "401"):
            call_openai_compatible(
                "prompt", "key", "https://api.groq.com/openai/v1",
                post=post, logger=lambda *_: None, sleep_fn=lambda _: None,
            )
        self.assertEqual(post.call_count, 1)

    def test_custom_model_is_not_silently_replaced(self):
        missing = self.response(404, {"error": {"message": "model not found"}})
        post = Mock(return_value=missing)
        with self.assertRaisesRegex(RuntimeError, "my-custom-model"):
            call_openai_compatible(
                "prompt", "key", "https://api.groq.com/openai/v1",
                model="my-custom-model", post=post, logger=lambda *_: None,
                sleep_fn=lambda _: None,
            )
        self.assertEqual(post.call_count, 1)

    def test_length_finish_reason_is_reported(self):
        post = Mock(return_value=self.success(finish_reason="length"))
        with self.assertRaisesRegex(RuntimeError, "ucięta przez limit tokenów"):
            call_openai_compatible(
                "prompt", "key", "https://api.groq.com/openai/v1",
                post=post, logger=lambda *_: None, sleep_fn=lambda _: None,
            )

    def test_extract_json_with_markdown_or_surrounding_text(self):
        self.assertEqual(extract_json_object('```json\n{"x": 1}\n```'), {"x": 1})
        self.assertEqual(
            extract_json_object('Here is the result:\n{"x": {"y": "}"}}\nDone.'),
            {"x": {"y": "}"}},
        )


if __name__ == "__main__":
    unittest.main()
