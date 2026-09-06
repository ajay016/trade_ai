"""Deterministic receive-only recorder source; supplied observations are synthetic."""

from trading_app.p2.telegram_gateway.recorder_source import HistoryPage


class FakeRecorderSource:
    def __init__(self, pages=None, batches=(), failures=()):
        self.pages = pages or {}
        self.batches = list(batches)
        self.failures = list(failures)
        self.history_calls = []
        self.connect_calls = 0
        self.health_calls = 0
        self.closed = False

    async def connect(self):
        self.connect_calls += 1
        self.closed = False
        if self.failures:
            problem = self.failures.pop(0)
            if problem:
                raise problem

    async def close(self):
        self.closed = True

    async def history(self, chat, before, limit):
        self.history_calls.append((chat, before, limit))
        page = self.pages.get((chat, before), HistoryPage((), before, True))
        if isinstance(page, Exception):
            raise page
        return page

    async def poll(self, timeout):
        if self.batches:
            batch = self.batches.pop(0)
            if isinstance(batch, Exception):
                raise batch
            return batch
        return ()

    async def health(self):
        self.health_calls += 1

    async def verify(self, chat, ids):
        return (), []
