import unittest
from frankenstein.contracts import ContractError
from frankenstein.animation import AnimationKey, AnimationTrack, AnimationTimeline

class AnimationTests(unittest.TestCase):
    def track(self, id="walk", start=0, end=2, channel="position_x", actor="hero"):
        return AnimationTrack(id, actor, channel, (AnimationKey(start,0),AnimationKey(end,10)), start,end)
    def test_smooth_interpolation(self):
        timeline=AnimationTimeline([self.track()],["hero"],2)
        self.assertEqual(timeline.evaluate(1)[0].value,5)
    def test_deterministic_evaluation(self):
        timeline=AnimationTimeline([self.track()],["hero"],2)
        self.assertEqual(timeline.evaluate(.7),timeline.evaluate(.7))
    def test_unknown_actor_rejected(self):
        with self.assertRaises(ContractError): AnimationTimeline([self.track(actor="ghost")],["hero"],2)
    def test_overlapping_same_channel_rejected(self):
        second=self.track("second",1,2)
        with self.assertRaises(ContractError): AnimationTimeline([self.track(),second],["hero"],2)
    def test_different_channels_can_overlap(self):
        second=self.track("yaw",0,2,"yaw")
        self.assertEqual(len(AnimationTimeline([self.track(),second],["hero"],2).evaluate(1)),2)
    def test_track_needs_endpoint_keys(self):
        bad=AnimationTrack("bad","hero","yaw",(AnimationKey(.5,0),AnimationKey(2,1)),0,2)
        with self.assertRaises(ContractError): AnimationTimeline([bad],["hero"],2)
    def test_bounds_checked(self):
        with self.assertRaises(ContractError): AnimationTimeline([self.track(end=3)],["hero"],2)
