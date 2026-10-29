"""Rebuild a private audit from frozen files only. No controller or MT5 access."""
import argparse
import hashlib
import json
from datetime import datetime,UTC
from pathlib import Path
from trading_app.p2.signals.evidence_audit import build,render


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--snapshot-dir',type=Path,required=True)
    p.add_argument('--dates',nargs='+',required=True,help='UTC dates, YYYY-MM-DD')
    args=p.parse_args();root=args.snapshot_dir
    files=['rows.snapshot.json','native.snapshot.json','management.snapshot.json','provisional.snapshot.json']
    raw={name:(root/name).read_bytes() for name in files}
    data={name:json.loads(value) for name,value in raw.items()}
    before=json.loads((root/'review_inventory.json').read_text(encoding='utf-8')) if (root/'review_inventory.json').exists() else []
    notes=json.loads((root/'review_notes.json').read_text(encoding='utf-8')) if (root/'review_notes.json').exists() else {}
    report=build(*(data[name] for name in files),args.dates,before=before,review_notes=notes)
    for name in ('review_notes.json','review_inventory.json','controller.snapshot.json','capture.json'):
        if (root/name).exists():raw[name]=(root/name).read_bytes()
    report['manifest']=dict(generated_at=datetime.now(UTC).isoformat(),files={name:hashlib.sha256(value).hexdigest() for name,value in raw.items()},
                            snapshot_scope='Independently saved snapshots; not an atomic cross-ledger transaction')
    if (root/'controller.snapshot.json').exists():
        report['manifest']['controller_heartbeat']=json.loads((root/'controller.snapshot.json').read_text())['heartbeat_at']
    if (root/'capture.json').exists():report['manifest']['capture']=json.loads((root/'capture.json').read_text())
    if (root/'smoke_summary.json').exists():
        report['sequence_stress']=json.loads((root/'smoke_summary.json').read_text())
    if (root/'final_verified.json').exists():
        check=json.loads((root/'final_verified.json').read_text())
        report['validation']={k:check[k] for k in ('tests','passed','failures','errors')}
    (root/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf-8')
    (root/'index.html').write_text(render(report),encoding='utf-8')
    print(json.dumps(dict(days=report['days'],verdicts=report['verdicts'],report=str((root/'index.html').resolve())),indent=2))


if __name__=='__main__':main()
