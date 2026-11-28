"""Private maintenance import for locally generated audio, without a fake chat event."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import secrets
import stat
from pathlib import Path

from ump_core.composition import MAX_AUDIO_TRACK_BYTES, MAX_AUDIO_TRACKS, validate_audio_library
from ump_core.jobs import DomainError, JobStore, read_bounded_regular_file
from ump_core.tools import _probe_audio_file
from ump_core.worker import owned

_SOURCE = re.compile(r"[a-z][a-z0-9_-]{0,47}\.(?:mp3|ogg|wav|m4a|opus|aac|flac|webm)\Z")
_TRACK = re.compile(r"[a-z][a-z0-9_-]{0,47}\Z")
_SHA = re.compile(r"[0-9a-f]{64}\Z")
_KINDS = {"voice", "music", "sfx", "ambience"}
_STAGES = {"intake", "naskah_approved", "composition_draft", "preview", "final_ready"}


def import_local_audio(store: JobStore, job_id: str, rev: int, source_name: str,
                       track_id: str, kind: str, sha256: str, provenance: str) -> dict:
    """Pin an owned audio file into a new job revision with its actual source."""
    if (not isinstance(source_name, str) or not _SOURCE.fullmatch(source_name)
            or not isinstance(track_id, str) or not _TRACK.fullmatch(track_id)
            or kind not in _KINDS or not isinstance(sha256, str) or not _SHA.fullmatch(sha256)
            or not isinstance(provenance, str) or not provenance.strip()
            or provenance != provenance.strip() or len(provenance) > 1024):
        raise DomainError("INVALID_AUDIO_TRACK", "source, track, hash or provenance is invalid")
    current = store.get(job_id)
    if rev != current["rev"]:
        raise DomainError("STALE_REVISION", f"expected {current['rev']}")
    if current["stage"] not in _STAGES:
        raise DomainError("STAGE_ORDER", "local audio is only supported on the custom composition route")
    library = validate_audio_library(store.get_revision_payload(job_id, rev).get("audio_library", []))
    if len(library) >= MAX_AUDIO_TRACKS:
        raise DomainError("AUDIO_TRACK_LIMIT_EXCEEDED", "job audio library is full")
    if any(record["track_id"] == track_id for record in library):
        raise DomainError("AUDIO_TRACK_EXISTS", track_id)

    incoming = store.root / "imports"
    if incoming.is_symlink():
        raise DomainError("INVALID_AUDIO_SOURCE", "imports directory must not be a symlink")
    incoming.mkdir(mode=0o700, exist_ok=True)
    directory_info = incoming.stat()
    if (incoming.resolve() != incoming or directory_info.st_uid != os.getuid()
            or stat.S_IMODE(directory_info.st_mode) & 0o077):
        raise DomainError("INVALID_AUDIO_SOURCE", "imports directory must be owned and private")
    source = owned(store.root, Path("imports") / source_name)
    try:
        info = source.lstat()
    except OSError as exc:
        raise DomainError("INVALID_AUDIO_SOURCE", "source file is unavailable") from exc
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1
            or stat.S_IMODE(info.st_mode) & 0o077):
        raise DomainError("INVALID_AUDIO_SOURCE", "source must be a private regular file")
    data = read_bounded_regular_file(source, MAX_AUDIO_TRACK_BYTES, error_code="INVALID_AUDIO_SOURCE")
    digest = hashlib.sha256(data).hexdigest()
    if digest != sha256:
        raise DomainError("AUDIO_INTEGRITY", "source hash does not match declared digest")

    blob_ref = secrets.token_urlsafe(12)
    audio_root = owned(store.root, Path("jobs") / job_id / "audio_blobs")
    audio_root.mkdir(mode=0o700, exist_ok=True)
    blob = audio_root / f"{blob_ref}{source.suffix}"
    fd = os.open(blob, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "wb") as output:
            output.write(data)
        probe = _probe_audio_file(blob)
        record = {
            "track_id": track_id, "blob_ref": blob_ref, "kind": kind,
            "sha256": digest, "size_bytes": len(data), "extension": source.suffix,
            "source_format": probe["source_format"], "media_type": probe["media_type"],
            "codec": probe["codec"], "duration_ms": probe["duration_ms"],
            "sample_rate": probe["sample_rate"], "channels": probe["channels"],
            "provenance": provenance, "rights_status": "unverified",
        }
        updated = validate_audio_library([*library, record])
        result = store.revise(job_id, rev, {"audio_library": updated})
        return {**result, "audio_library": updated}
    except Exception:
        blob.unlink(missing_ok=True)
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="UMP DATA_ROOT, never a code checkout")
    parser.add_argument("--job-id", required=True)
    parser.add_argument("--rev", type=int, required=True)
    parser.add_argument("--source-name", required=True, help="basename inside DATA_ROOT/imports")
    parser.add_argument("--track-id", required=True)
    parser.add_argument("--kind", choices=sorted(_KINDS), required=True)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--provenance", required=True)
    args = parser.parse_args()
    result = import_local_audio(JobStore(args.root), args.job_id, args.rev, args.source_name,
                                args.track_id, args.kind, args.sha256, args.provenance)
    print(json.dumps({"job_id": result["job_id"], "rev": result["rev"],
                      "audio_library": result["audio_library"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
