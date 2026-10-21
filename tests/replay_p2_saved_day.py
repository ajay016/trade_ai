"""Replay a private retrieved-message file with saved tick arrays; fake native API only."""
import argparse
from collections import Counter
from contextlib import nullcontext
import hashlib
import json
from pathlib import Path
from unittest.mock import patch
import numpy as np
from replay_p2_channel_sequence import replay,render


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--messages',type=Path,required=True)
    p.add_argument('--ticks',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--fast-storage',action='store_true')
    p.add_argument('--broker-float-residue',action='store_true')
    args=p.parse_args()
    source=json.loads(args.messages.read_text(encoding='utf-8'))
    rows=[dict(provider_id='fxtradingvision_vip',observation=m) for m in source['messages']]
    # One chronological version per message; historical edits are not fabricated
    # as a known live receipt stream. The report carries that limitation.
    assert len({r['observation']['message_id'] for r in rows})==len(rows)
    with np.load(args.ticks,allow_pickle=False) as a:ticks={k:a[k].copy() for k in a.files}
    if np.any(np.diff(ticks['time_msc'])<0):raise ValueError('NONCHRONOLOGICAL_TICKS')
    args.output.mkdir(parents=True,exist_ok=True)
    def progress(n,row):
        if n%20==0:print('REPLAY_PROGRESS',n,'halted',row['halted'],flush=True)
    with patch('os.fsync',lambda fd:None) if args.fast_storage else nullcontext():
        result=replay(rows,ticks,monitor_idle=not args.fast_storage,monitor_events=args.fast_storage,
                      pending=True,diagnostics=True,broker_float_residue=args.broker_float_residue,progress=progress)
    result['assumptions']['test_fsync_disabled']=args.fast_storage
    result['provenance']={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in (args.messages,args.ticks)}
    result['provenance']['tick_rows']=len(ticks['time_msc'])
    (args.output/'report.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    (args.output/'index.html').write_text(render(result,rows).replace('October 20 message-sequence regression','Saved-day complete controller replay'),encoding='utf-8')
    summary=dict(messages=len(rows),fake_allocations=result['simulated_allocations'],
                 fake_management_requests=len(result['management_requests']),halted=result['halted'],
                 halted_rows=sum(r['halted'] for r in result['decisions']),actual_orders_sent=0,
                 outcomes=dict(Counter(r['outcome'] for r in result['decisions'])))
    (args.output/'summary.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')
    print(json.dumps(summary,indent=2),flush=True)


if __name__=='__main__':main()
