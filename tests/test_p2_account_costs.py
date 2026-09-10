import contextlib
from datetime import UTC, datetime, timedelta
from decimal import Decimal
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as NS
from unittest import TestCase
from unittest.mock import patch

from trading_app.config import Settings
from trading_app.p2.shadow.account_costs import CostSource, collect, summarize
from trading_app.p2.storage.journal import WriterLock
from trading_app.services.p2_account_costs import main, run, verify

NOW = datetime(2026, 9, 10, 12, tzinfo=UTC)


def deal(ticket=1, **changes):
    values = dict(ticket=ticket, symbol="XAUUSD", type=0, entry=0, volume=.1,
                  time=int((NOW-timedelta(hours=1)).timestamp()),
                  time_msc=int((NOW-timedelta(hours=1)).timestamp()*1000),
                  commission=-.35, fee=0, swap=0, comment="PRIVATE", position_id=456,
                  profit=999, external_id="PRIVATE")
    return NS(**(values | changes))


class Module:
    """Intentionally has no order, position modification or login methods."""
    def __init__(self, pages=()):
        self.pages = list(pages)
        self.calls = []
        self.closed = False
        self.connected = True
        self.account = NS(trade_mode=0, server="ICMarketsSC-Demo", currency="USD", login="PRIVATE")
        self.spec = NS(visible=True, currency_profit="USD", point=.01, trade_contract_size=100,
                       volume_min=.01, volume_max=100, volume_step=.01, trade_tick_size=.01,
                       trade_stops_level=10, trade_freeze_level=0, trade_mode=4)

    def initialize(self, **kwargs): return True
    def shutdown(self): self.closed = True
    def account_info(self): return self.account
    def terminal_info(self): return NS(connected=self.connected)
    def symbol_info(self, name): return self.spec
    def history_deals_get(self, start, end):
        self.calls.append((start, end))
        return self.pages.pop(0) if self.pages else ()


def source(module):
    settings = Settings(allow_real_mt5=True, broker_name="ICMarkets", broker_server="ICMarketsSC-Demo")
    return CostSource(settings, module=module, clock=lambda: NOW + timedelta(seconds=1))


