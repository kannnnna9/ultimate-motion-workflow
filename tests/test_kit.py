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

    def _stage_and_eval_html(self, html_text: str, fn):
        if os.environ.get("UMP_BROWSER") == "0":
            self.skipTest("browser probes disabled")
        chrome = next(
            (p for p in ("/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser") if Path(p).exists()),
            None,
        )
        if chrome is None:
            self.skipTest("Chrome/Chromium unavailable")
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            self.skipTest("playwright unavailable")

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp)
            (ws / "kit").mkdir(mode=0o700)
            for rel, blob in kit.read_kit_blobs(REPO_ROOT):
                (ws / rel).write_bytes(blob)
            html_path = ws / "index.html"
            html_path.write_text(html_text, encoding="utf-8")
            with sync_playwright() as p:
                browser = p.chromium.launch(executable_path=chrome, headless=True, args=["--no-sandbox"])
                try:
                    page = browser.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
                    page.goto(html_path.as_uri(), wait_until="load")
                    return fn(page, ws)
                finally:
                    browser.close()

    def test_frame_zero_is_not_blank(self):
        blank_html = """<!doctype html><html><head>
        <link rel="stylesheet" href="kit/ump-shell.css"><script src="kit/ump-kit.js"></script>
        </head><body><div class="ump-canvas"></div><script>UMPKit.init('flat-vector');</script></body></html>"""
        blank_png = self._stage_and_eval_html(blank_html, lambda pg, _ws: pg.screenshot())

        scene_html = """<!doctype html><html><head>
        <link rel="stylesheet" href="kit/ump-shell.css"><script src="kit/ump-kit.js"></script>
        </head><body><div class="ump-canvas"></div><script>
        const theme = UMPKit.init('flat-vector');
        const sc = UMPKit.createScene({
          id: 's0', eyebrow: 'BAB 1', title: 'Sumbu Bumi Miring',
          slotA: UMPKit.science.earthTilt({ progress: 0.4, theme }),
        });
        UMPKit.createTimeline({ fps: 30, durationFrames: 120, scenes: [{ el: sc.root, start: 0, end: 4 }] });
        </script></body></html>"""

        def _check_scene(pg, _ws):
            info = pg.evaluate("""() => {
              const s = document.querySelector('#s0');
              const cs = getComputedStyle(s);
              return { opacity: cs.opacity, visibility: cs.visibility, svgW: s.querySelector('svg').getBoundingClientRect().width };
            }""")
            shot = pg.screenshot()
            return info, shot

        scene_info, scene_png = self._stage_and_eval_html(scene_html, _check_scene)
        self.assertEqual(scene_info["opacity"], "1")
        self.assertEqual(scene_info["visibility"], "visible")
        self.assertGreater(scene_info["svgW"], 400)
        self.assertNotEqual(scene_png, blank_png)
        self.assertGreater(len(scene_png), len(blank_png) + 4000)

        world_html = """<!doctype html><html><head>
        <link rel="stylesheet" href="kit/ump-shell.css"><script src="kit/ump-kit.js"></script>
        </head><body><div class="ump-canvas"></div><script>
        const w = UMPKit.createWorld({ style: 'flat-vector' });
        w.atmosphere('space');
        const hero = w.layer({ id: 'hero', depth: 1.0 });
        w.camera.key(0, { x: 540, y: 800, zoom: 1.0 }).hold(0, 2, { change: 'earth glow reveals' });
        w.beat({ start: 0, end: 4, onSeek: ({ localProgress }) => hero.replaceChildren(UMPKit.science.earthTilt({ progress: Math.max(0.4, localProgress) })) });
        w.mountTimeline({ fps: 30, durationFrames: 120 });
        </script></body></html>"""

        def _check_world(pg, _ws):
            info = pg.evaluate("""() => {
              const svg = document.querySelector('[data-layer-id="hero"] svg');
              return { w: svg ? svg.getBoundingClientRect().width : 0, holds: window.UMP.getHolds() };
            }""")
            return info, pg.screenshot()

        world_info, world_png = self._stage_and_eval_html(world_html, _check_world)
        self.assertGreater(world_info["w"], 500)
        self.assertEqual(len(world_info["holds"]), 1)
        self.assertNotEqual(world_png, blank_png)
        self.assertGreater(len(world_png), len(blank_png) + 4000)

    def test_footnote_renders_below_slot_b(self):
        html = """<!doctype html><html><head>
        <link rel="stylesheet" href="kit/ump-shell.css"><script src="kit/ump-kit.js"></script>
        </head><body><div class="ump-canvas"></div><script>
        const theme = UMPKit.init('flat-vector');
        UMPKit.createScene({
          id: 's1', active: true, eyebrow: 'IKLIM', title: 'Dua Musim', layout: 'two-slot',
          slotA: UMPKit.map.asiaAustralia({ monsoon: 'overview', windProgress: 1, theme }),
          slotB: UMPKit.compareCards(
            { icon: 'rain', kicker: 'OKT–MAR', title: 'Musim Hujan', sub: 'Angin basah', tone: 'cold' },
            { icon: 'sun', kicker: 'APR–SEP', title: 'Musim Kemarau', sub: 'Angin kering', tone: 'warm' }
          ),
          footnote: 'Khatulistiwa menjaga suhu hangat sepanjang tahun',
        });
        </script></body></html>"""

        def _check(pg, _ws):
            return pg.evaluate("""() => {
              const slotB = document.querySelector('.ump-slot-b');
              const fn = document.querySelector('.ump-footnote');
              const cards = Array.from(slotB.querySelectorAll('.ump-card'));
              const maxCardBottom = Math.max(...cards.map(c => c.getBoundingClientRect().bottom));
              return {
                nestedInsideSlotB: slotB.contains(fn),
                slotBBottom: slotB.getBoundingClientRect().bottom,
                maxCardBottom,
                fnTop: fn.getBoundingClientRect().top,
                fnBottom: fn.getBoundingClientRect().bottom,
              };
            }""")

        res = self._stage_and_eval_html(html, _check)
        self.assertFalse(res["nestedInsideSlotB"])
        self.assertGreaterEqual(res["fnTop"], res["slotBBottom"] - 1.0)
        self.assertGreaterEqual(res["fnTop"], res["maxCardBottom"] - 1.0)
        self.assertLessEqual(res["fnBottom"], 1440.0)

    def test_two_slot_does_not_leave_bottom_gap(self):
        html = """<!doctype html><html><head>
        <link rel="stylesheet" href="kit/ump-shell.css"><script src="kit/ump-kit.js"></script>
        </head><body><div class="ump-canvas"></div><script>
        UMPKit.init('dark-editorial');
        UMPKit.createScene({
          id: 's1', active: true, eyebrow: 'DATA', title: 'Dua Slot Seimbang', layout: 'two-slot',
          slotA: UMPKit.map.indonesia({ showOcean: true, highlight: 'jawa' }),
          slotB: UMPKit.compareCards(
            { icon: 'rain', kicker: 'HUJAN', title: 'Basah', sub: 'Angin Asia', tone: 'cold' },
            { icon: 'sun', kicker: 'KEMARAU', title: 'Kering', sub: 'Angin Australia', tone: 'warm' }
          ),
        });
        </script></body></html>"""

        def _check(pg, _ws):
            return pg.evaluate("""() => {
              const slotB = document.querySelector('.ump-slot-b').getBoundingClientRect();
              const cards = Array.from(document.querySelectorAll('.ump-slot-b .ump-card')).map(c => c.getBoundingClientRect());
              return {
                slotBTop: slotB.top,
                slotBBottom: slotB.bottom,
                cardsBottom: Math.max(...cards.map(c => c.bottom)),
              };
            }""")

        res = self._stage_and_eval_html(html, _check)
        self.assertGreaterEqual(res["slotBTop"], 1060.0)
        self.assertGreaterEqual(res["slotBBottom"], 1200.0)
        self.assertLessEqual(res["slotBBottom"], 1440.0)
        self.assertGreaterEqual(res["cardsBottom"], 1200.0)
        self.assertLessEqual(res["cardsBottom"], 1430.0)

    def test_dry_east_callout_does_not_overlap_regions(self):
        def _run_mode(monsoon_mode):
            html = f"""<!doctype html><html><head>
            <link rel="stylesheet" href="kit/ump-shell.css"><script src="kit/ump-kit.js"></script>
            </head><body><div class="ump-canvas"></div><script>
            UMPKit.init('flat-vector');
            const root = document.querySelector('.ump-canvas');
            root.appendChild(UMPKit.map.asiaAustralia({{ monsoon: '{monsoon_mode}', windProgress: 1 }}));
            </script></body></html>"""

            def _check(pg, _ws):
                return pg.evaluate("""() => {
                  const box = el => {
                    const r = el.getBoundingClientRect();
                    return { left: r.left, top: r.top, right: r.right, bottom: r.bottom };
                  };
                  const callouts = {};
                  document.querySelectorAll('[data-callout]').forEach(g => {
                    const rect = g.querySelector('rect') || g;
                    callouts[g.getAttribute('data-callout')] = box(rect);
                  });
                  const labels = {};
                  document.querySelectorAll('[data-region-label]').forEach(t => {
                    labels[t.getAttribute('data-region-label')] = box(t);
                  });
                  const ausPoly = box(document.querySelector('[data-region="australia"] path'));
                  const asiaPoly = box(document.querySelector('[data-region="asia"] path'));
                  const flowStarts = Array.from(document.querySelectorAll('.ump-flow-band polyline')).map(p => {
                    const m = (p.getAttribute('points') || '').trim().match(/^([\\d.-]+),([\\d.-]+)/);
                    return m ? [Number(m[1]), Number(m[2])] : null;
                  }).filter(Boolean);
                  const svgRect = document.querySelector('svg').getBoundingClientRect();
                  const ausAttrRect = ausPoly;
                  return { callouts, labels, ausPoly, asiaPoly, flowStarts, svgW: svgRect.width, svgH: svgRect.height };
                }""")

            return self._stage_and_eval_html(html, _check)

        def _overlaps(a, b):
            return not (a["right"] <= b["left"] or b["right"] <= a["left"] or a["bottom"] <= b["top"] or b["bottom"] <= a["top"])

        dry = _run_mode("dry-east")
        self.assertIn("dry-high-pressure", dry["callouts"])
        self.assertIn("dry-season", dry["callouts"])
        for cid, cbox in dry["callouts"].items():
            for lid, lbox in dry["labels"].items():
                self.assertFalse(_overlaps(cbox, lbox), f"{cid} overlapped {lid}: {cbox} vs {lbox}")
        self.assertFalse(_overlaps(dry["callouts"]["dry-high-pressure"], dry["ausPoly"]))
        # Dry streams originate inside the Australian continent (viewBox 900x620)
        self.assertEqual(len(dry["flowStarts"]), 3)
        for sx, sy in dry["flowStarts"]:
            self.assertGreaterEqual(sx, 360)
            self.assertLessEqual(sx, 710)
            self.assertGreaterEqual(sy, 460)
            self.assertLessEqual(sy, 540)

        wet = _run_mode("wet-west")
        self.assertIn("wet-high-pressure", wet["callouts"])
        self.assertIn("wet-season", wet["callouts"])
        self.assertIn("wet-low-pressure", wet["callouts"])
        for cid, cbox in wet["callouts"].items():
            for lid, lbox in wet["labels"].items():
                self.assertFalse(_overlaps(cbox, lbox), f"{cid} overlapped {lid}: {cbox} vs {lbox}")
            self.assertFalse(_overlaps(cbox, wet["ausPoly"]), f"{cid} overlapped ausPoly: {cbox} vs {wet['ausPoly']}")

    def test_camera_rig_hold_requires_change_and_parallax_moves_layers(self):
        html = """<!doctype html><html><head>
        <link rel="stylesheet" href="kit/ump-shell.css"><script src="kit/ump-kit.js"></script>
        </head><body><div class="ump-canvas"></div><script>
        window.__TEST_RESULTS__ = (() => {
          const w = UMPKit.createWorld({ style: 'dark-editorial' });
          const far = w.layer({ id: 'far', depth: 0.25 });
          const hero = w.layer({ id: 'hero', depth: 1.0 });
          const fg = w.layer({ id: 'fg', depth: 1.35 });

          const holdErrors = [];
          for (const bad of [[0, 2], [0, 2, {}], [0, 2, { change: '   ' }], [2, 2, { change: 'equal' }]]) {
            try {
              w.camera.hold(...bad);
              holdErrors.push(false);
            } catch (_e) {
              holdErrors.push(true);
            }
          }

          w.camera
            .key(0.0, { x: 540, y: 960, zoom: 1.0, rot: 0 })
            .hold(0.0, 1.5, { change: 'sunlight rays animate across globe' })
            .key(3.0, { x: 640, y: 800, zoom: 1.4, rot: 0 })
            .cut(4.0, { x: 380, y: 680, zoom: 1.8, rot: 0 });
          const api = w.mountTimeline({ fps: 30, durationFrames: 180 });

          const snaps = {};
          for (const t of [0.0, 0.75, 1.49, 3.0, 3.99, 4.0]) {
            api.seek(t);
            snaps[String(t)] = {
              cam: w.camera.evaluate(t),
              farT: far.style.transform,
              heroT: hero.style.transform,
              fgT: fg.style.transform,
            };
          }
          return { holdErrors, snaps, holds: w.getHolds() };
        })();
        </script></body></html>"""

        res = self._stage_and_eval_html(html, lambda pg, _ws: pg.evaluate("() => window.__TEST_RESULTS__"))
        self.assertEqual(res["holdErrors"], [True, True, True, True])
        self.assertEqual(res["holds"], [{"from": 0, "to": 1.5, "change": "sunlight rays animate across globe"}])

        # Hold must lock camera strictly with zero auto-breathing during [0.0, 1.5)
        self.assertEqual(res["snaps"]["0"]["cam"], res["snaps"]["0.75"]["cam"])
        self.assertEqual(res["snaps"]["0"]["cam"], res["snaps"]["1.49"]["cam"])
        self.assertEqual(res["snaps"]["0"]["heroT"], res["snaps"]["1.49"]["heroT"])

        # Parallax depths must produce distinct transforms during camera pan/zoom
        s3 = res["snaps"]["3"]
        self.assertNotEqual(s3["farT"], s3["heroT"])
        self.assertNotEqual(s3["heroT"], s3["fgT"])

        # Cut must hold until t=4.0 and jump cleanly at t=4.0
        self.assertEqual(res["snaps"]["3.99"]["cam"]["x"], 640)
        self.assertEqual(res["snaps"]["4"]["cam"], {"x": 380, "y": 680, "zoom": 1.8, "rot": 0})

    def test_beat_group_isolates_cross_layer_elements_count_to_guard_and_top_bar_clearance(self):
        html = """<!doctype html><html><head><meta charset="utf-8">
        <link rel="stylesheet" href="kit/ump-shell.css"><script src="kit/ump-kit.js"></script>
        </head><body><div class="ump-canvas"></div><script>
        window.__TEST_RESULTS__ = (() => {
          const countErrors = [];
          for (const args of [[], [100], [100, 0.5], [100, 0.5, 0], [100, NaN, 0, 1], [100, 0.5, 0, undefined]]) {
            try { UMPKit.anim.countTo(...args); countErrors.push(false); }
            catch (e) { countErrors.push(String(e).includes('requires 4 numeric arguments')); }
          }
          const countValid = UMPKit.anim.countTo(100, 1, 0, 1);

          const w = UMPKit.createWorld({ style: 'flat-vector' });
          const top = document.createElement('div');
          top.className = 'ump-zone-top';
          const track = document.createElement('div');
          track.className = 'ump-progress-track';
          const fill = document.createElement('div');
          fill.className = 'ump-progress-fill';
          track.appendChild(fill);
          top.appendChild(track);
          const badge = document.createElement('div');
          badge.className = 'ump-chapter-badge';
          badge.textContent = 'BAB 01';
          w.screenLayer.append(top, badge);

          const far = w.layer({ id: 'far', depth: 0.3 });
          const hero = w.layer({ id: 'hero', depth: 1.0 });
          const fg = w.layer({ id: 'fg', depth: 1.4 });

          const g1 = w.beatGroup('b1');
          const g1Far = g1.add(far, document.createElement('div'));
          const g1Fg = g1.add(fg, document.createElement('div'));
          const g2 = w.beatGroup('b2');
          const g2Hero = g2.add(hero, document.createElement('div'));
          const g2Fg = g2.add(fg, document.createElement('div'));
          const arrEl = document.createElement('div');
          hero.appendChild(arrEl);

          w.camera.key(0, { x: 540, y: 800, zoom: 1.0 }).cut(2.0, { x: 600, y: 760, zoom: 1.2 });
          w.beat({ start: 0, end: 2.0, group: g1 });
          w.beat({ start: 2.0, end: 4.0, group: g2 });
          w.beat({ start: 2.0, end: 4.0, group: [arrEl] });
          const api = w.mountTimeline({ fps: 30, durationFrames: 120 });

          const rootRect = w.root.getBoundingClientRect();
          const trackRect = track.getBoundingClientRect();
          const badgeRect = badge.getBoundingClientRect();
          const readNode = (el) => ({
            vis: el.style.visibility,
            op: Number(el.style.opacity),
            active: el.classList.contains('is-active'),
            grp: el.getAttribute('data-beat-group'),
          });
          api.seek(0.5);
          const at05 = {
            g1Far: readNode(g1Far),
            g1Fg: readNode(g1Fg),
            g2Hero: readNode(g2Hero),
            g2Fg: readNode(g2Fg),
            arrEl: readNode(arrEl),
          };
          api.seek(2.5);
          const at25 = {
            g1Far: readNode(g1Far),
            g1Fg: readNode(g1Fg),
            g2Hero: readNode(g2Hero),
            g2Fg: readNode(g2Fg),
            arrEl: readNode(arrEl),
          };
          return {
            countErrors,
            countValid,
            trackBottom: trackRect.bottom - rootRect.top,
            badgeTop: badgeRect.top - rootRect.top,
            at05,
            at25,
          };
        })();
        </script></body></html>"""

        res = self._stage_and_eval_html(html, lambda pg, _ws: pg.evaluate("() => window.__TEST_RESULTS__"))
        self.assertEqual(res["countErrors"], [True, True, True, True, True, True])
        self.assertEqual(res["countValid"], "100")
        self.assertLessEqual(res["trackBottom"], 48)
        self.assertGreaterEqual(res["badgeTop"], 64)

        self.assertEqual(res["at05"]["g1Far"]["grp"], "b1")
        self.assertTrue(res["at05"]["g1Far"]["active"])
        self.assertEqual(res["at05"]["g1Far"]["vis"], "visible")
        self.assertGreater(res["at05"]["g1Far"]["op"], 0.9)
        self.assertTrue(res["at05"]["g1Fg"]["active"])
        self.assertFalse(res["at05"]["g2Hero"]["active"])
        self.assertEqual(res["at05"]["g2Hero"]["vis"], "hidden")
        self.assertEqual(res["at05"]["g2Hero"]["op"], 0)
        self.assertFalse(res["at05"]["g2Fg"]["active"])
        self.assertFalse(res["at05"]["arrEl"]["active"])

        self.assertFalse(res["at25"]["g1Far"]["active"])
        self.assertEqual(res["at25"]["g1Far"]["vis"], "hidden")
        self.assertEqual(res["at25"]["g1Far"]["op"], 0)
        self.assertFalse(res["at25"]["g1Fg"]["active"])
        self.assertTrue(res["at25"]["g2Hero"]["active"])
        self.assertEqual(res["at25"]["g2Hero"]["vis"], "visible")
        self.assertGreater(res["at25"]["g2Hero"]["op"], 0.9)
        self.assertTrue(res["at25"]["g2Fg"]["active"])
        self.assertTrue(res["at25"]["arrEl"]["active"])


if __name__ == "__main__":
    unittest.main()

