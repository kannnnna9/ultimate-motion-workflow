import hashlib
import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ump_core import kit, subtitles, worker
from ump_core.jobs import JobStore


REPO_ROOT = Path(__file__).resolve().parents[1]
SHELL_CSS = REPO_ROOT / "kit" / "ump-shell.css"
KIT_JS = REPO_ROOT / "kit" / "ump-kit.js"
RECORDER_SCRIPT = REPO_ROOT / "scripts" / "record_custom.mjs"


class KitAndSafeZoneTests(unittest.TestCase):
    def test_kit_covers_all_20_registry_styles_with_zero_external_network_or_randomness(self):
        style_ids = kit.load_style_ids(REPO_ROOT)
        self.assertEqual(len(style_ids), 20)
        css_text = SHELL_CSS.read_text(encoding="utf-8")
        js_text = KIT_JS.read_text(encoding="utf-8")

        for sid in style_ids:
            with self.subTest(style_id=sid):
                self.assertIn(f'[data-ump-style="{sid}"]', css_text)
                self.assertRegex(js_text, re.compile(rf"['\"]{re.escape(sid)}['\"]\s*:"))
                self.assertIn(sid, subtitles.KARAOKE_STYLE_THEMES)
                palette = kit.load_style_palette(sid, REPO_ROOT)
                self.assertTrue(palette)

        for label, body in (("ump-shell.css", css_text), ("ump-kit.js", js_text)):
            sanitized = body.replace("http://www.w3.org/2000/svg", "")
            with self.subTest(file=label):
                self.assertNotIn("http://", sanitized)
                self.assertNotIn("https://", sanitized)
                self.assertNotIn("fonts.googleapis", sanitized)
                self.assertIsNone(re.search(r"\b(?:Math\.random|Date\.now)\s*\(", sanitized))

    def test_kit_detection_blob_reading_capture_key_and_style_pinning(self):
        self.assertTrue(kit.html_uses_kit('<link rel="stylesheet" href="kit/ump-shell.css">'))
        self.assertTrue(kit.html_uses_kit('<script src="./kit/ump-kit.js"></script>'))
        self.assertFalse(kit.html_uses_kit("<!doctype html><body>plain</body>"))
        blobs = kit.read_kit_blobs(REPO_ROOT)
        blob_map = dict(blobs)
        self.assertEqual(set(blob_map), {"kit/ump-shell.css", "kit/ump-kit.js"})
        self.assertGreater(len(blob_map["kit/ump-shell.css"]), 500)
        self.assertGreater(len(blob_map["kit/ump-kit.js"]), 2000)

        meta = {"width": 1080, "height": 1920, "fps": 30, "duration_frames": 30}
        with patch.object(worker, "_capture_runtime", return_value={"node": "22", "chrome": "1"}):
            key_no_kit = worker._custom_capture_key(b"<html/>", b"{}", [], None, None, meta, kit_blobs=[])
            key_kit_1 = worker._custom_capture_key(b"<html/>", b"{}", [], None, None, meta, kit_blobs=blobs)
            modified_blobs = [("kit/ump-shell.css", b"changed"), ("kit/ump-kit.js", blob_map["kit/ump-kit.js"])]
            key_kit_2 = worker._custom_capture_key(b"<html/>", b"{}", [], None, None, meta, kit_blobs=modified_blobs)
        self.assertNotEqual(key_no_kit, key_kit_1)
        self.assertNotEqual(key_kit_1, key_kit_2)

        with tempfile.TemporaryDirectory() as tmp:
            store = JobStore(Path(tmp))
            job = store.create("style pin test", mode="autonomous")
            rev_styled = store.revise(job["job_id"], job["rev"], {"style_id": "cyber-hud", "naskah": {"text": "narasi uji"}})
            store.set_stage(job["job_id"], rev_styled["rev"], "naskah_approved")
            written = store.write_composition(job["job_id"], rev_styled["rev"], {
                "html": "<!doctype html><body><script src='kit/ump-kit.js'></script></body>",
                "width": 1080, "height": 1920, "fps": 30, "duration_frames": 30,
                "audio_enabled": False, "subtitles_enabled": False,
            })
            pinned = store.get_revision_payload(job["job_id"], written["rev"])["composition"]
            self.assertEqual(pinned["metadata"].get("style_id"), "cyber-hud")

    def test_browser_renders_kit_shell_components_and_pause_bridged_karaoke(self):
        if os.environ.get("UMP_BROWSER") == "0":
            self.skipTest("browser probes disabled")
        chrome = next(
            (p for p in ("/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser") if Path(p).exists()),
            None,
        )
        if chrome is None:
            self.skipTest("Chrome/Chromium unavailable")

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            kit_dir = ws / "kit"
            kit_dir.mkdir(mode=0o700)
            for rel, blob in kit.read_kit_blobs(REPO_ROOT):
                (ws / rel).write_bytes(blob)

            html_path = ws / "index.html"
            html_path.write_text(
                """<!doctype html><html lang="id"><head><meta charset="utf-8">
                <link rel="stylesheet" href="kit/ump-shell.css">
                <script src="kit/ump-kit.js"></script></head><body>
                <div class="ump-canvas"></div><script>
                const theme = UMPKit.init('flat-vector');
                const sc = UMPKit.createScene({
                  id: 's1', active: true,
                  eyebrow: 'IKLIM INDONESIA',
                  titleHtml: 'Satu Iklim, <span class="hl">Dua Musim</span>',
                  layout: 'two-slot',
                  slotB: UMPKit.compareCards(
                    { icon: 'rain', kicker: 'OKT–MAR', title: 'Musim Hujan', sub: 'Angin basah dari Benua Asia', tone: 'cold' },
                    { icon: 'sun', kicker: 'APR–SEP', title: 'Musim Kemarau', sub: 'Angin kering dari Australia', tone: 'warm' }
                  ),
                  footnote: 'Garis khatulistiwa menjaga suhu tetap hangat'
                });
                function draw(prog) {
                  sc.slotA.replaceChildren(UMPKit.map.asiaAustralia({ monsoon: 'wet-west', windProgress: prog, theme }));
                }
                draw(0.2);
                UMPKit.createTimeline({
                  fps: 30, durationFrames: 90,
                  scenes: [{ el: sc.root, start: 0, end: 3, fadeIn: 0, fadeOut: 0, onSeek: ({ localProgress }) => draw(localProgress) }]
                });
                </script></body></html>""",
                encoding="utf-8",
            )
            audio_sha = hashlib.sha256(b"fixture-voice").hexdigest()
            timeline = {
                "schema_version": 1, "language": "id", "audio_sha256": audio_sha,
                "provider": "whisperx", "model_id": "m", "model_revision": "r",
                "status": "aligned", "duration_ms": 3000,
                "words": [
                    {"id": "w00001", "text": "Musim.", "start_ms": 200, "end_ms": 600, "speaker_id": None, "timing_status": "aligned"},
                    {"id": "w00002", "text": "Hujan", "start_ms": 750, "end_ms": 1400, "speaker_id": None, "timing_status": "aligned"},
                ],
            }
            karaoke_bytes = subtitles.render_karaoke_subtitles(
                timeline, audio_sha256=audio_sha, track_duration_ms=3000, style_id="cyber-hud",
            )
            karaoke_path = ws / "subtitles.json"
            karaoke_path.write_bytes(karaoke_bytes)

            timing_path = ws / "timing.json"
            timing_path.write_text(json.dumps({
                "audio_sha256": audio_sha, "words": timeline["words"], "anchors": [],
            }), encoding="utf-8")

            project_path = ws / "project.json"
            project_path.write_text(json.dumps({
                "width": 1080, "height": 1920, "fps": 30, "duration_frames": 90,
                "audio_enabled": True, "subtitles_enabled": True,
                "subtitle_mode": "web", "subtitle_effect": "karaoke",
                "draws_speech_text": False, "speech_anchors": [],
                "audio_tracks": [{
                    "track_id": "voice", "blob_ref": "V" * 16, "kind": "voice",
                    "sha256": audio_sha, "duration_ms": 3000, "path": "audio/voice.wav",
                    "offset_ms": 0, "trim_start_ms": 0, "trim_end_ms": 3000,
                    "gain_db": 0, "fade_in_ms": 0, "fade_out_ms": 0,
                    "extension": ".wav", "source_format": "wav", "media_type": "audio/wav",
                    "codec": "pcm_s16le", "sample_rate": 16000, "channels": 1,
                    "size_bytes": 1000, "provenance": "test", "rights_status": "unverified",
                }],
            }), encoding="utf-8")

            out_dir = ws / "probes"
            # Seek 0.30s (active w1), 0.68s (150ms gap <= pause_bridge_ms=220ms: bridged pill, no active word), 1.00s (active w2).
            proc = subprocess.run(
                ["node", str(RECORDER_SCRIPT), "--probe-seeks", str(html_path), str(project_path),
                 str(out_dir), "0.30,0.68,1.00", str(timing_path), str(karaoke_path)],
                cwd=str(ws), capture_output=True, text=True, timeout=45,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            report = json.loads(proc.stdout)
            self.assertEqual(report["frames"], 3)
            self.assertEqual(report["karaoke"], {"overlay_count": 1, "closed_shadow_root": True})
            png0 = (out_dir / "seek-00.png").read_bytes()
            png1 = (out_dir / "seek-01.png").read_bytes()
            png2 = (out_dir / "seek-02.png").read_bytes()
            self.assertNotEqual(png0, png1)
            self.assertNotEqual(png1, png2)


if __name__ == "__main__":
    unittest.main()
