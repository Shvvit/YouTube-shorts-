import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from frankenstein.video_qa import (
    VideoFrameQAError, analyze_video, measure_frame,
)


class VideoFrameMetricTests(unittest.TestCase):
    def test_measurement_returns_real_metrics_and_no_fake_subject_detection(self):
        image = Image.new("RGB", (160, 280), "white")
        draw = ImageDraw.Draw(image)
        draw.rectangle((30, 40, 130, 240), fill="black")
        result = measure_frame(image, index=0, timestamp=0.5,
                               source_width=1080, source_height=1920)
        self.assertEqual((result.width, result.height), (1080, 1920))
        self.assertIsNone(result.subject_coverage)
        self.assertIsNone(result.subject_visible)
        self.assertEqual(len(result.perceptual_hash), 16)
        self.assertGreater(result.sharpness, 0)

    def test_missing_video_rejected(self):
        with self.assertRaises(VideoFrameQAError):
            analyze_video("this-file-does-not-exist.mp4")


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"),
                     "FFmpeg/ffprobe are not installed")
class FFmpegVideoAdapterTests(unittest.TestCase):
    def test_samples_frames_from_a_real_generated_mp4(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "sample.mp4"
            subprocess.run([
                shutil.which("ffmpeg"), "-v", "error", "-y",
                "-f", "lavfi", "-i", "testsrc2=size=320x568:rate=8:duration=3",
                "-c:v", "libx264", "-pix_fmt", "yuv420p", "-an", str(path),
            ], check=True, capture_output=True)
            report = analyze_video(path, sample_count=3, preview_width=160)
            self.assertEqual(report.source_width, 320)
            self.assertEqual(report.source_height, 568)
            self.assertEqual(report.qa.checked_frames, 3)
            self.assertFalse(report.subject_detection_available)
            self.assertTrue(report.qa.passed, report.qa.findings)


if __name__ == "__main__":
    unittest.main()
