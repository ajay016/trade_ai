import contextlib
from dataclasses import replace
from decimal import Decimal
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from test_p2_capture import settings
from test_p2_history import FakeHistory
from trading_app.p2.schemas import MessageEventKind
from trading_app.p2.shadow.historical_replay import Scenario, reconstruct
from trading_app.p2.shadow.synthetic import NOW, at, message, quote, two_target_quotes
from trading_app.p2.signals.lifecycle import build_lifecycle
from trading_app.p2.signals.pipeline import parse_journal
from trading_app.p2.signals.synthetic import CHAT, PROVIDER, envelope
from trading_app.p2.storage.journal import Journal
from trading_app.services.p2_history import run as history_run
from trading_app.services.p2_historical_replay import main, run, scenarios


class HistoricalReplayTests(TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name); (self.root/"pyproject.toml").write_text("")
        self.path=self.root/"data/p2/raw/journal.jsonl"
        self.j=Journal(self.path,{CHAT:PROVIDER})
        self.policy=Scenario("SYNTHETIC","0","0","0")

    def build(self,quotes=None,messages=None,policy=None):
        self.j.commit(messages or [message()]); parse_journal(self.j,PROVIDER)
        lifecycle=build_lifecycle(self.j,PROVIDER)
        row=next(r for r in self.j.rows.values() if r["observation"]["message_id"]==1)
        return reconstruct(row,lifecycle["events"],self.j,quotes if quotes is not None else two_target_quotes(),policy or self.policy)

    def test_two_equal_allocations_and_unknown_net(self):
        result=self.build()
        self.assertEqual(result["status"],"CLOSED")
        self.assertEqual([l["reason"] for l in result["legs"]],["TP1","TP2"])
        self.assertEqual(Decimal(result["equal_weight_gross_price_units"]),14)
        self.assertIsNone(result["equal_weight_net_price_units"])
        self.assertIsNone(result["net_pnl_usd"])

    def test_tp1_survivor_entry_stop_loses_fee(self):
        result=self.build([quote(1,3000,3001),quote(2,3010,3011),quote(3,3005,3006),quote(4,3001,3002)],
                          policy=replace(self.policy,round_trip_cost_price_units="0.07"))
        self.assertEqual([l["reason"] for l in result["legs"]],["TP1","STOP"])
        self.assertEqual(Decimal(result["legs"][1]["gross_price_units"]),0)
        self.assertEqual(Decimal(result["legs"][1]["net_price_units"]),Decimal("-0.07"))

    def test_late_stop_move_cannot_erase_initial_stop(self):
        result=self.build([quote(1,3000,3001),quote(2,3010,3011),quote(3,2980,2981)],
                          policy=replace(self.policy,latency_seconds="1"))
        self.assertEqual(result["legs"][1]["exit"],"2980")
        self.assertEqual(result["legs"][1]["reason"],"STOP")

    def test_provider_claim_is_not_a_fill(self):
        result=self.build([quote(1,3000,3001),quote(3,3002,3003)],
                          [message(),message(2,2,"TP1 HIT",1)])
        self.assertEqual(result["status"],"UNRESOLVED")
        self.assertTrue(all("exit" not in l for l in result["legs"]))
        self.assertIn("TP_CLAIM_NOT_A_FILL",[a["reason"] for a in result["audit"]])

    def test_provider_close_next_quote(self):
        result=self.build([quote(1,3000,3001),quote(3,3004,3005)],
                          [message(),message(2,2,"CLOSE",1)])
        self.assertEqual([l["reason"] for l in result["legs"]],["PROVIDER_CLOSE"]*2)

    def test_provider_tightens_stop_before_later_price_cross(self):
        result=self.build([quote(1,3000,3001),quote(3,3002,3003),quote(4,2994,2995)],
                          [message(),message(2,2,"MOVE SL TO 2995",1)])
        self.assertEqual(result["stop"],"2995")
        self.assertEqual([l["reason"] for l in result["legs"]],["STOP"]*2)

    def test_provider_stop_widening_retains_previous_protection(self):
        result=self.build([quote(1,3000,3001),quote(3,3002,3003),quote(4,2989,2990)],
                          [message(),message(2,2,"MOVE SL TO 2980",1)])
        self.assertEqual(result["stop"],"2990")
        self.assertIn("STOP_WIDENING_NOT_APPLIED",[a["reason"] for a in result["audit"]])

    def test_compound_claim_and_entry_stop_request_remain_distinct(self):
        from test_p2_lifecycle import COMPOUND
        result=self.build([quote(1,3000,3001),quote(3,3005,3006),quote(4,3001,3002)],
                          [message(),message(2,2,COMPOUND,1)])
        self.assertEqual([l["reason"] for l in result["legs"]],["STOP"]*2)
        self.assertEqual(sum(a["reason"]=="TP_CLAIM_NOT_A_FILL" for a in result["audit"]),2)

    def test_same_time_stop_precedes_close_request(self):
        result=self.build([quote(1,3000,3001),quote(2,2988,2989)],
                          [message(),message(2,2,"CLOSE",1)])
        self.assertEqual([l["reason"] for l in result["legs"]],["STOP"]*2)

    def test_cancel_before_entry(self):
        result=self.build([quote(3,3000,3001)],[message(),message(2,2,"CANCEL",1)])
        self.assertEqual(result["status"],"CANCELLED")
        self.assertFalse(result["legs"])

    def test_no_entry_is_not_loss(self):
        result=self.build([quote(1,3020,3021)])
        self.assertEqual(result["status"],"NOT_EVALUATED")
        self.assertIsNone(result["equal_weight_gross_price_units"])

    def test_sell_prices_and_spread_adjustment(self):
        msg=message(body=envelope("SELL GOLD 3000-3002\nSL 3010\nTP1 2990\nTP2 2980"))
        result=self.build([quote(1,3001,3002),quote(2,2988,2989),quote(3,2978,2979)], [msg],
                          replace(self.policy,widen_per_side="0.05"))
        self.assertEqual(result["entry"],"3000.95")
        self.assertEqual([l["reason"] for l in result["legs"]],["TP1","TP2"])

    def test_material_entry_tie_uncertain_independent_of_row_order(self):
        quotes=[quote(1,3000,3001),quote(1,"3000.1","3001.1")]
        a=self.build(quotes); b=self.build(quotes[::-1])
        self.assertEqual(a,b)
        self.assertEqual(a["reason"],"SAME_TIMESTAMP_ALTERNATIVES")
        self.assertEqual(a["alternative_count"],2)

    def test_neutral_ties_do_not_reject_whole_window(self):
        quotes=[quote(1,4000+i,4001+i) for i in range(6)]+[quote(2,3000,3001),quote(3,3020,3021)]
        self.assertEqual(self.build(quotes)["status"],"CLOSED")

    def test_target_ties_with_same_final_state_resolve(self):
        result=self.build([quote(1,3000,3001),quote(2,3020,3021),quote(2,3021,3022)])
        self.assertEqual(result["status"],"CLOSED")

    def test_decimal_precision_is_not_an_economic_alternative(self):
        result=self.build([quote(1,3000,3001),quote(2,"3020.00","3021.00"),quote(2,"3020.0","3021.0")])
        self.assertEqual(result["status"],"CLOSED")

    def test_ambiguous_stop_price_keeps_bounded_completed_results(self):
        result=self.build([quote(1,3000,3001),quote(2,2988,2989),quote(2,2987,2988)])
        self.assertEqual(result["status"],"CLOSED_WITH_ALTERNATIVES")
        self.assertEqual(result["gross_price_units_range"],["-14.0","-13.0"])
        self.assertEqual(result["alternative_count"],2)

    def test_ambiguous_entry_branches_continue_until_targets(self):
        result=self.build([quote(1,3000,3001),quote(1,"3000.1","3001.1"),quote(2,3020,3021)])
        self.assertEqual(result["status"],"CLOSED_WITH_ALTERNATIVES")
        self.assertEqual([Decimal(x) for x in result["gross_price_units_range"]],[Decimal("13.90"),Decimal("14")])

    def test_edited_initial_snapshot_not_used_before_edit(self):
        result=self.build(two_target_quotes(),[message(observed_at=NOW.replace(second=10),
                            edited_at=NOW.replace(second=10),kind=MessageEventKind.EDIT)])
        self.assertEqual(result["status"],"NOT_EVALUATED")
        self.assertTrue(result["initial_snapshot_edited"])

    def test_invalid_costs_and_latency(self):
        for changes in ({"widen_per_side":"-1"},{"round_trip_cost_price_units":"NaN"},{"latency_seconds":"4000"}):
            with self.assertRaises(ValueError): replace(self.policy,**changes)

    def test_reference_scenario_uses_measured_uniform_delta_only(self):
        reference={"time_and_midpoint_reference_match":True,"reference_quotes_in_window":10,
                   "live_minus_history_deltas":[{"bid":"-0.05","ask":"0.05","count":10}]}
        policies=scenarios("both",reference,"1","0",None)
        self.assertEqual([p.widen_per_side for p in policies],["0","0.05"])
        with self.assertRaisesRegex(ValueError,"REFERENCE_REQUIRED"): scenarios("both",None,"1","0",None)
        reference["live_minus_history_deltas"][0]["count"]=9
        with self.assertRaisesRegex(ValueError,"NOT_UNIFORM"): scenarios("reference",reference,"1","0",None)

    def test_service_persistence_repeat_and_privacy(self):
        self.build()
        with patch("trading_app.services.p2_history.load_retention_days",return_value=10), \
             patch("trading_app.services.p2_history.load_settings",return_value=settings()), \
             patch("trading_app.p2.storage.journal.utcnow",return_value=NOW):
            history_run(self.root,PROVIDER,command="collect",signals=1,before_seconds=2,after_seconds=30,source_factory=FakeHistory)
            first=run(self.root,PROVIDER,"latest","archive","0","0")
            second=run(self.root,PROVIDER,"latest","archive","0","0")
            self.assertTrue(first["saved_replay_verified"])
            self.assertFalse(second["snapshot_written"])
            saved=Journal(self.path,{},maintenance=True)
            self.assertIn("history_review",saved.lifecycle)
            saved.redact([next(iter(saved.rows.values()))["key"]])
            self.assertIsNone(Journal(self.path,{},maintenance=True).lifecycle)
            self.assertNotIn('"historical_replay"',self.path.read_text())

    def test_private_cli_error(self):
        stream=io.StringIO()
        with patch("trading_app.services.p2_historical_replay.run",side_effect=RuntimeError("SECRET")),contextlib.redirect_stdout(stream):
            self.assertEqual(main(["--provider",PROVIDER,"--spread-scenario","archive","--latency-seconds","0","--slippage-price-units","0"]),2)
        self.assertNotIn("SECRET",stream.getvalue())