class CostEvidenceTests(TestCase):
    def capture(self, module, days=1):
        return collect(source(module), days, clock=lambda: NOW)

    def test_weighted_signed_rates_and_separate_entry_exit(self):
        result = self.capture(Module([(deal(), deal(2, volume=.2, commission=-.7),
                                       deal(3, entry=1, volume=.1, commission=-.4, swap=-1))]))
        groups = result["summary"]["by_entry"]
        self.assertEqual(Decimal(groups["IN"]["commission_observed_debit_usd_per_lot"]), Decimal("3.5"))
        self.assertEqual(Decimal(groups["OUT"]["commission_observed_debit_usd_per_lot"]), Decimal("4"))
        self.assertIsNone(result["summary"]["commission_per_lot_per_side"])
        self.assertIsNone(result["summary"]["round_trip_cost_usd"])

    def test_empty_is_unknown_not_zero_and_closes(self):
        module = Module()
        result = self.capture(module)
        self.assertEqual(result["summary"]["evidence"], "NO_GOLD_DEALS_IN_WINDOW")
        self.assertIsNone(result["summary"]["by_entry"]["IN"]["commission_signed_usd"])
        self.assertTrue(module.closed)

    def test_missing_cost_not_imputed_and_rebates_signed(self):
        result = self.capture(Module([(deal(commission=None, fee=.1),)]))
        group = result["summary"]["by_entry"]["IN"]
        self.assertIsNone(group["commission_signed_usd"])
        self.assertEqual(group["commission_missing_rows"], 1)
        self.assertEqual(Decimal(group["fee_observed_debit_usd_per_lot"]), -1)

    def test_zero_observed_is_not_tariff_and_reversals_separate(self):
        result = self.capture(Module([(deal(commission=0), deal(2, entry=2), deal(3, entry=3))]))
        self.assertEqual(result["summary"]["by_entry"]["INOUT"]["deals"], 1)
        self.assertEqual(result["summary"]["by_entry"]["OUT_BY"]["deals"], 1)
        self.assertIsNone(result["summary"]["round_trip_cost_usd"])
        self.assertIn("ZERO_OBSERVED_FIELDS_DO_NOT_PROVE_ZERO_TOTAL_COST", result["limits"])

    def test_privacy_filters_and_actual_receipt_distinct(self):
        result = self.capture(Module([(deal(), deal(2, symbol="BTCUSD"), deal(3, type=7, symbol=""))]))
        self.assertEqual(result["excluded"]["other_symbol_deals"], 1)
        self.assertEqual(result["excluded"]["non_trade_rows"], 1)
        rendered = json.dumps(result)
        for private in ("PRIVATE", "position_id", "ticket", "comment", "external_id", "BTCUSD"):
            self.assertNotIn(private, rendered)
        row = result["rows"][0]
        self.assertNotEqual(row["source_time_epoch_rendered_utc"], row["received_at"])
        self.assertEqual(result["source_clock"], "BROKER_REPORTED_EPOCH_UNVERIFIED")

    def test_daily_bounds_and_duplicate_boundary(self):
        module = Module([(deal(),), (deal(),)])
        result = self.capture(module, 2)
        self.assertEqual(result["summary"]["gold_deals"], 1)
        self.assertEqual(result["excluded"]["duplicate_deliveries"], 1)
        self.assertEqual(module.calls[0][1], module.calls[1][0])
        self.assertEqual(module.calls[-1][1], NOW)
        self.assertEqual(module.calls[0][1]-module.calls[0][0], timedelta(days=1))

    def test_changed_duplicate_aborts(self):
        module = Module([(deal(),), (deal(commission=-9),)])
        with self.assertRaisesRegex(RuntimeError, "DEAL_CHANGED"):
            self.capture(module, 2)
        self.assertTrue(module.closed)

    def test_none_is_error_not_empty_history(self):
        module = Module([None])
        with self.assertRaisesRegex(RuntimeError, "HISTORY_UNAVAILABLE"):
            self.capture(module)
        self.assertTrue(module.closed)

    def test_bounds_and_row_cap(self):
        for days in (0, 32, True):
            with self.assertRaisesRegex(RuntimeError, "DAYS_INVALID"):
                self.capture(Module(), days)
        with patch("trading_app.p2.shadow.account_costs.MAX_ROWS", 1):
            with self.assertRaisesRegex(RuntimeError, "ROW_LIMIT"):
                self.capture(Module([(deal(), deal(2))]))

    def test_invalid_numbers_and_entry_fail_closed(self):
        for changes in ({"volume": 0}, {"volume": None}, {"commission": "NaN"},
                        {"swap": "Infinity"}, {"entry": 99}, {"time": None, "time_msc": None}):
            with self.assertRaisesRegex(RuntimeError, "INVALID_DEAL"):
                self.capture(Module([(deal(**changes),)]))

    def test_disconnect_wrong_account_and_switch_rejected(self):
        module = Module()
        module.connected = False
        with self.assertRaisesRegex(RuntimeError, "DISCONNECTED"):
            self.capture(module)
        module = Module()
        module.account.trade_mode = 2
        with self.assertRaisesRegex(RuntimeError, "IDENTITY_MISMATCH"):
            self.capture(module)
        module = Module()
        def switch(*args):
            module.account.login = "CHANGED"
            return ()
        module.history_deals_get = switch
        with self.assertRaisesRegex(RuntimeError, "IDENTITY_CHANGED"):
            self.capture(module)
        self.assertTrue(module.closed)

    def test_save_check_tamper_and_failure_preserves_previous(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"pyproject.toml").touch()
            output = run(root, "collect", 1, source=source(Module([(deal(),)])))
            path = root/"data/p2/account_costs/latest.json"
            original = path.read_bytes()
            self.assertTrue(output["saved_report_verified"])
            self.assertEqual(run(root, "check")["status"], "P2_COST_EVIDENCE_VALID")
            with self.assertRaisesRegex(RuntimeError, "HISTORY_UNAVAILABLE"):
                run(root, "collect", 1, source=source(Module([None])))
            self.assertEqual(path.read_bytes(), original)
            saved = json.loads(original)
            saved["report"]["rows"][0]["commission"] = "-100"
            path.write_text(json.dumps(saved))
            with self.assertRaisesRegex(ValueError, "MISSING_OR_INVALID"):
                verify(path)

    def test_quote_writer_lock_shared(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"pyproject.toml").touch()
            with WriterLock(root/".secrets/p2/quotes.lock"):
                with self.assertRaisesRegex(RuntimeError, "P2_ALREADY_RUNNING"):
                    run(root, "collect", 1, source=source(Module()))

    def test_cli_private_error_suppression(self):
        with patch("trading_app.services.p2_account_costs.run", side_effect=RuntimeError("PRIVATE account")):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(main(["check"]), 1)
            self.assertEqual(output.getvalue().strip(), "P2_COST_FAILED_PRIVATE_DETAILS_SUPPRESSED")

    def test_explicit_terminal_override_preserves_config_and_identity_gate(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"pyproject.toml").touch()
            settings = Settings(allow_real_mt5=True, broker_name="ICMarkets", broker_server="Other")
            fake = source(Module())
            with patch("trading_app.services.p2_account_costs.load_settings", return_value=settings), \
                    patch("trading_app.services.p2_account_costs.CostSource", return_value=fake) as factory:
                run(root, "collect", 1, expected_server="ICMarketsSC-Demo", terminal_path="terminal.exe")
            passed = factory.call_args.args[0]
            self.assertEqual(passed.broker_server, "ICMarketsSC-Demo")
            self.assertEqual(passed.mt5_terminal_path, Path("terminal.exe"))
            self.assertEqual(settings.broker_server, "Other")
