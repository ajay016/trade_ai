import unittest
import test_p2_account_messages as fixtures
from trading_app.p2.demo.account_messages import process_once


def proposal(text, **changes):
    item = dict(action="close", scope="all_on_side", side="buy", allocation="all_open",
                price=None, condition=None, evidence=text)
    return {"outcome":"proposal", "actions":[dict(item, **changes)]}


class FallbackScenarios:
    def account(self):
        account = fixtures.AccountMessageTests()
        account.environment = self.environment
        account.setUp()
        self.addCleanup(account.doCleanups)
        account.send("OPEN GOLD BUYS", 1)
        self.assertEqual(len(account.f.n.positions), 2)
        return account

    def deliver(self, account, job):
        account.client.claim.return_value = job
        process_once(account.session, account.client)
        return account.client.acknowledge.call_args.args[1]["decision"]

    def test_uses_owned_open_legs_and_original_revision_once(self):
        acct = self.account()
        peer = self.account()
        text = "Square those longs here"
        job = dict(acct.job(text, 2), fallback_proposal=proposal(text))
        decision = self.deliver(acct,job)
        self.assertEqual(len(acct.f.n.positions), 0, decision)
        self.assertEqual(len(peer.f.n.positions), 2)
        self.assertTrue(decision["management"])
        calls = len(acct.f.n.sends)
        self.deliver(acct,job)
        self.assertEqual(len(acct.f.n.sends), calls)

    def test_reviewed_side_exit_cannot_become_an_unconditional_market_close(self):
        from trading_app.p2.demo.workflow_execution import poll_conditions
        from trading_app.p2.signals.fallback import route
        from test_p2_fallback_route import event, PROVIDER
        acct = self.account()
        text = "Exit gold buys now around entry.\n\nLet’s wait patiently for gold to move."
        self.assertEqual(route(event(text), PROVIDER), 'candidate')
        acct.f.m.raw.bid, acct.f.m.raw.ask = 2999, 2999.2
        job = dict(acct.job(text, 2, 1), fallback_proposal=proposal(text, condition="around entry"))
        self.assertEqual(self.deliver(acct, job)['outcome'], 'MANAGEMENT_WAITING_PRICE')
        self.assertEqual(len(acct.f.n.positions), 2)
        acct.f.m.raw.bid, acct.f.m.raw.ask = 3002, 3002.2
        poll_conditions(acct.session.controller)
        self.assertFalse(acct.f.n.positions)

    def test_unreviewed_clause_condition_and_mismatched_side_fail_closed(self):
        acct = self.account()
        for mid, text in enumerate(("Square those longs here if gold breaks 3000",
                                    "Do not square those longs here", "Square those longs here"), 2):
            self.deliver(acct,dict(acct.job(text,mid),fallback_proposal=proposal(text, side="sell")))
            self.assertEqual(len(acct.f.n.positions),2)

    def test_late_proposal_stays_inert_and_next_local_signal_is_processed(self):
        acct = self.account()
        text = "Square those longs here"
        job = dict(acct.job(text,2),fallback_proposal=proposal(text))
        acct.f.clock.sleep(11)
        self.deliver(acct,job)
        self.assertEqual(len(acct.f.n.positions),2)
        acct.send("Close this here", 3, 1)
        self.assertEqual(len(acct.f.n.positions),0)

    def test_unthreaded_exit_with_reason_requires_scope_agreement(self):
        acct = self.account()
        text = 'Exit now, I don’t want to risk it.'
        self.deliver(acct, dict(acct.job(text, 2), fallback_proposal=proposal(text)))
        self.assertEqual(len(acct.f.n.positions), 2)
        extended = text + ' Only if price reaches 3005.'
        self.deliver(acct, dict(acct.job(extended, 3), fallback_proposal=proposal(
            extended, scope='trade_group', side='unspecified')))
        self.assertEqual(len(acct.f.n.positions), 2)
        self.deliver(acct, dict(acct.job(text, 4), fallback_proposal=proposal(
            text, scope='trade_group', side='unspecified')))
        self.assertFalse(acct.f.n.positions)

    def test_reply_protects_both_legs_at_exact_source_price(self):
        acct = self.account()
        text = "Shift the stop to 2999"
        job = dict(acct.job(text,2,1),fallback_proposal=proposal(text,action="move_sl",
                   scope="trade_group",side="unspecified",price="2999"))
        decision = self.deliver(acct,job)
        self.assertEqual([p.sl for p in acct.f.n.positions],[2999,2999],decision)

    def test_whole_group_close_after_tp1_closes_only_remaining_runner(self):
        acct = self.account()
        # A profitable quote keeps the existing break-even protection policy
        # from immediately closing the runner at the entry price.
        acct.f.m.raw.bid, acct.f.m.raw.ask = 3007, 3007.2
        acct.send("Close TP1 here",2,1)
        self.assertEqual(len(acct.f.n.positions),1)
        text = "Exit this trade here"
        job = dict(acct.job(text,3,1),fallback_proposal=proposal(text,scope="trade_group",side="unspecified"))
        self.assertTrue(self.deliver(acct,job)["management"])
        self.assertEqual(len(acct.f.n.positions),0)


class DemoAcceptance(FallbackScenarios, unittest.TestCase):
    environment = "demo"


class RealAcceptance(FallbackScenarios, unittest.TestCase):
    environment = "live"
