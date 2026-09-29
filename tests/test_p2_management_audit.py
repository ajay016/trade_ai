"""Synthetic management timelines; real submission APIs are never connected."""
from copy import deepcopy
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
import json

import test_p2_management_execution as fixtures
from trading_app.p2.demo.management_audit import summarize
from trading_app.p2.demo.management_execution import read
from trading_app.p2.storage.journal import atomic_json
from trading_app.services.p2_management_audit import build,render
from trading_app.services.p2_demo_run import paths


class AuditTests(TestCase):
    def setUp(self):
        self.f=fixtures.ManagementExecutionTests();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.c=self.f.c;self.b=self.f.b;self.now=self.f.f.f.clock.now

    def report(self,**overrides):
        args=dict(rows=self.c.journal.rows,native=self.b.read(),engine=self.c.engine.read(),
                  management=read(self.b),controller={},now=self.now(),retention_days=10,policy_active=True)
        args.update(overrides);return summarize(**args)

    def early_close(self):
        self.f.update('Close TP1 here');self.c.reconcile()

    def test_no_actions_cannot_be_operational_pass(self):
        report=self.report(management={},policy_active=False)
        self.assertEqual(report['status'],'OBSERVATIONS_INCOMPLETE')
        self.assertIn('MANAGEMENT_POLICY_NOT_ADOPTED',report['missing_evidence'])
        self.assertEqual(report['counts']['visible_actions'],0)

    def test_close_and_automatic_entry_stop_join_correct_allocation(self):
        self.early_close();r=self.report()
        self.assertEqual(r['counts']['visible_actions'],2)
        self.assertEqual(r['counts']['corroborated_actions'],2)
        self.assertEqual([x['allocation'] for x in r['actions']],[1,2])
        self.assertEqual(r['actions'][1]['trigger'],'ACTUAL_TP1_TRANSITION')
        self.assertEqual(r['lifecycles'][0]['status'],'RUNNER_ENTRY_STOP_VERIFIED')
        self.assertIsNotNone(r['actions'][0]['broker_close_at'])

    def test_compound_operations_map_to_same_instruction(self):
        self.f.update('Close TP1 here\nMove SL to entry');self.c.reconcile()
        r=self.report();instruction=r['instructions'][0]
        self.assertEqual(len(instruction['action_ids']),2)
        self.assertTrue(all(x['instruction_revision']==instruction['revision'] for x in r['actions'][:2]))

    def test_later_runner_close_retains_confirmed_entry_stop_evidence(self):
        self.early_close();self.f.f.f.close(0,10);self.c.reconcile()
        r=self.report()
        self.assertTrue(r['lifecycles'][0]['entry_stop_action_confirmed'])
        self.assertEqual(r['status'],'READY_FOR_MANUAL_LIFECYCLE_REVIEW')
        self.assertNotIn('ACTUAL_ENTRY_STOP_OBSERVATION_REQUIRED',r['missing_evidence'])

    def test_wrong_account_rejected(self):
        state=read(self.b);state['account_key']='other'
        with self.assertRaisesRegex(ValueError,'BINDING_MISMATCH'):self.report(management=state)

    def test_wrong_position_cannot_corroborate_an_action(self):
        self.early_close();native=self.b.read()
        for a in native['attempts'].values():a['evidence']['position_id']=999999
        r=self.report(native=native)
        self.assertEqual(r['counts']['corroborated_actions'],0)
        self.assertIn('ACTION_EVIDENCE_POSITION_MISMATCH',r['issues'])

    def test_removed_source_withholds_detail_but_not_unresolved_risk(self):
        self.early_close();state=read(self.b)
        next(iter(state['actions'].values()))['status']='ATTEMPTED'
        r=self.report(rows={},management=state)
        self.assertFalse(r['actions']);self.assertFalse(r['instructions']);self.assertFalse(r['lifecycles'])
        self.assertEqual(r['counts']['withheld_actions'],2)
        self.assertIn('UNRESOLVED_MANAGEMENT_ATTEMPT',r['issues'])

    def test_retention_and_phase_filter_old_instructions(self):
        self.early_close()
        self.assertFalse(self.report(now=self.now()+timedelta(days=11))['instructions'])
        self.assertFalse(self.report(phase_start=(self.now()+timedelta(seconds=1)).isoformat())['actions'])

    def test_unconfirmed_journal_is_not_a_success_despite_closed_snapshot(self):
        self.early_close();state=read(self.b)
        next(iter(state['actions'].values()))['status']='ATTEMPTED'
        r=self.report(management=state)
        self.assertEqual(r['status'],'REVIEW_ISSUES')
        self.assertEqual(r['counts']['journal_confirmed'],1)

    def test_out_of_order_confirmation_is_flagged(self):
        self.early_close();state=read(self.b)
        next(iter(state['actions'].values()))['confirmed_at']=(self.now()-timedelta(days=1)).isoformat()
        self.assertIn('ACTION_CONFIRMATION_BEFORE_INTENT',self.report(management=state)['issues'])

    def test_later_amendment_does_not_turn_earlier_confirmation_into_failure(self):
        self.early_close();self.f.direct(dict(action='AMEND_TP',price='3030'),key='unlinked-test')
        self.c.reconcile();r=self.report()
        self.assertFalse(r['issues'])
        self.assertEqual(r['counts']['journal_confirmed'],2)
        self.assertFalse(r['actions'][1]['corroborated_in_saved_broker_snapshot'])

    def test_render_escapes_fields_and_does_not_publish_bodies_or_account(self):
        self.early_close();r=self.report()
        r['instructions'][0]['provider']='<script>bad</script>'
        page=render(r)
        self.assertIn('&lt;script&gt;',page);self.assertNotIn('<script>',page)
        self.assertNotIn(self.b.account_key(),page)
        self.assertNotIn('Close TP1 here',page)

    def test_build_repeatable_read_only_and_privacy_invalidation(self):
        self.early_close()
        with TemporaryDirectory() as tmp:
            root=Path(tmp);(root/'.env').write_text('P2_RETENTION_DAYS=10\n')
            p=paths(root);journal=root/'data/p2/raw/journal.jsonl';journal.parent.mkdir(parents=True)
            journal.write_text(json.dumps({'rows':list(self.c.journal.rows.values())})+'\n')
            atomic_json(p['ledger'],self.b.read());atomic_json(p['engine'],self.c.engine.read())
            atomic_json(p['ledger'].with_suffix('.management.json'),read(self.b))
            before={v:v.read_bytes() for v in (journal,p['ledger'],p['engine'])}
            r,target=build(root,now=self.now());self.assertEqual(r['counts']['visible_actions'],2)
            self.assertEqual(build(root,now=self.now())[0],r)
            self.assertTrue(all(v.read_bytes()==content for v,content in before.items()))
            from trading_app.p2.storage.live_report_cache import invalidate
            invalidate(journal);self.assertFalse(target.exists())
            self.assertTrue(p['ledger'].exists())
