import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


class ReferenceStyleContractTests(unittest.TestCase):
    def test_scene_count_repair_is_bounded_and_validates_repaired_scenes(self):
        source = (ROOT / "shorts_pipeline.py").read_text(encoding="utf-8")
        self.assertIn("def repair_scene_count(", source)
        self.assertIn("exactly {target_count} scenes", source)
        self.assertIn("draft = repair_scene_count(draft, call_task, language, logger)", source)
        self.assertIn("Naprawa liczby scen nie powiodła się", source)
        self.assertIn("at most 16 words", source)

    def test_story_pipeline_targets_reference_style_and_current_word_range(self):
        source = (ROOT / "shorts_pipeline.py").read_text(encoding="utf-8")
        self.assertIn("Roblox gameplay-style", source)
        self.assertIn("100-140 spoken words total", source)
        self.assertIn("target 110-125 words", source)
        self.assertIn("first scene must show the central anomaly", source)

    def test_renderer_does_not_add_unrelated_generic_orb(self):
        source = (ROOT / "engine.html").read_text(encoding="utf-8")
        self.assertNotIn("const glow=sph(storyGroup", source)
        self.assertIn("No unrelated placeholder object", source)
        self.assertIn("return null;", source)
        self.assertNotIn("return 'generic';", source)

    def test_renderer_supports_common_story_critical_props(self):
        source = (ROOT / "engine.html").read_text(encoding="utf-8")
        for kind in ("phone", "clock", "door"):
            self.assertIn("kind==='%s'" % kind, source)
            self.assertIn("%s:'%s'" % (kind, kind), source)

    def test_scene_actions_drive_avatar_poses_and_walk_motion(self):
        source = (ROOT / "engine.html").read_text(encoding="utf-8")
        self.assertIn("if(k===0&&ch.pose==='idle')", source)
        self.assertIn("ch.pose='run'", source)
        self.assertIn("ch.pose='jump'", source)
        self.assertIn("ch.pose='wave'", source)
        self.assertIn("walk|walks|walking|approach", source)
        self.assertIn("back away|retreat|retreats", source)

    def test_action_animation_regexes_use_real_word_boundaries(self):
        source = (ROOT / "engine.html").read_text(encoding="utf-8")
        self.assertNotIn(r")\\b/.test", source)
        self.assertGreaterEqual(source.count(r")\b/.test"), 9)

    def test_story_set_pieces_follow_visual_direction_not_narration_keywords(self):
        source = (ROOT / "engine.html").read_text(encoding="utf-8")
        self.assertIn("const words=[sc.visual,sc.action,sc.location]", source)
        self.assertNotIn("const words=[sc.world,sc.action,sc.visual,sc.text]", source)

    def test_visual_and_review_prompts_require_scene_by_scene_alignment(self):
        source = (ROOT / "shorts_pipeline.py").read_text(encoding="utf-8")
        self.assertIn("numbered shot list", source)
        self.assertIn("same physical event as the narration", source)
        self.assertIn("Check each scene", source)
        self.assertIn("story-to-visual mismatches", source)
        self.assertIn("wrong actors", source)
        self.assertIn("missing story-critical objects", source)

    def test_held_prop_visibility_raycast_targets_the_prop_not_actor(self):
        source = (ROOT / "engine.html").read_text(encoding="utf-8")
        self.assertIn("pointVisible(objectCenter,ch.heldProp)", source)
        self.assertNotIn("pointVisible(objectCenter,ch.root)", source)

    def test_camera_tracks_scene_subject_and_keeps_vertical_framing_stable(self):
        source = (ROOT / "engine.html").read_text(encoding="utf-8")
        self.assertIn("const focusChars=chars.slice(0,cam==='wide'?4:cam==='medium'?2:1)", source)
        self.assertIn("camera.position.set(focusX+drift", source)
        self.assertIn("camera.lookAt(focusX+trackPan*0.22", source)
        self.assertIn("const drift=Math.sin(lt*0.48+i*1.3)*0.12", source)
        self.assertNotIn("const sgn=(i%2?-1:1);camera.rotateZ", source)

    def test_camera_metadata_is_derived_locally_not_required_from_visual_model(self):
        source = (ROOT / "shorts_pipeline.py").read_text(encoding="utf-8")
        self.assertIn('def choose_camera(visual_scene, index):', source)
        self.assertIn('scene["camera"] = choose_camera(visual_scene, index)', source)
        self.assertIn('do NOT output a separate camera field', source)
        self.assertIn('"visual": {"type": "string"}', source)
        self.assertIn('"action": {"type": "string"}', source)
        self.assertNotIn('"location": {"type": "string"', source)
        self.assertNotIn('"time": {"type": "string"', source)
        self.assertIn('Location/time are deliberately not part of the LLM schema', source)
        self.assertIn('Describe time-of-day naturally inside the visual description', source)
        self.assertIn('def complete_visual_scene(scene, visual_scene, fallback_location', source)
        self.assertIn('scene["location"] = fallback_location or "town street"', source)
        self.assertIn('scene["time"] = fallback_time', source)
        self.assertIn('_require_text(visual_scene, ["visual", "action"]', source)
        self.assertIn('fallback = ("medium", "close", "medium", "wide", "medium", "closeup")', source)

    def test_environment_dressing_adds_location_specific_depth_and_night_readability(self):
        engine = (ROOT / "engine.html").read_text(encoding="utf-8")
        self.assertIn("function dressEnvironment(g,loc,time,visual,action,r)", engine)
        self.assertIn("dressEnvironment(group,sc.location,time,sc.visual,sc.action,rnd)", engine)
        self.assertIn("const trim=", engine)
        self.assertIn("row<3", engine)
        self.assertIn("const x=side*(6.5+k*1.6)", engine)
        self.assertIn("hemi.intensity=(interior?1.28:S.hemi*1.18)", engine)
        self.assertIn("interior?4.0:2.55", engine)

    def test_visual_prompt_requires_layered_detailed_and_readable_environments(self):
        source = (ROOT / "shorts_pipeline.py").read_text(encoding="utf-8")
        self.assertIn("at least two set details", source)
        self.assertIn("foreground edge", source)
        self.assertIn("large empty dark", source)
        self.assertIn("Night scenes must remain clearly lit", source)

    def test_visual_prompt_defines_vertical_safe_area_and_camera_stability(self):
        source = (ROOT / "shorts_pipeline.py").read_text(encoding="utf-8")
        self.assertIn("central vertical safe area", source)
        self.assertIn("do not crop faces, feet during movement", source)
        self.assertIn("unmotivated dutch angles", source)

    def test_scene_actions_drive_character_expressions_and_reaction_gestures(self):
        source = (ROOT / "engine.html").read_text(encoding="utf-8")
        self.assertIn("head,face,c,pose:", source)
        self.assertIn("function inferSceneExpression(text, fallback='neutral')", source)
        self.assertIn("ch.expressionTrack=[{p:0,expr:baseExpression}]", source)
        self.assertIn("setFaceExpression(ch,expression)", source)
        self.assertIn("revealEmotion", source)
        self.assertIn("faceTexture(next)", source)
        self.assertIn("ch.pose='facepalm'", source)
        self.assertIn("ch.pose='shrug'", source)
        self.assertIn("ch.pose='cover'", source)

    def test_visual_prompt_requests_distinct_scene_specific_emotions(self):
        source = (ROOT / "shorts_pipeline.py").read_text(encoding="utf-8")
        self.assertIn("do not give every", source)
        self.assertIn("same happy face", source)
        self.assertIn("simple physical gesture", source)

    def test_location_aliases_resolve_specific_roblox_sets(self):
        source = (ROOT / "engine.html").read_text(encoding="utf-8")
        self.assertIn("const locationAliases=[", source)
        self.assertIn("['grocery store','shop']", source)
        self.assertIn("if(loc==='classroom')", source)
        self.assertIn("box(g,13,3.0,0.18,'#315b4a'", source)
        self.assertIn("loc=normalizedLoc.replace(/ /g,'_')", source)

    def test_visual_prompt_requires_concrete_consistent_locations(self):
        source = (ROOT / "shorts_pipeline.py").read_text(encoding="utf-8")
        self.assertIn("concrete, recognizable location", source)
        self.assertIn("same canonical location wording", source)
        self.assertIn("Avoid vague labels", source)

    def test_doors_and_pickups_have_action_driven_interactions(self):
        source = (ROOT / "engine.html").read_text(encoding="utf-8")
        self.assertIn("hinge.rotation.y=-1.15*clamp(t/0.8,0,1)", source)
        self.assertIn("const pickingUp=", source)
        self.assertIn("ch.heldProp.visible=p>0.52", source)
        self.assertIn("ch.arms[1].rotation.x+=0.95*reach", source)
        prompt = (ROOT / "shorts_pipeline.py").read_text(encoding="utf-8")
        self.assertIn("reach-down then lift motion", prompt)
        self.assertIn("around its hinge", prompt)

    def test_story_props_can_be_held_and_are_placed_near_the_action(self):
        source = (ROOT / "engine.html").read_text(encoding="utf-8")
        self.assertIn("function attachHeldProp(ch,kind,armIndex=1)", source)
        self.assertIn("portableKinds=new Set(['phone','book','key','ball'])", source)
        self.assertIn("attachHeldProp(chars[0],first)", source)
        self.assertIn("const leadX=chars[0]?.root.position.x||0", source)
        self.assertNotIn("const slots=[[-4.2,-1.2],[4.2,-1.4]", source)

    def test_emotion_prompt_uses_real_line_breaks_not_literal_backslash_n(self):
        source = (ROOT / "shorts_pipeline.py").read_text(encoding="utf-8")
        slash_n = chr(92) + "n"
        self.assertIn("readable" + chr(10) + "facial emotion", source)
        self.assertNotIn("readable" + slash_n + "facial", source)
        self.assertIn("background." + chr(10) + "Choose a concrete", source)
        self.assertNotIn("background." + slash_n + "Choose", source)


    def test_two_character_dialogue_has_face_to_face_staging_and_listener_reaction(self):
        engine = (ROOT / "engine.html").read_text(encoding="utf-8")
        self.assertIn("const interactionScene=list.length===2", engine)
        self.assertIn("const stageX=twoPersonScene?(k===0?-0.95:0.95):x", engine)
        self.assertIn("ch.pose='talk'", engine)
        self.assertIn("ch.isListener=true", engine)
        self.assertIn("if(ch.isListener)ch.head.rotation.y", engine)
        self.assertIn("talk:{A:[0,6],B:[-35,40]}", engine)
        prompt = (ROOT / "shorts_pipeline.py").read_text(encoding="utf-8")
        self.assertIn("list the speaking character first and the reacting listener second", prompt)
        self.assertIn("natural conversational distance", prompt)
        self.assertIn("distinct fitting reaction", prompt)


    def test_expression_tracks_are_per_actor_and_change_on_story_beats(self):
        engine = (ROOT / "engine.html").read_text(encoding="utf-8")
        self.assertIn("function normalizeExpression(value)", engine)
        self.assertIn("function inferSceneExpression(text, fallback='neutral')", engine)
        self.assertIn("ch.expressionTrack.push({p:0.58,expr:revealEmotion})", engine)
        self.assertIn("if(p>=key.p)expression=key.expr", engine)
        self.assertIn("interactionScene?inferSceneExpression(sceneEmotionText,'neutral'):'neutral'", engine)

    def test_held_props_are_checked_for_visible_hand_contact(self):
        engine = (ROOT / "engine.html").read_text(encoding="utf-8")
        self.assertIn("const interactions=chars.filter(ch=>ch.heldProp&&ch.heldProp.visible)", engine)
        self.assertIn("handAnchor.distanceTo(objectCenter)", engine)
        self.assertIn("checked_interactions", (ROOT / "frankenstein/subject_qa.py").read_text(encoding="utf-8"))

    def test_portable_props_are_handed_between_two_characters(self):
        engine = (ROOT / "engine.html").read_text(encoding="utf-8")
        self.assertIn("offer:{A:[0,6],B:[-62,48]}", engine)
        self.assertIn("receive:{A:[-62,-48],B:[0,6]}", engine)
        self.assertIn("const handoffScene=list.length===2", engine)
        self.assertIn("activeHandoff={object:held,from:chars[0],to:chars[1],fromArm:1,toArm:0}", engine)
        self.assertIn("const transfer=clamp((p-0.18)/0.64,0,1)", engine)
        self.assertIn("const canHold=handoffScene||", engine)
        self.assertIn("sc._handoffScene?'medium'", engine)
        self.assertIn("activeHandoff.to.arms[activeHandoff.toArm].attach(activeHandoff.object)", engine)
        prompt = (ROOT / "shorts_pipeline.py").read_text(encoding="utf-8")
        self.assertIn("the giver first and the receiver second", prompt)
        self.assertIn("one continuous handoff", prompt)
        self.assertIn("do not duplicate the prop", prompt)


if __name__ == "__main__":
    unittest.main()
