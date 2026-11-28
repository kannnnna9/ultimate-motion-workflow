# Aviation explainer preview — implementation plan

**Goal:** Produce a real 30 s Indonesian explainer preview from the operator-approved brief/research/naskah of job `SLgxFNn2nhjmqC4Y`, with registered local VO, resolved word timing, two speech-bound visual actions, one ASS subtitle owner, and decoded-motion QA.
**Architecture:** Continue the same directed job from `naskah_approved` using v2 custom composition, which permits an optional storyboard and pins the approved naskah hash. Author original deterministic Canvas/SVG scene and offline Piper VO independently, then import voice into JobStore, write composition via `ump_core.tools.dispatch`, and render through the normal worker. Keep all approvals immutable; preview awaits a separate operator decision.
**Tech stack:** UMP JobStore, Piper Indonesian model, FFmpeg, WhisperX/faster-whisper provider fallback, Playwright recorder, Canvas 2D, ASS, ffprobe.
**Spec:** `docs/ultra/specs/2026-11-25-ump-v2.0-master-blueprint.md`; approved job rev7 and `docs/verification/ump-v2.0.1-aviation-source-notes.md`.

## Global Constraints
- Job `SLgxFNn2nhjmqC4Y` rev7 `naskah_approved`, artefact `hWlp18-YhGQaFkz_`; exact narration immutable. Brief rev3/research rev4/naskah rev7 each has a distinct operator message; no synthetic approvals.
- 1080×1920, 30 fps, 900 frames, six beats, sourced NASA Glenn/FAA. Visual action must illustrate air deflection and lift/pressure, not animated slides.
- Use a **real local** VO source and actual word alignment provider; cue times in rev7 are estimates. If alignment fails, do not forge timings or claim G6/G7.
- `subtitle_mode=ass`, `subtitles_enabled=true`, `draws_speech_text=false`, exactly one pinned voice track, two valid speech anchors; no duplicate scene captions. One render at a time, budget decision `allow` before expensive work. No remote push/tag/release or production plugin reinstall in this plan.

## Review Focus
1. Approved naskah text/refs survive audio and composition revisions unchanged.
2. Local voice provenance, sha256 and audio duration match JobStore and source bundle.
3. Provider's word timestamps, not cue estimates, trigger two visual actions at quantized frames; fallback status is labeled.
4. ASS caption is legible on phone, not duplicated by Canvas copy; source card holds through the end.
5. MP4 decoded frames demonstrate air and lift motion without unintended freeze; art and source bundle bind to the same run/revision.

## Dependency graph
Audio A ─────┐
             ├→ Integration C → Verification D
Visual B ────┘

### Task A — local VO and provenance (independent of B)
**Files:** scratch `aviation/voice/` (six line WAVs, bed, measurements); private `~/.hermes/ump/imports/aviation-voice.m4a` only after source validation.
**Interfaces:** consumes the exact six `naskah.beats[].narration` from job rev7; produces a private, decoded, non-clipped ~30 s M4A, SHA-256, per-beat measured speech intervals and model/config identity.
- [ ] Locate existing Piper runtime/model+config and measure each line; reject replacement text or a missing model.
- [ ] Mix six lines to an exact 30 s bed with speech at their beat starts and silence/source-card tail; verify ffprobe, PCM energy windows, duration, clipping and sha256.
- [ ] Copy the verified bed as a private regular file under DATA_ROOT/imports; do not import into the job before C's preflight.

### Task B — original seekable visual (independent of A)
**Files:** scratch `aviation/visual/index.html`, storyboard/shot plan, probe output; no repo preset modifications.
**Interfaces:** consumes approved six beats/cue intent and `minimal-explainer` visual register; produces self-contained HTML with `window.UMP={width,height,fps,durationFrames,ready,setTimeline,seek}`; `setTimeline` reads actual words/anchors from worker when available. Canvas draws scene as pure function of t.
- [ ] Write six-shot/action plan: physical plane, engine thrust vs drag, airfoil airflow down, pressure/lift as same aerodynamic force, balanced forces only for straight steady flight, source card. Define `flow_turn` and `lift_arrow` visual action IDs.
- [ ] Draw and probe distinct frames, forward/backward seek, 30 s duration and safe areas with a local browser/capture; use no network or wall-clock randomness.
- [ ] Quantify relevant object's movement at action windows; keep VO/caption band vacant and source credit legible.

### Task C — bind approved job and render
**Files:** DATA_ROOT job revisions and run (append-only); scratch integration command/report.
**Interfaces:** consumes A's M4A and B's HTML, current approved rev7; produces a new composition revision and a worker preview run with ASR timeline, ASS and source bundle.
- [ ] Preflight exact job stage/rev, approvals, source checksum and resource lease/budget. Import A through `scripts/import_local_audio.py` with declared hash/provenance; read back library/track.
- [ ] Validate `composition` payload with 900 frames, voice track, ASS style, two word IDs resolved from approved transcript; write through normal tool dispatcher. Do not use a fake Telegram attachment or mutate approvals.
- [ ] Render with shared lease; wait for a terminal result/notification, then read exact run, sidecars, source bundle and resource report. If ASR or resource gate fails, stop without a fabricated preview.

### Task D — QA and handoff
**Files:** verification addendum and ledger; deliverable MP4 copy for Telegram.
- [ ] `ffprobe` video/audio/30 s/900 frames, decode all frames, check two anchor windows before/on/after and no unintended >0.5 s freeze; inspect subtitle/source safe area and VO text match.
- [ ] Verify source archive, approved naskah hash, audio sha and JobStore artifact/run binding; distinguish technical proof from operator 1× playback.
- [ ] Record exact evidence, commit only verified docs/plan, attach real preview and ask for **preview-only** operator approval. No release/push/tag.

## Ruling
The legacy preset route refused `style_frame` at `naskah_approved` because it requires the `storyboard` stage, despite v1.6.0 saying storyboards are optional. Do not synthesize a storyboard approval or force that stage. The v2 custom route is explicitly allowed from `naskah_approved` and preserves the approved script; cost if wrong: custom scene takes longer, but avoids a false style-frame gate and better meets the actual brief.

## Self-review
Each requirement maps to A (VO), B (actions), C (pin/alignment/render), or D (decoded QA). The two independent lanes touch only separate scratch directories; JobStore mutations start at C. Timing and voice identity are concrete outputs, not placeholders. No step asks the model to approve its own artifact. Acceptance stays open until the MP4 and human playback are verified.
