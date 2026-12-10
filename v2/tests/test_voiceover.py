import unittest

import numpy as np

from voiceover import pause_audio


class VoiceoverPauseTests(unittest.TestCase):
    def test_half_second_marker_produces_exact_silence(self):
        silence = pause_audio(500, 24000)
        self.assertEqual(len(silence), 12000)
        self.assertTrue(np.all(silence == 0))

    def test_pause_duration_is_bounded(self):
        with self.assertRaises(ValueError):
            pause_audio(10, 24000)
        with self.assertRaises(ValueError):
            pause_audio(500, 0)


if __name__ == "__main__":
    unittest.main()
