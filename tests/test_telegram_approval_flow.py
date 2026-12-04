import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ump_core import tools
from ump_core.jobs import JobStore
from test_approval_sentence import _make_event, _make_gateway


class TelegramApprovalFlowTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.store = JobStore(self.home / 'ump')
        self.chat = '892369397'
        self.mid = '100'
        for name, value in (
            ('_home', lambda: self.home), ('_store', lambda: self.store),
            ('_event_key', lambda: (self.home, self.chat, self.chat, self.mid)),
            ('_EVENTS', {}),
        ):
            ctx = patch.object(tools, name, value)
            ctx.start()
            self.addCleanup(ctx.stop)
        self.job = self.store.create('Pentas wayang')['job_id']
        self.store.set_stage(self.job, 1, 'research_draft')
        self.art = self.add_research()
        self.offer(self.art)

    def add_research(self):
        run_dir = Path('runs') / 'abcdefghijklmnop'
        (self.store.root / run_dir).mkdir(parents=True, exist_ok=True)
        doc = run_dir / tools.MEDIA['research']
        (self.store.root / doc).write_text('Riset wayang')
        return self.store.add_artifact(self.job, 1, 'research', doc)['id']

    def offer(self, artifact):
        reply = json.loads(tools.dispatch('ump_artifact', {'job_id': self.job, 'artifact_id': artifact}))
        self.assertTrue(reply['ok'], reply)

    def reply(self, mid, text):
        self.mid = mid
        tools.inbound(_make_event(text, mid), _make_gateway())
        tools._EVENTS.clear()  # Tool handler starts in another interpreter.

    def approve(self, artifact):
        return json.loads(tools.dispatch('ump_job', {'action': 'approve', 'payload': {
            'job_id': self.job, 'rev': 1, 'stage': 'research', 'artifact_id': artifact,
        }}))

    def test_go_once_then_repeat_continues_from_research_approved(self):
        self.reply('101', 'Go')
        first = self.approve(self.art)
        self.assertTrue(first['ok'], first)
        self.assertEqual(first['data']['next_step'], 'select_style')
        self.reply('102', 'Approve, go buru lanjut napa begitu begitu terus siy')
        second = self.approve(self.art)
        self.assertTrue(second['data']['already_approved'])
        self.assertEqual(second['data']['next_step'], 'select_style')
        status = self.store.get(self.job)
        self.assertEqual(sum(h['action'] == 'approve_research' for h in status['stage_history']), 1)
        with self.store._db() as db:
            self.assertEqual(db.execute('SELECT message_id FROM approvals').fetchone()[0], '101')
        selected = json.loads(tools.dispatch('ump_job', {'action': 'select_style', 'payload': {
            'job_id': self.job, 'rev': 1, 'style_id': 'flat-vector',
        }}))
        self.assertTrue(selected['ok'], selected)
        self.assertEqual(self.store.stage_of(self.job), 'style_approved')

    def test_named_reply_applies_only_to_the_previously_shown_artifact(self):
        self.reply('101', 'Setuju riset, lanjut!')
        other = self.add_research()
        self.offer(other)
        self.assertFalse(self.approve(other)['ok'])
        self.assertTrue(self.approve(self.art)['ok'])

    def test_go_cannot_be_borrowed_from_another_message_or_chat(self):
        self.reply('101', 'Go')
        self.mid = '102'
        self.assertFalse(self.approve(self.art)['ok'])
        self.mid = '101'
        self.chat = 'another-dm'
        self.assertFalse(self.approve(self.art)['ok'])

    def test_question_quote_command_for_another_artifact_or_negation_cannot_approve(self):
        for i, text in enumerate(('Go?', 'jangan go', 'dia bilang “go”', 'no go',
                                  'jangan approve', 'UMP APPROVE AAAAAAAAAAAAAAAA 1 research BBBBBBBBBBBBBBBB\nGo')):
            with self.subTest(text=text):
                self.reply(str(110 + i), text)
                self.assertFalse(self.approve(self.art)['ok'])

    def test_reply_to_an_older_offer_and_two_artifacts_in_one_turn_are_ambiguous(self):
        self.mid = '101'
        event = _make_event('Go', self.mid)
        event.reply_to_message_id = '98'
        tools.inbound(event, _make_gateway())
        self.assertFalse(self.approve(self.art)['ok'])
        self.mid = '102'
        other = self.add_research()
        self.offer(self.art)
        self.offer(other)
        self.reply('103', 'Go')
        self.assertFalse(self.approve(self.art)['ok'])
        self.assertFalse(self.approve(other)['ok'])

    def test_approval_in_a_different_telegram_topic_is_not_bound(self):
        self.mid = '104'
        event = _make_event('Go', self.mid)
        event.source.thread_id = '3456'
        tools.inbound(event, _make_gateway())
        self.assertFalse(self.approve(self.art)['ok'])

    def test_old_command_on_its_own_line_and_go_remain_bound(self):
        self.reply('101', f'UMP APPROVE {self.job} 1 research {self.art}\u200b\n\nGo')
        self.assertTrue(self.approve(self.art)['ok'])
