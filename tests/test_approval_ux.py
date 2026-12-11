from __future__ import annotations

import json
import os
import sys
import tempfile
import types
import unittest
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from ump_core import tools
from ump_core.jobs import DomainError, JobStore


@contextmanager
def _stub_gateway_runtime(home: Path, chat_ref: dict[str, str]):
    """Provide lightweight gateway.* stubs only when Hermes gateway package is absent."""
    saved = {name: sys.modules.get(name) for name in (
        "gateway", "gateway.platforms", "gateway.platforms.event", "gateway.session_context"
    )}
    try:
        try:
            import gateway.platforms.event  # noqa: F401
            import gateway.session_context  # noqa: F401
            has_gateway = True
        except ImportError:
            has_gateway = False

        if not has_gateway:
            gateway_mod = types.ModuleType("gateway")
            platforms_mod = types.ModuleType("gateway.platforms")
            event_mod = types.ModuleType("gateway.platforms.event")
            session_ctx_mod = types.ModuleType("gateway.session_context")

            class MessageType:
                TEXT = "text"
                PHOTO = "photo"

            event_mod.MessageType = MessageType

            def get_session_env(tag: str) -> str:
                mapping = {
                    "HERMES_SESSION_PLATFORM": chat_ref.get("platform", "telegram"),
                    "HERMES_SESSION_CHAT_TYPE": chat_ref.get("chat_type", "dm"),
                    "HERMES_SESSION_CHAT_ID": chat_ref.get("chat_id", "892369397"),
                    "HERMES_SESSION_USER_ID": chat_ref.get("user_id", "892369397"),
                    "HERMES_SESSION_MESSAGE_ID": chat_ref.get("message_id", "100"),
                    "HERMES_SESSION_THREAD_ID": chat_ref.get("thread_id", ""),
                }
                return mapping.get(tag, os.environ.get(tag, ""))

            session_ctx_mod.get_session_env = get_session_env
            sys.modules["gateway"] = gateway_mod
            sys.modules["gateway.platforms"] = platforms_mod
            sys.modules["gateway.platforms.event"] = event_mod
            sys.modules["gateway.session_context"] = session_ctx_mod

        yield
    finally:
        for name, orig in saved.items():
            if orig is None:
                sys.modules.pop(name, None)
            else:
                sys.modules[name] = orig


def _make_dm_event(text: str, message_id: str, chat_id: str = "892369397", thread_id: str = ""):
    from gateway.platforms.event import MessageType

    platform = types.SimpleNamespace(value="telegram")
    source = types.SimpleNamespace(
        platform=platform,
        chat_type="dm",
        user_id=chat_id,
        chat_id=chat_id,
        is_bot=False,
        thread_id=thread_id,
    )
    return types.SimpleNamespace(
        source=source,
        message_id=message_id,
        text=text,
        media_urls=[],
        media_types=[],
        message_type=MessageType.TEXT,
        raw_message=None,
    )


def _gateway_ok():
    return types.SimpleNamespace(_is_user_authorized_for_source=lambda *a, **kw: True)


