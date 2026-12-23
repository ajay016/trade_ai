"""Telegram receipts through the real session/controller with isolated fake MT5."""
from dataclasses import replace
from datetime import timedelta
import hashlib
import json
from unittest import TestCase
from unittest.mock import patch

import test_p2_account_controller as controller
import test_p2_account_messages as accounts
from test_p2_fallback_route import PROVIDER, event
from trading_app.p2.demo.account_adapter import AccountFeatures
from trading_app.p2.demo.management_execution import ManagementPreflightRejected, read
from trading_app.p2.demo.workflow_execution import poll_conditions
from trading_app.p2.signals.fallback import route, agreed_intent
from trading_app.p2.signals.workflow import understand


ORIGINAL = 'Move SL to 3595 for wicks.'
EDIT = 'Move SL to 3596 for wicks.'
EXTRA = 'Move SL to 3587\n\n& open extra gold sell here at 3582.'
ENTRY = ('TP 1 & 2 are both hit ✅\n\n+ 90 pips profit secured on double lotsize!🔥🔥🔥'
         '\n\nMove your SL back to entry.')
DETAIL = ('NEW TRADE IDEA\n\nXAUUSD SELL 3587\n\nTP 1 3583\nTP 2 3582\nTP 3 3575\n\nSL @ 3593\n\n'
          'Trade accordingly and only trade with money you can afford to LOSE.')


class StopLanguage(TestCase):
    def test_fallback_agreement_requires_the_exact_price_and_scope(self):
        action = dict(action='move_sl', side='unspecified', price='3596', scope='trade_group',
                      evidence=EDIT, condition=None, allocation='all_open')
        def check(text, **kw):
            return agreed_intent(text, dict(outcome='proposal', actions=[dict(action, **kw)]))
        self.assertTrue(check(EDIT))
        self.assertFalse(check(EDIT, price='3595'))
        self.assertFalse(check(EDIT, scope='all_gold'))
        self.assertFalse(check(EXTRA, price='3587', evidence=EXTRA.splitlines()[0]))
        self.assertFalse(check("Don't " + EDIT))

    def test_annotation_does_not_change_the_instruction(self):
        for text, expected in (
            ("RUNNING + 110 PIPS IN PROFIT\nMOVE SL BACK TO ENTRY AND RIDE IT OUT RISK FREE", ['MOVE_SL_TO_ENTRY']),
            ("Close TP 1 here\n+ 100 pips profit!\nMove SL back to entry and ride it out risk-free.",
             ['CLOSE', 'MOVE_SL_TO_ENTRY']),
            (ENTRY.replace('lotsize!', 'lotsize that’s + 180 pips!'), ['CLAIM', 'CLAIM', 'MOVE_SL_TO_ENTRY']),
            ("Move gold stoploss to 3702 for spread wicks and ride it out.\n"
             "We hit SL in the morning because we didn’t do this.\nLet’s not make the same mistake again.",
             ['AMEND_SL']),
            ("Move all gold stoplosses to 3663.\n& open extra gold sells here.\nWe run for jackpot.",
             ['AMEND_SL', 'ADD'])):
            self.assertEqual([o.action for o in understand(event(text), PROVIDER).operations], expected)

    def test_full_message_forms(self):
        for text in (ORIGINAL, EDIT, 'MOVE SL TO 3596!', 'Moving my stop-loss to 3596.25 for spread wicks.',
                     'Move your gold stop loss to 3596, for the wicks.', 'Move SL to 3596 to be safe from wicks'):
            with self.subTest(text=text):
                msg = event(text)
                self.assertEqual(route(msg, PROVIDER), 'local_parser')
                op, = understand(msg, PROVIDER).operations
                self.assertEqual((op.action, op.scope, op.condition), ('AMEND_SL', 'CONTEXT', None))
                self.assertIn(op.price, text)
        op, = understand(event('Move all gold stop losses to 3596 for wicks.'), PROVIDER).operations
        self.assertEqual(op.scope, 'BASKET')

    def test_no_partial_match(self):
        for text in ('Do not ' + ORIGINAL, 'If it hits 3590 ' + ORIGINAL, ORIGINAL + ' Wait for confirmation',
                     'Move SL to 0 for wicks.', 'Move SL to 3596 for wicks?', 'Move SL to 3595 or 3596 for wicks',
                     EXTRA + ' if it breaks support', ENTRY + '\nOnly if I say so'):
            with self.subTest(text=text):
                self.assertEqual(understand(event(text), PROVIDER).status, 'UNSUPPORTED')


