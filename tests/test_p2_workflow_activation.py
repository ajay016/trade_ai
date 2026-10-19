"""Policy migration preserves original journals and never sends or clears halt."""
from unittest import TestCase
from unittest.mock import patch
from copy import deepcopy
import json
from tempfile import TemporaryDirectory
from pathlib import Path

import test_p2_recovery_inspection as fixtures
from trading_app.p2.demo.workflow_activation import prepare,adopt
from trading_app.p2.demo.concurrency import configure
from trading_app.p2.demo.native_groups import NativeGroups
from trading_app.p2.demo.recovery_inspection import inventory


class ActivationTests(TestCase):
    def setUp(self):
        self.f=fixtures.InspectionTests();self.f.setUp();self.addCleanup(self.f.doCleanups)
        self.b=self.f.b;self.root=self.f.root;self.settings=self.f.f.settings
        self.f.f.f.close(0,1);self.f.f.f.close(0,1)
        self.addCleanup(patch.stopall)
        patch('trading_app.services.p2_demo_run.paths',return_value=self.f.paths).start()
        patch('trading_app.services.p2_demo_run.management_approved',return_value=True).start()
        patch('trading_app.p2.demo.workflow_activation.acceptance_ready',return_value=None).start()
        self.before=inventory(self.root);self.sends=len(self.f.f.f.sends)

    def proposal(self):
        return prepare(self.f.f.f.source,self.settings,self.root,self.root/'scratch',2,self.f.f.f.clock.now)

    def activate(self,digest):
        return adopt(self.f.f.f.source,self.settings,self.root,self.root/'scratch',2,digest,self.f.f.f.clock.now)

    def unchanged(self):
        for name,content in self.before.items():self.assertEqual((self.root/name).read_bytes(),content,name)
        self.assertEqual(len(self.f.f.f.sends),self.sends)
        self.assertTrue(self.b.engine_path.with_suffix('.stop').exists())

    def test_prepare_does_not_change_original_state(self):
        p=self.proposal();self.assertEqual(p['status'],'P2_WORKFLOW_PROPOSAL_READY');self.unchanged()

    def test_adoption_preserves_originals_and_selects_settled_generation(self):
        p=self.proposal();r=self.activate(p['proposal_digest'])
        self.assertEqual(r['status'],'P2_WORKFLOW_ADOPTED');self.unchanged()
        configure(self.b,self.root/'concurrency_approval.json',self.f.f.secret)
        store=NativeGroups(self.b).store();state=store.read()
        self.assertEqual(state['binding']['max_groups'],2)
        self.assertEqual(len(state['groups']),1)
        self.assertTrue(all(l['state']=='CLOSED' for g in state['groups'].values() for l in g['legs'].values()))

    def test_wrong_digest_cannot_change_policy(self):
        with self.assertRaisesRegex(ValueError,'NOT_APPROVED'):self.activate('wrong')
        self.assertFalse((self.root/'concurrency_approval.json').exists());self.unchanged()

    def test_repeat_adoption_does_not_overwrite_generation(self):
        p=self.proposal();self.activate(p['proposal_digest'])
        before=inventory(self.root)
        self.assertEqual(self.activate(p['proposal_digest'])['status'],'P2_WORKFLOW_ALREADY_ADOPTED')
        self.assertEqual(before,inventory(self.root))

    def test_crash_before_policy_publishing_leaves_old_runtime_selected(self):
        from trading_app.p2.storage.journal import atomic_json
        p=self.proposal()
        def fail(path,value):
            if path.name=='concurrency_approval.json':raise OSError('invented publication failure')
            return atomic_json(path,value)
        with patch('trading_app.p2.demo.workflow_activation.atomic_json',side_effect=fail):
            with self.assertRaises(OSError):self.activate(p['proposal_digest'])
        self.assertFalse((self.root/'concurrency_approval.json').exists());self.unchanged()
        self.assertEqual(self.activate(p['proposal_digest'])['status'],'P2_WORKFLOW_ADOPTED')

    def test_open_account_cannot_adopt(self):
        p=self.proposal()
        with patch.object(self.f.f.f.m,'positions_get',return_value=[object()]):
            result=self.activate(p['proposal_digest'])
        self.assertEqual(result['status'],'P2_WORKFLOW_PREPARATION_BLOCKED');self.unchanged()

    def test_policy_change_requires_new_review(self):
        p=self.proposal();self.activate(p['proposal_digest'])
        from trading_app.p2.shadow.inputs import fingerprint
        changed=dict(p['proposal'],max_groups=3)
        with self.assertRaisesRegex(ValueError,'ALREADY_DIFFERENT'):
            adopt(self.f.f.f.source,self.settings,self.root,self.root/'scratch',3,fingerprint(changed),self.f.f.f.clock.now)

    def test_failed_acceptance_cannot_publish_policy(self):
        p=self.proposal()
        with patch('trading_app.p2.demo.workflow_activation.acceptance_ready',side_effect=ValueError('P2_WORKFLOW_ACCEPTANCE_REQUIRED')):
            with self.assertRaisesRegex(ValueError,'ACCEPTANCE_REQUIRED'):self.activate(p['proposal_digest'])
        self.assertFalse((self.root/'concurrency_approval.json').exists());self.unchanged()


class AcceptanceGateTests(TestCase):
    def test_complete_matching_evidence_passes_and_changed_evidence_fails(self):
        from trading_app.p2.demo.workflow_activation import acceptance_ready
        from trading_app.p2.demo.acceptance_matrix import CASES
        from trading_app.p2.storage.journal import atomic_json
        with TemporaryDirectory() as directory:
            root=Path(directory)
            base=dict(source_digest='invented',cases=[dict(c,outcome='PASS') for c in CASES])
            week=dict(source_digest='invented',status='WEEK_SEQUENCE_CHECK_PASSED',halted_rows=0,reviewed=2,reviewed_passed=2)
            matrix_path=root/'data/p2/reports/workflow_acceptance/report.json'
            week_path=root/'data/p2/reports/workflow_week_acceptance/report.json'
            atomic_json(matrix_path,base);atomic_json(week_path,week)
            with patch('trading_app.services.p2_workflow_acceptance.source_digest',return_value='invented'):
                acceptance_ready(root)
                for changed in (dict(week,source_digest='old'),dict(week,halted_rows=1),dict(week,reviewed_passed=1)):
                    atomic_json(week_path,changed)
                    with self.assertRaisesRegex(ValueError,'ACCEPTANCE_REQUIRED'):acceptance_ready(root)
                atomic_json(week_path,week);atomic_json(matrix_path,dict(base,cases=base['cases'][:-1]))
                with self.assertRaisesRegex(ValueError,'ACCEPTANCE_REQUIRED'):acceptance_ready(root)
                matrix_path.unlink()
                with self.assertRaisesRegex(ValueError,'ACCEPTANCE_REQUIRED'):acceptance_ready(root)
                matrix_path.write_text('invalid json')
                with self.assertRaisesRegex(ValueError,'ACCEPTANCE_REQUIRED'):acceptance_ready(root)
