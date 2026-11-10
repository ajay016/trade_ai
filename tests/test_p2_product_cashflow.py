"""Verified product cashflow during execution; no broker withdrawal is performed."""
from copy import deepcopy
from decimal import Decimal as D
from types import SimpleNamespace as Bag
from unittest import TestCase
from unittest.mock import patch

import test_p2_account_movements as movements
import test_p2_product_fix_parity as parity


class ProductCashflowTests(TestCase):
    def setUp(self):
        self.f=movements.MovementTests();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.f.broker.product_binding=object()
        self.f.broker.permit=object();self.f.broker.review_account_movements=False
        enabled=patch('trading_app.p2.demo.manual_exposure.enabled',return_value=True)
        enabled.start();self.addCleanup(enabled.stop)

    def cash(self,ticket,amount,**kw):
        fields=dict(magic=0,order=0,position_id=0);fields.update(kw)
        return self.f.deal(ticket,2,amount,**fields)

    def test_deposit_withdrawal_and_manual_loss_preserve_anchor_and_idempotency(self):
        f=self.f;before=deepcopy(f.state)
        f.deals=[self.cash(1,40),self.cash(2,-20),f.deal(3,1,-5,magic=0)]
        self.assertEqual(f.check('115','0'),(D('20'),D('-5'),D('5')))
        audit=f.broker.path.with_suffix('.movements.json').read_bytes()
        self.assertEqual(f.check('115','0'),(D('20'),D('-5'),D('5')))
        self.assertEqual(f.broker.path.with_suffix('.movements.json').read_bytes(),audit)
        f.deals.append(self.cash(4,-30))
        self.assertEqual(f.check('85','0'),(D('-10'),D('-5'),D('5')))
        self.assertEqual(f.state,before)

    def test_non_plain_cash_or_foreign_trade_requires_review(self):
        for extra in ({'magic':99},{'magic':None},{'order':1},{'position_id':2},{'comment':'p2-test'}):
            with self.subTest(extra=extra):
                self.f.deals=[self.cash(1,5,**extra)]
                with self.assertRaisesRegex(ValueError,'REQUIRE_RESUME'):self.f.check('105','0')

    def test_unexplained_or_changed_history_cannot_be_hidden_by_cashflow(self):
        f=self.f;f.deals=[self.cash(1,-10)]
        with self.assertRaisesRegex(ValueError,'UNRECONCILED'):f.check('85','0')
        f.check('90','0');f.deals=[self.cash(1,-15)]
        with self.assertRaisesRegex(ValueError,'HISTORY_CHANGED'):f.check('85','0')

    def test_zero_net_manual_trades_do_not_hide_losses(self):
        f=self.f;f.deals=[f.deal(1,0,-5,magic=0),f.deal(2,1,5,magic=0)]
        self.assertEqual(f.check('100','0'),(D('0'),D('0'),D('5')))

    def test_empty_verified_history_can_start_and_subsequent_cashflow_is_checked(self):
        self.assertEqual(self.f.check('100','0'),(D('0'),D('0'),D('0')))
        self.f.deals=[self.cash(1,-5)]
        self.assertEqual(self.f.check('95','0')[0],D('-5'))


class ProductManualLifecycleTests(TestCase):
    def setUp(self):
        self.p=parity.ProductFixParityTests();self.p.setUp();self.addCleanup(self.p.doCleanups)

    def test_customer_closes_bot_allocations_then_channel_management_and_next_signal(self):
        p=self.p;f=p.f;p.send('OPEN GOLD BUYS',1)
        f.n.close(0,5);f.n.deals[-1].magic=0;f.n.deals[-1].reason=0
        f.m.raw.bid=3007;f.m.raw.ask=3007.2
        p.send('Move SL to entry',2,1)
        self.assertEqual(len(f.n.positions),1)
        self.assertEqual(f.n.positions[0].sl,f.n.positions[0].price_open)
        f.n.close(0,-2);f.n.deals[-1].magic=0;f.n.deals[-1].reason=0
        p.send('Close TP2 here',3,1)
        self.assertFalse(f.n.positions);self.assertIsNone(p.c.execution_error)
        p.send('OPEN NEW GOLD SELLS',4)
        self.assertEqual(len(f.n.positions),2);self.assertIsNone(p.c.execution_error)

    def test_withdrawal_while_bot_open_then_management_and_consecutive_signal(self):
        p=self.p;f=p.f;p.send('OPEN GOLD BUYS',10)
        loss_before=D(f.b.snapshot()['loss_used_usd'])
        original=f.m.account_info
        def adjusted_account():
            account=original()
            return Bag(**{**vars(account),'balance':account.balance-10,'equity':account.equity-10,
                          'margin_free':account.margin_free-10})
        f.m.account_info=adjusted_account
        f.n.deals.append(Bag(ticket=99001,type=2,profit=-10,commission=0,swap=0,fee=0,
            magic=0,order=0,position_id=0,comment='withdrawal',time_msc=int(f.clock.now().timestamp()*1000)))
        # The shared synthetic sender refreshes all deal timestamps on an entry;
        # real broker cashflow history is immutable across subsequent orders.
        cash=f.n.deals[-1];cash_at=cash.time_msc;sender=f.m.order_send
        def send_with_immutable_cash(request):
            result=sender(request);cash.time_msc=cash_at;return result
        f.m.order_send=send_with_immutable_cash
        facts=f.b.snapshot()
        self.assertEqual(D(facts['external_cashflow_usd']),-10)
        self.assertEqual(D(facts['loss_used_usd']),loss_before)
        f.m.raw.bid=3007;f.m.raw.ask=3007.2
        p.send('Move SL to entry',11,10)
        self.assertTrue(all(row.sl==row.price_open for row in f.n.positions))
        p.send('Close this here',12,10);p.send('OPEN NEW GOLD SELLS',13)
        self.assertEqual(len(f.n.positions),2,p.a.client.acknowledge.call_args.args[1]);self.assertIsNone(p.c.execution_error)


class LiveIdentityManualLifecycleTests(ProductManualLifecycleTests):
    """Same implementation, simulated real-account identity; no real broker calls."""
    def setUp(self):
        mode=patch('test_p2_account_messages.AccountMessageTests.environment','live',create=True)
        mode.start();self.addCleanup(mode.stop)
        super().setUp()
