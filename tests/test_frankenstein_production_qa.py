import unittest
from unittest.mock import patch

from frankenstein.production_qa import (
    ProductionVisualQAError,
    ProductionVisualQASummary,
    require_production_visual_quality,
    validate_production_video,
)
from frankenstein.video_qa import VideoFrameQAReport
from frankenstein.visual_qa import QAReport, QAFinding


def report(findings=()):
    return VideoFrameQAReport(
        source="short.mp4",
        duration=30.0,
        source_width=1080,
        source_height=1920,
        qa=QAReport(not any(f.severity == "error" for f in findings), 12, tuple(findings)),
    )


class ProductionVisualQATests(unittest.TestCase):
    @patch("frankenstein.production_qa.analyze_video")
    def test_passes_clean_render_and_uses_full_hd_vertical_gate(self, analyze):
        analyze.return_value = report()
        result = validate_production_video("short.mp4")
        self.assertTrue(result.passed)
        kwargs = analyze.call_args.kwargs
        self.assertEqual(kwargs["sample_count"], 12)
        self.assertEqual(kwargs["config"].expected_width, 1080)
        self.assertEqual(kwargs["config"].expected_height, 1920)

    @patch("frankenstein.production_qa.analyze_video")
    def test_blocks_blurry_or_frozen_video(self, analyze):
        analyze.return_value = report([
            QAFinding("blur", 3, "error", "frame sharpness below threshold"),
        ])
        with self.assertRaisesRegex(ProductionVisualQAError, "blur@3"):
            require_production_visual_quality("short.mp4")

    @patch("frankenstein.production_qa.analyze_video")
    def test_warnings_are_reported_but_do_not_block(self, analyze):
        analyze.return_value = report([
            QAFinding("exposure", 2, "warning", "frame is too dark or too bright"),
        ])
        result = require_production_visual_quality("short.mp4")
        self.assertTrue(result.passed)
        self.assertEqual(len(result.warnings), 1)

    @patch("frankenstein.production_qa.analyze_video")
    def test_sampling_failure_fails_closed_before_upload(self, analyze):
        from frankenstein.video_qa import VideoFrameQAError
        analyze.side_effect = VideoFrameQAError("ffmpeg unavailable")
        with self.assertRaisesRegex(ProductionVisualQAError, "could not complete"):
            require_production_visual_quality("short.mp4")

    def test_sample_count_is_bounded(self):
        with self.assertRaises(ValueError):
            validate_production_video("short.mp4", sample_count=3)


if __name__ == "__main__":
    unittest.main()
