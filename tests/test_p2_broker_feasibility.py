import contextlib
from dataclasses import replace
from decimal import Decimal
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from trading_app.config import BrokerPricingType, Settings
from trading_app.p2.shadow.broker_feasibility import FeasibilitySource, assess, probe, request, structural_issues
from trading_app.p2.storage.journal import WriterLock
from trading_app.services.p2_broker_feasibility import main, run, verify
from test_p2_account_costs import Module, NOW


class Calculator(Module):
    ORDER_TYPE_BUY = 0
    ORDER_TYPE_SELL = 1

    def __init__(self):
        super().__init__()
        self.account.margin_mode = 2
        self.calculations = []

    def order_calc_profit(self, action, symbol, volume, entry, exit):
        self.calculations.append((action, symbol, volume, entry, exit))
        return (exit-entry)*volume*100*(1 if action == 0 else -1)

    def order_calc_margin(self, action, symbol, volume, entry):
        return 6.25

    def history_deals_get(self, *args):
        raise AssertionError("Deal history is not part of feasibility")


def source(module):
    return FeasibilitySource(Settings(allow_real_mt5=True, broker_name="ICMarkets",
                                     broker_server="ICMarketsSC-Demo", broker_pricing_type=BrokerPricingType.STANDARD),
                             module=module, clock=lambda: NOW)


def geometry(**kw):
    return request(**(dict(side="BUY", entry="3000", sl="2990", tp1="3005", tp2="3010", lots="0.01") | kw))


class FeasibilityTests(TestCase):
    def test_two_equal_allocations_and_costs_are_conditional(self):
        module = Calculator()
        r = probe(source(module), geometry())
        standard, raw = r["assessment"]["tariff_scenarios"]
        self.assertEqual(Decimal(raw["two_allocations_round_turn_commission_usd"]), Decimal("0.14"))
        self.assertEqual(Decimal(raw["combined_sl_loss_plus_commission_usd"]), Decimal("20.14"))
        self.assertEqual(Decimal(raw["both_targets_after_commission_only_usd"]), Decimal("14.86"))
        self.assertEqual(Decimal(raw["remaining_leg_entry_stop_after_commission_only_usd"]), Decimal("-0.07"))
        self.assertEqual(Decimal(standard["combined_sl_loss_plus_commission_usd"]), Decimal("20"))
        self.assertIsNone(r["assessment"]["confirmed_pricing_type"])
        self.assertEqual(raw["risk_budget_comparison"], "NOT_ASSESSED")
        self.assertFalse(r["assessment"]["execution_eligible"])
        self.assertEqual(len(module.calculations), 3)
        self.assertTrue(module.closed)

    def test_sell_calculations_and_explicit_budget_boundary(self):
        r = probe(source(Calculator()), geometry(side="SELL", sl="3010", tp1="2995", tp2="2990", budget="20"))
        standard, raw = r["assessment"]["tariff_scenarios"]
        self.assertEqual(standard["risk_budget_comparison"], "WITHIN_DECLARED_BUDGET_EXCLUDING_OTHER_COSTS")
        self.assertEqual(raw["risk_budget_comparison"], "EXCEEDS_DECLARED_BUDGET")

    def test_invalid_geometry_and_nonfinite_numbers(self):
        for kw in ({"sl":"3001"}, {"tp1":"3011"}, {"entry":"NaN"}, {"lots":"0"}, {"budget":"Infinity"}):
            with self.assertRaises(ValueError):
                geometry(**kw)

    def test_off_step_below_min_max_and_tick_never_round(self):
        for kw, issue in (({"lots":"0.005"}, "ALLOCATION_VOLUME_OUTSIDE_LIMITS"),
                          ({"lots":"0.015"}, "ALLOCATION_VOLUME_OFF_STEP"),
                          ({"lots":"100.01"}, "ALLOCATION_VOLUME_OUTSIDE_LIMITS"),
                          ({"entry":"3000.001"}, "PRICE_OFF_TICK_GRID")):
            module = Calculator()
            r = probe(source(module), geometry(**kw))
            self.assertIn(issue, r["assessment"]["structural_issues"])
            self.assertIsNone(r["measurements"])
            self.assertEqual(module.calculations, [])

    def test_reported_stop_distance_checked_but_freeze_not_acceptance(self):
        module = Calculator()
        module.spec.trade_stops_level = 600
        r = probe(source(module), geometry())
        self.assertIn("DISTANCE_BELOW_SNAPSHOT_MINIMUM", r["assessment"]["structural_issues"])
        self.assertIsNone(r["measurements"])

    def test_netting_and_unknown_modes_are_not_hedging(self):
        for mode in (0, 1, None):
            module = Calculator()
            module.account.margin_mode = mode
            self.assertEqual(probe(source(module), geometry())["assessment"]["two_separate_positions"], "NOT_ESTABLISHED")

    def test_missing_or_inconsistent_broker_calculations_abort(self):
        for value in (None, float("nan"), 10):
            module = Calculator()
            module.order_calc_profit = lambda *args: value
            with self.assertRaises((ValueError, RuntimeError)):
                probe(source(module), geometry())
            self.assertTrue(module.closed)

    def test_missing_margin_no_invented_formula(self):
        module = Calculator()
        module.order_calc_margin = lambda *args: None
        with self.assertRaisesRegex(RuntimeError, "CALCULATION_UNAVAILABLE"):
            probe(source(module), geometry())

    def test_disconnected_identity_change_and_no_private_output(self):
        module = Calculator()
        module.connected = False
        with self.assertRaisesRegex(RuntimeError, "DISCONNECTED"):
            probe(source(module), geometry())
        module = Calculator()
        def changed(*args):
            module.account.login = "DIFFERENT"
            return 6
        module.order_calc_margin = changed
        with self.assertRaisesRegex(RuntimeError, "IDENTITY_CHANGED"):
            probe(source(module), geometry())
        text = json.dumps(probe(source(Calculator()), geometry()))
        for private in ('PRIVATE', '"login"', '"balance"', '"name"'):
            self.assertNotIn(private, text)

    def test_save_recompute_tamper_and_failed_probe_preserves_previous(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"pyproject.toml").touch()
            run(root, "probe", geometry(), source=source(Calculator()))
            path = root/"data/p2/broker_feasibility/latest.json"
            before = path.read_bytes()
            self.assertTrue(run(root, "check")["saved_report_verified"])
            module = Calculator()
            module.order_calc_margin = lambda *args: None
            with self.assertRaises(RuntimeError):
                run(root, "probe", geometry(), source=source(module))
            self.assertEqual(path.read_bytes(), before)
            payload = json.loads(before)
            payload["report"]["assessment"]["execution_eligible"] = True
            path.write_text(json.dumps(payload))
            with self.assertRaises(ValueError):
                verify(path)

    def test_writer_lock_and_error_privacy(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"pyproject.toml").touch()
            with WriterLock(root/".secrets/p2/quotes.lock"):
                with self.assertRaisesRegex(RuntimeError, "P2_ALREADY_RUNNING"):
                    run(root, "probe", geometry(), source=source(Calculator()))
        with patch("trading_app.services.p2_broker_feasibility.run", side_effect=RuntimeError("PRIVATE")):
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                self.assertEqual(main(["check"]), 1)
            self.assertEqual(output.getvalue().strip(), "P2_FEASIBILITY_FAILED_PRIVATE_DETAILS_SUPPRESSED")
