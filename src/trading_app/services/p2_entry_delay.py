"""Offline fixed delay/entry-limit audits of the frozen cohort. No connections/orders."""
import argparse
from datetime import timedelta
from html import escape
import hashlib
import json
from pathlib import Path

from trading_app.p2.config import local_path, load_retention_days
from trading_app.p2.shadow.entry_delay import DELAYS, evaluate, summarize
from trading_app.p2.shadow.inputs import fingerprint, timestamp
from trading_app.p2.shadow.stop_study import load_quotes, VERSION
from trading_app.p2.storage.journal import Journal, WriterLock, atomic_json, encode, utcnow
from trading_app.services.p2_stop_study import directory_for


def run(root, run_id, *, entry_grid=False, delay=60):
    if delay not in DELAYS:
        raise ValueError('P2_DELAY_NOT_DECLARED')
    with WriterLock(local_path(root,'.secrets/p2/process.lock')), WriterLock(local_path(root,'.secrets/p2/quotes.lock')):
        journal = Journal(local_path(root,'data/p2/raw/journal.jsonl'),{},maintenance=True)
        journal.expire(load_retention_days(root))
        directory = directory_for(root,run_id)
        wrapper = json.loads((directory/'plan.json').read_text()); plan=wrapper['plan']
        if wrapper['digest']!=fingerprint(plan) or plan['version']!=VERSION:
            raise ValueError('P2_STUDY_PLAN_CHANGED')
        if plan['provider'] in journal.blocked:
            raise ValueError('P2_PROVIDER_BLOCKED')
        records=[]; unavailable=0; windows_missing=0
        for index,revision in enumerate(plan['revisions']):
            row=journal.rows.get(revision)
            if row is None:
                unavailable+=1
                continue
            identity={k:v for k,v in row['observation'].items() if k not in (
                'observed_at','capture_mode','kind','delivery_context','adapter_version')}
            if hashlib.sha256(encode(identity)).hexdigest()!=revision or row['provider_id']!=plan['provider']:
                raise ValueError('P2_DELAY_SOURCE_CHANGED')
            # New receipts change the whole-journal fingerprint. Keep the ORIGINAL
            # frozen revision list; verify each retained immutable revision rather
            # than silently selecting replacement signals or restoring deleted ones.
            window=directory/f'w{index:03d}'; coverage_path=window/'coverage.json'
            if not coverage_path.exists():
                windows_missing+=1; continue
            coverage=json.loads(coverage_path.read_text())
            if coverage.get('status')!='P2_STUDY_WINDOW_SAVED':
                windows_missing+=1; continue
            published=timestamp(row['observation']['published_at'])
            quotes,quality=load_quotes(window,published-timedelta(seconds=plan['before_seconds']),
                                       published+timedelta(seconds=plan['after_seconds']),coverage)
            if entry_grid:
                from trading_app.p2.shadow.entry_distance import compare_limits
                records.extend(compare_limits(row,journal,quotes,quality,plan,delay))
            else:
                for seconds in DELAYS:
                    records.append(evaluate(row,journal,quotes,quality,plan,seconds))
            if (index+1)%10==0:
                print(json.dumps({'windows_checked':index+1,'selected':len(plan['revisions'])}),flush=True)
        from trading_app.p2.shadow.entry_distance import summarize_limits
        report={'created_at':utcnow().isoformat(),'run_id':directory.name,'selected':len(plan['revisions']),
            'source_fingerprint':journal.source_fingerprint(),'missing_retained_sources':unavailable,
            'missing_quote_windows':windows_missing,'results':summarize_limits(records) if entry_grid else summarize(records),'orders_enabled':False,
            'assumptions':{'delay_origin':'RETAINED_SNAPSHOT_SOURCE_TIME_NOT_ACTUAL_RECEIPT',
                'stop_policy':'keep-original','entry_deviation':plan['max_entry_deviation_price_units'],
                'slippage':plan['slippage_price_units'],'risk_margin_and_overlap_limits_applied':False,
                'earlier_barrier_touches':'REPORTED_NOT_USED_TO_SELECT_WINNERS',
                'commission_swap':'UNKNOWN','live_policy_changed':False}}
        if entry_grid:
            report['assumptions'].update(entry_deviation='FIXED_GRID_FLAT_AND_PERCENT_OF_ENTRY_MIDPOINT',
                delay_seconds=delay,percentage_denominator='PROVIDER_ENTRY_ZONE_MIDPOINT',
                limits_apply_to='ABSOLUTE_DISTANCE_OUTSIDE_ZONE_BOTH_DIRECTIONS')
        output=local_path(root,'data/p2/reports/'+('entry_distance' if entry_grid else 'entry_delay')); output.mkdir(parents=True,exist_ok=True)
        atomic_json(output/'report.json',report)
        atomic_json(output/'binding.json',{'source_fingerprint':journal.source_fingerprint()})
        rows=''.join('<tr>'+''.join('<td>'+escape(str(value))+'</td>' for value in (
            r['limit'] if entry_grid else r['delay_seconds'],r['evaluated'],r['categories'].get('TP1_TP2',0),r['categories'].get('SL_BEFORE_TP1',0),
            r['categories'].get('TP1_THEN_SL',0),r['closed_usable'],r['gross_price_units']))+'</tr>' for r in report['results'])
        page='''<!doctype html><meta charset="utf-8"><title>P2 delayed-entry audit</title>
<style>body{font:16px system-ui;margin:30px}td,th{padding:12px;border:1px solid #ccc}table{border-collapse:collapse}pre{white-space:pre-wrap}</style>
<h1>What changes if a signal arrives later?</h1><p>Original SL, TP1/TP2. Conditional historical price paths, not actual receipt times or executed profits. No account risk/margin/overlap limits applied. Earlier barrier touches are reported below; a completed conditional path does not prove the signal was still valid. Every delay uses the same retained cohort.</p>
<p>Target/stop path counts include outcomes common to every quote-order alternative. Ambiguous fill-price cases are counted separately below and excluded from completed single-outcome P&amp;L.</p>
<table><tr><th>Delay seconds</th><th>Evaluated</th><th>Both targets</th><th>SL before TP1</th><th>TP1 then SL</th><th>Completed usable</th><th>Gross normalized price units</th></tr>'''+rows+'</table><pre>'+escape(json.dumps(report,indent=2))+'</pre>'
        if entry_grid:
            page=page.replace('P2 delayed-entry audit','P2 entry-distance comparison').replace(
                'What changes if a signal arrives later?',f'Entry-distance limits at {delay} seconds delay').replace(
                'Delay seconds','Entry-distance limit').replace('Every delay uses','Every limit uses')
            extra_rows=''.join('<tr>'+''.join('<td>'+escape(str(v))+'</td>' for v in (
                r['limit'],r['additional_entries_vs_2'],r['additional_categories'].get('TP1_TP2',0),
                r['additional_categories'].get('SL_BEFORE_TP1',0),r['additional_categories'].get('TP1_THEN_SL',0),
                r['removed_entries_vs_2'],r['additional_completed_gross_price_units']))+'</tr>' for r in report['results'])
            page=page.replace('<pre>','<h2>Additional entries compared with $2</h2><p>Percentages use the provider entry-zone midpoint, not account balance. Both favorable and adverse price moves are bounded. Totals are conditional gross price units, not net account profit; earlier target/SL touches are reported below.</p><table><tr><th>Limit</th><th>Additional entries</th><th>Both targets</th><th>SL first</th><th>TP1 then SL</th><th>Removed entries</th><th>Additional completed gross units</th></tr>'+extra_rows+'</table><pre>')
        (output/'index.html').write_text(page,encoding='utf-8')
        return report


def main():
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('--run-id',default='latest')
    parser.add_argument('--entry-grid',action='store_true')
    parser.add_argument('--delay',type=int,choices=DELAYS,default=60)
    args=parser.parse_args()
    try:
        print(json.dumps(run(Path.cwd().resolve(),args.run_id,entry_grid=args.entry_grid,delay=args.delay),indent=2)); return 0
    except Exception:
        print('P2_DELAY_AUDIT_FAILED: inspect source availability and saved pages; private details suppressed'); return 2


if __name__=='__main__':
    raise SystemExit(main())