class StopReplay(TestCase):
    environment = 'demo'

    def setUp(self):
        def features(**kw):
            return AccountFeatures(**kw, stop_cap_enabled=True, multiple_linked_children=True)

        def fixture_settings(settings, **kw):
            if 'features' in kw:
                kw.update(max_combined_risk_usd='EQUITY90_SL32_V1', lots_per_allocation='EQUITY_TIERS_V1',
                          max_signal_age_seconds='300')
            return replace(settings, **kw)

        self.a = accounts.AccountMessageTests()
        self.a.environment = self.environment
        self.addCleanup(self.a.doCleanups)
        with patch.object(controller, 'AccountFeatures', features), patch.object(controller, 'replace', fixture_settings):
            self.a.setUp()
        self.c = self.a.session.controller
        self.raw = self.a.f.m.raw
        self.raw.bid, self.raw.ask = 3587, 3587.2
        self.positions = self.a.f.n.positions
        self.calls = self.a.f.calls

    def report(self):
        return self.a.client.acknowledge.call_args.args[1]['decision']

    def deliver(self, text=EDIT, mid=5, reply=None, **overrides):
        job = self.a.job(text, mid, reply)
        payload = job['payload']
        payload.update(kind='edit', published_at=self.published, edited_at=payload['observed_at'])
        payload.update(overrides)
        job['digest'] = hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        self.a.client.claim.return_value = job
        accounts.process_once(self.a.session, self.a.client)
        return self.report()['outcome']

    def original(self, text=ORIGINAL):
        self.a.send('OPEN NEW GOLD SELLS', 3)
        self.a.send(DETAIL, 4)
        self.assertEqual(self.report()['outcome'], 'PROVISIONAL_DETAILS_UPDATED')
        self.a.send(text, 5)
        self.published = self.a.client.claim.return_value['payload']['published_at']

    def test_two_groups_correct_only_latest_and_keep_targets(self):
        self.a.send('OPEN GOLD SELLS', 1)
        prior = [(p.ticket, p.sl, p.tp) for p in self.positions]
        self.assertEqual(len(prior), 2)
        self.original()
        self.assertEqual([p.sl for p in self.positions[2:]], [3595, 3595], self.report())
        count = len(self.calls)
        self.assertEqual(self.deliver(ORIGINAL, edited_at=self.published), 'P2_STOP_EDIT_DUPLICATE')
        self.assertEqual(len(self.calls), count)
        self.a.f.clock.sleep(20)
        self.assertEqual(self.deliver(), 'MANAGEMENT_PROCESSED')
        self.assertEqual(len(self.calls), count + 2)
        self.assertEqual([p.sl for p in self.positions[2:]], [3596, 3596])
        self.assertEqual([p.tp for p in self.positions[2:]], [3583, 3575])
        self.assertEqual([(p.ticket, p.sl, p.tp) for p in self.positions[:2]], prior)
        self.assertEqual(self.deliver('Move SL to 3596.00 for wicks!'), 'P2_STOP_EDIT_DUPLICATE')
        self.assertEqual(len(self.calls), count + 2)
        self.assertEqual(self.deliver(ORIGINAL), 'MANAGEMENT_PROCESSED')
        self.assertEqual([p.sl for p in self.positions[2:]], [3595, 3595])
        events = read(self.c.broker)['events']
        self.assertEqual(len(events), 3)
        self.assertEqual(sum(e['plan'].get('corrects_event') in events for e in events.values()), 2)

    def test_intervening_stop_is_never_overwritten(self):
        self.original()
        self.a.send('Move SL to 3594', 6)
        self.assertEqual(self.deliver(), 'P2_STOP_EDIT_TARGET_CHANGED')
        self.assertEqual([p.sl for p in self.positions], [3594, 3594])

    def incomplete_edit(self):
        self.original()
        manage = self.c.broker.manage
        def stale_second(request, operation, key, deadline):
            if request['allocation'] == 2:
                raise ManagementPreflightRejected('P2_MANAGEMENT_QUOTE_STALE')
            return manage(request, operation, key, deadline)
        with patch.object(self.c.broker, 'manage', side_effect=stale_second):
            self.assertEqual(self.deliver(), 'MANAGEMENT_WAITING_PRICE')
        self.assertEqual([p.sl for p in self.positions], [3596, 3595])

    def test_only_unsent_correction_retries_on_new_quote(self):
        self.incomplete_edit()
        count = len(self.calls)
        poll_conditions(self.c)
        poll_conditions(self.c)
        self.assertEqual(len(self.calls), count + 1)
        self.assertEqual([p.sl for p in self.positions], [3596, 3596])

    def test_new_edit_invalidates_unsent_leg(self):
        self.incomplete_edit()
        count = len(self.calls)
        self.deliver("Don't move SL.")
        poll_conditions(self.c)
        self.assertEqual(len(self.calls), count)

    def test_corrected_price_does_not_bypass_broker_distance(self):
        self.original()
        count = len(self.calls)
        self.assertEqual(self.deliver('Move SL to 3586 for wicks.'), 'MANAGEMENT_PARTIAL_OR_BLOCKED')
        self.assertEqual(len(self.calls), count)
        self.assertEqual([p.sl for p in self.positions], [3595, 3595])

    def test_manual_change_blocks_correction(self):
        self.original()
        count = len(self.calls)
        self.positions[0].sl = 3591
        self.deliver()
        self.assertEqual(len(self.calls), count)
        self.assertEqual(self.positions[0].sl, 3591)

    def test_prior_session_must_not_be_resumed(self):
        self.original()
        count = len(self.calls)
        self.c.started_at = self.a.f.clock.now()
        self.assertEqual(self.deliver(), 'EDIT_PREDATES_SESSION')
        self.assertEqual(len(self.calls), count)

    def test_pip_qualifier_survives_until_the_actual_fill_check(self):
        self.a.send('OPEN GOLD SELLS', 1)
        bounded = ("But we don’t need to take risks.\nMove gold sl to 3593\n"
                   "Let’s risk max 50 pips here, in case it wants to go up already.")
        self.a.send(bounded, 2)
        self.assertFalse(self.calls)
        self.a.send(bounded.replace('3593','3592'), 3)
        self.assertEqual([p.sl for p in self.positions], [3592, 3592])
        self.a.send("Move SL to 3594\nIf we hit SL, it’s just a small loss and we continue tomorrow\n"
                    "Don’t wanna risk more than 60-70 pips on this trade", 4)
        self.assertEqual([p.sl for p in self.positions], [3592, 3592])

    def test_expired_original_cannot_get_a_new_publication_time(self):
        self.original()
        self.a.f.clock.sleep(301)
        self.assertEqual(self.deliver(), 'P2_STOP_EDIT_EXPIRED')
        self.assertEqual([p.sl for p in self.positions], [3595, 3595])

    def test_stale_or_out_of_order_edit(self):
        self.original()
        self.a.f.clock.sleep(12)
        self.assertEqual(self.deliver(edited_at=self.published), 'P2_STOP_EDIT_STALE')
        self.assertEqual([p.sl for p in self.positions], [3595, 3595])

    def test_old_revision_cannot_reverse_a_correction(self):
        self.original()
        self.a.f.clock.sleep(2)
        self.assertEqual(self.deliver(), 'MANAGEMENT_PROCESSED')
        old = (self.a.f.clock.now() - timedelta(seconds=1)).isoformat()
        self.assertEqual(self.deliver(ORIGINAL, edited_at=old), 'P2_STOP_EDIT_OUT_OF_ORDER')
        self.assertEqual([p.sl for p in self.positions], [3596, 3596])

    def test_edit_cannot_change_scope_or_switch_actions(self):
        self.original()
        self.assertEqual(self.deliver('Move all SL to 3596 for wicks.'), 'P2_STOP_EDIT_SCOPE_CHANGED')
        self.assertEqual(self.deliver('Close all gold sells'), 'EDIT_HAS_PRIOR_SNAPSHOT')
        self.deliver('OPEN GOLD BUYS')
        self.assertEqual([p.sl for p in self.positions], [3595, 3595])

    def test_edit_cannot_acquire_a_parent(self):
        self.original()
        self.assertEqual(self.deliver(reply=3), 'P2_STOP_EDIT_CONTEXT_CHANGED')
        self.assertEqual([p.sl for p in self.positions], [3595, 3595])

    def test_stopped_group_does_not_redirect_to_a_new_trade(self):
        self.original()
        self.a.send('Close gold sells', 6)
        self.assertFalse(self.positions)
        self.a.send('OPEN GOLD SELLS', 7)
        before = [(p.ticket, p.sl) for p in self.positions]
        self.assertEqual(len(before), 2)
        self.deliver()
        self.assertEqual([(p.ticket, p.sl) for p in self.positions], before)

    def test_unconfirmed_original_is_not_a_correction_parent(self):
        self.original('Move SL to 3580 for wicks.')
        before = len(self.calls)
        self.assertEqual(self.deliver(), 'P2_STOP_EDIT_NO_CONFIRMED_SOURCE')
        self.assertEqual(len(self.calls), before)

    def test_first_snapshot_edit_and_backfill(self):
        self.a.send('OPEN GOLD SELLS', 1)
        self.published = self.a.f.clock.now().isoformat()
        self.assertEqual(self.deliver(), 'MANAGEMENT_PROCESSED')
        self.deliver(ORIGINAL, capture_mode='HISTORICAL_BACKFILL')
        self.assertEqual([p.sl for p in self.positions], [3596, 3596])

    def test_protect_before_priced_extra_never_repeat_on_edit(self):
        self.raw.bid, self.raw.ask = 3578, 3578.2
        self.a.send('OPEN NEW GOLD SELLS', 1)
        self.raw.bid, self.raw.ask = 3582, 3582.2
        self.a.send(EXTRA, 5)
        self.published = self.a.client.claim.return_value['payload']['published_at']
        self.assertEqual([p.sl for p in self.positions[:2]], [3587, 3587], self.report())
        self.assertEqual(len(self.positions), 4)
        self.deliver(EXTRA)
        self.deliver(EXTRA.replace('3587', '3588'))
        self.assertEqual(len(self.positions), 4)
        self.assertEqual([p.sl for p in self.positions[:2]], [3587, 3587])

    def test_no_extra_after_failed_protection(self):
        self.a.send('OPEN GOLD SELLS', 1)
        self.a.send(EXTRA, 2)
        self.assertEqual(len(self.positions), 2)
        self.assertNotEqual(self.report()['outcome'], 'PROVISIONAL_OPEN_PAIR')

    def test_reply_moves_stop_to_entry_without_treating_claims_as_fills(self):
        self.a.send('OPEN GOLD SELLS', 1)
        self.raw.bid, self.raw.ask = 3584, 3584.2
        self.a.send(ENTRY, 2, 1)
        self.assertEqual(len(self.positions), 2)
        self.assertTrue(all(p.sl == p.price_open for p in self.positions), self.report())
        self.assertTrue(all(call['action'] == 6 for call in self.calls))


class SimulatedLive(StopReplay):
    environment = 'live'
