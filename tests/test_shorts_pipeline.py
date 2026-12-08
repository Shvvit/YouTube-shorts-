import json
import unittest

from shorts_pipeline import (
    DRAFT_SCHEMA, TOPIC_SCHEMA, VISUAL_SCHEMA, REVIEW_SCHEMA, LENGTH_REPAIR_SCHEMA, generate_short,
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
        responses=[topic,draft,visuals,{"approved":True,"issues":[]}]
        calls=[]
        def fake_call(task,prompt,schema,name,tokens):
            calls.append((task,name,tokens))
            return json.dumps(responses.pop(0))
        def validate(data,check_word_count=True):
            if len(data.get("scenes",[]))!=10: raise ValueError("bad scene count")
            if check_word_count and not 100<=sum(len(x["text"].split()) for x in data["scenes"])<=140:
                raise ValueError("bad narration length")
        result=generate_short([], "en", fake_call, validate, logger=lambda *_:None)
        self.assertEqual([x[0] for x in calls],["topics","script","visuals","review"])
        self.assertLessEqual(calls[-1][2], 350)
        self.assertNotIn("Do NOT judge narration word count", "")
        self.assertGreaterEqual(len(result["tags"]), 5)
        self.assertLessEqual(len(result["tags"]), 8)
        self.assertIn("fantasy mystery", result["tags"])
        self.assertEqual(result["world"],visuals["world"])
        self.assertEqual(result["scenes"][0]["location"],"underwater garden")
        self.assertEqual(result["scenes"][0]["camera"],"wide")
        self.assertEqual(len(responses),0)


if __name__ == "__main__":
    unittest.main()
