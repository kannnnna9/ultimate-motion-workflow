# ledger — plan: docs/ultra/plans/2026-11-28-ump-aviation-preview.md
Task A: pending — local Piper VO with measured per-line duration and provenance; no job mutation before integration.
Task B: pending — original seekable six-beat diagram composition and visual probe.
Task C: pending — import VO, pin approved naskah and custom composition, render/ASR/ASS with budget gate.
Task D: pending — decoded MP4/anchor/subtitle/source-bundle QA and operator preview delivery.
Ruling: legacy `style_frame` refused `STAGE_ORDER` at `naskah_approved` because storyboard stage is mandatory in code although v1.6.0 docs say optional. Do not fake a storyboard; continue approved script on the v2 custom composition route, which explicitly accepts `naskah_approved` and supports the preview checkpoint. Cost: custom art and actual VO/ASR take longer than a preset frame, but can meet the six-beat visual requirement.
TDD exemption for A/B: creative scratch artefacts and external audio/browser probes have no durable code diff; use measured audio, browser seeks and decoded frames as concrete gates. If either lane alters repository code, add a failing regression before implementation.
