from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ump_core import soundscape, subagent, tools
from ump_core.jobs import DomainError, JobStore

ROOT = Path(__file__).resolve().parents[1]

VALID_HTML = """<!doctype html><html lang="id"><head><meta charset="utf-8">
<link rel="stylesheet" href="kit/ump-shell.css"><script src="kit/ump-kit.js"></script></head><body>
<div class="ump-canvas"></div><script>
const w = UMPKit.createWorld({ style: 'flat-vector' });
const bg = w.atmosphere('tropical');
const hero = w.layer({ id: 'hero', depth: 1.0 });
w.camera.key(0, { x: 540, y: 800, zoom: 1.0 }).hold(0, 2.5, { change: 'gelombang dan perahu bergerak melintasi frame' });
w.beat({ start: 0, end: 3.0, onSeek: ({ localProgress }) => { bg.style.opacity = '1'; hero.dataset.p = String(localProgress); } });
w.mountTimeline({ fps: 30, durationFrames: 90 });
</script></body></html>"""

SAMPLE_BEATS = [
    {"id": "b1", "start_s": 0.0, "end_s": 2.5, "narration": "Patahan naik mendorong kolam air laut."},
    {"id": "b2", "start_s": 2.5, "end_s": 6.0, "narration": "Gelombang menyebar cepat menuju pantai."},
]


def _make_illustrator_output(*, html: str = VALID_HTML) -> dict:
    return {
        "html": html,
        "beats": [
            {"id": "b1", "start": 0.0, "end": 2.5, "verb": "hold", "group": "g1", "change": "lempeng naik dan muka air melengkung ke atas"},
            {"id": "b2", "start": 2.5, "end": 6.0, "verb": "cut", "group": "g2"},
        ],
        "holds": [
            {"from": 0.0, "to": 2.5, "change": "muka air naik berangsur membentuk puncak awal"},
        ],
        "shots": [
            {"t": 0.0, "pose": "penampang sesar bawah laut sejajar horison"},
            {"t": 2.5, "pose": "cut ke gelombang laut melaju ke pesisir"},
        ],
        "camera": {"keys": 3, "cuts": 1},
    }


def _make_pan_video(dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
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
            "-c:v", "libx264", "-pix_fmt", "yuv420p", str(dest),
        ],
        check=True,
        timeout=30,
    )


