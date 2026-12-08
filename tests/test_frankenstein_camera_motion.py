import unittest
from frankenstein.contracts import ContractError
from frankenstein.camera_motion import CameraKey, CameraShot, CameraMotionTimeline

class CameraMotionTests(unittest.TestCase):
    def shot(self):
        return CameraShot("intro",0,4,(CameraKey(0,(0,0,8),(0,1,0)),CameraKey(4,(2,1,6),(0,1,0))),"follow the hero")
    def test_midpoint_smooth(self):
        timeline=CameraMotionTimeline([self.shot()],4)
        state=timeline.evaluate(2)
        self.assertEqual(state.position,(1.0,.5,7.0))
    def test_deterministic(self):
        timeline=CameraMotionTimeline([self.shot()],4)
        self.assertEqual(timeline.evaluate(1.3),timeline.evaluate(1.3))
    def test_empty_shots_rejected(self):
        with self.assertRaises(ContractError): CameraMotionTimeline([],4)
    def test_missing_motivation_rejected(self):
        shot=CameraShot("x",0,4,self.shot().keys,"")
        with self.assertRaises(ContractError): CameraMotionTimeline([shot],4)
    def test_overlap_rejected(self):
        second=CameraShot("b",3,4,(CameraKey(3,(0,0,4),(0,0,0)),CameraKey(4,(0,0,3),(0,0,0))),"reveal")
        with self.assertRaises(ContractError): CameraMotionTimeline([self.shot(),second],4)
    def test_gap_is_not_silently_filled(self):
        first=self.shot()
        second=CameraShot("later",5,6,(CameraKey(5,(0,0,3),(0,0,0)),CameraKey(6,(0,0,2),(0,0,0))),"new scene")
        timeline=CameraMotionTimeline([first,second],6)
        with self.assertRaises(ContractError): timeline.evaluate(4.5)
    def test_time_bounds(self):
        with self.assertRaises(ContractError): CameraMotionTimeline([self.shot()],4).evaluate(5)
