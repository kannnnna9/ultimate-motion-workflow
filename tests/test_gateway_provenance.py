import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ump_core import tools


class GatewayProvenanceTests(unittest.TestCase):
    def test_forwarded_and_via_bot_messages_cannot_create_operator_receipts(self):
        from gateway.config import Platform
        from gateway.platforms.event import MessageEvent
        from gateway.session import SessionSource
        from telegram import Message

        source = SessionSource(platform=Platform.TELEGRAM, chat_id="42", user_id="42", chat_type="dm")
        raw = {
            "date": 1735600000, "message_id": 123, "text": "Setuju",
            "chat": {"id": 42, "type": "private"},
            "from": {"id": 42, "first_name": "Operator", "is_bot": False},
        }
        class Gateway:
            def _is_user_authorized_for_source(self, source, *, allow_adapter_delegation):
                return source.user_id == "42" and not allow_adapter_delegation

        gateway = Gateway()
        cases = (
            ({"forward_origin": {"type": "hidden_user", "sender_user_name": "A", "date": 1735600000}}, False),
            ({"via_bot": {"id": 99, "first_name": "Other bot", "is_bot": True}}, False),
            ({}, True),
        )
        for metadata, allowed in cases:
            with self.subTest(metadata=metadata), patch.object(tools, "_remember_command") as remember:
                message = Message.de_json({**raw, **metadata}, None)
                event = MessageEvent(source=source, text=message.text, message_id=str(message.message_id),
                                     raw_message=message)
                with patch.object(tools, "_EVENTS", {}):
                    tools.inbound(event, gateway)
                self.assertEqual(remember.call_count, int(allowed))

    def test_isolated_hermes_tool_names_the_missing_provenance(self):
        try:
            from hermes_cli.plugin_isolation import HOST_PROCESS_ENV
        except ImportError:
            self.skipTest("Hermes runtime has no plugin host")
        from hermes_cli.plugins import PluginManager, PluginManifest
        from tools.registry import registry

        repo = Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"HERMES_HOME": tmp}):
            profile = Path(tmp)
            (profile / "config.yaml").write_text("plugins:\n  isolation: host\n")
            manager = PluginManager(scope_key=tmp, owner_home=profile)
            self.assertNotEqual(os.environ.get(HOST_PROCESS_ENV), "1")
            try:
                manager._load_plugin(PluginManifest(name="ump", source="user", path=str(repo)))
                self.assertIsNone(manager._plugins["ump"].error)
                host = manager._running_plugin_host()
                self.assertIsNotNone(host)
                self.assertNotEqual(host.pid, os.getpid())

                def call(name, **args):
                    return json.loads(registry.dispatch(name, args, scope=manager.scope_key))

                created = call("ump_job", action="create", payload={"brief": "Topik"})["data"]
                job_id = created["job_id"]
                draft = call("ump_job", action="set_brief", payload={
                    "job_id": job_id, "rev": created["rev"], "patch": {"brief": "Brief uji"},
                })["data"]
                target = {"job_id": job_id, "rev": draft["rev"]}
                artifact = call("ump_render", **target, target="brief")["data"]
                result = call("ump_job", action="approve", payload={
                    **target, "stage": "brief", "artifact_id": artifact["artifact_id"],
                })
                self.assertEqual(result["error"]["code"], "GATEWAY_PROVENANCE_UNAVAILABLE")
                self.assertIn("plugins.isolation: in_process", result["error"]["message"])
                current = call("ump_job", action="get", payload={"job_id": job_id})["data"]
                self.assertEqual(current["stage"], "brief_draft")
            finally:
                manager.unload()
                host = manager._running_plugin_host()
                if host is not None:
                    host.shutdown()
