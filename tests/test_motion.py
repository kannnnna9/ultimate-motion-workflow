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
        self.assertEqual(result["camera_only_seconds"], 0.0)
        self.assertEqual(result["suspect_dead_zones"], [])

    def test_camera_drift_over_static_scene_flags_camera_only_dead_zone(self):
        with tempfile.TemporaryDirectory() as tmp:
            video = Path(tmp) / "pan_static_6s.mp4"
            vf = (
                "drawgrid=w=48:h=48:t=4:c=white@0.8,"
                "drawbox=x=120:y=180:w=180:h=280:color=orange:t=fill,"
                "drawbox=x=260:y=560:w=220:h=200:color=cyan:t=fill,"
                "crop=360:640:x='round(n*1.0667)':y='round(n*0.8)'"
            )
            subprocess.run(
                [
                    "ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                    "-f", "lavfi", "-i", "smptebars=s=720x1280:r=15:d=6",
                    "-vf", vf,
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(video),
                ],
                check=True,
                timeout=30,
            )
            result = quality.measure_static_seconds(video)
        self.assertGreaterEqual(result["median_change_ratio"], 0.02)
        self.assertLess(result["median_content_change_ratio"], 0.02)
        self.assertGreaterEqual(result["camera_only_seconds"], 4.0)
        self.assertTrue(
            any(z["kind"] == "camera_only" and z["duration_s"] >= 3.0 for z in result["suspect_dead_zones"]),
            result["suspect_dead_zones"],
        )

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
