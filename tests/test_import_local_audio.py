import hashlib
import json
import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path

from ump_core.jobs import DomainError, JobStore
from scripts.import_local_audio import import_local_audio


class LocalGeneratedAudioTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "ump"
        self.store = JobStore(self.root)
        self.job = self.store.create("local voice", mode="autonomous")["job_id"]
        self.imports = self.root / "imports"
        self.imports.mkdir(mode=0o700)
        self.source = self.imports / "vo_bed.m4a"
        subprocess.run([
            "ffmpeg", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=0.5",
            "-c:a", "aac", "-b:a", "64k", "-y", str(self.source),
        ], check=True, capture_output=True, timeout=15)
        self.source.chmod(0o600)
        self.sha = hashlib.sha256(self.source.read_bytes()).hexdigest()

    def tearDown(self):
        self.tmp.cleanup()

    def do_import(self, **kw):
        return import_local_audio(self.store, self.job, kw.get("rev", 1),
                                  kw.get("source_name", "vo_bed.m4a"),
                                  kw.get("track_id", "voice"), kw.get("kind", "voice"),
                                  kw.get("sha256", self.sha),
                                  kw.get("provenance", "Generated locally with Piper voice model"))

    def test_import_pins_real_audio_with_honest_provenance(self):
        result = self.do_import()
        self.assertEqual(result["rev"], 2)
        record = result["audio_library"][0]
        self.assertEqual(record["sha256"], self.sha)
        self.assertEqual(record["codec"], "aac")
        self.assertEqual(record["provenance"], "Generated locally with Piper voice model")
        self.assertEqual(record["rights_status"], "unverified")
        blob = self.root / "jobs" / self.job / "audio_blobs" / f"{record['blob_ref']}.m4a"
        self.assertEqual(blob.read_bytes(), self.source.read_bytes())
        self.assertEqual(stat.S_IMODE(blob.stat().st_mode), 0o600)
        self.source.write_bytes(b"source changed after import")
        self.assertEqual(hashlib.sha256(blob.read_bytes()).hexdigest(), self.sha)

    def test_bad_sources_fail_without_revision_or_blob(self):
        for name, change in (
            ("traversal", lambda: {"source_name": "../vo_bed.m4a"}),
            ("missing", lambda: {"source_name": "missing.m4a"}),
            ("hash", lambda: {"sha256": "0" * 64}),
            ("public", lambda: (self.source.chmod(0o644), {})[1]),
            ("symlink", self._make_symlink),
            ("mismatch", self._make_mismatched_extension),
        ):
            with self.subTest(name=name):
                try:
                    args = change()
                    with self.assertRaises(DomainError):
                        self.do_import(**args)
                    self.assertEqual(self.store.get(self.job)["rev"], 1)
                    blobs = self.root / "jobs" / self.job / "audio_blobs"
                    self.assertEqual(list(blobs.iterdir()) if blobs.exists() else [], [])
                finally:
                    if self.source.is_symlink():
                        self.source.unlink()
                    if not self.source.exists():
                        self.source.write_bytes(self._fixture_bytes)
                    self.source.chmod(0o600)

    def _make_symlink(self):
        self._fixture_bytes = self.source.read_bytes()
        other = self.imports / "other.m4a"
        other.write_bytes(self._fixture_bytes)
        other.chmod(0o600)
        self.source.unlink()
        self.source.symlink_to(other)
        return {}

    def _make_mismatched_extension(self):
        wrong = self.imports / "fake.mp3"
        wrong.write_bytes(self.source.read_bytes())
        wrong.chmod(0o600)
        return {"source_name": "fake.mp3", "sha256": hashlib.sha256(wrong.read_bytes()).hexdigest()}

    def test_duplicate_track_is_refused_without_new_revision(self):
        self.do_import()
        with self.assertRaises(DomainError) as caught:
            self.do_import(rev=2)
        self.assertEqual(caught.exception.code, "AUDIO_TRACK_EXISTS")
        self.assertEqual(self.store.get(self.job)["rev"], 2)


if __name__ == "__main__":
    unittest.main()
