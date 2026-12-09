import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from ump_core import worker
from ump_core.jobs import DomainError, JobStore


class WorkerAudioContractTests(unittest.TestCase):
    def test_speech_anchor_is_quantized_once_to_nearest_in_range_frame(self):
        anchors = [
            {"id": "a1", "word_id": "w00001", "action_id": "arrive", "at_ms": 201},
            {"id": "a2", "word_id": "w00002", "action_id": "depart", "at_ms": 517},
            {"id": "a3", "word_id": "w00003", "action_id": "end", "at_ms": 999},
        ]
        result = worker._quantize_speech_anchors(anchors, duration_frames=30, fps=30)
        self.assertEqual([item["frame"] for item in result], [6, 16, 29])
        self.assertEqual([item["at_ms"] for item in result], [201, 517, 999])

    def test_unresolved_whisperx_uses_exact_text_fallback_or_fails_closed(self):
        from ump_core.audio import validate_speech_timeline

        audio_hash = "a" * 64
        unresolved = validate_speech_timeline({
            "schema_version": 1, "language": "id", "audio_sha256": audio_hash,
            "provider": "whisperx", "model_id": "aligner", "model_revision": "rev1",
            "status": "unresolved", "reason": "transcript_mismatch", "duration_ms": 1000, "words": [],
            "approved_transcript": "Cakra.", "recognized_text": "Cakra.",
        }, audio_sha256=audio_hash, duration_ms=1000)
        aligned = validate_speech_timeline({
            "schema_version": 1, "language": "id", "audio_sha256": audio_hash,
            "provider": "faster-whisper", "model_id": "asr", "model_revision": "rev2",
            "status": "estimated", "duration_ms": 1000,
            "words": [{"id": "w00001", "text": "Cakra.", "start_ms": 100, "end_ms": 500,
                       "speaker_id": None, "timing_status": "estimated"}],
            "approved_transcript": "Cakra.", "recognized_text": "Cakra.",
        }, audio_sha256=audio_hash, duration_ms=1000)
        with patch.object(worker, "_run_alignment", side_effect=[unresolved, aligned]) as align:
            result = worker._align_voice_timeline(
                Path("/workspace"), Path("voice.wav"), Path("naskah.json"),
                audio_sha256=audio_hash, duration_ms=1000, approved_text="Cakra.", deadline=9999999999,
            )
        self.assertEqual(result["provider"], "faster-whisper")
        self.assertEqual(align.call_count, 2)

        with patch.object(worker, "_run_alignment", side_effect=[unresolved, unresolved]):
            with self.assertRaises(DomainError) as raised:
                worker._align_voice_timeline(
                    Path("/workspace"), Path("voice.wav"), Path("naskah.json"),
                    audio_sha256=audio_hash, duration_ms=1000, approved_text="Cakra.", deadline=9999999999,
                )
        self.assertEqual(raised.exception.code, "SPEECH_ALIGNMENT_FAILED")

    def test_mux_multiple_tracks_uses_one_bounded_amix(self):
        project = {"duration_frames": 60, "fps": 30}
        base = {
            "sample_rate": 44100, "trim_start_ms": 0, "trim_end_ms": 2000,
            "gain_db": 0.0, "fade_in_ms": 0, "fade_out_ms": 0,
        }
        tracks = [
            {**base, "track_id": "voice", "offset_ms": 0},
            {**base, "track_id": "bed", "offset_ms": 250, "gain_db": -20.0},
        ]
        argv = worker._build_custom_mux_argv(
            Path("video.mp4"), [Path("voice.wav"), Path("bed.wav")], tracks,
            Path("mix.mp4"), project,
        )
        joined = " ".join(argv)
        self.assertIn("amix=inputs=2:duration=longest:normalize=0", joined)
        self.assertIn("adelay=250:all=1", joined)
        self.assertIn("apad=whole_dur=2.000000000", joined)
        self.assertIn("-t 2.000000000", joined)

    def test_timing_is_required_for_ass_web_or_visual_anchors(self):
        self.assertFalse(worker._needs_speech_timing({"subtitle_mode": "none", "speech_anchors": []}))
        self.assertFalse(worker._needs_speech_timing({"subtitle_mode": "none", "speech_anchors": [], "audio_enabled": True}))
        self.assertTrue(worker._needs_speech_timing({"subtitle_mode": "ass", "speech_anchors": []}))
        self.assertTrue(worker._needs_speech_timing({"subtitle_mode": "web", "speech_anchors": []}))
        self.assertTrue(worker._needs_speech_timing({"subtitle_mode": "none", "speech_anchors": [{"id": "a"}]}))

    def test_mux_filtergraph_applies_trim_gain_fades_offset_and_exact_duration(self):
        project = {"duration_frames": 30, "fps": 30}
        tracks = [{
            "track_id": "voice", "path": "audio/voice.wav", "kind": "voice",
            "sample_rate": 16000, "trim_start_ms": 100, "trim_end_ms": 900,
            "offset_ms": 200, "gain_db": -6.0, "fade_in_ms": 100, "fade_out_ms": 100,
        }]
        argv = worker._build_custom_mux_argv(
            Path("video-only.mp4"), [Path("voice.wav")], tracks, Path("final.partial.mp4"),
            project, subtitle_filename="subtitles.ass",
        )
        joined = " ".join(argv)
        self.assertIn("subtitles=filename=subtitles.ass", joined)
        self.assertIn("atrim=start_sample=1600:end_sample=14400", joined)
        self.assertIn("volume=-6.000dB", joined)
        self.assertIn("afade=t=in:st=0:d=0.100000", joined)
        self.assertIn("afade=t=out:st=0.700000:d=0.100000", joined)
        self.assertIn("adelay=200:all=1", joined)
        self.assertIn("-t 1.000000000", joined)
        self.assertIn("48000", joined)

    def test_mux_filtergraph_applies_audio_mix_sidechain_ducking_and_loudnorm(self):
        project = {
            "duration_frames": 90,
            "fps": 30,
            "width": 1080,
            "height": 1920,
            "audio_mix": {"normalize": True, "target_lufs": -14.0, "true_peak_db": -1.5, "lra": 11.0, "duck_bgm_db": -10.0},
        }
        base = {
            "sample_rate": 32000, "trim_start_ms": 0, "trim_end_ms": 3000,
            "offset_ms": 0, "gain_db": 0.0, "fade_in_ms": 0, "fade_out_ms": 0,
        }
        tracks = [
            {**base, "track_id": "voice", "kind": "voice"},
            {**base, "track_id": "bgm", "kind": "music", "gain_db": -14.0},
        ]
        argv = worker._build_custom_mux_argv(
            Path("video.mp4"), [Path("voice.wav"), Path("bgm.wav")], tracks,
            Path("mix.mp4"), project,
        )
        joined = " ".join(argv)
        self.assertIn("asplit=2[avoice_main][avoice_sc0]", joined)
        self.assertIn("sidechaincompress=", joined)
        self.assertIn("loudnorm=I=-14.00:TP=-1.50:LRA=11.00", joined)
        self.assertIn("alimiter=limit=0.95:level=0", joined)

        with tempfile.TemporaryDirectory() as tmp:
            v = Path(tmp) / "v.mp4"
            a1 = Path(tmp) / "a1.wav"
            a2 = Path(tmp) / "a2.wav"
            for p in (v, a1, a2):
                p.write_bytes(b"stub")
            with patch("ump_core.worker.subprocess.run") as fake_run:
                fake_run.return_value = SimpleNamespace(returncode=0, stdout="ffmpeg version 6.1\n")
                key1 = worker._custom_mux_key(v, [a1, a2], tracks, None, project)
                key2 = worker._custom_mux_key(
                    v, [a1, a2], tracks, None,
                    {**project, "audio_mix": {**project["audio_mix"], "duck_bgm_db": -14.0}},
                )
        self.assertIsNotNone(key1)
        self.assertNotEqual(key1, key2)


class WorkerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.store = JobStore(self.root)
        self.job = self.store.create('test worker')['job_id']

    def test_copy_regular_output_copies_bounded_workspace_file(self):
        workspace = self.root / "sandbox"
        workspace.mkdir()
        source = workspace / "render.mp4"
        source.write_bytes(b"video")
        destination = self.root / "preview.partial.mp4"

        worker._copy_regular_output(source, destination, workspace=workspace, max_bytes=8)

        self.assertEqual(destination.read_bytes(), b"video")

    def test_copy_regular_output_rejects_symlink(self):
        workspace = self.root / "sandbox"
        workspace.mkdir()
        secret = self.root / "secret.bin"
        secret.write_bytes(b"not-render-output")
        source = workspace / "render.mp4"
        source.symlink_to(secret)

        with self.assertRaises(DomainError) as raised:
            worker._copy_regular_output(source, self.root / "preview.partial.mp4",
                                        workspace=workspace, max_bytes=64)

        self.assertEqual(raised.exception.code, "INVALID_ARTIFACT")
        self.assertFalse((self.root / "preview.partial.mp4").exists())

    def test_copy_regular_output_rejects_hardlink(self):
        workspace = self.root / "sandbox"
        workspace.mkdir()
        secret = self.root / "secret.bin"
        secret.write_bytes(b"not-render-output")
        source = workspace / "render.mp4"
        os.link(secret, source)

        with self.assertRaises(DomainError) as raised:
            worker._copy_regular_output(source, self.root / "preview.partial.mp4",
                                        workspace=workspace, max_bytes=64)

        self.assertEqual(raised.exception.code, "INVALID_ARTIFACT")
        self.assertFalse((self.root / "preview.partial.mp4").exists())

    def _advance_to_naskah_approved(self):
        chain = [
            ('set_brief', 'intake', 'brief_draft'),
            ('approve', 'brief_draft', 'brief_approved'),
            ('research', 'brief_approved', 'research_draft'),
            ('approve', 'research_draft', 'research_approved'),
            ('select_style', 'research_approved', 'style_approved'),
            ('write_naskah', 'style_approved', 'naskah_draft'),
            ('approve', 'naskah_draft', 'naskah_approved'),
            ('advance', 'naskah_approved', 'storyboard'),
        ]
        for action, expect, target in chain:
            if self.store.stage_of(self.job) == expect:
                self.store.advance(self.job, self.store.get(self.job)['rev'], action,
                                   expect=expect, to=target)
        self.assertEqual(self.store.stage_of(self.job), 'storyboard')
        return self.store.get(self.job)['rev']

    def test_finish_registers_additional_artifacts_atomically(self):
        composition = {
            "html": "<!doctype html><body>artifact test</body>",
            "width": 1080, "height": 1920, "fps": 30, "duration_frames": 30,
            "audio_enabled": False, "subtitles_enabled": False,
        }
        job = self.store.create("artifact bundle", mode="autonomous")
        custom = self.store.write_composition(job["job_id"], job["rev"], composition)
        run = self.store.claim(job["job_id"], custom["rev"], "preview")
        directory = self.root / "runs" / run["run_id"]
        (directory / "preview.mp4").write_bytes(b"video")
        (directory / "source.zip").write_bytes(b"source")
        (directory / "web-preview.html").write_text("<video controls>", encoding="utf-8")

        finished = self.store.finish(
            run["run_id"], "preview.mp4", None,
            additional_artifacts={"source": "source.zip", "web_preview": "web-preview.html"},
        )
        self.assertEqual(finished["status"], "finished")
        self.assertEqual(finished["artifact"]["kind"], "preview")
        self.assertEqual({item["kind"] for item in self.store.get(job["job_id"])["artifacts"]},
                         {"preview", "source", "web_preview"})

        second = self.store.create("artifact rollback", mode="autonomous")
        custom2 = self.store.write_composition(second["job_id"], second["rev"], composition)
        run2 = self.store.claim(second["job_id"], custom2["rev"], "preview")
        (self.root / "runs" / run2["run_id"] / "preview.mp4").write_bytes(b"video")
        with self.assertRaises(DomainError) as raised:
            self.store.finish(run2["run_id"], "preview.mp4", None,
                              additional_artifacts={"source": "../outside.zip"})
        self.assertEqual(raised.exception.code, "INVALID_ARTIFACT")
        self.assertEqual(self.store.get_run(run2["run_id"])["status"], "running")
        self.assertFalse(self.store.get(second["job_id"])["artifacts"])
        self.store.finish(run2["run_id"], None, "test abort")

    def test_worker_failure(self):
        rev = self._advance_to_naskah_approved()
        run = self.store.claim(self.job, rev, 'style_frame')['run_id']
        worker.execute_run(self.store, run, [sys.executable, '-c', 'raise SystemExit(7)'])
        status = JobStore(self.root).get(self.job)
        self.assertEqual(status['status'], 'failed')
        self.assertIn('exit 7', status['error'])
        self.assertFalse(status['artifacts'])
        self.assertFalse(list(self.root.rglob('*.mp4')))

    def test_submit_returns_id(self):
        # Spawn a real child whose lifetime is bounded by the parent's pipe.
        children = []
        def spawn(*args, **kwargs):
            p = subprocess.Popen([sys.executable, '-c', 'import sys; sys.stdin.read()'], stdin=subprocess.PIPE)
            children.append(p)
            self.addCleanup(p.wait, 5)
            assert p.stdin is not None
            self.addCleanup(p.stdin.close)
            return p
        with patch.object(worker, '_spawn', spawn, create=True):
            rev = self._advance_to_naskah_approved()
            run = worker.submit(self.store, self.job, rev, 'style_frame')
            self.assertIn('run_id', run)
            self.assertIsNone(children[0].poll())
            with self.assertRaisesRegex(DomainError, 'ALREADY_RUNNING'):
                worker.submit(self.store, self.job, rev, 'style_frame')

    def test_document_targets_publish_json_without_render(self):
        job = self.store.create('documents')['job_id']
        self.store.revise(job, 1, {'brief': 'Topik CSW untuk penonton komuter'})
        rev = self.store.get(job)['rev']
        run = self.store.claim(job, rev, 'brief')['run_id']
        finished = worker.execute_run(self.store, run)
        self.assertEqual(finished['status'], 'finished')
        self.assertEqual(finished['artifact']['kind'], 'brief')
        path = self.root / finished['artifact']['path']
        self.assertTrue(path.is_file())
        self.assertEqual(path.name, 'brief.json')
        import json as _json
        self.assertIn('CSW', _json.loads(path.read_text())['brief'])

    def test_document_target_requires_its_stage(self):
        with self.assertRaisesRegex(DomainError, 'STAGE_ORDER'):
            self.store.claim(self.job, 1, 'brief')
        job = self.store.create('documents')['job_id']
        self.store.revise(job, 1, {'brief': 'x'})
        self.store.claim(job, 2, 'brief')

    def test_abandoned_worker(self):
        rev = self._advance_to_naskah_approved()
        run = self.store.claim(self.job, rev, 'style_frame')['run_id']
        run_dir = self.root / 'runs' / run
        # Real OS lock, then SIGKILL without finish.
        child = subprocess.Popen([sys.executable, '-c',
            'import fcntl,sys; f=open(sys.argv[1],"w"); fcntl.flock(f,2); print("ready",flush=True); sys.stdin.read()',
            str(run_dir / 'worker.lock')], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        try:
            assert child.stdout is not None
            self.assertEqual(child.stdout.readline(), b'ready\n')
            (run_dir / 'started').touch()
            child.kill()
            child.wait(5)
        finally:
            assert child.stdin is not None and child.stdout is not None
            child.stdin.close()
            child.stdout.close()
        worker.reconcile(self.store, self.job)
        self.assertEqual(JobStore(self.root).get_run(run)['status'], 'failed')
        self.assertNotEqual(self.store.claim(self.job, 1, 'style_frame')['run_id'], run)

    def test_import_audio(self):
        audio = self.root / 'assets' / 'audio'
        audio.mkdir(parents=True)
        (audio / 'vo.mp3').write_bytes(b'fixture')
        work = self.root / 'work'
        work.mkdir()
        (work / 'captions.json').write_text('{"words":[{"text":"guess","start_ms":40,"end_ms":10}]}')
        calls = []
        def runner(argv):
            calls.append(argv)
            raise DomainError('RENDER_FAILED', 'transcriber not installed')
        with self.assertRaisesRegex(DomainError, 'transcriber not installed'):
            worker.prepare_audio(self.root, runner)
        self.assertIn('external', calls[0])
        self.assertFalse((work / 'captions.json').exists())


class WorkerV230ProjectionAndDurationTests(unittest.TestCase):
    def test_projection_is_populated(self):
        import json
        from ump_core import resources

        proj = resources.estimate_render_projection('custom_render', audio_enabled=True)
        self.assertGreater(proj['projected_bytes'], 0)
        self.assertGreater(proj['projected_temp_bytes'], 0)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store = JobStore(root)
            run_dir = root / 'runs' / 'r1'
            run_dir.mkdir(parents=True)
            report = {
                'schema_version': 1,
                'status': 'running',
                'workload': 'custom_render',
                'backend': 'custom',
                'projection': proj,
                'budget_checks': [],
                'budget': None,
                'disk_before': None,
                'disk_after': None,
                'wall_time_seconds': 0.0,
                'peak_memory_bytes': 0,
            }
            fake_sample = {
                'root_free_bytes': 20 * 1024**3,
                'data_root_free_bytes': 20 * 1024**3,
                'data_root_used_bytes': 1 * 1024**3,
                'temp_free_bytes': 8 * 1024**3,
                'projected_temp_bytes': 0,
                'root_device': 1,
                'data_root_device': 1,
                'memory_headroom_bytes': 2 * 1024**3,
                'memory_headroom_complete': True,
            }
            with patch.object(resources, 'probe_resources', return_value=dict(fake_sample)):
                for phase in ('initial', 'custom_capture', 'custom_ready'):
                    worker._run_budget_check(store, run_dir, 'custom_render', proj, report, phase, 0.0)

            self.assertEqual(report['budget']['decision'], 'allow')
            self.assertGreater(report['budget']['projected_bytes'], 0)
            self.assertGreater(report['budget']['projected_temp_bytes'], 0)
            self.assertEqual(
                report['latest_probe']['projected_temp_bytes'],
                report['budget']['projected_temp_bytes'],
            )
            self.assertGreater(report['latest_probe']['projected_temp_bytes'], 0)
            saved = json.loads((run_dir / 'resources.json').read_text(encoding='utf-8'))
            self.assertGreater(saved['budget']['projected_bytes'], 0)
            self.assertGreater(saved['budget']['projected_temp_bytes'], 0)
            self.assertEqual(
                saved['latest_probe']['projected_temp_bytes'],
                saved['budget']['projected_temp_bytes'],
            )
            self.assertGreater(saved['latest_probe']['projected_temp_bytes'], 0)

    def test_duration_cap_boundary(self):
        from ump_core import composition

        base = {
            'html': '<!doctype html><body><p>ok</p></body>',
            'width': 1080,
            'height': 1920,
            'fps': 30,
            'audio_enabled': False,
            'subtitles_enabled': False,
        }
        for valid_frames in (1800, 1801, 3600):
            validated = composition.validate_composition({**base, 'duration_frames': valid_frames})
            self.assertEqual(validated['duration_frames'], valid_frames)

        with self.assertRaises(DomainError) as exc_info:
            composition.validate_composition({**base, 'duration_frames': 3601})
        self.assertEqual(exc_info.exception.code, 'DURATION_LIMIT_EXCEEDED')

        import time
        from ump_core import sandbox

        self.assertEqual(worker.RUN_TIMEOUT, 1500)
        self.assertEqual(sandbox.MAX_RUNTIME_S, 1500)
        self.assertEqual(sandbox.ASR_MAX_RUNTIME_S, 900)
        self.assertEqual(worker._render_timeout_seconds(None), 1500.0)
        self.assertEqual(worker._render_timeout_seconds(1800), 900.0)
        self.assertEqual(worker._render_timeout_seconds(1801), 1051.0)
        self.assertEqual(worker._render_timeout_seconds(2400), 1200.0)
        self.assertEqual(worker._render_timeout_seconds(3600), 1500.0)
        self.assertGreater(worker._remaining_seconds(time.monotonic() + 1450.0), 1400.0)
        self.assertEqual(sandbox._positive_timeout(1500), 1500)
        with self.assertRaises(DomainError) as asr_exc:
            sandbox._positive_timeout(901, max_runtime=sandbox.ASR_MAX_RUNTIME_S)
        self.assertEqual(asr_exc.exception.code, 'INVALID_PAYLOAD')
        with patch.object(worker, 'RUN_TIMEOUT', 0.2):
            self.assertEqual(worker._render_timeout_seconds(3600), 0.2)
            self.assertEqual(worker._render_timeout_seconds(None), 0.2)

