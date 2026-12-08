import unittest
from frankenstein.contracts import ContractError
from frankenstein.visual_qa import FrameMetrics, inspect_frames

def frame(i, hash_value=None, sharp=50, visible=True):
    return FrameMetrics(i,float(i),1080,1920,sharp,100,.01,.2,visible,hash_value or f"{i:016x}")

class VisualQATests(unittest.TestCase):
    def test_good_frames_pass(self):
        self.assertTrue(inspect_frames([frame(0),frame(1),frame(2)]).passed)
    def test_blurry_frame_fails(self):
        report=inspect_frames([frame(0,sharp=1)])
        self.assertFalse(report.passed)
        self.assertIn("blur",[f.code for f in report.findings])
    def test_missing_subject_fails(self):
        self.assertFalse(inspect_frames([frame(0,visible=False)]).passed)
    def test_wrong_resolution_fails(self):
        bad=FrameMetrics(0,0,576,1024,50,100,.01,.2,True,"abc123")
        self.assertFalse(inspect_frames([bad]).passed)
    def test_repeated_frozen_frames_detected(self):
        frames=[frame(i,"aaaaaaaaaaaaaaaa") for i in range(5)]
        report=inspect_frames(frames)
        self.assertIn("frozen_video",[f.code for f in report.findings])
    def test_bad_hash_rejected(self):
        frames=[frame(0,"bad-hash!"),frame(1,"bad-hash!")]
        with self.assertRaises(ContractError): inspect_frames(frames)
    def test_timestamps_must_increase(self):
        a=frame(0); b=FrameMetrics(1,0,1080,1920,50,100,.01,.2,True,"bbbbbbbbbbbbbbbb")
        with self.assertRaises(ContractError): inspect_frames([a,b])
    def test_no_frames_rejected(self):
        with self.assertRaises(ContractError): inspect_frames([])
