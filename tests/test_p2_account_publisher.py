from dataclasses import replace
import asyncio
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock,AsyncMock
from trading_app.p2.demo.account_publisher import PublisherOutbox,collect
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
        self.assertEqual(self.box.read()['pending'],[]);source.close.assert_awaited()

    def test_reconnect_and_stop_leave_pending_evidence(self):
        source=Mock(connect=AsyncMock(side_effect=[RetryableSourceError(),None]),close=AsyncMock(),poll=AsyncMock(return_value=()),health=AsyncMock())
        asyncio.run(collect(source,self.box,self.client,self.root/'stop',max_polls=2,sleep=AsyncMock()))
        self.assertEqual(source.connect.await_count,2)
        self.box.enqueue([message()]);(self.root/'stop').touch()
        asyncio.run(collect(source,self.box,self.client,self.root/'stop',max_polls=2,sleep=AsyncMock()))
        self.assertEqual(len(self.box.read()['pending']),1)
