# UMP approval evidence repair — implementation plan

**Goal:** one authorized inbound DM approval can advance exactly one matching job/revision/stage/artifact even when the gateway hook and UMP tool execute in different processes; no model-generated approval is accepted.
**Architecture:** preserve the existing `approvals.json` record keyed by chat/user/message ID. Classify short affirmative sentences and parse exact commands from authorized inbound Telegram DMs; persist only decision/stage or command fields, never the original text. Validate against the current tool call and atomically consume the message after `JobStore.approve` succeeds while holding an interprocess lock. Do not treat global process memory or copied chat history as authorization.
**Tech stack:** Python stdlib `fcntl`, JSON, `unittest`, existing `JobStore`.
**Spec:** `docs/ultra/specs/2026-11-25-ump-v2.0-master-blueprint.md` §§ ADR-007, G1.

## Global constraints
- Never synthesize an operator message or write an approval to the production JobStore during tests.
- Retain exact command approval compatibility and Telegram-audio attachment authorization.
- Approval remains revision/artifact bound and expires after 600 seconds; ambiguous/rejected/stale/non-DM/unauthorized text fails closed.
- No raw arbitrary inbound text in a diagnostic log or the approval record.

## Review focus
1. Hook/tool in different OS processes; direct `_EVENTS` mutation is not evidence.
2. One message cannot approve two different jobs, and concurrent processes cannot claim it twice.
3. Wrong revision/artifact/stage or stale record cannot succeed; failure does not advance the job.
4. Explicit command and audio attachment paths still work.
5. No sensitive text is logged or stored as new evidence; only classified fields persist with bounded TTL.

### Task 1: cross-process positive and negative tests
**Files:** modify `tests/test_approval_sentence.py`.
**Interfaces:** `inbound(message, gateway)` records an authorized affirmative DM; `_job(store,'approve',payload)` validates in a fresh process using `HERMES_SESSION_*` and the owned data root.
- [ ] Write an isolated temp-root test: inbound `Setuju` in parent, tool approve in child; assert `brief_approved` plus one approval row; second attempt with same message fails. Test wrong stage/rev and negative text; assert no approval.
- [ ] Run `PYTHONPATH=. python3 -m unittest tests.test_approval_sentence`; expect cross-process test failure before code change.

### Task 2: persistent one-use evidence
**Files:** modify `ump_core/tools.py`, `tests/test_approval_sentence.py`.
**Interfaces:** `_claimed_command(expected, job_id, rev, *, consume)` validates the current message against one requested command/artefact; `_command_lock()` serializes read/check, `store.approve`, and consume.
- [ ] Persist only classified affirmative stage or parsed command fields in `inbound`; preserve compatibility with still-valid legacy records. Add owned-file interprocess lock, nonnegative TTL, and one-use consume after successful database approval.
- [ ] Remove approval fallback from `_EVENTS`/`_turn_operator_text`; keep audio attachment authorization unchanged. Remove inbound raw-text diagnostic logger.
- [ ] Run focused approval/audio tests; expect all OK and no raw-text log in isolated test root.

### Task 3: integration and release boundary
**Files:** modify `docs/verification/ump-v2-progress.md` (only verified result, no gate closure by assertion).
- [ ] Run full `UMP_BROWSER=1 UMP_SANDBOX_TESTS=1` suite, `scripts/check.py`, `git diff --check`; report exact counts and skip reasons.
- [ ] After explicit operator approval for production install, verify exact installed hash and perform a real one-message approval from chat; until that read-back, G1 is unit/integration-tested, not live-closed.

## Self-review
- Spec coverage: G1 evidence/one-use/expiration/DM and revision binding maps to Tasks 1–2; live operator channel maps to Task 3.
- Interface check: the same `HERMES_SESSION_*` key in hook and tool is used by the cross-process test; no fake approval is inserted into live data.
- Failure coverage: five Review Focus items are explicit assertions or regressions.
- Release discipline: Task 3's install and real DM verification remain a separate approval gate; test success alone cannot authorize publication.
