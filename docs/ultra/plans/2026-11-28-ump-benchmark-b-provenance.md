# UMP v2.0.1 benchmark B provenance repair — implementation plan

**Goal:** register locally generated Indonesian VO honestly in a UMP job, render it through the normal worker, and close the factual/speech-timed benchmark only with real research, approved script, word timing, anchors, subtitle ownership and operator playback evidence.
**Architecture:** a maintenance CLI imports an operator-owned local audio file into the existing `audio_library` snapshot using the same validated metadata and pinned blob shape as Telegram import, without inventing a Telegram message. `write_composition` then pins the voice in a new revision; the existing worker handles muxing. The final G6/G7 benchmark needs a separately approved naskah path; do not call a visually-captioned clip with no timing/anchors a passing speech-timed benchmark.
**Tech stack:** Python stdlib, existing `JobStore`/`ump_core.composition`, ffprobe, `unittest`, Piper VO, existing WhisperX/faster-whisper adapters.
**Spec:** `docs/ultra/specs/2026-11-25-ump-v2.0-master-blueprint.md` §§ benchmark B, G6/G7/G10.

## Global constraints
- Do not fake a Telegram attachment or an operator approval; each record states its real provenance.
- Never modify the accepted rev4 artifact in place; new import/write/render makes new revisions and runs.
- Local audio is a private, regular, owned file under `DATA_ROOT/imports`, ≤20 MiB and SHA-256 matched; do not accept arbitrary filesystem paths or symlinks.
- Render serially under the global lease and respect soft/hard disk gates.
- Factual claims must cite real source records and pass `fact_refs`; word timing status must reflect the actual provider result.
- Treat normal-speed operator playback as a separate acceptance gate.

## Review focus
1. Symlink, traversal, world-readable, hash mismatch or unsupported codec never becomes an audio library entry.
2. Failed import leaves revision and blob store unchanged; a successful one pins bytes and provenance under a new revision.
3. Rendered output's audio stream and source manifest match the registered voice hash; voice is audible in all six windows, picture is not silently replaced.
4. Captions in scene are not mislabeled ASS/word-timed; no double ownership.
5. No provenance or research claim based only on a manually muxed external file.

### Task 1: honest local-audio import utility
**Files:** create `scripts/import_local_audio.py`, `tests/test_import_local_audio.py`; update `scripts/README.md`.
**Interfaces:** `import_local_audio(store: JobStore, job_id: str, rev: int, source_name: str, track_id: str, kind: str, sha256: str, provenance: str) -> dict`.
- [ ] Test an isolated `DATA_ROOT/imports/vo_bed.m4a` with a real ffmpeg-generated AAC fixture: one import increments revision and keeps copied bytes/hash; traversal, symlink, public perms, hash mismatch, invalid codec and duplicate `track_id` fail with no new revision.
- [ ] Run focused tests; expected RED on missing helper.
- [ ] Implement with `read_bounded_regular_file`, `validate_audio_library`, ffprobe normalization, `O_EXCL` private blob copy, `store.revise`; no new public plugin action. On failure remove only the blob created by this invocation.
- [ ] Run focused audio and regression tests; expected GREEN. Commit this task.

### Task 2: exercise the benchmark with a registered track
**Files:** append evidence to `docs/verification/ump-v2-m5-benchmarks.md` only after real results; production data under `~/.hermes/ump` with user authorization.
- [ ] Inventory original rev4/run `DFrn1HV0KqemFrmM` and `vo_bed.m4a` hash, then copy bed into `DATA_ROOT/imports` privately.
- [ ] Import into explainer job `vyZCxi1ewM4Rsp9_` as `voice` with provenance `Piper id_ID-news_tts-medium, local generation`; write composition on a new revision using the unchanged HTML, `audio_enabled=true`, one voice reference, and scene-text ownership; keep ASS/anchor claims pending.
- [ ] Run a serial preview; read back run/job/source artifact, ffprobe 900 frames / 30 s / 1080×1920 H.264 + AAC, compare video frame samples and audio windows; exact artifact hashes recorded. If the gate is not `allow`, stop before render.
- [ ] Do not close G6/G7 or claim an approved factual research record based on this partial exercise.

### Task 3: close the factual speech-timed gate
**Files:** `docs/verification/ump-v2-m5-benchmarks.md`, `docs/verification/ump-v2-progress.md` and job artifacts in the authorized DATA_ROOT.
- [ ] Choose a verifiable phenomenon and primary factual sources; create a *new* directed benchmark job and real worker-produced brief/research artifacts. Ask the operator one clear approval for each pending artifact after installed tool and gateway reload are verified; never reuse prior generic "Setuju" messages.
- [ ] Author/approve style and script with fact_refs, synthesize VO, import via Task 1, generate word timeline through the real provider, add speech anchors and ASS/web subtitle with only one owner, render and verify decoded before/on/after anchor frames.
- [ ] Send the actual MP4; record the operator's normal-speed listening/playback verdict bound to the new run. If unavailable, keep G10 partial.

## Self-review
- T1 is a maintenance import, not a new public action; a patch version remains coherent. T2 is useful evidence but explicitly not the factual/timing gate. T3's two or more human approvals are dependencies rather than hidden scripted bypasses.
- Every Review Focus item maps to T1 negative tests or T2/T3 artifact checks. No task assumes generated audio has rights that the source record cannot establish.
- The plan is scoped separately from approval transport and release documentation; implementation can pause at a human gate without labeling it complete.
