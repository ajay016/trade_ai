"""Product receipt -> controller -> pending recovery, on both identity paths."""
from unittest import TestCase
import test_p2_product_pending_sequences as fixtures
from trading_app.p2.demo.account_session import AccountSession


class ProductLostPendingTests(TestCase):
    environment='demo'

    def setUp(self):
        self.p=fixtures.ProductPendingSequences();self.p.environment=self.environment
        self.p.setUp();self.addCleanup(self.p.doCleanups)
        original=self.p.f.m.order_send
        def lose(request):
            result=original(request)
            if request['action']==5:
                order=next(o for o in self.p.pending.pending if o.ticket==result.order)
                order.comment=request['comment']
                order.time_setup_msc=int(self.p.f.clock.now().timestamp()*1000)
                raise TimeoutError('Pending accepted; response lost')
            if request['action']==8:raise TimeoutError('Cancel accepted; response lost')
            return result
        self.p.f.m.order_send=lose

    def restart(self):
        p=self.p;p.a.session.__exit__(None,None,None)
        p.f.b=p.f.f.make();p.c=p.f.make()
        p.a.session=AccountSession(p.f.f.binding,p.f.f.root,lambda _:p.c)
        p.a.session.__enter__();self.addCleanup(p.a.session.__exit__,None,None,None)

    def test_lost_pending_replies_restart_wrong_target_cancel_then_new_pair(self):
        from trading_app.p2.demo.account_messages import process_once
        p=self.p;job=p.a.job(p.idea(),20);p.a.client.claim.return_value=job
        process_once(p.a.session,p.a.client)
        tickets=[o.ticket for o in p.pending.pending]
        self.restart();process_once(p.a.session,p.a.client)
        self.assertEqual([o.ticket for o in p.pending.pending],tickets)
        p.send('CANCEL',21,999)
        self.assertEqual([o.ticket for o in p.pending.pending],tickets)
        p.send('CANCEL',22,20);self.assertFalse(p.pending.pending)
        p.send(p.idea(),23);self.assertEqual(len(p.pending.pending),2)
        p.send('CANCEL',24,20);self.assertEqual(len(p.pending.pending),2)
        p.send('CANCEL',25,23);self.assertFalse(p.pending.pending)
        self.assertEqual(sum(r['action']==5 for r in p.f.n.sends),4)
        self.assertFalse(p.c.engine.read()['halted'])

    def test_recovered_pending_fills_then_entry_stop_and_targeted_closes(self):
        p=self.p;p.send(p.idea(),30)
        p.f.m.raw.bid=2999.7;p.f.m.raw.ask=2999.9
        p.pending.tick();p.c.status('CONNECTED_IDLE')
        self.restart()
        p.f.m.raw.bid=3002;p.f.m.raw.ask=3002.2
        p.send('Close TP1 here and move SL to entry',31,30)
        self.assertEqual(len(p.f.n.positions),1)
        self.assertEqual(p.f.n.positions[0].sl,p.f.n.positions[0].price_open)
        p.send('Close TP2 here',32,30)
        self.assertFalse(p.f.n.positions)
        self.assertEqual(sum(r['action']==5 for r in p.f.n.sends),2)
        self.assertFalse(p.c.engine.read()['halted'])


class RealIdentityProductLostPendingTests(ProductLostPendingTests):
    environment='live'
