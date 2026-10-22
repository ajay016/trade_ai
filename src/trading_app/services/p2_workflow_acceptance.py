"""Run the fixed fake-broker matrix from a source checkout and publish its results."""
from datetime import datetime, UTC
import hashlib
import importlib.abc
import json
from pathlib import Path
import subprocess
import socket
import sys
from tempfile import TemporaryDirectory
import unittest

from trading_app.p2.demo.acceptance_matrix import CASES, summarize, render
from trading_app.p2.storage.journal import WriterLock, atomic_json, replace_with_retry


def source_digest(root):
    # Include fixture dependencies, not only selected methods; no .env/runtime
    # data is read. A mixed-code run must not retain a passing report.
    paths=sorted(set((root/'src/trading_app/p2').rglob('*.py')) |
                 set((root/'src/trading_app/services').glob('p2*.py')) |
                 set((root/'tests').glob('test_p2*.py')))
    if not paths or not (root/'tests/test_p2_acceptance_sequences.py').is_file():
        raise ValueError('P2_ACCEPTANCE_SOURCE_CHECKOUT_REQUIRED')
    digest=hashlib.sha256()
    for p in paths:
        digest.update(p.relative_to(root).as_posix().encode());digest.update(b'\0');digest.update(p.read_bytes())
    return digest.hexdigest()


class OfflineOnly(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'MetaTrader5','telethon'}:
            raise ImportError('P2_ACCEPTANCE_NATIVE_CLIENT_BLOCKED')


def deny_network(event,args):
    # Windows asyncio creates its wakeup socketpair using a loopback connect.
    # Permit only that stdlib internal call, not arbitrary loopback/network I/O.
    if event == 'socket.connect':
        caller=sys._getframe(1).f_code
        if (caller.co_name == '_fallback_socketpair' and caller.co_filename == socket.__file__
                and isinstance(args[1],tuple) and args[1][0] in ('127.0.0.1','::1')):
            return
    if event in {'socket.connect','socket.connect_ex','socket.getaddrinfo','socket.sendto'}:
        raise RuntimeError('P2_ACCEPTANCE_NETWORK_BLOCKED')


def worker(root, output):
    sys.meta_path.insert(0,OfflineOnly())
    sys.addaudithook(deny_network)
    # Source-checkout test loading is private to this subprocess. No PYTHONPATH,
    # install changes or production interpreter state modifications are needed.
    sys.path.insert(0,str(root/'tests'))
    rows=[]
    for spec in CASES:
        suite=unittest.defaultTestLoader.loadTestsFromName(spec['test'])
        def instances(tests):
            for test in tests:
                if isinstance(test,unittest.TestSuite):yield from instances(test)
                else:yield test
        tests=list(instances(suite))  # Keep references after unittest clears the suite.
        result=unittest.TestResult();suite.run(result)
        passed=(result.testsRun==1 and result.wasSuccessful() and not result.skipped
                and not result.expectedFailures and not result.unexpectedSuccesses)
        rows.append(dict(spec,outcome='PASS' if passed else 'FAIL',
                         steps=[step for test in tests for step in getattr(test,'sequence_steps',[])],
                         details=[str(v) for v in result.failures+result.errors+result.skipped+result.expectedFailures+result.unexpectedSuccesses]))
    atomic_json(output,dict(cases=rows))


def publish(directory,report):
    atomic_json(directory/'report.json',report)
    temp=directory/'index.tmp';temp.write_text(render(report),encoding='utf-8')
    replace_with_retry(temp,directory/'index.html')


def run(root):
    root=Path(root).resolve();directory=root/'data/p2/reports/workflow_acceptance'
    with WriterLock(root/'.secrets/p2/workflow_acceptance.lock'):
        report=dict(status='RUNNING',generated_at=datetime.now(UTC).isoformat(),cases=[],
                    operational_acceptance='PENDING',execution_eligible=False,actual_orders_sent=0)
        publish(directory,report)  # A failed/interrupted rerun must not display old PASS.
        try:
            before=source_digest(root)
            with TemporaryDirectory() as temporary:
                output=Path(temporary)/'matrix.json'
                result=subprocess.run([sys.executable,'-m',__spec__.name,'--worker',str(output)],
                    cwd=root,capture_output=True,text=True,timeout=240)
                if result.returncode or not output.exists():raise ValueError('P2_ACCEPTANCE_WORKER_FAILED')
                rows=json.loads(output.read_text(encoding='utf-8'))['cases']
            if source_digest(root)!=before:raise ValueError('P2_ACCEPTANCE_SOURCE_CHANGED')
            report.update(summarize(rows),cases=rows,source_digest=before)
        except Exception as error:
            if isinstance(error,subprocess.TimeoutExpired):
                error=ValueError('P2_ACCEPTANCE_WORKER_TIMEOUT')
            report.update(status='OFFLINE_ACCEPTANCE_FAILED',failure_code=(str(error) if isinstance(error,ValueError)
                and str(error).startswith('P2_ACCEPTANCE_') else 'P2_ACCEPTANCE_RUN_FAILED'))
        publish(directory,report)
        return report


def main():
    if len(sys.argv)==3 and sys.argv[1]=='--worker':
        worker(Path.cwd(),Path(sys.argv[2]));return 0
    if len(sys.argv)!=1:raise SystemExit('Usage: python -m trading_app.services.p2_workflow_acceptance')
    report=run(Path.cwd())
    print(json.dumps({k:v for k,v in report.items() if k not in {'cases','source_digest'}}))
    print('Report: data/p2/reports/workflow_acceptance/index.html')
    return 0 if report['status']=='OFFLINE_ACCEPTANCE_PASSED' else 2


if __name__=='__main__':raise SystemExit(main())
