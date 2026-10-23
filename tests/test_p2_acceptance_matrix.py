from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from trading_app.p2.demo.acceptance_matrix import CASES, summarize, render
from trading_app.services.p2_workflow_acceptance import run, source_digest, OfflineOnly, deny_network


class MatrixTests(TestCase):
    def rows(self):return [dict(c,outcome='PASS',details=[]) for c in CASES]

    def test_fixed_matrix_unique_and_success_not_operational_approval(self):
        self.assertEqual(len(CASES),len({c['test'] for c in CASES}))
        r=summarize(self.rows())
        self.assertEqual(r['status'],'OFFLINE_ACCEPTANCE_PASSED')
        self.assertEqual(r['operational_acceptance'],'PENDING')
        self.assertFalse(r['execution_eligible'])

    def test_missing_duplicate_failed_skipped_or_changed_rows_cannot_pass(self):
        for change in ('missing','duplicate','failed','skipped','kind'):
            with self.subTest(change=change):
                rows=self.rows()
                if change=='missing':rows.pop()
                elif change=='duplicate':rows[-1]=deepcopy(rows[0])
                elif change=='kind':rows[-1]['kind']='UNSUPPORTED'
                else:rows[-1]['outcome']=change.upper()
                self.assertEqual(summarize(rows)['status'],'OFFLINE_ACCEPTANCE_FAILED')

    def test_unsupported_guard_is_not_displayed_as_implemented(self):
        r=summarize(self.rows())|dict(cases=self.rows())
        html=render(r)
        self.assertEqual(html.count('UNSUPPORTED — guard verified'),sum(c['kind']=='UNSUPPORTED' for c in CASES))
        self.assertIn('Operational acceptance: PENDING',html)

    def test_limits_and_sequence_trace_are_explicit_and_escaped(self):
        rows=self.rows();rows[0]['steps']=[dict(step='<script>step</script>',passed=True)]
        r=summarize(rows)|dict(cases=rows)
        self.assertIn('AROUND_ENTRY',{x['code'] for x in r['limitations']})
        self.assertIn('Sequence steps',render(r));self.assertNotIn('<script>',render(r))
        self.assertEqual(r['version'],'workflow-acceptance-13')

    def test_report_escapes_text(self):
        r=summarize(self.rows())|dict(cases=self.rows(),failure_code='<script>bad</script>')
        self.assertNotIn('<script>',render(r))
        self.assertIn('&lt;script&gt;',render(r))

    def test_live_clients_and_network_are_blocked(self):
        for module in ('MetaTrader5','telethon','telethon.client'):
            with self.assertRaises(ImportError):OfflineOnly().find_spec(module)
        for event in ('socket.connect','socket.getaddrinfo','socket.sendto'):
            with self.assertRaises(RuntimeError):deny_network(event,())

    def test_source_hash_changes_with_fixture_or_code(self):
        with TemporaryDirectory() as temp:
            root=Path(temp);p=root/'tests/test_p2_acceptance_sequences.py';p.parent.mkdir();p.write_text('a')
            first=source_digest(root);p.write_text('b')
            self.assertNotEqual(first,source_digest(root))

    def test_missing_checkout_replaces_old_pass_with_failure(self):
        with TemporaryDirectory() as temp:
            root=Path(temp);out=root/'data/p2/reports/workflow_acceptance';out.mkdir(parents=True)
            (out/'index.html').write_text('OLD PASS')
            r=run(root)
            self.assertEqual(r['status'],'OFFLINE_ACCEPTANCE_FAILED')
            self.assertNotIn('OLD PASS',(out/'index.html').read_text())

    def test_worker_crash_and_source_change_fail_closed(self):
        for fault in ('crash','changed'):
            with self.subTest(fault=fault),TemporaryDirectory() as temp:
                root=Path(temp)
                def execute(args,**kwargs):
                    Path(args[-1]).write_text(json.dumps(dict(cases=self.rows())))
                    return SimpleNamespace(returncode=1 if fault=='crash' else 0)
                with patch('trading_app.services.p2_workflow_acceptance.source_digest',side_effect=['before','after']),patch('trading_app.services.p2_workflow_acceptance.subprocess.run',side_effect=execute):
                    r=run(root)
                self.assertEqual(r['status'],'OFFLINE_ACCEPTANCE_FAILED')
                self.assertFalse(r['execution_eligible'])


class NetworkGuardTests(TestCase):
    def test_arbitrary_network_and_loopback_remain_blocked(self):
        from trading_app.services.p2_workflow_acceptance import deny_network
        for event,args in [('socket.connect',(None,('127.0.0.1',443))),
                           ('socket.connect',(None,('203.0.113.1',443))),
                           ('socket.getaddrinfo',('example.test',443)),
                           ('socket.sendto',(None,b'x',('127.0.0.1',443)))]:
            with self.subTest(event=event,args=args):
                with self.assertRaisesRegex(RuntimeError,'NETWORK_BLOCKED'):
                    deny_network(event,args)
