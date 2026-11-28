# ledger — plan: docs/ultra/plans/2026-11-28-ump-benchmark-b-provenance.md
Task 1: complete (RED `ModuleNotFoundError: scripts.import_local_audio`, then RED missing-file `FileNotFoundError`; GREEN `test_import_local_audio.py` 3 OK and `test_audio_tools.py` 6 OK). The source is basename-only under private imports, verified by SHA/ffprobe, and a new revision pins a private blob; failed imports do not advance the job.
Task 2: pending; benchmark production job mutation authorized by operator, original rev4 immutable.
Task 3: blocked on real staged operator approvals and playback after plugin install; no synthetic approval in production.
Ruling: use a private maintenance CLI, not a new public plugin action — avoids changing the approval/auth surface and patch version; if the operator needs chat-side generation later, a separate feature is required.
