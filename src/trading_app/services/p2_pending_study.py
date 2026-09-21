"""Read-only saved-data pending replay and retained-cohort inventory. No orders."""
import argparse
from collections import Counter
from datetime import date,datetime,UTC,timedelta
import json
from pathlib import Path

from trading_app.p2.config import local_path,load_retention_days
from trading_app.p2.shadow.pending_study import summary
from trading_app.services.p2_day_audit import build,snapshot


def inventory(root):
    rows,binding=snapshot(local_path(root,'data/p2/raw/journal.jsonl'))
    base=local_path(root,'data/p2/market/stop_study')
    run=json.loads((base/'latest.json').read_text())['run_id']
    plan=json.loads(local_path(base,run+'/plan.json').read_text())['plan']
    cutoff=datetime.now(UTC)-timedelta(days=load_retention_days(root));counts=Counter()
    for revision in plan['revisions']:
        row=rows.get(revision)
        if row is None:counts['revision_unavailable']+=1;continue
        if datetime.fromisoformat(row['observation']['published_at'])<cutoff:
            counts['outside_current_retention']+=1;continue
        counts['retained_in_window']+=1
        if row.get('signal_parse',{}).get('entry_kind')=='LIMIT':counts['retained_limit_signals']+=1
    return {'frozen_cohort_size':len(plan['revisions']),'counts':dict(counts),
            'retention_days':load_retention_days(root),'source_fingerprint':binding}


def run(root,day):
    history=inventory(root)
    report,_=build(root,day)
    if history['source_fingerprint']!=report['source_fingerprint']:
        raise ValueError('P2_DAY_SOURCE_CHANGED')
    return {'status':'P2_PENDING_REPLAY_COMPLETE','date':day.isoformat(),
            'coverage':report['coverage'],'broader_inventory':history,
            **summary(report['pending_study'])}


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--date',required=True,type=date.fromisoformat)
    args=parser.parse_args()
    print(json.dumps(run(Path.cwd(),args.date),indent=2))