class ApprovalUXClassifierTests(unittest.TestCase):
    def test_casual_indonesian_short_approvals(self):
        casual_inputs = (
            "setuju",
            "ok",
            "oke",
            "lanjut",
            "gas",
            "siap",
            "okey",
            "okay",
            "gaskan",
            "deal",
            "ya",
            "iya",
            "yes",
            "go aja",
            "setuju, lanjut opsi 2",
            "sip gas",
            "oke lanjut!",
        )
        for text in casual_inputs:
            with self.subTest(text=text):
                verdict, stage = tools.classify_approval(text, awaiting="naskah")
                self.assertEqual((verdict, stage), ("approve", "naskah"))

    def test_multiline_replies(self):
        self.assertEqual(
            tools.classify_approval("Setuju naskahnya\nPakai opsi 2 aja", awaiting="brief"),
            ("approve", "naskah"),
        )
        self.assertEqual(
            tools.classify_approval("Ok\nLanjut gas", awaiting="brief"),
            ("approve", "brief"),
        )
        self.assertEqual(
            tools.classify_approval("Setuju\nTapi ganti dulu", awaiting="brief")[0],
            "reject",
        )
        self.assertEqual(
            tools.classify_approval("Setuju\nSudah benar?", awaiting="brief"),
            ("unclear", None),
        )
        self.assertEqual(
            tools.classify_approval("> dikutip\nSetuju", awaiting="brief"),
            ("unclear", None),
        )
        self.assertEqual(
            tools.classify_approval("a\nb\nc\nd\nsetuju", awaiting="brief"),
            ("unclear", None),
        )

    def test_no_revision_confirmations_approve_while_real_revisions_reject(self):
        for text in (
            "Setuju, gak ada revisi",
            "Oke lanjut, tidak ada perubahan",
            "Gas tanpa revisi",
            "Ok tidak ada catatan, lanjut",
            "Sip, gak perlu diubah",
        ):
            with self.subTest(approve_text=text):
                self.assertEqual(tools.classify_approval(text, awaiting="naskah"), ("approve", "naskah"))

        for text in ("revisi dulu dong", "gak setuju", "jangan lanjut", "perbaiki beat 2"):
            with self.subTest(reject_text=text):
                self.assertEqual(tools.classify_approval(text, awaiting="naskah")[0], "reject")

    def test_stage_disambiguation_without_video_hijack_and_word_boundaries(self):
        self.assertEqual(
            tools.classify_approval("Setuju, lanjut bikin video", awaiting="naskah"),
            ("approve", "naskah"),
        )
        self.assertEqual(
            tools.classify_approval("Setuju naskahnya, lanjut render video", awaiting="brief"),
            ("approve", "naskah"),
        )
        self.assertEqual(
            tools.classify_approval("Setuju preview video", awaiting="brief"),
            ("approve", "preview"),
        )
        # 'konteksnya' contains substring 'teks', must NOT mis-map brief -> naskah
        self.assertEqual(
            tools.classify_approval("Setuju, konteksnya pas", awaiting="brief"),
            ("approve", "brief"),
        )

    def test_hedges_and_menganggap_stay_unclear(self):
        for text in (
            "kalau setuju lanjut ya",
            "oke nanti aja",
            "anggap saja setuju",
            "Aku setuju kalau kamu menganggap ini oke",
        ):
            with self.subTest(text=text):
                self.assertEqual(tools.classify_approval(text, awaiting="brief"), ("unclear", None))


class ApprovalUXEndToEndFlowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        self.store = JobStore(self.home / "ump")
        self.chat = {"chat_id": "892369397", "user_id": "892369397", "message_id": "100", "thread_id": ""}

    def _call(self, name: str, args: dict) -> dict:
        return json.loads(tools.dispatch(name, args))

    def _reply(self, mid: str, text: str, chat_id: str = "892369397"):
        self.chat["message_id"] = mid
        self.chat["chat_id"] = chat_id
        self.chat["user_id"] = chat_id
        tools.inbound(_make_dm_event(text, mid, chat_id=chat_id), _gateway_ok())
        tools._EVENTS.clear()

    def test_e2e_sync_render_auto_offers_without_ump_artifact(self):
        with _stub_gateway_runtime(self.home, self.chat), \
                patch.object(tools, "_store", return_value=self.store), \
                patch.object(tools, "_home", return_value=self.home), \
                patch.object(
                    tools, "_event_key",
                    lambda: (self.home, self.chat["chat_id"], self.chat["user_id"], self.chat["message_id"]),
                ):
            created = self._call("ump_job", {"action": "create", "payload": {"brief": "Proses petir"}})["data"]
            job_id, rev = created["job_id"], created["rev"]
            draft = self._call("ump_job", {
                "action": "set_brief",
                "payload": {"job_id": job_id, "rev": rev, "patch": {"brief": "Brief petir"}},
            })["data"]
            rev = draft["rev"]

            # Render brief document (must auto-offer without calling ump_artifact!)
            self.chat["message_id"] = "101"
            rendered = self._call("ump_render", {"job_id": job_id, "rev": rev, "target": "brief"})
            self.assertTrue(rendered["ok"], rendered)
            brief_art = rendered["data"]["artifact_id"]

            # Operator replies casually in plain words -> must approve immediately
            self._reply("102", "gas")
            approved = self._call("ump_job", {
                "action": "approve",
                "payload": {"job_id": job_id, "rev": rev, "stage": "brief", "artifact_id": brief_art},
            })
            self.assertTrue(approved["ok"], approved)
            self.assertEqual(approved["data"]["job_stage"], "brief_approved")

    def _stage_artifact(self, job_id: str, rev: int, kind: str, content: str, run_id: str = "abcdefghijklmnop") -> str:
        run_dir = Path("runs") / run_id
        (self.store.root / run_dir).mkdir(parents=True, exist_ok=True)
        rel = run_dir / tools.MEDIA[kind]
        (self.store.root / rel).write_text(content, encoding="utf-8")
        return self.store.add_artifact(job_id, rev, kind, rel)["id"]

    def test_e2e_get_auto_offers_single_pending_artifact_and_recover_on_unclear(self):
        with _stub_gateway_runtime(self.home, self.chat), \
                patch.object(tools, "_store", return_value=self.store), \
                patch.object(tools, "_home", return_value=self.home), \
                patch.object(
                    tools, "_event_key",
                    lambda: (self.home, self.chat["chat_id"], self.chat["user_id"], self.chat["message_id"]),
                ):
            job = self.store.create("Kisah petir")
            job_id, rev = job["job_id"], job["rev"]
            self.store.advance(job_id, rev, "set_brief", expect="intake", to="brief_draft")
            art_id = self._stage_artifact(job_id, rev, "brief", "Brief petir", run_id="runbrief00000001")

            # 1) Calling approve before operator consents returns APPROVAL_UNCLEAR, never asks for UMP APPROVE,
            #    and auto-offers the artifact for the operator's next reply.
            self.chat["message_id"] = "200"
            failed = self._call("ump_job", {
                "action": "approve",
                "payload": {"job_id": job_id, "rev": rev, "stage": "brief", "artifact_id": art_id},
            })
            self.assertFalse(failed["ok"])
            self.assertEqual(failed["error"]["code"], "APPROVAL_UNCLEAR")
            self.assertIn("NEVER ask the operator to type 'UMP APPROVE'", failed["error"]["message"])

            # 2) Operator replies naturally ("setuju, gak ada revisi") -> immediate approval!
            self._reply("201", "setuju, gak ada revisi")
            ok_approve = self._call("ump_job", {
                "action": "approve",
                "payload": {"job_id": job_id, "rev": rev, "stage": "brief", "artifact_id": art_id},
            })
            self.assertTrue(ok_approve["ok"], ok_approve)
            self.assertEqual(ok_approve["data"]["job_stage"], "brief_approved")

            # 3) Advance to research_draft with 1 unoffered research artifact; calling `get` auto-offers it!
            res_out = self._call("ump_job", {
                "action": "research",
                "payload": {"job_id": job_id, "rev": rev, "sources": [{"id": "s1", "title": "BMKG", "url": "https://example.org"}]},
            })
            self.assertTrue(res_out["ok"], res_out)
            rev2 = res_out["data"]["rev"]
            res_art = self._stage_artifact(job_id, rev2, "research", "Riset BMKG petir", run_id="runres0000000002")

            self.chat["message_id"] = "202"
            fetched = self._call("ump_job", {"action": "get", "payload": {"job_id": job_id}})
            self.assertTrue(fetched["ok"], fetched)

            self._reply("203", "lanjut")
            res_app = self._call("ump_job", {
                "action": "approve",
                "payload": {"job_id": job_id, "rev": rev2, "stage": "research", "artifact_id": res_art},
            })
            self.assertTrue(res_app["ok"], res_app)
            self.assertEqual(res_app["data"]["next_step"], "select_style")

    def test_security_invariants_reject_cross_chat_stale_and_declines(self):
        with _stub_gateway_runtime(self.home, self.chat), \
                patch.object(tools, "_store", return_value=self.store), \
                patch.object(tools, "_home", return_value=self.home), \
                patch.object(
                    tools, "_event_key",
                    lambda: (self.home, self.chat["chat_id"], self.chat["user_id"], self.chat["message_id"]),
                ):
            job = self.store.create("Keamanan approval")
            job_id, rev = job["job_id"], job["rev"]
            self.store.advance(job_id, rev, "set_brief", expect="intake", to="brief_draft")
            art_id = self._stage_artifact(job_id, rev, "brief", "Brief keamanan", run_id="runsec0000000003")

            self.chat["message_id"] = "300"
            tools._offer_approval(self.store, job_id, art_id)

            # Rejection must raise APPROVAL_REJECTED
            self._reply("301", "jangan lanjut")
            rej = self._call("ump_job", {
                "action": "approve",
                "payload": {"job_id": job_id, "rev": rev, "stage": "brief", "artifact_id": art_id},
            })
            self.assertFalse(rej["ok"])
            self.assertEqual(rej["error"]["code"], "APPROVAL_REJECTED")

            # Valid reply in message 302 cannot be reused from message 303 or another chat
            self._reply("302", "ok")
            self.chat["message_id"] = "303"
            stale = self._call("ump_job", {
                "action": "approve",
                "payload": {"job_id": job_id, "rev": rev, "stage": "brief", "artifact_id": art_id},
            })
            self.assertFalse(stale["ok"])

            self.chat["message_id"] = "302"
            self.chat["chat_id"] = "999999"
            self.chat["user_id"] = "999999"
            cross = self._call("ump_job", {
                "action": "approve",
                "payload": {"job_id": job_id, "rev": rev, "stage": "brief", "artifact_id": art_id},
            })
            self.assertFalse(cross["ok"])


if __name__ == "__main__":
    unittest.main()
