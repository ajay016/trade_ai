from dataclasses import replace
import asyncio
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock,AsyncMock,patch
from datetime import timedelta
import json
from trading_app.p2.demo.account_publisher import LivePublisherOutbox,PublisherOutbox,collect
from trading_app.p2.schemas import CaptureMode,MessageEventKind
from trading_app.p2.shadow.synthetic import message
from trading_app.p2.signals.synthetic import CHAT
from trading_app.p2.telegram_gateway.recorder_source import RetryableSourceError


class PublisherTests(TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup)
        self.root=Path(temp.name);self.path=self.root/'outbox.json'
        self.box=PublisherOutbox(self.path,{CHAT:7});self.client=Mock()
        self.client.publish.return_value={'status':'LIVE_RECEIPT_RECORDED'}

    def test_lost_ack_restart_retains_uuid_and_original_chronology(self):
        self.box.enqueue([message(mid=1),message(mid=2)])
        first=self.box.read()['pending'][0]
        self.client.publish.side_effect=ValueError('PRODUCT_GRANT_UNAVAILABLE')
        with self.assertRaises(ValueError):self.box.flush_one(self.client)
        restarted=PublisherOutbox(self.path,{CHAT:7})
        self.assertEqual(restarted.read()['pending'][0],first)
        self.client.publish.side_effect=None;self.client.publish.return_value={'status':'ALREADY_RECORDED'}
        restarted.flush_one(self.client)
        self.assertEqual(self.client.publish.call_args.args,(7,first['payload']))
        self.assertEqual(restarted.read()['pending'][0]['payload']['message_id'],2)

    def test_edit_backfill_caption_delete_and_redaction(self):
        event=message(mid=1)
        self.box.enqueue([replace(event,text=None,caption='OPEN GOLD BUYS',capture_mode=CaptureMode.BACKFILL)])
        row=self.box.read()['pending'][0]['payload']
        self.assertEqual(row['text'],'OPEN GOLD BUYS');self.assertEqual(row['capture_mode'],'HISTORICAL_BACKFILL')
        self.box.enqueue([replace(event,kind=MessageEventKind.EDIT,edited_at=event.observed_at)])
        self.box.enqueue([replace(event,kind=MessageEventKind.REDACT,text='must not retain')])
        rows=self.box.read()['pending'];self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]['payload']['kind'],'redact');self.assertNotIn('must not retain',self.path.read_text())

    def test_wrong_channel_and_route_changes_fail_without_partial_batch(self):
        with self.assertRaises(ValueError):self.box.enqueue([message(),replace(message(),chat_id=CHAT-1)])
        self.assertFalse(self.path.exists())
        self.box.enqueue([message()])
        with self.assertRaisesRegex(ValueError,'ROUTES_CHANGED'):PublisherOutbox(self.path,{CHAT:9})

    def test_route_refresh_drains_pending_with_original_uuid_before_disconnect(self):
        self.box.enqueue([message()])
        pending=self.box.read()['pending'][0]
        source=Mock(connect=AsyncMock(),close=AsyncMock(),poll=AsyncMock())
        marker=self.root/'routes.reload'
        marker.touch()
        asyncio.run(collect(source,self.box,self.client,self.root/'stop',reload_path=marker))
        source.connect.assert_not_called()
        source.close.assert_awaited_once()
        self.client.publish.assert_called_once_with(7,pending['payload'])
        new_box=PublisherOutbox(self.path,{CHAT:8})
        self.assertFalse(new_box.read()['pending'])

    def test_loop_retries_publish_but_never_changes_event(self):
        source=Mock(connect=AsyncMock(),close=AsyncMock(),poll=AsyncMock(side_effect=[(message(),),()]),health=AsyncMock())
        self.client.publish.side_effect=[ValueError('PRODUCT_GRANT_UNAVAILABLE'),{'status':'ALREADY_RECORDED'}]
        asyncio.run(collect(source,self.box,self.client,self.root/'stop',max_polls=2,sleep=AsyncMock()))
        self.assertEqual(self.client.publish.call_args_list[0],self.client.publish.call_args_list[1])
        self.assertEqual([c.args[0] for c in source.poll.await_args_list], [.5, .001])
        timings = self.box.read()['publish_timings']
        self.assertEqual(len(timings), 1)
        self.assertEqual(timings[0]['status'], 'ALREADY_RECORDED')
        self.assertLessEqual(timings[0]['started_at'], timings[0]['acknowledged_at'])
        self.assertEqual(self.box.read()['pending'],[]);source.close.assert_awaited()

    def test_reconnect_and_stop_leave_pending_evidence(self):
        source=Mock(connect=AsyncMock(side_effect=[RetryableSourceError(),None]),close=AsyncMock(),poll=AsyncMock(return_value=()),health=AsyncMock())
        asyncio.run(collect(source,self.box,self.client,self.root/'stop',max_polls=2,sleep=AsyncMock()))
        self.assertEqual(source.connect.await_count,2)
        self.box.enqueue([message()]);(self.root/'stop').touch()
        asyncio.run(collect(source,self.box,self.client,self.root/'stop',max_polls=2,sleep=AsyncMock()))
        self.assertEqual(len(self.box.read()['pending']),1)

    def invalid_edit(self):
        original = message()
        return replace(original, kind=MessageEventKind.EDIT,
                       edited_at=original.observed_at + timedelta(microseconds=195297))

    def test_startup_archives_blocked_batch_before_receiving_fresh_signal(self):
        self.box.enqueue([self.invalid_edit()] + [message(mid=i) for i in range(2,216)])
        previous = self.box.read()['pending']
        box = LivePublisherOutbox(self.path,{CHAT:7})
        box.recover_interrupted_queue()
        box.recover_interrupted_queue()
        self.assertEqual(box.read()['reviewed_count'],215)
        archives = list((self.root/'receipt_review').glob('*.json'))
        self.assertEqual(len(archives),1)
        self.assertEqual(json.loads(archives[0].read_text())['rows'],previous)
        source = Mock(connect=AsyncMock(),close=AsyncMock(),poll=AsyncMock(side_effect=[(message(mid=220),),()]))
        asyncio.run(collect(source,box,self.client,self.root/'stop',max_polls=2))
        self.client.publish.assert_called_once()
        self.assertEqual(self.client.publish.call_args.args[1]['message_id'],220)
        self.assertEqual(box.read()['pending'],[])

    def test_missing_required_times_do_not_block_fresh_delivery(self):
        box = LivePublisherOutbox(self.path, {CHAT:7})
        box.enqueue([replace(message(mid=1), published_at=None),
                     replace(message(mid=2), kind=MessageEventKind.EDIT, edited_at=None),
                     message(mid=3)])
        self.assertEqual(box.flush_one(self.client), 'ARCHIVED')
        self.assertEqual(box.flush_one(self.client), 'ARCHIVED')
        self.assertEqual(box.flush_one(self.client), 'PUBLISHED')
        self.client.publish.assert_called_once()
        self.assertEqual(self.client.publish.call_args.args[1]['message_id'], 3)
        self.assertEqual(box.read()['reviewed_count'], 2)

    def test_running_collector_skips_invalid_and_backfill_but_retries_transient_errors(self):
        box = LivePublisherOutbox(self.path,{CHAT:7})
        box.enqueue([self.invalid_edit(),replace(message(mid=2),capture_mode=CaptureMode.BACKFILL),message(mid=3)])
        fresh = box.read()['pending'][-1]
        self.assertEqual(box.flush_one(self.client),'ARCHIVED')
        self.assertEqual(box.flush_one(self.client),'ARCHIVED')
        self.client.publish.assert_not_called()
        self.client.publish.side_effect = ValueError('PRODUCT_GRANT_UNAVAILABLE')
        with self.assertRaisesRegex(ValueError,'GRANT_UNAVAILABLE'):
            box.flush_one(self.client)
        box = LivePublisherOutbox(self.path,{CHAT:7})
        box.recover_interrupted_queue()
        self.assertEqual(box.read()['pending'],[fresh])
        self.client.publish.side_effect = None
        self.client.publish.return_value = {'status':'ALREADY_RECORDED'}
        self.assertEqual(box.flush_one(self.client),'PUBLISHED')
        self.assertEqual(self.client.publish.call_args.args,(7,fresh['payload']))

    def test_archive_queue_commit_failure_is_retry_safe(self):
        from trading_app.p2.storage.journal import atomic_json
        box = LivePublisherOutbox(self.path,{CHAT:7})
        box.enqueue([self.invalid_edit(),message(mid=2)])
        original = box.read()
        def fail_queue_write(path, data):
            if path == self.path:
                raise OSError('queue locked')
            atomic_json(path,data)
        with patch('trading_app.p2.demo.account_publisher.atomic_json',side_effect=fail_queue_write):
            with self.assertRaises(OSError):
                box.recover_interrupted_queue()
        self.assertEqual(box.read(),original)
        box.recover_interrupted_queue()
        self.assertEqual(len(list((self.root/'receipt_review').glob('*.json'))),1)
        self.assertEqual(box.read()['reviewed_count'],2)
        self.client.publish.assert_not_called()
