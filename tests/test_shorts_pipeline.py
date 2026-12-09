import json
import unittest

from shorts_pipeline import (
    DRAFT_SCHEMA, TOPIC_SCHEMA, VISUAL_SCHEMA, REVIEW_SCHEMA, LENGTH_REPAIR_SCHEMA, generate_short, generate_visual_design, pad_slightly_short_narration,
)


def valid_draft():
    scenes=[]
    lines=[
        "The door suddenly swallowed the little red bicycle whole, without making even one sound.",
        "Maya heard her brother shouting from the dark hallway behind the old wooden staircase.",
        "She grabbed a flashlight and followed the strange blue footprints across the dusty floor.",
        "Behind the stairs, a tiny glowing key began spinning faster than a little silver fan.",
        "Her brother pointed toward the locked basement door, trembling and unable to speak.",
        "Maya pushed the key inside and heard distant thunder rolling beneath their feet.",
        "The basement walls opened into an enormous underwater garden filled with glowing plants.",
        "A giant turtle carried her brother across the glowing lake toward a distant lighthouse.",
        "Maya climbed aboard and pulled the golden lever carefully, hoping to bring everyone home.",
        "The garden lights returned, revealing hundreds of floating bicycles circling above their heads.",
    ]
    for i,line in enumerate(lines):
        scenes.append({"text":line,"characters":[{"id":"maya","expression":"shocked","pose":"point"}],
                       "props":["flashlight"] if i==2 else []})
    return {"title":"The Door Beneath The Stairs","rule":"A hidden door leads somewhere impossible.",
            "description":"A strange door changes everything.","tags":["mystery","fantasy","story","3d","shorts"],
            "cast":[{"id":"maya","name":"Maya","species":"human","shirt":"red","pants":"blue",
                     "skin":"light","hat":"none","hat_color":"black"},
                    {"id":"brother","name":"Leo","species":"human","shirt":"green","pants":"brown",
                     "skin":"light","hat":"none","hat_color":"black"}],
            "scenes":scenes}


