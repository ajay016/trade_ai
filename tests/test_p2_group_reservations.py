from copy import deepcopy
from datetime import datetime, UTC, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from trading_app.p2.demo.group_reservations import GroupReservations


class GroupTests(TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/'groups.json'
        self.now=datetime(2026,10,3,tzinfo=UTC)
        self.store=self.open()
        self.snap=dict(account_key='account',demo=True,complete=True,unowned_exposure=False,
            sequence=1,at=self.now.isoformat(),equity='100',free_margin='100',floating_by_group={'a':'-5'})

    def open(self,**kw):
        return GroupReservations(self.path,account_key='account',settings_digest='settings',
                                 risk_limit='50',margin_limit='20',**(dict(max_groups=2)|kw))

    def legs(self,key):
        return [dict(client_key=key+str(n),allocation=n,request_digest=key+str(n),risk='10',margin='2') for n in (1,2)]

    def reserve(self,key='a',role='ORIGINAL',side='BUY',parent=None,**kw):
        return self.store.reserve(key,role=role,parent=parent,side=side,legs=self.legs(key),
                                  snapshot=self.snap,now=self.now,**kw)

    def evidence(self,key='a',status='OPEN',**kw):
        return {key+str(n):dict(request_digest=key+str(n),state=status,verified=True,risk='10',margin='2',**kw) for n in (1,2)}

    def reconcile(self,evidence):
        self.snap['sequence']+=1
        return self.store.reconcile(evidence,snapshot=self.snap,now=self.now)

    def test_restart_duplicate_does_not_reserve_twice(self):
        self.reserve();self.store=self.open()
        self.assertEqual(self.reserve()['status'],'EXISTING')
        self.assertEqual(self.store.exposure(self.store.read())['risk'],20)

    def test_changed_retry_and_binding_rejected(self):
        self.reserve()
        with self.assertRaisesRegex(ValueError,'ID_REUSED'):self.reserve(side='SELL')
        with self.assertRaisesRegex(ValueError,'BINDING_CHANGED'):self.open(max_groups=1).read()

    def test_partial_fill_and_missing_ack_keep_both_reservations(self):
        self.reserve();e=self.evidence();e.pop('a2')
        r=self.reconcile(e)
        self.assertEqual((r['status'],r['risk']),('BLOCKED','20'))
        self.store=self.open()
        with self.assertRaisesRegex(ValueError,'UNRESOLVED_FILL'):self.reserve('b','HEDGE','SELL','a')

    def test_unverified_close_does_not_release(self):
        self.reserve();e=self.evidence(status='CLOSED')
        for v in e.values():v['verified']=False
        self.assertEqual(self.reconcile(e)['risk'],'20')

    def test_rejected_second_leg_only_releases_that_leg(self):
        self.reserve();e=self.evidence();e['a2']['state']='REJECTED'
        self.assertEqual(self.reconcile(e)['risk'],'10')

    def test_hedge_keeps_gross_reserve(self):
        self.reserve();self.reconcile(self.evidence());self.reserve('b','HEDGE','SELL','a')
        self.assertEqual(self.store.exposure(self.store.read())['risk'],40)
        with self.assertRaisesRegex(ValueError,'COUNT_LIMIT'):self.reserve('c','HEDGE','SELL','a')

    def test_addon_only_while_winning_same_direction(self):
        self.reserve();self.reconcile(self.evidence())
        with self.assertRaisesRegex(ValueError,'DIRECTION_OR_PNL'):self.reserve('b','ADDON','BUY','a')
        self.snap['sequence']+=1;self.snap['floating_by_group']['a']='5'
        self.reserve('b','ADDON','BUY','a')

    def test_one_extra_until_episode_fully_flat(self):
        self.reserve();self.reconcile(self.evidence());self.reserve('b','HEDGE','SELL','a')
        self.reconcile(self.evidence()|self.evidence('b','CLOSED'))
        with self.assertRaisesRegex(ValueError,'EXTRA_NOT_ELIGIBLE'):self.reserve('c','HEDGE','SELL','a')
        self.reconcile(self.evidence(status='CLOSED')|self.evidence('b','CLOSED'))
        self.reserve('c')
        self.assertEqual(self.store.read()['episode'],2)

    def test_pending_parent_not_eligible_for_hedge(self):
        self.reserve();self.reconcile(self.evidence(status='PENDING'))
        with self.assertRaisesRegex(ValueError,'EXTRA_NOT_ELIGIBLE'):self.reserve('b','HEDGE','SELL','a')

    def test_pending_replacement_preview_never_releases_persisted_exposure(self):
        self.reserve();self.reconcile(self.evidence(status='PENDING'))
        before=self.path.read_bytes()
        self.reserve('b',persist=False,replacing_pending='a')
        self.assertEqual(self.path.read_bytes(),before)
        self.assertEqual(self.store.exposure(self.store.read())['risk'],20)
        with self.assertRaisesRegex(ValueError,'REPLACEMENT_RESERVATION_INVALID'):
            self.reserve('b',replacing_pending='a')
        self.assertEqual(self.path.read_bytes(),before)

    def test_pending_replacement_preview_cannot_discard_open_or_unknown_risk(self):
        self.reserve();self.reconcile(self.evidence())
        with self.assertRaisesRegex(ValueError,'REPLACEMENT_RESERVATION_INVALID'):
            self.reserve('b',persist=False,replacing_pending='a')

    def test_sl_amendment_never_recycles_budget(self):
        self.reserve();e=self.evidence()
        for v in e.values():v['risk']='0'
        self.assertEqual(self.reconcile(e)['risk'],'20')

    def test_adverse_fill_records_breach_and_blocks_extra(self):
        self.reserve();e=self.evidence()
        for v in e.values():v['risk']='30'
        self.assertEqual(self.reconcile(e)['status'],'BLOCKED')
        with self.assertRaisesRegex(ValueError,'GROSS_RISK_LIMIT'):self.reserve('b','HEDGE','SELL','a')

    def test_insufficient_equity_or_margin_rejected(self):
        self.snap['equity']='19'
        with self.assertRaisesRegex(ValueError,'GROSS_RISK_LIMIT'):self.reserve()
        self.snap['equity']='100';self.snap['free_margin']='3'
        with self.assertRaisesRegex(ValueError,'MARGIN_LIMIT'):self.reserve()
        self.assertFalse(self.path.exists())

    def test_old_or_changed_or_foreign_snapshot_rejected(self):
        self.reserve();bad=deepcopy(self.snap);bad['sequence']=0
        with self.assertRaisesRegex(ValueError,'OLD_SNAPSHOT'):self.store.reconcile({},snapshot=bad,now=self.now)
        bad=deepcopy(self.snap);bad['equity']='99'
        with self.assertRaisesRegex(ValueError,'SNAPSHOT_CHANGED'):self.store.reconcile({},snapshot=bad,now=self.now)
        self.snap['account_key']='foreign'
        with self.assertRaisesRegex(ValueError,'ACCOUNT_OR_EXPOSURE'):self.reconcile({})

    def test_stale_future_and_unowned_snapshot_rejected(self):
        for change in (dict(at=(self.now-timedelta(seconds=6)).isoformat()),
                       dict(at=(self.now+timedelta(seconds=1)).isoformat()),dict(unowned_exposure=True)):
            with self.subTest(change=change):
                old=deepcopy(self.snap);self.snap.update(change)
                with self.assertRaises(ValueError):self.reserve()
                self.snap=old

    def test_terminal_conflict_and_foreign_evidence_fail_atomically(self):
        self.reserve();self.reconcile(self.evidence(status='CLOSED'));before=self.path.read_bytes()
        with self.assertRaisesRegex(ValueError,'TERMINAL_CONFLICT'):self.reconcile(self.evidence())
        self.assertEqual(self.path.read_bytes(),before)
        with self.assertRaisesRegex(ValueError,'UNOWNED_EVIDENCE'):self.reconcile(self.evidence('foreign'))

    def test_write_failure_does_not_return_reservation(self):
        with patch('trading_app.p2.demo.group_reservations.atomic_json',side_effect=OSError('injected')):
            with self.assertRaises(OSError):self.reserve()
        self.assertFalse(self.path.exists())

    def test_single_group_default_disallows_extra(self):
        self.store=self.open(max_groups=1);self.reserve();self.reconcile(self.evidence())
        with self.assertRaisesRegex(ValueError,'COUNT_LIMIT'):self.reserve('b','HEDGE','SELL','a')

    def test_open_allocation_cannot_be_released_as_rejected_order(self):
        self.reserve();self.reconcile(self.evidence())
        with self.assertRaisesRegex(ValueError,'LIFECYCLE_CONFLICT'):self.reconcile(self.evidence(status='REJECTED'))
        self.assertEqual(self.store.exposure(self.store.read())['risk'],20)

    def test_unknown_after_open_still_remembers_fill(self):
        self.reserve();self.reconcile(self.evidence());self.reconcile({})
        with self.assertRaisesRegex(ValueError,'LIFECYCLE_CONFLICT'):self.reconcile(self.evidence(status='CANCELLED'))


class NativeManagementGroupTests(TestCase):
    def test_tp1_close_runner_stop_restart_then_tp2_close(self):
        import test_p2_management_execution as fixtures
        from trading_app.p2.demo.engine import confirmed
        from trading_app.p2.shadow.inputs import fingerprint
        f=fixtures.ManagementExecutionTests();f.setUp();self.addCleanup(f.doCleanups)
        with TemporaryDirectory() as temp:
            path=Path(temp)/'groups.json';b=f.b;c=f.c
            def store():return GroupReservations(path,account_key=b.account_key(),settings_digest=c.settings.digest,
                                                 risk_limit='50',margin_limit='20')
            seq=0
            def snapshot():
                nonlocal seq
                seq+=1
                return dict(account_key=b.account_key(),demo=True,complete=True,unowned_exposure=False,
                            sequence=seq,at=c.clock().isoformat(),equity='100',free_margin='100',floating_by_group={})
            legs=[dict(client_key=r['client_key'],allocation=n,request_digest=fingerprint(r),risk='10',margin='2')
                  for n,r in f.requests.items()]
            tracker=store();tracker.reserve('original',role='ORIGINAL',parent=None,side='BUY',legs=legs,snapshot=snapshot(),now=c.clock())
            def reconcile():
                evidence={}
                for r in f.requests.values():
                    e=b.evidence(r);closed=e.get('status')=='CLOSED' and e.get('history_verified')
                    evidence[r['client_key']]=dict(request_digest=fingerprint(r),state='CLOSED' if closed else 'OPEN' if confirmed(r,e) else 'UNKNOWN',
                                                   verified=bool(closed or confirmed(r,e)),risk='0',margin='2')
                return tracker.reconcile(evidence,snapshot=snapshot(),now=c.clock())
            self.assertEqual(reconcile()['risk'],'20')
            f.update('Close TP1 here\nMove SL to entry')
            self.assertEqual(len(f.calls),2)  # Native fake close + runner SL amend.
            self.assertEqual(reconcile()['risk'],'10')
            tracker=store();self.assertEqual(reconcile()['risk'],'10')
            f.behavior='lost'  # Fake broker closes, but acknowledgement is lost.
            f.update('Close TP2 here',mid=4)
            from trading_app.p2.demo.management_execution import refresh
            refresh(b)  # Read-only history confirmation, never resend the close.
            self.assertEqual(reconcile()['risk'],'0')
            self.assertEqual(len(f.calls),3)
