import json
import subprocess
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

from ump_core import kit, soundscape, tools, worker
from ump_core.jobs import DomainError, JobStore


class SoundscapeUnitTests(unittest.TestCase):
    def test_default_bgm_mood_covers_all_20_styles(self):
        for sid in kit.load_style_ids():
            with self.subTest(style_id=sid):
                mood = soundscape.default_bgm_mood(sid)
                self.assertIn(mood, soundscape.BGM_MOODS)
        self.assertEqual(soundscape.default_bgm_mood(None), "calm-explainer")

    def test_all_bgm_moods_and_sfx_kinds_generate_deterministic_stereo_wavs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for mood in soundscape.BGM_MOODS:
                with self.subTest(mood=mood):
                    p1 = root / f"{mood}_1.wav"
                    p2 = root / f"{mood}_2.wav"
                    meta = soundscape.synthesize_bgm(p1, duration_ms=2500, mood=mood, seed=7)
                    soundscape.synthesize_bgm(p2, duration_ms=2500, mood=mood, seed=7)
                    self.assertEqual(p1.read_bytes(), p2.read_bytes())
                    self.assertEqual(meta["mood"], mood)
                    with wave.open(str(p1), "rb") as w:
                        self.assertEqual(w.getnchannels(), 2)
                        self.assertEqual(w.getsampwidth(), 2)
                        self.assertEqual(w.getframerate(), soundscape.SAMPLE_RATE)
                        frames = w.readframes(w.getnframes())
                    self.assertTrue(any(b != 0 for b in frames))

            for kind in soundscape.SFX_KINDS:
                with self.subTest(sfx_kind=kind):
                    sp = root / f"{kind}.wav"
                    meta = soundscape.synthesize_sfx(sp, kind=kind, seed=3)
                    self.assertEqual(meta["kind"], kind)
                    with wave.open(str(sp), "rb") as w:
                        self.assertEqual(w.getnchannels(), 2)
                        self.assertGreater(w.getnframes(), 0)
                        frames = w.readframes(w.getnframes())
                    self.assertTrue(any(b != 0 for b in frames))

            timeline_wav = root / "sfx_timeline.wav"
            tl_meta = soundscape.synthesize_sfx_timeline(
                timeline_wav, duration_ms=3000,
                cues=[
                    {"at_ms": 150, "kind": "whoosh", "gain_db": -2.0},
                    {"at_ms": 1400, "kind": "pop"},
                    {"at_ms": 2300, "kind": "chime", "gain_db": -4.0},
                ],
                seed=5,
            )
            self.assertEqual(tl_meta["cue_count"], 3)
            with wave.open(str(timeline_wav), "rb") as w:
                self.assertEqual(w.getnchannels(), 2)
                self.assertEqual(w.getnframes(), round(3.0 * soundscape.SAMPLE_RATE))

    def test_soundscape_rejects_invalid_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "bad.wav"
            with self.assertRaises(ValueError):
                soundscape.synthesize_bgm(out, duration_ms=500)
            with self.assertRaises(ValueError):
                soundscape.synthesize_bgm(out, duration_ms=2000, mood="dubstep")
            with self.assertRaises(ValueError):
                soundscape.synthesize_sfx(out, kind="laser")
            with self.assertRaises(ValueError):
                soundscape.synthesize_sfx_timeline(out, duration_ms=2000, cues=[])
            with self.assertRaises(ValueError):
                soundscape.synthesize_sfx_timeline(out, duration_ms=2000, cues=[{"at_ms": 2000, "kind": "pop"}])

    def test_tools_dispatch_synthesize_bgm_and_sfx_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = JobStore(Path(tmp))
            with patch.object(tools, "_store", return_value=store):
                created = json.loads(tools.dispatch("ump_job", {"action": "create", "payload": {"brief": "soundscape test"}}))
                self.assertTrue(created["ok"], created)
                job_id = created["data"]["job_id"]
                rev = created["data"]["rev"]

                bgm_res = json.loads(tools.dispatch("ump_job", {
                    "action": "synthesize_bgm",
                    "payload": {
                        "job_id": job_id, "rev": rev, "track_id": "bgm",
                        "duration_ms": 4000, "style_id": "cyber-hud", "seed": 42,
                    },
                }))
                self.assertTrue(bgm_res["ok"], bgm_res)
                bgm_rec = bgm_res["data"]["audio_library"][0]
                self.assertEqual(bgm_rec["kind"], "music")
                self.assertEqual(bgm_rec["duration_ms"], 4000)
                self.assertEqual(bgm_rec["channels"], 2)
                self.assertIn("tech-pulse", bgm_rec["provenance"])

                sfx_res = json.loads(tools.dispatch("ump_job", {
                    "action": "synthesize_sfx",
                    "payload": {
                        "job_id": job_id, "rev": bgm_res["data"]["rev"], "track_id": "sfx",
                        "duration_ms": 4000,
                        "sfx_cues": [{"at_ms": 200, "kind": "whoosh"}, {"at_ms": 2000, "kind": "pop"}],
                        "seed": 9,
                    },
                }))
                self.assertTrue(sfx_res["ok"], sfx_res)
                self.assertEqual(len(sfx_res["data"]["audio_library"]), 2)
                self.assertEqual(sfx_res["data"]["audio_library"][1]["kind"], "sfx")

    def test_real_ffmpeg_audio_mix_with_sidechain_ducking_and_loudnorm(self):
        import struct

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            video = root / "silent.mp4"
            subprocess.run(
                ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                 "-f", "lavfi", "-i", "color=c=navy:s=1080x1920:r=30:d=3",
                 "-c:v", "libx264", "-pix_fmt", "yuv420p", "-frames:v", "90", str(video)],
                check=True, timeout=30,
            )
            voice_wav = root / "voice.wav"
            bgm_wav = root / "bgm.wav"
            soundscape.synthesize_bgm(bgm_wav, duration_ms=3000, mood="calm-explainer", seed=1)
            # Generate 3s speech-like tone active only between 0.5s and 1.8s.
            subprocess.run(
                ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                 "-f", "lavfi", "-i", "sine=frequency=220:sample_rate=16000:duration=1.3",
                 "-af", "adelay=500|500,apad=whole_dur=3.0,atrim=duration=3.0", str(voice_wav)],
                check=True, timeout=30,
            )
            base_project = {
                "width": 1080, "height": 1920, "fps": 30, "duration_frames": 90,
                "audio_mix": {"normalize": True, "target_lufs": -14.0, "true_peak_db": -1.5, "lra": 11.0, "duck_bgm_db": -12.0},
            }
            tracks = [
                {"track_id": "voice", "kind": "voice", "sample_rate": 16000,
                 "trim_start_ms": 0, "trim_end_ms": 3000, "offset_ms": 0, "gain_db": 0.0, "fade_in_ms": 0, "fade_out_ms": 0},
                {"track_id": "bgm", "kind": "music", "sample_rate": soundscape.SAMPLE_RATE,
                 "trim_start_ms": 0, "trim_end_ms": 3000, "offset_ms": 0, "gain_db": -8.0, "fade_in_ms": 100, "fade_out_ms": 100},
            ]
            out_mp4 = root / "mixed.mp4"
            argv = worker._build_custom_mux_argv(video, [voice_wav, bgm_wav], tracks, out_mp4, base_project)
            subprocess.run(argv, check=True, timeout=60)
            worker._validate_custom_video(
                out_mp4, {"width": 1080, "height": 1920, "fps": 30, "duration_frames": 90},
                deadline=9999999999, audio_enabled=True,
            )

            # Verify sidechain ducking measurably lowers total energy during active sidechain vs non-ducked mix (with normalize=False).
            noduck_wav = root / "noduck.wav"
            duck_wav = root / "duck.wav"
            for dst, duck_db in ((noduck_wav, 0.0), (duck_wav, -14.0)):
                mixed_mp4 = root / f"{dst.stem}.mp4"
                cfg = {"normalize": False, "target_lufs": -14.0, "true_peak_db": -1.5, "lra": 11.0, "duck_bgm_db": duck_db}
                cmd = worker._build_custom_mux_argv(
                    video, [voice_wav, bgm_wav], tracks, mixed_mp4, {**base_project, "audio_mix": cfg},
                )
                subprocess.run(cmd, check=True, timeout=60)
                subprocess.run(
                    ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                     "-i", str(mixed_mp4), "-ac", "1", "-ar", "16000", str(dst)],
                    check=True, timeout=30,
                )

            def _rms(wav_path: Path, start_s: float, end_s: float) -> float:
                with wave.open(str(wav_path), "rb") as w:
                    rate = w.getframerate()
                    w.setpos(round(start_s * rate))
                    raw = w.readframes(round((end_s - start_s) * rate))
                samples = struct.unpack(f"<{len(raw) // 2}h", raw)
                return (sum(s * s for s in samples) / max(1, len(samples))) ** 0.5

            self.assertLess(_rms(duck_wav, 0.7, 1.6), _rms(noduck_wav, 0.7, 1.6))

    def test_duration_boundaries_1s_and_120s(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            p_short = root / "bgm_1s.wav"
            p_long = root / "bgm_120s.wav"
            meta_short = soundscape.synthesize_bgm(p_short, duration_ms=1_000, mood="calm-explainer", seed=1)
            meta_long = soundscape.synthesize_bgm(p_long, duration_ms=120_000, mood="tech-pulse", seed=2)
            self.assertEqual(meta_short["duration_ms"], 1_000)
            self.assertEqual(meta_long["duration_ms"], 120_000)
            self.assertLessEqual(p_long.stat().st_size, 20 * 1024 * 1024)
            with wave.open(str(p_short), "rb") as w_short:
                self.assertEqual(w_short.getnchannels(), 2)
                self.assertEqual(w_short.getnframes(), soundscape.SAMPLE_RATE)
            with wave.open(str(p_long), "rb") as w_long:
                self.assertEqual(w_long.getnchannels(), 2)
                self.assertEqual(w_long.getnframes(), 120 * soundscape.SAMPLE_RATE)


if __name__ == "__main__":
    unittest.main()

