import json
import tempfile
import unittest
from pathlib import Path
from subprocess import CompletedProcess
from unittest.mock import patch

from video_quality import VideoValidationError, validate_video


def metadata(width=1080, height=1920, audio=True, duration="12.0", fps="30/1"):
    streams = [{
        "codec_type": "video", "codec_name": "h264", "width": width, "height": height,
        "avg_frame_rate": fps, "duration": duration,
    }]
    if audio:
        streams.append({"codec_type": "audio", "codec_name": "aac", "duration": duration})
    return {"streams": streams, "format": {"duration": duration}}


class VideoQualityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "short.mp4"
        self.path.write_bytes(b"x" * 20_000)

    def tearDown(self):
        self.temp.cleanup()

    def run_validation(self, payload, decode_returncode=0, decode_stderr=""):
        results = [
            CompletedProcess([], 0, json.dumps(payload), ""),
            CompletedProcess([], decode_returncode, "", decode_stderr),
        ]
        with patch("video_quality.subprocess.run", side_effect=results):
            return validate_video(self.path, expected_duration=12.0)

    def test_accepts_valid_full_hd_short(self):
        result = self.run_validation(metadata())
        self.assertEqual((result["width"], result["height"]), (1080, 1920))
        self.assertEqual(result["video_codec"], "h264")
        self.assertEqual(result["audio_codec"], "aac")

    def test_rejects_upscaled_low_resolution_source(self):
        with self.assertRaisesRegex(VideoValidationError, "Resolution too low"):
            self.run_validation(metadata(576, 1024))

    def test_rejects_missing_audio(self):
        with self.assertRaisesRegex(VideoValidationError, "no audio"):
            self.run_validation(metadata(audio=False))

    def test_rejects_duration_mismatch(self):
        with self.assertRaisesRegex(VideoValidationError, "Duration mismatch"):
            self.run_validation(metadata(duration="20.0"))

    def test_rejects_decode_errors(self):
        with self.assertRaisesRegex(VideoValidationError, "Full MP4 decode failed"):
            self.run_validation(metadata(), 1, "corrupt packet")

    def test_rejects_wrong_aspect_ratio(self):
        with self.assertRaisesRegex(VideoValidationError, "not 9:16"):
            self.run_validation(metadata(1080, 1800))


if __name__ == "__main__":
    unittest.main()
