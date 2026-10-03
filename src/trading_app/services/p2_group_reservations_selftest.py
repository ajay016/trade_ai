"""Synthetic reservation/recovery demonstration; no MT5 or Telegram connection."""
from datetime import datetime, UTC
from html import escape
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from trading_app.p2.demo.group_reservations import GroupReservations
from trading_app.p2.storage.journal import atomic_json, WriterLock, replace_with_retry


def exercise():
    checks=[];now=datetime(2026,10,3,tzinfo=UTC)
    with TemporaryDirectory() as directory:
        path=Path(directory)/'synthetic-groups.json'
        def store():return GroupReservations(path,account_key='synthetic',settings_digest='synthetic',
                                             risk_limit=50,margin_limit=20,max_groups=2)
        tracker=store();sequence=0
        def snapshot():
            nonlocal sequence
            sequence+=1
            return dict(account_key='synthetic',demo=True,complete=True,unowned_exposure=False,
                        sequence=sequence,at=now.isoformat(),equity='100',free_margin='100',floating_by_group={'original':'-5'})
        def legs(group):
            return [dict(client_key=group+str(n),allocation=n,request_digest=group+str(n),risk='10',margin='2') for n in (1,2)]
        def reserve(group,role='ORIGINAL',parent=None,side='BUY'):
            return tracker.reserve(group,role=role,parent=parent,side=side,legs=legs(group),snapshot=snapshot(),now=now)
        def evidence(group,status='OPEN'):
            return {group+str(n):dict(request_digest=group+str(n),state=status,verified=True,risk='10',margin='2') for n in (1,2)}
        def check(label,expected,status=None):
            amount=str(tracker.exposure(tracker.read())['risk'])
            if amount!=str(expected):raise RuntimeError('P2_GROUP_SELFTEST_FAILED')
            checks.append(dict(scenario=label,reserved_risk=amount,status=status or 'PASS'))
        reserve('original');check('Reserve both original allocations before submission',20)
        tracker=store()
        if reserve('original')['status']!='EXISTING':raise RuntimeError('P2_GROUP_SELFTEST_DUPLICATE')
        check('Restart and duplicate request reserve nothing extra',20)
        e=evidence('original');tracker.reconcile(e,snapshot=snapshot(),now=now)
        reserve('hedge','HEDGE','original','SELL');check('Opposite hedge retains gross risk',40)
        e.update(evidence('hedge'));e['hedge2']['state']='UNKNOWN'
        r=tracker.reconcile(e,snapshot=snapshot(),now=now)
        if r['status']!='BLOCKED':raise RuntimeError('P2_GROUP_SELFTEST_UNKNOWN')
        check('Uncertain second hedge fill blocks additions without releasing risk',40,r['status'])
        e['hedge2']['state']='OPEN';e['original1']['state']='CLOSED';e['original2']['risk']='0'
        tracker.reconcile(e,snapshot=snapshot(),now=now)
        check('Verified TP1 closure releases only TP1; runner SL change retains reserve',30)
        e['original2']['state']='CLOSED';tracker.reconcile(e,snapshot=snapshot(),now=now)
        check('Closing original does not release hedge allocations',20)
        e.update(evidence('hedge','CLOSED'));tracker.reconcile(e,snapshot=snapshot(),now=now)
        check('Verified closure of all groups releases remaining reservations',0)
        reserve('next');check('New flat episode starts with a fresh original group',20)
    return dict(status='PASS',synthetic=True,checks=checks,orders_sent=0,execution_eligible=False,
                limitation='Invented account/evidence; native management integration is tested separately. No demo settings changed.')


def main():
    root=Path.cwd();directory=root/'data/p2/reports/group_reservations'
    with WriterLock(root/'.secrets/p2/group_reservations_selftest.lock'):
        report=exercise();atomic_json(directory/'report.json',report)
        rows=''.join('<tr><td>'+escape(c['scenario'])+'</td><td>'+escape(c['reserved_risk'])+'</td><td>'+escape(c['status'])+'</td></tr>' for c in report['checks'])
        html='<!doctype html><meta charset="utf-8"><title>P2 group reservation checks</title><style>body{font:17px system-ui;margin:30px}td,th{padding:12px;border-bottom:1px solid #ccc}table{border-collapse:collapse}</style><h1>Group reservation and recovery checks</h1><p>SYNTHETIC ONLY — no trading, real account inspection or profitability evidence.</p><table><tr><th>Scenario</th><th>Reserved risk $</th><th>Result</th></tr>'+rows+'</table><p>'+escape(report['limitation'])+'</p>'
        temporary=directory/'index.tmp';temporary.write_text(html,encoding='utf-8');replace_with_retry(temporary,directory/'index.html')
    print(json.dumps(dict(status=report['status'],checks=len(report['checks']),synthetic=True,orders_sent=0)))
    print('Report: data/p2/reports/group_reservations/index.html')
    return 0


if __name__=='__main__':raise SystemExit(main())
