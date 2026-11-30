import os
import tempfile
import unittest
from pathlib import Path

from ump_core import tts


class ResolvePiperTests(unittest.TestCase):
    def test_raises_when_binary_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {"UMP_PIPER_BIN": str(Path(tmp) / "nope"),
                   "UMP_PIPER_MODEL": str(Path(tmp) / "model.onnx")}
            with self.assertRaises(tts.PiperUnavailable) as raised:
                tts.resolve_piper(env)
            self.assertIn("piper", str(raised.exception).lower())

    def test_raises_when_model_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / "piper"
            binary.write_text("#!/bin/sh\nexit 0\n")
            binary.chmod(0o755)
            env = {"UMP_PIPER_BIN": str(binary),
                   "UMP_PIPER_MODEL": str(Path(tmp) / "model.onnx")}
            with self.assertRaises(tts.PiperUnavailable) as raised:
                tts.resolve_piper(env)
            self.assertIn("model", str(raised.exception).lower())

    def test_returns_both_paths_when_present(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary = Path(tmp) / "piper"
            binary.write_text("#!/bin/sh\n")
            binary.chmod(0o755)
            model = Path(tmp) / "m.onnx"
            model.write_bytes(b"x")
            env = {"UMP_PIPER_BIN": str(binary), "UMP_PIPER_MODEL": str(model)}
            self.assertEqual(tts.resolve_piper(env), (binary, model))


class SynthesizeTests(unittest.TestCase):
    def test_rejects_empty_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(tts.PiperFailed):
                tts.synthesize("   ", Path(tmp) / "out.wav")

    def test_rejects_text_over_the_cap(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(tts.PiperFailed) as raised:
                tts.synthesize("a" * (tts.MAX_TTS_CHARS + 1), Path(tmp) / "out.wav")
            self.assertIn(str(tts.MAX_TTS_CHARS), str(raised.exception))


if __name__ == "__main__":
    unittest.main()


import io
import wave
from pathlib import Path
from unittest.mock import patch

from ump_core.jobs import DomainError, JobStore
from ump_core import tools


def tiny_wav():
    out = io.BytesIO()
    with wave.open(out, "wb") as stream:
        stream.setnchannels(1)
        stream.setsampwidth(2)
        stream.setframerate(16000)
        stream.writeframes(b"\0\0" * 4000)
    return out.getvalue()


WAV_PROBE = {"source_format": "wav", "media_type": "audio/wav", "codec": "pcm_s16le",
             "duration_ms": 250, "sample_rate": 16000, "channels": 1}


class SynthesizeVoiceTests(unittest.TestCase):
    def _job(self, tmp):
        store = JobStore(Path(tmp) / "data")
        job = store.create("vo", mode="autonomous")
        store.set_stage(job["job_id"], 1, "naskah_approved")
        return store, job["job_id"]

    def test_registers_track_like_an_import(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            store, job_id = self._job(tmp)
            with patch("ump_core.tts.synthesize") as fake:
                def write(text, output, env=None):
                    Path(output).write_bytes(tiny_wav())
                    return output
                fake.side_effect = write
                with patch.object(tools, "_probe_audio_file", return_value=dict(WAV_PROBE)):
                    result = tools._job(store, "synthesize_voice", {
                        "job_id": job_id, "rev": 1, "track_id": "vo1", "text": "Halo dunia",
                    })
            record = result["audio_library"][0]
            self.assertEqual(record["track_id"], "vo1")
            self.assertEqual(record["kind"], "voice")
            self.assertEqual(record["codec"], "pcm_s16le")
            self.assertEqual(record["rights_status"], "unverified")
            self.assertIn("piper", record["provenance"].lower())
            blob = store.root / "jobs" / job_id / "audio_blobs" / f"{record['blob_ref']}.wav"
            self.assertTrue(blob.is_file())

    def test_unavailable_piper_is_a_domain_error(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            store, job_id = self._job(tmp)
            with patch("ump_core.tts.synthesize", side_effect=tts.PiperUnavailable("no piper")):
                with self.assertRaises(DomainError) as raised:
                    tools._job(store, "synthesize_voice", {
                        "job_id": job_id, "rev": 1, "track_id": "vo1", "text": "Halo",
                    })
            self.assertEqual(raised.exception.code, "TTS_UNAVAILABLE")

    def test_duplicate_track_id_is_rejected(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            store, job_id = self._job(tmp)
            with patch("ump_core.tts.synthesize") as fake:
                def write(text, output, env=None):
                    Path(output).write_bytes(tiny_wav())
                    return output
                fake.side_effect = write
                with patch.object(tools, "_probe_audio_file", return_value=dict(WAV_PROBE)):
                    first = tools._job(store, "synthesize_voice", {
                        "job_id": job_id, "rev": 1, "track_id": "vo1", "text": "Halo",
                    })
                    with self.assertRaises(DomainError) as raised:
                        tools._job(store, "synthesize_voice", {
                            "job_id": job_id, "rev": first["rev"], "track_id": "vo1", "text": "Lagi",
                        })
            self.assertEqual(raised.exception.code, "AUDIO_TRACK_EXISTS")

    def test_empty_text_is_rejected(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            store, job_id = self._job(tmp)
            with self.assertRaises(DomainError) as raised:
                tools._job(store, "synthesize_voice", {
                    "job_id": job_id, "rev": 1, "track_id": "vo1", "text": "   ",
                })
            self.assertEqual(raised.exception.code, "INVALID_AUDIO_TRACK")
