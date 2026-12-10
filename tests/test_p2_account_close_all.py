from datetime import datetime,timedelta,timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as Bag
from unittest import TestCase
from unittest.mock import Mock
from uuid import uuid4
import json
from trading_app.p2.demo.account_close_all import CloseAllExecutor


class CloseAllTests(TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.now=datetime.now(timezone.utc);self.positions=[];self.pending=[];self.deals=[];self.orders=[];self.sends=[]
        self.account=str(uuid4());self.mode='ok'
        self.m=Mock()
        self.m.account_info.return_value=Bag(trade_mode=0,margin_mode=2,trade_allowed=True)
        self.m.terminal_info.return_value=Bag(connected=True,trade_allowed=True)
        self.m.positions_get.side_effect=lambda:list(self.positions)
        self.m.orders_get.side_effect=lambda:list(self.pending)
        self.m.history_deals_get.side_effect=lambda position:[d for d in self.deals if d.position_id==position]
        self.m.history_orders_get.side_effect=lambda ticket:[d for d in self.orders if d.ticket==ticket]
        self.m.symbol_info.return_value=Bag(filling_mode=1,point=.001)
        self.m.symbol_info_tick.side_effect=lambda symbol:Bag(time_msc=int(self.now.timestamp()*1000),bid=4100,ask=4100.2)
        self.m.order_send.side_effect=self.send
        self.b=Mock(workspace=Path(self.tmp.name),source=Bag(module=self.m),
                    settings=Bag(digest='b'*64,max_quote_age_seconds='5',slippage_buffer='2'),
                    product_binding=Bag(account_id=self.account,environment='demo'))
        self.b.account_key.return_value='a'*64;self.b.clock.side_effect=lambda:self.now
        self.b.reconcile.return_value={'attempts':{}}
        self.client=Mock();self.client.close_grant.side_effect=self.grant
        self.job=dict(account_id=self.account,command_id=str(uuid4()),requested_at=self.now.isoformat(),expires_at=(self.now+timedelta(minutes=30)).isoformat(),ever_authorized=False)
        self.executor=CloseAllExecutor(self.b,self.client)

    def grant(self,binding,account_key,settings_digest,command_id,effect_id,request_digest,request,*,limit_type=None):
        if self.job.get('target')=='limits':self.assertIn(limit_type,(2,3))
        return dict(account_id=self.account,account_key=account_key,settings_digest=settings_digest,
            command_id=command_id,effect_id=effect_id,request_digest=request_digest,
            expires_at=(self.now+timedelta(seconds=3)).isoformat())

    def position(self,ticket,side=0,volume=.02,magic=0):
        self.positions.append(Bag(ticket=ticket,identifier=ticket,type=side,volume=volume,symbol='XAUUSD',magic=magic,time_msc=int(self.now.timestamp()*1000)))

    def send(self,request):
        self.sends.append(request)
        if self.mode=='reject':return Bag(retcode=10020)
        if self.mode=='unknown':return None
        if request['action']==8:
            ticket=request['order'];self.pending=[p for p in self.pending if p.ticket!=ticket]
            self.orders.append(Bag(ticket=ticket,state=4 if self.mode=='fill_race' else 2,position_id=ticket))
            if self.mode=='fill_race':self.position(ticket)
        else:
            p=next(p for p in self.positions if p.ticket==request['position'])
            volume=p.volume/2 if self.mode=='partial' else p.volume
            self.deals.append(Bag(ticket=len(self.deals)+100,position_id=p.identifier,entry=1,
                                  volume=volume,type=request['type'],symbol=p.symbol))
            p.volume-=volume
            if p.volume==0:self.positions.remove(p)
        if self.mode=='lost':raise TimeoutError('Lost broker acknowledgement')
        return Bag(retcode=10009)

    def step(self):return self.executor.step(self.job)
    def drain(self,n=12):
        for _ in range(n):
            result=self.step()
            if result['status']=='FLAT':return result
        return result

    def test_manual_bot_both_sides_pending_and_flat_history(self):
        self.position(1);self.position(2,side=1,magic=123)
        self.pending=[Bag(ticket=3)]
        result=self.drain()
        self.assertEqual(result['status'],'FLAT');self.assertEqual(len(self.sends),3)
        self.assertEqual(self.sends[0],{'action':8,'order':3})
        self.assertEqual([r['type'] for r in self.sends[1:]],[1,0])
        self.assertEqual(self.sends[1]['deviation'],2000)

    def test_lost_ack_history_proves_close_without_resend(self):
        self.position(1);self.mode='lost';self.step()
        self.executor=CloseAllExecutor(self.b,self.client)
        self.assertEqual(self.step()['status'],'FLAT');self.assertEqual(len(self.sends),1)

    def test_empty_snapshot_does_not_hide_an_uncertain_earlier_entry(self):
        self.b.reconcile.return_value={'attempts':{'old':{'status':'UNKNOWN'}}}
        self.assertEqual(self.step()['status'],'UNCERTAIN');self.assertEqual(self.sends,[])
        self.b.reconcile.return_value={'attempts':{'old':{'status':'CLOSED'}}}
        self.assertEqual(self.step()['status'],'FLAT')

    def test_readonly_resolves_lost_ack_even_when_trading_disabled(self):
        from trading_app.p2.demo.recovery_inspection import ReadOnlyModule
        self.position(1);self.mode='lost';self.step()
        self.m.account_info.return_value.trade_allowed=False
        self.b.source.module=ReadOnlyModule(self.m)
        report=CloseAllExecutor(self.b,None).reconcile_saved()
        self.assertEqual(report['close_unresolved'],0)
        self.assertEqual(report['close_evidence'][0]['effects'][0]['state'],'PROVEN')
        self.assertEqual(len(self.sends),1)

    def test_readonly_does_not_infer_send_from_flatness_and_rejects_corrupt_state(self):
        self.position(1);self.mode='unknown';self.step();self.positions=[]
        self.assertEqual(self.executor.reconcile_saved()['close_unresolved'],1)
        value=json.loads(self.executor.path.read_text())
        value['commands'][self.job['command_id']]['effects'][0]['state']='INVENTED_DONE'
        self.executor.path.write_text(json.dumps(value))
        with self.assertRaisesRegex(ValueError,'JOURNAL_INVALID'):self.executor.reconcile_saved()
        self.assertEqual(len(self.sends),1)

    def test_duplicate_or_foreign_history_cannot_prove_partial_close(self):
        self.position(1);self.mode='partial';self.step();self.deals.append(self.deals[0])
        with self.assertRaisesRegex(ValueError,'HISTORY_INVALID'):self.executor.reconcile_saved()
        self.assertEqual(len(self.sends),1)

    def test_unknown_send_blocks_only_that_ticket_and_never_claims_flat(self):
        self.position(1);self.mode='unknown';self.step()
        self.position(2);self.mode='ok';self.drain()
        self.assertEqual([r['position'] for r in self.sends],[1,2])
        self.assertEqual(self.step()['status'],'UNCERTAIN')

    def test_partial_close_requires_history_before_remaining_volume(self):
        self.position(1);self.mode='partial';self.step();self.mode='ok'
        self.assertEqual(self.drain()['status'],'FLAT')
        self.assertEqual([r['volume'] for r in self.sends],[.02,.01])

    def test_cancellation_fill_race_closes_resulting_position(self):
        self.pending=[Bag(ticket=9)];self.mode='fill_race';self.step();self.mode='ok'
        self.assertEqual(self.drain()['status'],'FLAT');self.assertEqual(len(self.sends),2)

    def test_scoped_limit_fill_leaves_new_position_and_stop_order(self):
        self.job.update(status='OWNER_CLOSE_SCOPED',target='limits')
        self.pending=[Bag(ticket=9,type=3,time_setup_msc=int(self.now.timestamp()*1000)),Bag(ticket=10,type=4)]
        self.position(5);self.mode='fill_race';self.step()
        result=self.step()
        self.assertEqual((result['status'],result['matched'],result['affected']),('COMPLETE',1,0))
        self.assertEqual([p.ticket for p in self.positions],[5,9])
        self.assertEqual(self.sends,[{'action':8,'order':9}])

    def test_scoped_positions_preserves_pending_and_later_entry(self):
        self.job.update(status='OWNER_CLOSE_SCOPED',target='positions')
        self.pending=[Bag(ticket=7,type=2)];self.position(1);self.position(2)
        self.position(4);self.positions[-1].time_msc+=500
        self.step();self.position(3)
        self.executor=CloseAllExecutor(self.b,self.client)
        self.step();result=self.step()
        self.assertEqual((result['status'],result['matched'],result['affected']),('COMPLETE',2,2))
        self.assertEqual([p.ticket for p in self.positions],[4,3])
        self.assertEqual([p.ticket for p in self.pending],[7])

    def test_scoped_offline_worker_first_seen_after_expiry(self):
        self.job.update(status='OWNER_CLOSE_SCOPED',target='positions')
        self.now+=timedelta(hours=1)
        self.position(1)
        self.assertEqual(self.step()['status'],'EXPIRED')
        self.assertFalse(self.sends)

    def test_missing_history_and_success_retcode_never_prove_flat(self):
        self.position(1);self.step();self.deals=[]
        self.assertEqual(self.step()['status'],'UNCERTAIN');self.assertEqual(len(self.sends),1)

    def test_reject_retry_bounded_and_fresh_grants(self):
        self.position(1);self.mode='reject';self.drain()
        self.assertEqual(len(self.sends),3);self.assertEqual(self.client.close_grant.call_count,3)
        self.assertEqual(self.step()['status'],'BLOCKED')

    def test_failed_grant_never_sends_then_fresh_attempt(self):
        self.position(1);self.client.close_grant.side_effect=ValueError('PRODUCT_GRANT_UNAVAILABLE')
        with self.assertRaises(ValueError):self.step()
        self.assertFalse(self.sends);self.client.close_grant.side_effect=self.grant
        self.assertEqual(self.drain()['status'],'FLAT');self.assertEqual(len(self.sends),1)

    def test_expired_request_does_not_send_but_reconciles_past_send(self):
        self.position(1);self.step();self.now+=timedelta(hours=1)
        self.assertEqual(self.step()['status'],'FLAT')
        self.position(2);self.assertEqual(self.step()['status'],'EXPIRED');self.assertEqual(len(self.sends),1)

    def test_live_wrong_account_missing_journal_and_stale_quote_block(self):
        self.position(1);self.job['account_id']=str(uuid4())
        with self.assertRaisesRegex(ValueError,'WRONG_ACCOUNT'):self.step()
        self.job['account_id']=self.account;self.job['ever_authorized']=True
        with self.assertRaisesRegex(ValueError,'JOURNAL_MISSING'):self.step()
        self.job['ever_authorized']=False;original=self.m.account_info.return_value.trade_mode
        self.m.account_info.return_value.trade_mode=0 if original==2 else 2
        with self.assertRaisesRegex(ValueError,'DEMO_CONNECTION'):self.step()
        self.m.account_info.return_value.trade_mode=original
        self.m.symbol_info_tick.side_effect=lambda s:Bag(time_msc=0,bid=1,ask=2)
        with self.assertRaisesRegex(ValueError,'STALE_QUOTE'):self.step()
        self.assertFalse(self.sends)

    def test_crash_after_intent_never_resends(self):
        self.position(1);self.mode='unknown';self.step()
        value=json.loads(self.executor.path.read_text());value['commands'][self.job['command_id']]['effects'][0]['state']='INTENT'
        self.executor.path.write_text(json.dumps(value));self.mode='ok';self.drain()
        self.assertEqual(len(self.sends),1)

    def test_icmarkets_clock_convention_is_preserved(self):
        from trading_app.mt5_gateway.real import icmarkets_us_dst_history_offset
        self.position(1);self.b.source.source_clock='icmarkets-server'
        offset=icmarkets_us_dst_history_offset(self.now)
        self.m.symbol_info_tick.side_effect=lambda s:Bag(time_msc=int((self.now+offset).timestamp()*1000),bid=4100,ask=4100.2)
        self.assertEqual(self.drain()['status'],'FLAT')

    def test_expired_grant_between_read_and_send_never_sends(self):
        self.position(1)
        self.snapshot_count=0
        def identity():
            self.snapshot_count+=1
            if self.snapshot_count==5:self.now+=timedelta(seconds=4)
        self.b._verify_identity.side_effect=identity
        self.step();self.assertFalse(self.sends)


class ControllerCloseIntegrationTests(TestCase):
    def test_real_account_session_open_both_allocations_then_owner_close(self):
        import test_p2_account_messages as fixtures
        from trading_app.p2.demo.account_runtime import AccountRuntime
        f=fixtures.AccountMessageTests();f.setUp();self.addCleanup(f.doCleanups)
        f.send('OPEN GOLD BUY',1)
        self.assertEqual(len(f.f.n.positions),2)
        session=f.session;broker=session.controller.broker;client=f.client;client.epoch=3
        job=dict(status='OWNER_CLOSE_ALL',account_id=session.binding.account_id,command_id=str(uuid4()),
            expires_at=(broker.clock()+timedelta(minutes=5)).isoformat(),ever_authorized=False)
        client.close_claim.return_value=job
        client.lease.side_effect=lambda *args:dict(status='RUNTIME_LEASE_GRANTED',account_id=session.binding.account_id,
            epoch=3,expires_at=(broker.clock()+timedelta(seconds=30)).isoformat())
        def grant(binding,key,digest,command,effect,hashed,request):
            return dict(account_id=binding.account_id,account_key=key,settings_digest=digest,
                command_id=command,effect_id=effect,request_digest=hashed,expires_at=(broker.clock()+timedelta(seconds=3)).isoformat())
        client.close_grant.side_effect=grant
        client.claim.reset_mock()
        runtime=AccountRuntime(session,client,sleep=lambda _:None)
        runtime.run(max_steps=4)
        self.assertEqual(len(f.f.n.positions),0)
        self.assertEqual(client.close_ack.call_args.args[2]['status'],'FLAT')
        client.claim.assert_not_called()
        self.assertEqual(len(f.f.calls),2)
