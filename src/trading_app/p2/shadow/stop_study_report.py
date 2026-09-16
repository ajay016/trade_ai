"""Local, escaped timing table; invalidated alongside source-dependent reports."""
from html import escape
import json

from trading_app.p2.config import local_path
from trading_app.p2.storage.journal import atomic_json


def render(root, summary, records):
    directory=local_path(root,'data/p2/reports/stop_study')
    directory.mkdir(parents=True,exist_ok=True)
    def exits(result):
        if not result['legs']:
            return escape(result['reason'])
        lines=[]
        for leg in result['legs']:
            seconds=leg.get('seconds_after_publication')
            when=(f"{seconds/60:.2f} min after publication; {leg['exit_at']}" if seconds is not None else 'not resolved')
            lines.append(escape(f"Allocation {leg['allocation']}: {leg.get('reason','OPEN')} — {when}"))
        return '<br>'.join(lines)
    rows=[]
    for index,r in enumerate(records,1):
        rows.append('<tr>'+''.join(f'<td>{s}</td>' for s in [str(index),escape(r['published_at']),
            escape(r['category']),exits(r['policies']['keep-original']),exits(r['policies']['move-after-tp1'])])+'</tr>')
    content='''<!doctype html><meta charset="utf-8"><title>P2 Exness stop comparison</title>
<style>body{font:15px system-ui;margin:24px;color:#162536;background:#f7f9fb}table{border-collapse:collapse;width:100%;background:white}td,th{border:1px solid #ccd5df;padding:10px;text-align:left;vertical-align:top}th{background:#e5edf7}pre{white-space:pre-wrap}h1{font-size:26px}</style>
<h1>Exness: original SL versus moving SL after TP1</h1>
<p>Historical reconstruction; no orders. Two equal allocations. UTC timestamps. Costs beyond bid/ask and declared slippage are unknown. Edited snapshots may not represent original instructions. A later TP2 after an exit is not a TP2 fill.</p>
<details><summary>Interpretation</summary><p>Exact dates and frozen assumptions appear below. Initial levels only; later provider amendments excluded equally. Incomplete paths remain unresolved. Price-unit totals are normalized to one combined unit of exposure, not dollar profits. Drawdown is realized gross P&amp;L on the matched completed subset; open losses and intratrade equity are excluded. Observed exposure is censored at the window cutoff. This report does not select demo size or limits.</p></details>
<pre>'''+escape(json.dumps(summary,indent=2))+'''</pre><table><thead><tr><th>#</th><th>Publication UTC</th><th>Comparison</th><th>Keep original SL</th><th>Move after TP1</th></tr></thead><tbody>'''+''.join(rows)+'</tbody></table>'
    # Write the index last. Source mutation scrubs these three fixed filenames.
    atomic_json(directory/'report.json',{'summary':summary,'records':records})
    atomic_json(directory/'binding.json',{'source_fingerprint':summary['source_fingerprint']})
    path=directory/'index.html'
    temporary=path.with_suffix('.html.tmp'); temporary.write_text(content,encoding='utf-8'); temporary.replace(path)
    return path