class GroqPipelineTests(unittest.TestCase):
    def test_schemas_are_task_separated_and_strict(self):
        self.assertIn("topic", TOPIC_SCHEMA["required"])
        self.assertNotIn("world", DRAFT_SCHEMA["required"])
        self.assertIn("text", DRAFT_SCHEMA["properties"]["scenes"]["items"]["required"])
        self.assertIn("world", VISUAL_SCHEMA["required"])
        self.assertIn("approved", REVIEW_SCHEMA["required"])
        self.assertNotIn("repair_instructions", REVIEW_SCHEMA["properties"])
        self.assertIn("scene_texts", LENGTH_REPAIR_SCHEMA["required"])
        for schema in (TOPIC_SCHEMA,DRAFT_SCHEMA,VISUAL_SCHEMA,REVIEW_SCHEMA):
            self.assertIs(schema["additionalProperties"],False)

    def test_slight_narration_shortfall_is_padded_locally_without_api_call(self):
        draft = valid_draft()
        # Set an exact 97-word draft and leave room in one scene for the 3-word suffix.
        words = sum(len(scene["text"].split()) for scene in draft["scenes"])
        self.assertGreaterEqual(words, 100)
        while count := sum(len(scene["text"].split()) for scene in draft["scenes"]):
            if count <= 97:
                break
            for scene in reversed(draft["scenes"]):
                parts = scene["text"].split()
                if len(parts) > 5 and count > 97:
                    parts.pop()
                    scene["text"] = " ".join(parts)
                    count -= 1
        self.assertEqual(sum(len(scene["text"].split()) for scene in draft["scenes"]), 97)
        self.assertTrue(pad_slightly_short_narration(draft))
        total = sum(len(scene["text"].split()) for scene in draft["scenes"])
        self.assertEqual(total, 100)
        self.assertTrue(all(len(scene["text"].split()) <= 16 for scene in draft["scenes"]))

    def test_eleven_word_narration_shortfall_is_repaired_locally(self):
        draft = valid_draft()
        count = sum(len(scene["text"].split()) for scene in draft["scenes"])
        while count > 89:
            changed = False
            for scene in reversed(draft["scenes"]):
                words = scene["text"].split()
                if len(words) > 5 and count > 89:
                    words.pop()
                    scene["text"] = " ".join(words)
                    count -= 1
                    changed = True
                    break
            if not changed:
                self.fail("could not construct short narration fixture")
        self.assertEqual(count, 89)
        self.assertTrue(pad_slightly_short_narration(draft))
        self.assertEqual(sum(len(scene["text"].split()) for scene in draft["scenes"]), 100)
        self.assertTrue(all(len(scene["text"].split()) <= 16 for scene in draft["scenes"]))

    def test_visual_schema_requires_only_visual_and_action(self):
        from shorts_pipeline import VISUAL_SCHEMA
        scene_schema = VISUAL_SCHEMA["properties"]["scenes"]["items"]
        self.assertEqual(set(scene_schema["properties"]), {"visual", "action"})
        self.assertEqual(set(scene_schema["required"]), {"visual", "action"})

    def test_visual_metadata_defaults_when_model_omits_location_and_time(self):
        from shorts_pipeline import complete_visual_scene
        scene = {"location": "unspecified", "time": ""}
        complete_visual_scene(
            scene,
            {"visual": "Sam stands beneath moonlight in a quiet backyard",
             "action": "Sam looks up, surprised"},
            "suburban backyard",
            "day",
        )
        self.assertEqual(scene["location"], "suburban backyard")
        self.assertEqual(scene["time"], "night")

    def test_quality_repair_changes_only_visual_metadata(self):
        topic={"topic":"The impossible underwater garden","premise":"A hidden door opens beneath a staircase.",
               "hook":"What if a basement door opened into an ocean?","genre":"fantasy mystery",
               "setting":"underwater garden","why_compelling":"A familiar place hides an impossible world."}
        draft=valid_draft()
        visuals={"world":"A vast underwater garden beneath an old house, glowing blue plants and golden light.",
                 "visual_style":"Cinematic Roblox game scene with expressive characters and readable lighting.",
                 "scenes":[{"visual":f"Maya near glowing coral pillars and blue garden lanterns, scene {i+1}.",
                            "action":f"Maya carefully examines the glowing object number {i+1}.",
                            "location":"underwater garden","time":"night"}
                           for i in range(10)]}
        repair={"world":"A richly detailed underwater garden beneath an old house.",
                "visual_style":"Consistent Roblox game-cinematic look with clear readable lighting.",
                "scenes":[{"visual":f"Maya beside luminous coral arches and bright garden lanterns, shot {i+1}.",
                           "action":f"Maya reaches toward the glowing object number {i+1}.",
                           "location":"underwater garden","time":"night"}
                          for i in range(10)]}
        responses=[topic,draft,{**visuals,"scenes":visuals["scenes"][:5]},{**visuals,"scenes":visuals["scenes"][5:]},{"approved":False,"issues":["Scene 3 action does not match narration."]},repair]
        calls=[]
        original_text=[scene["text"] for scene in draft["scenes"]]
        original_cast=draft["cast"]
        def fake_call(task,prompt,schema,name,tokens):
            calls.append((task,name,tokens))
            return json.dumps(responses.pop(0))
        def validate(data,check_word_count=True):
            if len(data.get("scenes",[]))!=10: raise ValueError("bad scene count")
            if check_word_count and not 100<=sum(len(x["text"].split()) for x in data["scenes"])<=140:
                raise ValueError("bad narration length")
        result=generate_short([], "en", fake_call, validate, logger=lambda *_:None)
        self.assertEqual(calls[-1][1],"shorts_quality_visual_repair")
        self.assertLessEqual(calls[-1][2],1800)
        self.assertEqual([scene["text"] for scene in result["scenes"]],original_text)
        self.assertEqual(result["cast"],original_cast)
        self.assertEqual(len(result["scenes"]),10)
        self.assertEqual(result["scenes"][0]["location"],"underwater garden")
        self.assertEqual(len(responses),0)


    def test_truncated_visual_batch_is_split_and_retried_in_order(self):
        scenes = [
            {"text": f"spoken beat {i}", "characters": [{"id": "maya"}], "props": []}
            for i in range(5)
        ]
        visual_input = {"topic": {"topic": "test"}, "cast": [],
                        "world_and_style_requirements": "consistent",
                        "scenes": scenes}
        calls = []

        def fake_call(task, prompt, schema, name, tokens):
            payload = json.loads(prompt.split("Input:\n", 1)[1].split(
                "\nReturn only JSON", 1
            )[0])
            count = len(payload["scenes"])
            calls.append((count, tokens))
            if len(calls) == 1:
                raise RuntimeError("Odpowiedź ucięta przez limit tokenów.")
            offset = sum(size for size, _ in calls[1:-1])
            return json.dumps({
                "world": "One consistent test world",
                "visual_style": "Roblox cinematic",
                "scenes": [
                    {"visual": f"Distinct landmark and set details for beat {offset + i}.",
                     "action": f"Actor performs visible beat {offset + i}."}
                    for i in range(count)
                ],
            })

        result = generate_visual_design(
            fake_call, "Direct the story.\\nInput:\n{}\nReturn only JSON matching the visual schema.",
            visual_input, logger=lambda *_: None,
        )
        self.assertEqual(calls, [(5, 1250), (2, 800), (3, 950)])
        self.assertEqual(len(result["scenes"]), 5)
        self.assertEqual(result["scenes"][0]["visual"], "Distinct landmark and set details for beat 0.")
        self.assertEqual(result["scenes"][-1]["visual"], "Distinct landmark and set details for beat 4.")

    def test_incomplete_visual_scene_is_split_and_retried(self):
        scenes = [
            {"text": "spoken beat one", "characters": [{"id": "maya"}], "props": []},
            {"text": "spoken beat two", "characters": [{"id": "maya"}], "props": []},
        ]
        visual_input = {"topic": {"topic": "test"}, "cast": [], "scenes": scenes}
        calls = []

        def fake_call(task, prompt, schema, name, tokens):
            payload = json.loads(prompt.split("Input:\n", 1)[1].split(
                "\nReturn only JSON", 1
            )[0])
            batch = payload["scenes"]
            calls.append(len(batch))
            if len(calls) == 1:
                return json.dumps({
                    "world": "A consistent test world",
                    "visual_style": "Roblox cinematic",
                    "scenes": [
                        {"visual": "Maya stands beside the first landmark.",
                         "action": "Maya points toward the first landmark."},
                        {"visual": "Maya sees the second landmark."},
                    ],
                })
            beat = "one" if batch[0]["text"].endswith("one") else "two"
            return json.dumps({
                "world": "A consistent test world",
                "visual_style": "Roblox cinematic",
                "scenes": [{
                    "visual": f"Maya stands beside the {beat} landmark.",
                    "action": f"Maya points toward the {beat} landmark.",
                }],
            })

        result = generate_visual_design(
            fake_call, "Direct the story.\nInput:\n{}\nReturn only JSON.",
            visual_input, logger=lambda *_: None,
        )
        self.assertEqual(calls, [2, 1, 1])
        self.assertEqual(len(result["scenes"]), 2)
        self.assertTrue(all(scene.get("action") for scene in result["scenes"]))

    def test_local_physical_staging_repair_anchors_door_and_clock(self):
        from shorts_pipeline import repair_physical_staging_locally, visual_quality_issues
        data = {"scenes": [
            {"visual": "Maya stands near the old wooden basement door beneath a dusty staircase and lanterns.",
             "action": "Maya reaches toward the door."},
            {"visual": "Leo watches a clock above the classroom shelves beside the tall window.",
             "action": "Leo points toward the clock."},
        ]}
        repair_physical_staging_locally(data)
        self.assertIn("door set into a wall with visible frame and hinges", data["scenes"][0]["visual"])
        self.assertIn("small wall-mounted clock", data["scenes"][1]["visual"])
        self.assertFalse(visual_quality_issues(data))

    def test_pipeline_calls_four_dedicated_tasks_and_merges_visuals(self):
        topic={"topic":"The impossible underwater garden","premise":"A hidden door opens beneath a staircase.",
               "hook":"What if a basement door opened into an ocean?","genre":"fantasy mystery",
               "setting":"underwater garden","why_compelling":"A familiar place hides an impossible world."}
        draft=valid_draft()
        draft["tags"] = ["mystery"]
        visuals={"world":"A vast underwater garden beneath an old house, glowing blue plants and golden light.",
                 "visual_style":"Cinematic stylized 3D with expressive characters and rich underwater lighting.",
                 "scenes":[{"visual":f"Scene {i+1} with Maya and a distinctive underwater environment.",
                            "action":f"Maya takes action {i+1} and changes the scene outcome.",
                            "location":"underwater garden" if i%2==0 else "basement portal","time":"night","camera":"wide" if i%2==0 else "close"}
                           for i in range(10)]}
        responses=[topic,draft,{**visuals,"scenes":visuals["scenes"][:5]},{**visuals,"scenes":visuals["scenes"][5:]},{"approved":True,"issues":[]}]
        calls=[]
        def fake_call(task,prompt,schema,name,tokens):
            calls.append((task,name,tokens))
            return json.dumps(responses.pop(0))
        def validate(data,check_word_count=True):
            if len(data.get("scenes",[]))!=10: raise ValueError("bad scene count")
            if check_word_count and not 100<=sum(len(x["text"].split()) for x in data["scenes"])<=140:
                raise ValueError("bad narration length")
        result=generate_short([], "en", fake_call, validate, logger=lambda *_:None)
        self.assertEqual([x[0] for x in calls],["topics","script","visuals","visuals","review"])
        self.assertGreaterEqual(calls[1][2], 3000)
        self.assertEqual(calls[-1][2], 900)
        visual_calls = [call for call in calls if call[0] == "visuals"]
        self.assertEqual([call[2] for call in visual_calls], [1250, 1250])
        self.assertGreaterEqual(len(result["tags"]), 5)
        self.assertLessEqual(len(result["tags"]), 8)
        self.assertIn("fantasy mystery", result["tags"])
        self.assertEqual(result["world"],visuals["world"])
        self.assertEqual(result["scenes"][0]["location"],"underwater garden")
        self.assertEqual(result["scenes"][0]["camera"],"wide")
        self.assertEqual(len(responses),0)


if __name__ == "__main__":
    unittest.main()