class SubagentOpsiATests(unittest.TestCase):
    def test_zero_hardcoded_vendor_or_model_names(self):
        forbidden_re = re.compile(
            r"\b(?:claude|gpt-[0-9a-z]|gemini|anthropic|openai|qwen|deepseek|llama|mistral|sonnet|opus|haiku|grok)\b",
            re.IGNORECASE,
        )
        for path in (
            ROOT / "ump_core" / "subagent.py",
            ROOT / "skills" / "motion-pipeline" / "references" / "subagent-visual.md",
        ):
            text = path.read_text(encoding="utf-8")
            self.assertIsNone(forbidden_re.search(text), f"Hardcoded vendor/model found in {path}")

    def test_inspect_delegation_config_fail_fast_and_read_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            with self.assertRaises(DomainError) as missing_exc:
                subagent.inspect_delegation_config(home)
            self.assertEqual(missing_exc.exception.code, "SUBAGENT_MODEL_UNSET")

            cfg = home / "config.yaml"
            for bad_yaml in (
                "model:\n  provider: cheap-p\n  default: cheap-m\n",
                "delegation:\n  provider:\n  model:\n",
                "delegation:\n  provider: auto\n  model: inherit\n",
                "delegation:\n  provider: '<provider>'\n  model: '<model>'\n",
                "delegation:\n  provider: cheap-p\n  model: default\n",
            ):
                cfg.write_text(bad_yaml, encoding="utf-8")
                with self.subTest(bad_yaml=bad_yaml):
                    with self.assertRaises(DomainError) as exc_info:
                        subagent.inspect_delegation_config(home)
                    self.assertEqual(exc_info.exception.code, "SUBAGENT_MODEL_UNSET")

            # 33-provider catalog: reject unknown provider without auto-guessing
            providers_yaml = "\n".join(f"  prov_{i:02d}:\n    api_key: k{i}" for i in range(1, 34))
            cfg.write_text(
                "model:\n  provider: prov_01\n  default: budget-model\n"
                "delegation:\n  provider: unknown_prov\n  model: flagship-mm\n"
                f"providers:\n{providers_yaml}\n",
                encoding="utf-8",
            )
            with self.assertRaises(DomainError) as unk_exc:
                subagent.inspect_delegation_config(home)
            self.assertEqual(unk_exc.exception.code, "SUBAGENT_PROVIDER_UNKNOWN")

            valid_yaml = (
                "model:\n  provider: prov_01\n  default: budget-model\n"
                "delegation:\n  provider: prov_17 # user chosen\n  model: user-chosen-multimodal\n"
                f"providers:\n{providers_yaml}\n"
            )
            cfg.write_text(valid_yaml, encoding="utf-8")
            before_bytes = cfg.read_bytes()
            before_mtime = cfg.stat().st_mtime_ns
            info = subagent.inspect_delegation_config(home)
            self.assertEqual(info["mode"], "single_profile_multimodal")
            self.assertEqual(info["provider"], "prov_17")
            self.assertEqual(info["model"], "user-chosen-multimodal")
            self.assertTrue(info["provider_validated_against_catalog"])
            self.assertEqual(info["configured_provider_count"], 33)
            self.assertFalse(info["same_as_parent"])
            # Read-only guarantee: config.yaml bytes and mtime untouched
            self.assertEqual(cfg.read_bytes(), before_bytes)
            self.assertEqual(cfg.stat().st_mtime_ns, before_mtime)

    def test_illustrator_handoff_and_apply_preserves_pinned_audio_and_style(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root / "hermes"
            home.mkdir()
            (home / "config.yaml").write_text(
                "delegation:\n  provider: custom-prov\n  model: custom-mm\n",
                encoding="utf-8",
            )
            store = JobStore(root / "ump")
            job = store.create("Cara kerja tsunami")
            job_id, rev = job["job_id"], job["rev"]

            # Pin a real offline BGM track via dispatch so metadata carries audio_tracks
            with patch.object(tools, "_store", return_value=store), patch.object(tools, "_home", return_value=home):
                bgm = json.loads(tools.dispatch("ump_job", {
                    "action": "synthesize_bgm",
                    "payload": {
                        "job_id": job_id,
                        "rev": rev,
                        "track_id": "bgm_main",
                        "duration_ms": 6000,
                        "style_id": "flat-vector",
                        "seed": 7,
                    },
                }))
                self.assertTrue(bgm["ok"], bgm)
                rev = bgm["data"]["rev"]
                blob_ref = bgm["data"]["audio_library"][0]["blob_ref"]

                handoff = subagent.build_illustrator_handoff(
                    store,
                    job_id,
                    rev,
                    hermes_home=home,
                    beats=SAMPLE_BEATS,
                    word_timings=[{"word": "Patahan", "start_ms": 0, "end_ms": 400, "beat_id": "b1"}],
                    style_id="flat-vector",
                    duration_frames=180,
                )
                self.assertNotIn("provider", handoff["delegate_task"])
                self.assertNotIn("model", handoff["delegate_task"])
                self.assertEqual(handoff["delegate_task"]["toolsets"], [])
                self.assertIn("web_search", handoff["constraints"]["forbidden_tools"])
                self.assertIn("session_search", handoff["constraints"]["forbidden_tools"])

                # Exceeding loop cap fails fast
                with self.assertRaises(DomainError) as cap_exc:
                    subagent.build_illustrator_handoff(
                        store,
                        job_id,
                        rev,
                        hermes_home=home,
                        beats=SAMPLE_BEATS,
                        style_id="flat-vector",
                        revision_round=3,
                        revision_feedback={"must_fix": ["fix frame 0"]},
                    )
                self.assertEqual(cap_exc.exception.code, "VISUAL_REVISION_LIMIT_EXCEEDED")

                # Round > 0 without feedback fails
                with self.assertRaises(DomainError) as fb_exc:
                    subagent.build_illustrator_handoff(
                        store,
                        job_id,
                        rev,
                        hermes_home=home,
                        beats=SAMPLE_BEATS,
                        style_id="flat-vector",
                        revision_round=1,
                    )
                self.assertEqual(fb_exc.exception.code, "INVALID_PAYLOAD")

                # Reject external URL & trivial hold in Illustrator output
                bad_out = _make_illustrator_output(
                    html=VALID_HTML.replace("kit/ump-shell.css", "https://cdn.example.com/evil.css")
                )
                with self.assertRaises(DomainError) as url_exc:
                    subagent.validate_illustrator_output(bad_out)
                self.assertEqual(url_exc.exception.code, "INVALID_ILLUSTRATOR_OUTPUT")

                trivial_hold = _make_illustrator_output()
                trivial_hold["holds"] = [{"from": 0.0, "to": 2.5, "change": "static"}]
                with self.assertRaises(DomainError) as hold_exc:
                    subagent.validate_illustrator_output(trivial_hold)
                self.assertEqual(hold_exc.exception.code, "INVALID_ILLUSTRATOR_OUTPUT")

                # Round 0 apply with audio metadata
                applied = subagent.apply_illustrator_output(
                    store,
                    job_id,
                    rev,
                    _make_illustrator_output(),
                    hermes_home=home,
                    composition_meta={
                        "width": 1080,
                        "height": 1920,
                        "fps": 30,
                        "duration_frames": 180,
                        "audio_enabled": True,
                        "subtitles_enabled": False,
                        "subtitle_mode": "none",
                        "style_id": "flat-vector",
                        "audio_mix": {"normalize": True, "target_lufs": -14.0},
                        "audio_tracks": [{
                            "track_id": "bgm_main",
                            "blob_ref": blob_ref,
                            "kind": "music",
                            "offset_ms": 0,
                            "trim_start_ms": 0,
                            "trim_end_ms": 6000,
                            "gain_db": -6,
                            "fade_in_ms": 0,
                            "fade_out_ms": 200,
                        }],
                    },
                    revision_round=0,
                )
                rev2 = applied["rev"]
                self.assertEqual(applied["warnings"], [])
                self.assertEqual(applied["visual_plan"]["revision_round"], 0)
                plan_path = store.root / "jobs" / job_id / "subagent" / f"plan-rev-{rev2}.json"
                self.assertTrue(plan_path.is_file())
                self.assertEqual(plan_path.stat().st_mode & 0o777, 0o600)

                # Round 1 apply WITHOUT composition_meta must keep audio_tracks & style_id & emit space warning on flat-vector
                space_out = _make_illustrator_output(
                    html=VALID_HTML.replace("w.atmosphere('tropical')", "w.atmosphere('space')")
                )
                applied_r1 = subagent.apply_illustrator_output(
                    store,
                    job_id,
                    rev2,
                    space_out,
                    hermes_home=home,
                    revision_round=1,
                )
                self.assertEqual(len(applied_r1["warnings"]), 1)
                self.assertIn("tropical", applied_r1["warnings"][0])
                payload_r1 = store.get_revision_payload(job_id, applied_r1["rev"])
                meta_r1 = payload_r1["composition"]["metadata"]
                self.assertEqual(meta_r1["style_id"], "flat-vector")
                self.assertEqual(meta_r1["audio_tracks"][0]["track_id"], "bgm_main")

    def test_critic_handoff_vision_guard_loop_bounds_and_tools_dispatch_e2e(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root / "hermes"
            home.mkdir()
            (home / "config.yaml").write_text(
                "model:\n  provider: cheap-p\n  default: cheap-m\n"
                "delegation:\n  provider: frontier-vision-p\n  model: frontier-mm\n",
                encoding="utf-8",
            )
            store = JobStore(root / "ump")
            job = store.create("Test Opsi A E2E")
            job_id, rev0 = job["job_id"], job["rev"]

            with patch.object(tools, "_store", return_value=store), patch.object(tools, "_home", return_value=home):
                cfg_res = json.loads(tools.dispatch("ump_job", {
                    "action": "check_subagent_config",
                    "payload": {},
                }))
                self.assertTrue(cfg_res["ok"], cfg_res)
                self.assertEqual(cfg_res["data"]["provider"], "frontier-vision-p")

                handoff_res = json.loads(tools.dispatch("ump_job", {
                    "action": "prepare_illustrator_handoff",
                    "payload": {
                        "job_id": job_id,
                        "rev": rev0,
                        "beats": SAMPLE_BEATS,
                        "style_id": "flat-vector",
                        "duration_frames": 180,
                    },
                }))
                self.assertTrue(handoff_res["ok"], handoff_res)
                self.assertNotIn("provider", handoff_res["data"]["delegate_task"])

                apply_res = json.loads(tools.dispatch("ump_job", {
                    "action": "apply_illustrator_output",
                    "payload": {
                        "job_id": job_id,
                        "rev": rev0,
                        "output": _make_illustrator_output(),
                        "composition_meta": {
                            "width": 1080,
                            "height": 1920,
                            "fps": 30,
                            "duration_frames": 180,
                            "audio_enabled": False,
                            "subtitles_enabled": False,
                            "subtitle_mode": "none",
                            "style_id": "flat-vector",
                        },
                        "revision_round": 0,
                    },
                }))
                self.assertTrue(apply_res["ok"], apply_res)
                rev1 = apply_res["data"]["rev"]

                # Stage synthetic panning-over-static preview video and register artifact via store + preview run
                run = store.claim(job_id, rev1, "preview")
                video_path = store.root / "runs" / run["run_id"] / "preview.mp4"
                _make_pan_video(video_path)
                store.finish(run["run_id"], "preview.mp4", None)
                job_now = store.get(job_id)
                art_id = job_now["artifacts"][-1]["id"]

                critic_handoff_res = json.loads(tools.dispatch("ump_job", {
                    "action": "prepare_critic_handoff",
                    "payload": {
                        "job_id": job_id,
                        "rev": rev1,
                        "artifact_id": art_id,
                    },
                }))
                self.assertTrue(critic_handoff_res["ok"], critic_handoff_res)
                cdata = critic_handoff_res["data"]
                self.assertNotIn("provider", cdata["delegate_task"])
                self.assertNotIn("model", cdata["delegate_task"])
                self.assertGreaterEqual(len(cdata["images"]), 2)
                self.assertLessEqual(len(cdata["images"]), 8)
                for img in cdata["images"]:
                    self.assertTrue(Path(img).is_file())
                self.assertGreaterEqual(cdata["static_audit"]["raw"]["camera_only_seconds"], 4.0)
                self.assertTrue(cdata["static_audit"]["raw"]["suspect_dead_zones"])
                self.assertLess(
                    cdata["static_audit"]["hold_aware"]["camera_only_seconds"],
                    cdata["static_audit"]["raw"]["camera_only_seconds"],
                )

                critic_no_hold = json.loads(tools.dispatch("ump_job", {
                    "action": "prepare_critic_handoff",
                    "payload": {
                        "job_id": job_id,
                        "rev": rev1,
                        "artifact_id": art_id,
                        "holds": [],
                    },
                }))
                self.assertTrue(critic_no_hold["ok"], critic_no_hold)
                self.assertTrue(critic_no_hold["data"]["static_audit"]["hold_aware"]["suspect_dead_zones"])

                # 1. Path-hint fallback must fail fast
                blind_report = {
                    "verdict": "accept",
                    "vision_mode": "path_hint_only",
                    "frame_observations": [
                        {"frame": "sheet.png", "visual_evidence": "Non-vision child fell back to path hints only."},
                        {"frame": "frame_01.png", "visual_evidence": "Cannot see pixels in this environment."},
                    ],
                    "static_audit_reviewed": True,
                    "dead_zones": [],
                    "overlaps": [],
                    "contrast_issues": [],
                    "must_fix": [],
                    "evidence_frames": [0.0],
                }
                blind_res = json.loads(tools.dispatch("ump_job", {
                    "action": "evaluate_critic_report",
                    "payload": {"job_id": job_id, "rev": rev1, "artifact_id": art_id, "report": blind_report},
                }))
                self.assertFalse(blind_res["ok"])
                self.assertEqual(blind_res["error"]["code"], "CRITIC_VISION_UNAVAILABLE")

                # 2. Disguised non-vision / path-only observations despite vision_mode='multimodal_pixels' must fail
                for bad_pair in (
                    (
                        "Inferred based on filename sheet.png without pixels.",
                        "/tmp/critic/frame_01.png",
                    ),
                    (
                        "file: /home/agentuser/.hermes/x/sheet.png",
                        '{"path": "/home/agentuser/.hermes/y.png"}',
                    ),
                    (
                        "Image file: ~/.hermes/critic/frame_01.png",
                        "See attached /home/user/sheet.png",
                    ),
                ):
                    disguised = dict(blind_report)
                    disguised["vision_mode"] = "multimodal_pixels"
                    disguised["frame_observations"] = [
                        {"frame": "/home/agentuser/.hermes/a.png", "visual_evidence": bad_pair[0]},
                        {"frame": "~/.hermes/y.png", "visual_evidence": bad_pair[1]},
                    ]
                    with self.subTest(bad_pair=bad_pair):
                        disguised_res = json.loads(tools.dispatch("ump_job", {
                            "action": "evaluate_critic_report",
                            "payload": {"job_id": job_id, "rev": rev1, "artifact_id": art_id, "report": disguised},
                        }))
                        self.assertFalse(disguised_res["ok"])
                        self.assertEqual(disguised_res["error"]["code"], "CRITIC_VISION_UNAVAILABLE")

                # Genuine description that ALSO cites a path must still pass the vision guard
                desc_with_path = dict(blind_report)
                desc_with_path["vision_mode"] = "multimodal_pixels"
                desc_with_path["frame_observations"] = [
                    {"frame": "sheet.png", "visual_evidence": "In /tmp/sheet.png the bright orange wave crest overlaps the top chapter badge text."},
                    {"frame": "frame_01.png", "visual_evidence": "Frame /tmp/f1.png clearly shows white grid bars without subtitle clipping."},
                ]
                desc_path_res = json.loads(tools.dispatch("ump_job", {
                    "action": "evaluate_critic_report",
                    "payload": {"job_id": job_id, "rev": rev1, "artifact_id": art_id, "report": desc_with_path, "revision_round": 0},
                }))
                self.assertTrue(desc_path_res["ok"], desc_path_res)

                # 3. Critic emitting HTML/code must be blocked
                code_report = {
                    "verdict": "reject",
                    "vision_mode": "multimodal_pixels",
                    "frame_observations": [
                        {"frame": "sheet.png", "visual_evidence": "Bright orange rectangle shifts slightly across static blue columns."},
                        {"frame": "frame_01.png", "visual_evidence": "Frame zero clearly shows vertical grid bars without subtitle clipping."},
                    ],
                    "static_audit_reviewed": True,
                    "dead_zones": [{"from": 0.0, "to": 5.0, "reason": "camera drift over static bars"}],
                    "overlaps": [],
                    "contrast_issues": [],
                    "must_fix": ["Add wave crest growth inside 0..5s"],
                    "evidence_frames": [0.0, 2.5],
                    "html": "<html><body>oops</body></html>",
                }
                code_res = json.loads(tools.dispatch("ump_job", {
                    "action": "evaluate_critic_report",
                    "payload": {"job_id": job_id, "rev": rev1, "artifact_id": art_id, "report": code_report},
                }))
                self.assertFalse(code_res["ok"])
                self.assertEqual(code_res["error"]["code"], "CRITIC_CODE_FORBIDDEN")

                # 4. Inconsistent accept + overlaps must fail
                inconsistent = {k: v for k, v in code_report.items() if k != "html"}
                inconsistent["verdict"] = "accept"
                inconsistent["dead_zones"] = []
                inconsistent["must_fix"] = []
                inconsistent["overlaps"] = [{"beat": "b1", "elements": ["title", "badge"]}]
                inc_res = json.loads(tools.dispatch("ump_job", {
                    "action": "evaluate_critic_report",
                    "payload": {"job_id": job_id, "rev": rev1, "artifact_id": art_id, "report": inconsistent},
                }))
                self.assertFalse(inc_res["ok"])
                self.assertEqual(inc_res["error"]["code"], "INVALID_CRITIC_REPORT")

                # 5. Valid reject on round 0 routes to revise_with_illustrator (round -> 1), reject on round 2 escalates
                valid_reject = {k: v for k, v in code_report.items() if k != "html"}
                rej_r0 = json.loads(tools.dispatch("ump_job", {
                    "action": "evaluate_critic_report",
                    "payload": {"job_id": job_id, "rev": rev1, "artifact_id": art_id, "report": valid_reject, "revision_round": 0},
                }))
                self.assertTrue(rej_r0["ok"], rej_r0)
                self.assertEqual(rej_r0["data"]["next_action"], "revise_with_illustrator")
                self.assertEqual(rej_r0["data"]["next_revision_round"], 1)
                self.assertEqual(rej_r0["data"]["quality_review"]["overall_status"], "fail")

                rej_r2 = json.loads(tools.dispatch("ump_job", {
                    "action": "evaluate_critic_report",
                    "payload": {"job_id": job_id, "rev": rev1, "artifact_id": art_id, "report": valid_reject, "revision_round": 2},
                }))
                self.assertTrue(rej_r2["ok"], rej_r2)
                self.assertEqual(rej_r2["data"]["next_action"], "escalate_to_operator")
                self.assertIsNone(rej_r2["data"]["next_revision_round"])

                # 6. Valid accept passes gate and records bound quality_review for finished preview run
                valid_accept = {
                    "verdict": "accept",
                    "vision_mode": "multimodal_pixels",
                    "frame_observations": [
                        {"frame": "sheet.png", "visual_evidence": "All nine tiles maintain bright tropical sky with distinct wave rise."},
                        {"frame": "frame_01.png", "visual_evidence": "Frame zero renders complete seabed fault and hull cleanly above subtitle zone."},
                    ],
                    "static_audit_reviewed": True,
                    "dead_zones": [],
                    "overlaps": [],
                    "contrast_issues": [],
                    "must_fix": [],
                    "evidence_frames": [0.0, 2.5],
                }
                acc_res = json.loads(tools.dispatch("ump_job", {
                    "action": "evaluate_critic_report",
                    "payload": {"job_id": job_id, "rev": rev1, "artifact_id": art_id, "report": valid_accept, "revision_round": 1},
                }))
                self.assertTrue(acc_res["ok"], acc_res)
                self.assertEqual(acc_res["data"]["next_action"], "proceed_to_approval")
                self.assertIsNone(acc_res["data"]["next_revision_round"])
                self.assertEqual(acc_res["data"]["quality_review"]["overall_status"], "pass")
                self.assertEqual(acc_res["data"]["quality_review"]["binding"]["run_id"], run["run_id"])

    def test_language_lock_visual_standards_and_extended_critic_checks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            home = root / "hermes"
            home.mkdir()
            (home / "config.yaml").write_text(
                "model:\n  provider: cheap-p\n  default: cheap-m\n"
                "delegation:\n  provider: frontier-vision-p\n  model: frontier-mm\n",
                encoding="utf-8",
            )
            store = JobStore(root / "ump")
            job = store.create("Bagaimana petir terbentuk")
            job_id, rev0 = job["job_id"], job["rev"]

            with patch.object(tools, "_store", return_value=store), patch.object(tools, "_home", return_value=home):
                handoff_res = json.loads(tools.dispatch("ump_job", {
                    "action": "prepare_illustrator_handoff",
                    "payload": {
                        "job_id": job_id,
                        "rev": rev0,
                        "beats": [
                            {"id": "b1", "start_s": 0.0, "end_s": 18.0, "narration": "Udara panas dan uap air naik ke atmosfer membentuk menara awan."},
                            {"id": "b2", "start_s": 18.0, "end_s": 30.0, "narration": "Muatan terpisah lalu kilat balik menyambar ke tanah dengan cahaya terang."},
                        ],
                        "style_id": "flat-vector",
                        "duration_frames": 900,
                    },
                }))
                self.assertTrue(handoff_res["ok"], handoff_res)
                hdata = handoff_res["data"]
                self.assertEqual(hdata["language"], "id")
                vs = hdata["constraints"]["visual_standards"]
                self.assertEqual(vs["language"], "id")
                self.assertEqual(vs["max_labels_per_shot"], 4)
                self.assertEqual(vs["min_canvas_font_px"], 22)
                self.assertEqual(vs["sync_tolerance_ms"], 400)
                rules_joined = "\n".join(hdata["constraints"]["rules"])
                self.assertIn("Language lock (id)", rules_joined)
                self.assertIn("word_timings[]", rules_joined)

                # Explicit English override
                en_res = json.loads(tools.dispatch("ump_job", {
                    "action": "prepare_illustrator_handoff",
                    "payload": {
                        "job_id": job_id,
                        "rev": rev0,
                        "beats": SAMPLE_BEATS,
                        "language": "en",
                        "style_id": "flat-vector",
                        "duration_frames": 180,
                    },
                }))
                self.assertTrue(en_res["ok"], en_res)
                self.assertEqual(en_res["data"]["language"], "en")

                # Re-run Indonesian handoff on rev0 so sidecar is 'id' before applying wrong-lang & 18s single-shot HTML
                tools.dispatch("ump_job", {
                    "action": "prepare_illustrator_handoff",
                    "payload": {
                        "job_id": job_id,
                        "rev": rev0,
                        "beats": [
                            {"id": "b1", "start_s": 0.0, "end_s": 18.0, "narration": "Udara panas dan uap air naik ke atmosfer membentuk awan."},
                            {"id": "b2", "start_s": 18.0, "end_s": 30.0, "narration": "Kilat balik menyambar dari tanah menuju dasar awan."},
                        ],
                        "style_id": "flat-vector",
                        "duration_frames": 900,
                    },
                })
                bad_lang_long_out = {
                    "html": VALID_HTML.replace('lang="id"', 'lang="en"'),
                    "beats": [
                        {"id": "b1", "start": 0.0, "end": 18.0, "verb": "hold", "change": "updraft terus mendorong uap air ke puncak awan"},
                        {"id": "b2", "start": 18.0, "end": 30.0, "verb": "cut"},
                    ],
                    "holds": [{"from": 0.0, "to": 18.0, "change": "kolom uap naik terus membentuk menara cumulonimbus"}],
                    "shots": [
                        {"t": 0.0, "pose": "fase awal siang hari"},
                        {"t": 18.0, "pose": "cut ke kilat balik menyambar"},
                    ],
                    "camera": {"keys": 2, "cuts": 1},
                }
                apply_warn = json.loads(tools.dispatch("ump_job", {
                    "action": "apply_illustrator_output",
                    "payload": {
                        "job_id": job_id,
                        "rev": rev0,
                        "output": bad_lang_long_out,
                        "composition_meta": {
                            "width": 1080,
                            "height": 1920,
                            "fps": 30,
                            "duration_frames": 900,
                            "audio_enabled": False,
                            "subtitles_enabled": False,
                            "subtitle_mode": "none",
                            "style_id": "flat-vector",
                        },
                        "revision_round": 0,
                    },
                }))
                self.assertTrue(apply_warn["ok"], apply_warn)
                warnings = apply_warn["data"]["warnings"]
                self.assertTrue(any("mismatches narration language 'id'" in w for w in warnings), warnings)
                self.assertTrue(any("spans 18.0s" in w for w in warnings), warnings)
                rev1 = apply_warn["data"]["rev"]

                run = store.claim(job_id, rev1, "preview")
                video_path = store.root / "runs" / run["run_id"] / "preview.mp4"
                _make_pan_video(video_path)
                store.finish(run["run_id"], "preview.mp4", None)
                art_id = store.get(job_id)["artifacts"][-1]["id"]

                critic_h = json.loads(tools.dispatch("ump_job", {
                    "action": "prepare_critic_handoff",
                    "payload": {"job_id": job_id, "rev": rev1, "artifact_id": art_id},
                }))
                self.assertTrue(critic_h["ok"], critic_h)
                self.assertEqual(critic_h["data"]["expected_language"], "id")
                self.assertTrue(critic_h["data"]["sheet_timestamps_ms"])
                critic_ctx = json.loads(critic_h["data"]["delegate_task"]["context"])
                self.assertEqual(critic_ctx["expected_language"], "id")
                self.assertEqual(len(critic_ctx["beats"]), 2)
                self.assertEqual(critic_ctx["sheet_timestamps_ms"], critic_h["data"]["sheet_timestamps_ms"])

                # Accept with non-empty language_mismatches/sync_issues/legibility_issues must fail
                inconsistent_ext = {
                    "verdict": "accept",
                    "vision_mode": "multimodal_pixels",
                    "frame_observations": [
                        {"frame": "sheet.png", "visual_evidence": "All tiles visible; tile 3 header reads RETURN STROKE in English."},
                        {"frame": "frame_01.png", "visual_evidence": "Frame zero shows full updraft column cleanly above subtitle area."},
                    ],
                    "static_audit_reviewed": True,
                    "dead_zones": [],
                    "overlaps": [],
                    "contrast_issues": [],
                    "language_mismatches": [{"frame": "tile_05", "found_text": "RETURN STROKE", "expected_language": "id"}],
                    "sync_issues": [],
                    "legibility_issues": [],
                    "must_fix": [],
                    "evidence_frames": [2.5],
                }
                bad_acc = json.loads(tools.dispatch("ump_job", {
                    "action": "evaluate_critic_report",
                    "payload": {"job_id": job_id, "rev": rev1, "artifact_id": art_id, "report": inconsistent_ext},
                }))
                self.assertFalse(bad_acc["ok"])
                self.assertEqual(bad_acc["error"]["code"], "INVALID_CRITIC_REPORT")

                # Reject with language, sync, and legibility issues routes cleanly & fails visual + editorial checks
                valid_ext_reject = {
                    **inconsistent_ext,
                    "verdict": "reject",
                    "sync_issues": [{"frame": "tile_08", "subtitle_or_beat": "tiga detik setiap kilometer", "visual_mismatch": "still on thunder shockwave diagram"}],
                    "legibility_issues": [{"frame": "tile_02", "detail": "10 km Freezing level overlaps cloud outline at tiny size"}],
                    "must_fix": ["Translate English labels to Indonesian", "Cut to distance calculator at 52.6s", "Keep <=4 labels >=22px clear of cloud strokes"],
                }
                rej_ext = json.loads(tools.dispatch("ump_job", {
                    "action": "evaluate_critic_report",
                    "payload": {"job_id": job_id, "rev": rev1, "artifact_id": art_id, "report": valid_ext_reject, "revision_round": 0},
                }))
                self.assertTrue(rej_ext["ok"], rej_ext)
                fb = rej_ext["data"]["revision_feedback"]
                self.assertEqual(len(fb["language_mismatches"]), 1)
                self.assertEqual(len(fb["sync_issues"]), 1)
                self.assertEqual(len(fb["legibility_issues"]), 1)
                qr = rej_ext["data"]["quality_review"]
                self.assertEqual(qr["visual"]["status"], "fail")
                self.assertEqual(qr["editorial"]["status"], "fail")


if __name__ == "__main__":
    unittest.main()
