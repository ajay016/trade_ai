import asyncio
from datetime import datetime, UTC, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch
from trading_app.services.p2_vip_history import acquire
from trading_app.p2.storage.journal import Journal
from trading_app.p2.signals.synthetic import observation, CHAT
from trading_app.p2.schemas import CaptureMode
from trading_app.p2.telegram_gateway.recorder_source import HistoryPage
from dataclasses import replace

class VipHistoryTests(IsolatedAsyncioTestCase):
    async def test_backfill_stops_at_date_boundary_and_never_fakes_live_receipts(self):
        now=datetime.now(UTC)
        events=[replace(observation(message_id=3),published_at=now-timedelta(days=2),observed_at=now,capture_mode=CaptureMode.BACKFILL),
                replace(observation(message_id=2),published_at=now-timedelta(days=91),observed_at=now,capture_mode=CaptureMode.BACKFILL)]
        source=AsyncMock();source.history.return_value=HistoryPage(tuple(events),2,False)
        with TemporaryDirectory() as d:
            journal=Journal(Path(d)/'journal.jsonl',{CHAT:'fxtradingvision_vip'})
            result=await acquire(source,journal,Path(d)/'summary.json',now=now)
            self.assertEqual(result['state'],'REQUESTED_BOUNDARY_REACHED')
            self.assertEqual(len(journal.rows),1)
            self.assertEqual(next(iter(journal.rows.values()))['observation']['capture_mode'],'HISTORICAL_BACKFILL')
            await acquire(source,journal,Path(d)/'summary.json',now=now)
            self.assertEqual(source.history.await_count,1)
        source.close.assert_awaited_once()

    async def test_foreign_channel_refused(self):
        now=datetime.now(UTC);source=AsyncMock()
        source.history.return_value=HistoryPage((replace(observation(),chat_id=CHAT-1,published_at=now,capture_mode=CaptureMode.BACKFILL),),1,False)
        with TemporaryDirectory() as d:
            journal=Journal(Path(d)/'journal.jsonl',{CHAT:'fxtradingvision_vip'})
            with self.assertRaisesRegex(ValueError,'CHANNEL_MISMATCH'):
                await acquire(source,journal,Path(d)/'summary.json',now=now)
            self.assertFalse(journal.rows)
