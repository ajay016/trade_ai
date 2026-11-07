from datetime import timedelta
import hashlib
import json
import uuid
from unittest import TestCase
from unittest.mock import Mock,patch
import test_p2_account_controller as fixtures
from trading_app.p2.demo.account_session import AccountSession
from trading_app.p2.demo.account_messages import process_once,MessageClient
from trading_app.p2.signals.synthetic import CHAT,PROVIDER


class AccountMessageTests(TestCase):
    def setUp(self):
        self.f=fixtures.AccountControllerTests();self.f.environment=getattr(self,'environment','demo')
        self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.session=AccountSession(self.f.f.binding,self.f.f.root,lambda folder:self.f.make())
        self.session.__enter__();self.addCleanup(self.session.__exit__,None,None,None)
        self.client=Mock();self.client.acknowledge.return_value={'status':'PROCESSING_ACKNOWLEDGED'}

    def job(self,text,mid,reply=None,capture='LIVE_CAPTURE'):
        self.f.clock.sleep(.1);now=self.f.clock.now();self.f.m.raw.time_msc=int(now.timestamp()*1000)
        payload=dict(event_key=str(uuid.uuid4()),message_id=mid,kind='new',text=text,reply_to=reply,
            reply_to_chat_id=None,published_at=now.isoformat(),observed_at=now.isoformat(),
            edited_at=None,capture_mode=capture)
        return dict(status='CLAIMED',account_id=self.session.binding.account_id,delivery=mid,token=str(uuid.uuid4()),
            sequence=mid,chat_id=CHAT,provider=PROVIDER,payload=payload,
            digest=hashlib.sha256(json.dumps(payload,sort_keys=True,ensure_ascii=False).encode()).hexdigest(),
            server_received_at=now.isoformat(),lease_until=(now+timedelta(seconds=30)).isoformat())

    def send(self,text,mid,reply=None):
        job=self.job(text,mid,reply);self.client.claim.return_value=job
        return process_once(self.session,self.client)

    def test_full_transport_contract_to_controller_and_owned_fills(self):
        self.send('OPEN GOLD BUYS',1)
        self.assertEqual(len(self.f.n.positions),2)
        report=self.client.acknowledge.call_args.args[1]['decision']
        self.assertEqual([x['allocation'] for x in report['legs']],[1,2])
        self.assertTrue(all(leg['order'] and leg['state']=='FILLED' and leg['attempted_at'] for leg in report['legs']))
        self.assertEqual(report['outcome'],'PROVISIONAL_OPEN_PAIR')
        self.send('OPEN EXTRA GOLD BUYS',2,1)
        self.assertEqual(len(self.f.n.positions),4)
        self.send('NEW TRADE IDEA\nBUY GOLD @ 2999\nTP1: 3010\nTP2: 3020\nSL: 2998\n'
                  'Trade accordingly and only trade with money you can afford to LOSE',3,2)
        self.assertEqual(len(self.f.calls),2)
        self.f.m.raw.bid=3007;self.f.m.raw.ask=3007.2
        self.send('Close TP1 here and move SL to entry',4,3)
        self.assertEqual(len(self.f.n.positions),3)
        result=self.send('Close TP2 here',5,3)
        self.assertEqual(len(self.f.n.positions),2)
        self.assertFalse(result['broker_fill_claimed'])

    def test_lost_processing_ack_reclaims_receipt_without_resending_order(self):
        job=self.job('OPEN GOLD BUYS',1);self.client.claim.return_value=job
        self.client.acknowledge.side_effect=TimeoutError('synthetic lost ack')
        with self.assertRaises(TimeoutError):process_once(self.session,self.client)
        self.assertEqual(len(self.f.n.sends),2)
        self.client.acknowledge.side_effect=None
        self.client.claim.return_value=dict(job,token=str(uuid.uuid4()))
        process_once(self.session,self.client)
        self.assertEqual(len(self.f.n.sends),2)

    def test_wrong_account_provider_digest_and_expired_claim_never_execute(self):
        job=self.job('OPEN GOLD BUY',1)
        for change in ({'account_id':str(uuid.uuid4())},{'provider':'other'},
                       {'digest':'0'*64},{'lease_until':self.f.clock.now().isoformat()}):
            self.client.claim.return_value={**job,**change}
            with self.assertRaisesRegex(ValueError,'RECEIPT_INVALID'):process_once(self.session,self.client)
        self.assertFalse(self.f.n.sends);self.client.acknowledge.assert_not_called()

    def test_new_customer_joins_after_fills_and_peer_rejection_is_isolated(self):
        def new_account():
            account=AccountMessageTests()
            account.setUp()
            self.addCleanup(account.doCleanups)
            return account

        def fanout(text,mid,reply=None):
            event=self.job(text,mid,reply)
            for account in active:
                if account is self:
                    job=event
                else:
                    elapsed=(self.f.clock.now()-account.f.clock.now()).total_seconds()
                    if elapsed>0:account.f.clock.sleep(elapsed)
                    account.f.m.raw.time_msc=int(account.f.clock.now().timestamp()*1000)
                    job={**event,'account_id':account.session.binding.account_id,'token':str(uuid.uuid4())}
                account.client.claim.return_value=job
                process_once(account.session,account.client)

        second=new_account()
        active=[self,second]
        fanout('OPEN GOLD BUYS',1)
        self.assertEqual([len(a.f.n.positions) for a in active],[2,2])
        second.f.management_behavior='reject'
        fanout('NEW TRADE IDEA\nBUY GOLD @ 2999\nTP1: 3010\nTP2: 3020\nSL: 2998\n'
               'Trade accordingly and only trade with money you can afford to LOSE',2,1)
        self.assertEqual([p.sl for p in self.f.n.positions],[2998,2998])
        self.assertNotEqual([p.sl for p in second.f.n.positions],[2998,2998])
        second.f.management_behavior=None
        third=new_account()
        active.append(third)
        fanout('OPEN NEW GOLD SELLS',3)
        self.assertEqual(len(self.f.n.positions),4)
        self.assertEqual(len(third.f.n.positions),2)
        self.assertEqual(len(third.session.controller.journal.rows),1)
        self.assertEqual(len({a.session.binding.account_id for a in active}),3)
        fanout('Close TP2 here',4,3)
        # The first publication preceded the simulated fills on the two slower accounts.
        self.assertEqual([len(a.f.n.positions) for a in active],[3,4,2])
        for account in (second,third):
            self.assertEqual(account.client.acknowledge.call_args.args[1]['decision']['management'],
                             ['POSITION_OPENED_AFTER_INSTRUCTION'])
        latest=max(a.f.clock.now() for a in active)
        self.f.clock.sleep((latest-self.f.clock.now()).total_seconds()+2)
        fanout('Close TP2 here',5,3)
        self.assertEqual([len(a.f.n.positions) for a in active],[3,3,1],
                         [a.client.acknowledge.call_args.args[1]['decision'] for a in active])

    def test_delayed_and_backfill_receipts_keep_original_timestamps(self):
        job=self.job('OPEN GOLD BUY',1);self.f.clock.sleep(15)
        self.f.m.raw.time_msc=int(self.f.clock.now().timestamp()*1000)
        self.client.claim.return_value=job;process_once(self.session,self.client)
        self.assertFalse(self.f.n.sends)
        self.client.claim.return_value=self.job('OPEN GOLD BUY',2,capture='HISTORICAL_BACKFILL')
        process_once(self.session,self.client)
        self.assertFalse(self.f.n.sends)

    def test_claim_uses_exact_signed_account_endpoint_and_no_auto_retry(self):
        client=MessageClient('https://worker.example.test',str(uuid.uuid4()),'a'*64,3)
        response=Mock(status=200);response.read.return_value=b'{"status":"EMPTY"}'
        connection=Mock();connection.getresponse.return_value=response
        with patch('trading_app.p2.demo.account_authorization_client.http.client.HTTPSConnection',return_value=connection):
            self.assertEqual(client.claim(self.session.binding.account_id)['status'],'EMPTY')
            target=f'/v1/accounts/{self.session.binding.account_id}/message-claim/'
            self.assertEqual(connection.request.call_args.args,('POST',target))
            body=json.loads(connection.request.call_args.kwargs['body']);self.assertEqual(body,{'epoch':3})
            self.assertEqual(response.read.call_args.args,(131073,))
            connection.reset_mock();connection.request.side_effect=TimeoutError('private transport detail')
            with self.assertRaisesRegex(ValueError,'PRODUCT_GRANT_UNAVAILABLE'):client.claim(self.session.binding.account_id)
            self.assertEqual(connection.request.call_count,1)
