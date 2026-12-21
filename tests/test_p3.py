"""All P3 tests are offline. No real terminal is initialized."""
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace as Bag
from unittest.mock import Mock, patch

from trading_app.p2.storage.journal import WriterLock

from p3.__main__ import error
from p3.desktop import details
from p3.execution import APPROVAL, CONFIRMATIONS, enter_once, reconcile
from p3.records import Records, entry_blocker, observe
from p3.strategy import MAGIC, Checks, pair
from p3.terminal import EXE, Blocked, DemoSource, Login, connection, credentials


class Pilot(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.store = Records(self.folder)
        self.now = datetime(2026, 1, 13, 11, tzinfo=UTC)
        self.login = Login(1234, "Exness-MT5Trial42", "fake#=@$*")
        self.user = Bag(login=self.login.number, server=self.login.server, trade_mode=0,
                        currency="USD", margin_mode=2, balance=100, equity=100,
                        margin_free=100, trade_allowed=True, trade_expert=True, leverage=2000)
        self.term = Bag(connected=True, path=str(EXE.parent), data_path=str(EXE.parent),
                        trade_allowed=True, tradeapi_disabled=False)
        self.spec = Bag(name="XAUUSD", trade_mode=4, currency_base="XAU", currency_profit="USD",
                        trade_contract_size=100, volume_min=.01, volume_max=200, volume_step=.01,
                        trade_tick_size=.001, point=.001, trade_stops_level=0, trade_freeze_level=0,
                        visible=True, filling_mode=1)
        self.tick = Bag(time_msc=int(self.now.timestamp() * 1000), ask=3000.020, bid=3000.0)
        self.m = m = Mock(TRADE_ACTION_DEAL=1, ORDER_TYPE_BUY=0, ORDER_TYPE_SELL=1,
                          ORDER_TIME_GTC=0, SYMBOL_TRADE_MODE_FULL=4)
        m.account_info.return_value = self.user
        m.terminal_info.return_value = self.term
        m.symbol_info.return_value = self.spec
        m.symbols_get.return_value = (self.spec,)
        m.symbol_info_tick.return_value = self.tick
        self.positions, self.deals = {}, {}
        m.positions_get.side_effect = lambda **kw: tuple(self.positions.values())
        m.orders_get.return_value = ()
        m.order_check.return_value = Bag(retcode=0)
        m.order_calc_margin.return_value = 18
        m.order_calc_profit.side_effect = lambda side, symbol, vol, p, end: round(
            (end - p) * (1 if side == 0 else -1) * vol * 100, 2)
        m.order_send.side_effect = self.fill
        m.history_deals_get.side_effect = self.history
        self.source = DemoSource(m, self.login, clock=lambda: self.now)
        self.checks = Checks(self.source)
        self.store.bind(self.source)

    def history(self, ticket=None, position=None):
        if ticket:
            return tuple(d for d in self.deals.values() if d.order == ticket)
        return tuple(d for d in self.deals.values() if d.position_id == position)

    def fill(self, request):
        side = request["type"]
        volume = request["volume"]
        ticket = 10 + side
        self.positions[ticket] = Bag(identifier=ticket, ticket=ticket, type=side,
                                     magic=MAGIC, symbol="XAUUSD", volume=volume,
                                     sl=request["sl"], tp=request["tp"])
        self.deals[ticket] = Bag(ticket=ticket + 50, order=ticket, position_id=ticket, type=side,
                                 symbol="XAUUSD", magic=MAGIC, time_msc=self.tick.time_msc + side,
                                 price=request["price"], entry=0, volume=volume, profit=0,
                                 fee=0, commission=-11*volume, swap=0, comment=request["comment"])
        return Bag(retcode=10009, order=ticket, deal=ticket + 50, volume=volume)

    def submit(self):
        with closing(sqlite3.connect(self.store.path)) as db, db:
            db.execute("INSERT INTO previews VALUES (1,'{}')")
        return enter_once(self.checks, self.store, APPROVAL)

    def test_demo_while_recording_after_first_preview(self):
        with self.store.command("record") as shared:
            self.assertFalse(shared)
            with self.assertRaises(Blocked), self.store.command("demo"):
                self.fail("must not attach during startup")
            start = self.now

            def advance(seconds):
                self.now += timedelta(seconds=seconds)
                self.tick.time_msc = int(self.now.timestamp() * 1000)
                if not self.m.order_send.called:
                    with self.store.command("demo") as attached:
                        self.assertTrue(attached)
                        with self.assertRaises(RuntimeError), self.store.command("demo"):
                            self.fail("concurrent entry")
                        result = enter_once(self.checks, self.store, APPROVAL)
                        self.assertEqual(result["status"], "OPEN")
            result = observe(self.checks, self.store, 1, lambda data: None, lambda: False,
                             monotonic=lambda: (self.now - start).total_seconds(), sleep=advance)
            self.assertGreater(result["quote_changes"], 1)
            self.assertLess(result["fresh_seconds"], 3)
            self.assertEqual(self.m.order_send.call_count, 2)

    def test_no_entry_on_disconnected_or_duplicate_recorder(self):
        with self.store.command("record"):
            self.store.pulse("RECORDING", quality="DISCONNECTED")
            with self.assertRaises(Blocked), self.store.command("demo"):
                self.fail("unhealthy recorder")
            with self.assertRaises(RuntimeError), self.store.command("record"):
                self.fail("duplicate recorder")
            with self.store.command("reconcile") as shared:
                self.assertTrue(shared)
        self.m.order_send.assert_not_called()

    def test_recorder_attach_does_not_submit_credentials(self):
        with connection(self.login, self.m, clock=lambda: self.now, attach_only=True):
            self.m.initialize.assert_called_once_with(str(EXE), portable=True, timeout=10000)
        self.m.initialize.reset_mock()
        self.m.initialize.return_value = False
        with self.assertRaises(Blocked), connection(self.login, self.m, attach_only=True):
            self.fail("must not retry with credentials")
        self.assertEqual(self.m.initialize.call_count, 1)
        self.m.login.assert_not_called()

    def test_smaller_size_is_explicit_and_reconciles_after_restart(self):
        self.m.order_calc_margin.side_effect = lambda side, symbol, size, price: size * 732
        with self.assertRaises(Blocked):
            self.submit()
        with self.assertRaises(Blocked):
            Checks(self.source, "0.30")
        small = Checks(self.source, "0.05")
        facts, legs, _ = small.preview("test")
        self.assertEqual(Decimal(facts["estimated_pair_fees_usd"]), Decimal("1.10"))
        self.assertEqual(Decimal(legs[0]["sl"]), Decimal("2998.02"))
        self.assertEqual(Decimal(legs[0]["tp"]), Decimal("3002.29"))
        with self.assertRaises(Blocked):
            enter_once(small, self.store, APPROVAL)
        self.m.order_send.assert_not_called()
        result = enter_once(small, self.store, CONFIRMATIONS["0.05"])
        self.assertEqual(result["status"], "OPEN")
        self.assertEqual([r["volume"] for r in result["legs"]], [.05, .05])
        self.assertEqual(reconcile(self.checks, self.store)["status"], "OPEN")

    def test_020_requires_matching_approval_and_funds(self):
        large = Checks(self.source, "0.20")
        self.m.order_calc_margin.return_value = 146.27
        self.m.order_check.return_value = Bag(retcode=10019)
        facts, legs, _ = large.preview("test")
        self.assertIn("MT5 reported insufficient funds", details(facts))
        self.assertIn("P2_DEMO_COMBINED_MARGIN_LIMIT", facts["demo_blockers"])
        self.assertEqual(Decimal(facts["estimated_pair_fees_usd"]), Decimal("4.40"))
        self.assertEqual(Decimal(facts["estimated_risk_usd"]), Decimal("25.20"))
        self.assertEqual(Decimal(legs[0]["sl"]), Decimal("2999.520"))
        self.assertEqual(Decimal(legs[0]["tp"]), Decimal("3000.753"))
        with closing(sqlite3.connect(self.store.path)) as db, db:
            db.execute("INSERT INTO previews VALUES (1,'{}')")
        with self.assertRaises(Blocked):
            enter_once(large, self.store, CONFIRMATIONS["0.20"])
        self.m.order_calc_margin.return_value = 36
        self.m.order_check.return_value = Bag(retcode=0)
        with self.assertRaises(Blocked):
            enter_once(large, self.store, APPROVAL)
        self.m.order_send.assert_not_called()
        result = enter_once(large, self.store, CONFIRMATIONS["0.20"])
        self.assertEqual(result["status"], "OPEN")
        self.assertEqual([r["volume"] for r in result["legs"]], [.2, .2])
        self.assertEqual(reconcile(self.checks, self.store)["status"], "OPEN")

    def test_entry_blockers_do_not_disable_quotes(self):
        last = dict(status="CLOSED", net_usd="0.25", created=self.now.isoformat())
        self.assertIn("11:15:00 UTC", entry_blocker([last], self.now))
        self.assertFalse(entry_blocker([last], self.now + timedelta(minutes=15)))
        last["net_usd"] = "-1"
        self.assertIn("next UTC day", entry_blocker([last], self.now + timedelta(hours=1)))
        self.assertFalse(entry_blocker([last], self.now + timedelta(days=1)))
        for state in ("REVIEW", "INTENT", "OPEN"):
            last["status"] = state
            self.assertTrue(entry_blocker([last], self.now))
            self.assertTrue(Checks(self.source, "0.20").preview("check")[0]["plan"])
        self.m.order_send.assert_not_called()

    def test_credentials_roundtrip_never_echo(self):
        path = self.folder / ".env"
        text = ("P3_MT5_LOGIN=1234\nP3_MT5_SERVER=Exness-MT5Trial42\n"
                "P3_MT5_PASSWORD=fake#=@$*\n")
        path.write_text(text, encoding="utf-8-sig")
        self.assertEqual(credentials(path), self.login)
        self.assertNotIn("fake", repr(credentials(path)))
        self.assertNotIn("fake", error(RuntimeError("fake#=@$*")))
        for bad in (text.replace("Trial", "Real"), text * 2, "", text.replace("1234", "x")):
            path.write_text(bad)
            with self.assertRaises(Blocked):
                credentials(path)

    def test_portable_identity_no_orders(self):
        with connection(self.login, self.m, clock=lambda: self.now) as source:
            facts, _, _ = Checks(source).preview("test")
        self.m.initialize.assert_called_once_with(str(EXE), portable=True, timeout=30000,
                                                 login=1234, server=self.login.server,
                                                 password=self.login.password)
        self.m.shutdown.assert_called_once()
        self.assertEqual(float(facts["combined_margin_usd"]), 36)
        self.assertEqual(float(facts["pair_spread_usd"]), .4)
        self.assertEqual(self.m.order_check.call_count, 2)
        self.m.order_send.assert_not_called()
        self.assertNotIn(self.login.password, json.dumps(facts))

    def test_wrong_identity(self):
        for field, value in [("login", 4321), ("trade_mode", 2), ("currency", "EUR"),
                             ("server", "Exness-MT5Real"), ("margin_mode", 0)]:
            before = getattr(self.user, field)
            setattr(self.user, field, value)
            with self.assertRaises((ValueError, RuntimeError)):
                self.submit()
            setattr(self.user, field, before)
        self.term.data_path = "some-other-terminal"
        with self.assertRaises(Blocked):
            self.submit()
        self.m.order_send.assert_not_called()

    def test_price_math(self):
        _, legs, snap = self.checks.preview("test")
        self.assertEqual([r["side"] for r in legs], ["BUY", "SELL"])
        self.assertEqual([Decimal(r["sl"]) for r in legs], [Decimal("2999.02"), Decimal("3001")])
        self.assertEqual([Decimal(r["tp"]) for r in legs],
                         [Decimal("3001.265"), Decimal("2998.755")])
        snap.update(tick_size="0.01", ask="3000.02")
        self.assertEqual(Decimal(pair(snap, "XAUUSD", "k")[0]["tp"]), Decimal("3001.27"))
        for change in [dict(freeze_distance="1"), dict(volume_step=".3"),
                       dict(ask="2999"), dict(contract_size="1"), dict(ask="3002")]:
            with self.assertRaises(Blocked):
                pair(dict(snap, **change), "XAUUSD", "k")

    def test_blocked_unapproved_unobserved_stopped(self):
        with self.assertRaises(Blocked):
            enter_once(self.checks, self.store, None)
        with self.assertRaises(Blocked):
            enter_once(self.checks, self.store, APPROVAL)
        self.store.halt.touch()
        with self.assertRaises(Blocked):
            self.submit()
        self.m.order_send.assert_not_called()

    def test_no_partial_precheck(self):
        for attr, field, val in [(self.user, "margin_free", 10), (self.user, "balance", 101),
                                 (self.term, "tradeapi_disabled", True),
                                 (self.term, "trade_allowed", False),
                                 (self.spec, "filling_mode", 0)]:
            old = getattr(attr, field)
            setattr(attr, field, val)
            with self.assertRaises(Blocked):
                self.submit()
            setattr(attr, field, old)
        self.m.order_check.side_effect = [Bag(retcode=0), Bag(retcode=10019)]
        with self.assertRaises(Blocked):
            self.submit()
        self.m.order_send.assert_not_called()

    def test_stale_or_external_exposure(self):
        self.m.orders_get.return_value = (Bag(),)
        with self.assertRaises(Blocked):
            self.submit()
        self.m.orders_get.return_value = ()
        self.now += timedelta(seconds=10)
        with patch("trading_app.p2.demo.native_checks.time.sleep"):
            with self.assertRaises(ValueError):
                self.submit()
        self.m.order_send.assert_not_called()

    def test_simulated_pair_reconciliation(self):
        self.assertEqual(self.submit()["status"], "OPEN")
        self.assertEqual(self.m.order_send.call_count, 2)
        for call in self.m.order_send.call_args_list:
            self.assertEqual(call.args[0]["magic"], MAGIC)
            self.assertTrue(call.args[0]["comment"].startswith("p3:"))
        with self.assertRaises(Blocked):
            self.submit()
        for i, ticket in enumerate((10, 11)):
            self.positions.pop(ticket)
            self.deals[ticket+100] = Bag(position_id=ticket, order=ticket+200, symbol="XAUUSD", reason=4,
                                         type=1-i, ticket=ticket+100, entry=1, price=3000,
                                         volume=.1, profit=(-10, 12.45)[i], fee=0, swap=0,
                                         commission=0)
            state = reconcile(self.checks, self.store)
            self.assertEqual(state["status"], ("OPEN", "CLOSED")[i])
        self.assertEqual(state["net_usd"], "0.25")
        self.assertEqual(state["fill_gap_ms"], 1)
        self.assertEqual(self.store.summary()["winners"], 1)
        with self.assertRaises(Blocked):
            self.submit()
        self.assertEqual(self.m.order_send.call_count, 2)

    def test_delayed_fill_history_does_not_resubmit_or_flatten(self):
        def delayed(**kw):
            if self.m.history_deals_get.call_count == 1:
                return ()
            return self.history(**kw)
        self.m.history_deals_get.side_effect = delayed
        with patch("p3.execution.sleep"):
            self.assertEqual(self.submit()["status"], "OPEN")
        self.assertEqual(self.m.order_send.call_count, 2)
        self.assertEqual(self.m.history_deals_get.call_args_list[0].kwargs["ticket"], 60)

    def test_recover_filled_pair_with_deal_ticket_only(self):
        self.m.history_deals_get.side_effect = None
        self.m.history_deals_get.return_value = None
        with patch("p3.execution.sleep"):
            self.assertEqual(self.submit()["status"], "REVIEW")
        for i, ticket in enumerate((10, 11)):
            self.positions.pop(ticket)
            self.deals[ticket+100] = Bag(position_id=ticket, order=ticket+200, symbol="XAUUSD",
                reason=4, type=1-i, ticket=ticket+100, entry=1, price=3000, volume=.1,
                profit=(12.45, -10)[i], fee=0, swap=0, commission=0)

        def by_deal(ticket=None, position=None):
            if position:
                return self.history(position=position)
            return tuple(d for d in self.deals.values() if d.ticket == ticket) or None

        self.m.history_deals_get.side_effect = by_deal
        result = reconcile(self.checks, self.store)
        self.assertEqual(result["status"], "CLOSED")
        self.assertEqual(result["net_usd"], "0.25")
        self.assertEqual(result["legs"][0]["gross_usd"], "12.45")
        self.m.history_deals_get.side_effect = AssertionError("already settled")
        self.assertEqual(reconcile(self.checks, self.store), result)
        self.assertEqual(self.m.order_send.call_count, 2)

    def test_mismatched_order_cannot_confirm_deal(self):
        def wrong(**kw):
            return (Bag(ticket=60, order=999),)
        self.m.history_deals_get.side_effect = wrong
        with patch("p3.execution.sleep"):
            self.assertEqual(self.submit()["status"], "REVIEW")
        self.assertEqual(self.m.order_send.call_count, 2)

    def test_one_reject_only_proved_leg_closed(self):
        def send(r):
            if "position" in r:
                self.assertEqual(r["position"], 10)
                return Bag(retcode=10009, order=210, deal=310, volume=.1)
            if r["type"] == 1:
                return Bag(retcode=10006, deal=0, order=0)
            return self.fill(r)
        self.m.order_send.side_effect = send
        result = self.submit()
        self.assertEqual(result["status"], "REVIEW")
        self.assertEqual(result["unwind"]["10"]["status"], "FILLED")
        reconcile(self.checks, self.store)
        self.assertEqual(self.m.order_send.call_count, 3)

    def test_timeout_survives_restart(self):
        self.m.order_send.side_effect = TimeoutError()
        self.assertEqual(self.submit()["status"], "REVIEW")
        self.store = Records(self.folder)
        with self.assertRaises(Blocked):
            self.submit()
        self.assertEqual(self.m.order_send.call_count, 2)

    def test_read_only_monitor(self):
        start = self.now
        ms = self.tick.time_msc
        self.m.copy_ticks_range.return_value = [
            {"time_msc": ms + offset, "bid": 3000, "ask": 3000.02}
            for offset in (-1, 0, 0, 999, 1000)
        ]
        def advance(seconds):
            self.now += timedelta(seconds=seconds)
            self.tick.time_msc = int(self.now.timestamp() * 1000)
        result = observe(self.checks, self.store, 3, lambda data: None, lambda: False,
                         monotonic=lambda: (self.now - start).total_seconds(), sleep=advance)
        self.assertEqual(result["fresh_seconds"], 3)
        self.assertEqual(result["shadow_previews"], 1)
        self.assertEqual(result["quote_changes"], 30)
        self.assertEqual(result["broker_ticks"], 3)
        self.m.order_send.assert_not_called()

    def test_atomic_write_failure(self):
        with patch.object(self.store, "save", side_effect=OSError()):
            with self.assertRaises(OSError):
                self.submit()
        self.m.order_send.assert_not_called()

    def test_terminal_disconnected(self):
        self.term.connected = False
        slept = []
        with self.assertRaises(RuntimeError):
            self.submit()
        result = observe(self.checks, self.store, 10, lambda data: None, lambda: bool(slept),
                         monotonic=lambda: 0, sleep=slept.append)
        self.assertEqual(result["fresh_seconds"], 0)
        self.assertEqual(result["monitor"]["quality"], "DISCONNECTED")
        self.m.order_send.assert_not_called()

    def test_mismatched_workspace(self):
        self.user.login = 5432
        other = DemoSource(self.m, Login(5432, self.login.server, "secret"))
        with self.assertRaises(Blocked):
            self.store.bind(other)
        self.m.order_send.assert_not_called()

    def test_moving_quote_aborts_before_dispatch(self):
        def check(order):
            self.tick.ask = 3000.050
            return Bag(retcode=0)
        self.m.order_check.side_effect = check
        with self.assertRaises(Blocked):
            self.submit()
        self.m.order_send.assert_not_called()
        self.assertFalse(self.store.read()["attempts"])

    def test_stale_recording_and_stopped(self):
        self.tick.time_msc -= 30000
        slept = []
        summary = observe(self.checks, self.store, 2, lambda data: None, lambda: bool(slept),
                          monotonic=lambda: 1, sleep=slept.append)
        self.assertEqual(summary["fresh_seconds"], 0)
        self.assertEqual(summary["monitor"]["quality"], "STALE_QUOTE")
        self.store.finish.touch()
        observe(self.checks, self.store, 2, lambda data: None, lambda: False,
                monotonic=lambda: 1, sleep=self.fail)
        self.m.order_send.assert_not_called()

    def test_report_contains_costs_and_no_secrets(self):
        facts, _, _ = self.checks.preview("test")
        report = details(facts)
        self.assertIn("$2.60", report)
        self.assertIn("No order sent", report)
        self.assertNotIn(self.login.password, report)
        self.assertNotIn(str(self.login.number), report)

    def test_no_order_if_approval_paused_during_check(self):
        def pause(req):
            self.store.halt.touch()
            return Bag(retcode=0)
        self.m.order_check.side_effect = pause
        with self.assertRaises(Blocked):
            self.submit()
        self.m.order_send.assert_not_called()

    def test_refuse_to_unwind_unknown_position(self):
        def send(req):
            if req["type"] == 1:
                return Bag(retcode=10006, deal=0, order=0)
            result = self.fill(req)
            self.positions[10].magic = 123
            return result
        self.m.order_send.side_effect = send
        with self.assertRaises(Blocked):
            self.submit()
        self.assertEqual(self.m.order_send.call_count, 2)
        with self.assertRaises(Blocked):
            self.submit()
        self.assertEqual(self.m.order_send.call_count, 2)

    def test_writer_lock(self):
        lock = self.folder / "pilot.lock"
        with WriterLock(lock):
            with self.assertRaises(RuntimeError):
                with WriterLock(lock):
                    self.fail("shared lock")
