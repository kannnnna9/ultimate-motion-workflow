import subprocess
import tempfile
import unittest
from pathlib import Path

from ump_core import quality


class StaticMotionAuditTests(unittest.TestCase):
    def test_static_six_second_video_flags_pending_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            video = Path(tmp) / "static_6s.mp4"
            subprocess.run(
                [
                    "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                    "-f", "lavfi", "-i", "color=c=#1E293B:s=360x640:r=15:d=6",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(video),
                ],
                check=True,
                timeout=30,
            )
            result = quality.measure_static_seconds(video)
        self.assertEqual(result["status"], "pending_review")
        self.assertGreaterEqual(result["longest_static_streak"], 4.0)
        self.assertLess(result["median_change_ratio"], 0.02)

    def test_dynamic_video_passes_static_check(self):
        with tempfile.TemporaryDirectory() as tmp:
            video = Path(tmp) / "dynamic_5s.mp4"
            subprocess.run(
                [
                    "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                    "-f", "lavfi", "-i", "testsrc2=size=360x640:rate=15:duration=5",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(video),
                ],
                check=True,
                timeout=30,
            )
            result = quality.measure_static_seconds(video)
        self.assertEqual(result["status"], "pass")
        self.assertGreater(result["median_change_ratio"], 0.02)
        self.assertLessEqual(result["longest_static_streak"], 3.0)

    def test_declared_hold_exempts_static_window(self):
        with tempfile.TemporaryDirectory() as tmp:
            video = Path(tmp) / "held_6s.mp4"
            subprocess.run(
                [
                    "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                    "-f", "lavfi", "-i", "color=c=#0F172A:s=360x640:r=15:d=6",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(video),
                ],
                check=True,
                timeout=30,
            )
            result = quality.measure_static_seconds(
                video,
                declared_holds=[{"from": 0.0, "to": 6.0, "change": "subtle narration caption hold"}],
            )
        self.assertEqual(result["status"], "pass")
        self.assertEqual(result["static_seconds"], 0.0)
        self.assertEqual(result["longest_static_streak"], 0.0)
        self.assertTrue(all(w["exempt"] for w in result["windows"]))


if __name__ == "__main__":
    unittest.main()
