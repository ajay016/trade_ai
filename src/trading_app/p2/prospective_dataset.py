"""Offline, append-only snapshot assembly of registered market pages."""
from collections import Counter
from datetime import UTC, datetime
from html import escape
from io import BytesIO
import json
from pathlib import Path
import zipfile

import numpy as np

from trading_app.p2.config import local_path
from trading_app.p2 import dynamic_exit_dataset, market_features, market_outcomes
from trading_app.p2.prospective_market import OUTPUT as SOURCE, LOCK, inspect, digest
from trading_app.p2.storage.journal import WriterLock, atomic_json, replace_with_retry

OUTPUT = 'data/p2/reports/prospective_dataset'
PROTOCOL = 'docs/p2_prospective_dataset_protocol.json'


def load_pages(root, manifest):
    """Read only committed hashes. Later overlapping candle revisions never win."""
    bars_by_time = {}; receipts = {}; ticks = []; samples = []; revisions = 0
    for page_index, page in enumerate(manifest['pages']):
        raw = local_path(root, SOURCE + '/' + page['file']).read_bytes()
        if digest(raw) != page['sha256']: raise ValueError('P2_PROSPECTIVE_DATASET_PAGE_CHANGED')
        with zipfile.ZipFile(BytesIO(raw)) as zipped:
            if sum(f.file_size for f in zipped.infolist()) > 50_000_000:
                raise ValueError('P2_PROSPECTIVE_DATASET_DECODE_BOUND')
        with np.load(BytesIO(raw), allow_pickle=False) as archive:
            t, b = archive['ticks'], archive['bars']
        start = datetime.fromisoformat(page['start']).timestamp(); end = datetime.fromisoformat(page['end']).timestamp()
        if (t.dtype != market_outcomes.TICK_DTYPE or len(t) != page['tick_rows'] or
                len(t) > 1_000_000 or len(b) != page['bar_rows'] or len(b) > 185 or
                np.any((t['time_msc'] < start*1000) | (t['time_msc'] >= end*1000))):
            raise ValueError('P2_PROSPECTIVE_DATASET_PAGE_SCHEMA')
        from trading_app.p2.market_bar_extension import summarize
        from datetime import timedelta
        q = summarize(b, datetime.fromisoformat(page['start'])-timedelta(minutes=180), datetime.fromisoformat(page['end']))
        if any(q[k] for k in ('invalid_rows', 'duplicate_or_regressing_times', 'out_of_requested_range')) or np.any(b['time'] % 60):
            raise ValueError('P2_PROSPECTIVE_DATASET_INVALID_BARS')
        received = datetime.fromisoformat(page['bars_received_at'])
        tick_received = datetime.fromisoformat(page['ticks_received_at'])
        if received.tzinfo is None or tick_received.tzinfo is None or received < tick_received or tick_received.timestamp() < end:
            raise ValueError('P2_PROSPECTIVE_DATASET_RECEIPTS')
        for row in b:
            at = int(row['time'])
            if at in bars_by_time:
                revisions += int(row.tolist() != bars_by_time[at].tolist())
            elif page_index == 0 or at >= start:
                # Later warmup copies cannot fill a missing earlier candle and
                # retroactively change setup admission or recursive indicators.
                bars_by_time[at] = row.copy(); receipts[at] = page['bars_received_at']
        # Bad/order-ambiguous ticks still reach the existing censoring logic, but
        # cannot contribute to evidence establishing relative timestamp alignment.
        if not np.any(np.diff(t['time_msc']) < 0):
            samples.append(market_features.tick_minutes(t))
        ticks.append(t)
    if not ticks:
        return None, None, receipts, samples, revisions
    bars = np.array([bars_by_time[k] for k in sorted(bars_by_time)], dtype=b.dtype)
    all_ticks = np.concatenate(ticks)
    if len(all_ticks) != manifest['rows'] or len(all_ticks) > 10_000_000:
        raise ValueError('P2_PROSPECTIVE_DATASET_ROW_BOUND')
    return bars, all_ticks, receipts, samples, revisions


def select_registered(bars, values, start, end):
    """Apply frozen setup rule; warmup may inform indicators, never reserve trades."""
    selected = []; counts = Counter(); segment = 0; next_allowed = start
    for i, bar in enumerate(bars):
        if i and bar['time']-bars['time'][i-1] != 60: segment = i
        at = int(bar['time'])+60
        if not start <= at < end: counts['WARMUP_OR_OUTSIDE'] += 1; continue
        if i-segment < 60 or not np.isfinite(values[i]).all(): counts['MISSING_FEATURES'] += 1; continue
        prior = bars[i-20:i]
        side = 1 if bar['close'] > max(prior['high']) else -1 if bar['close'] < min(prior['low']) else 0
        if not side: counts['NO_SETUP'] += 1; continue
        if at < next_allowed: counts['OVERLAPPING_TRIGGER'] += 1; continue
        # Reserve without consulting ticks, horizon maturity, alignment or labels.
        next_allowed = at+7200
        selected.append(dict(episode=f'prospective:{at}:{side}', decision_epoch=at,
            warmup_epoch=int(bars['time'][segment]), atr=float(values[i,0]), side=side))
    return selected, dict(counts)


def assemble(root, manifest, plan):
    bars, ticks, receipts, samples, revisions = load_pages(root, manifest)
    report = dict(source_pages=len(manifest['pages']), source_ticks=manifest['rows'],
        source_bars=0 if bars is None else len(bars), later_bar_revisions_ignored=revisions,
        decisions=0, resolved_labels=0, censored_labels=0, phases={}, episode_statuses={},
        orders_sent=0, training_fits=0, training_ready=False, execution_eligible=False,
        provenance='REGISTERED_WINDOW_RECONSTRUCTION_NOT_LIVE_DECISIONS',
        limits=['Gross proxy only; broker acceptance and net costs unverified',
                'Retrieval times are not original market receipt times',
                'Relative alignment does not certify absolute UTC',
                'No automatic ML training, partition assignment or promotion'])
    if bars is None or not len(bars):
        report.update(status='WAITING_FOR_SOURCE_DATA', alignment={'status':'NO_DATA'})
        return report, [], [], []
    values, resets = market_features.compute_features(bars)
    report['feature_gap_resets'] = resets
    aligned = market_features.alignment(bars, samples, (-120,-60,0,60,120), .01)
    report['alignment'] = aligned
    alignment_ok = aligned['status'] == 'SAMPLED_RELATIVE_ALIGNMENT' and aligned['best']['offset_minutes'] == 0
    start = int(datetime.fromisoformat(plan['start']).timestamp()); end = int(datetime.fromisoformat(plan['end']).timestamp())
    selected, selection = select_registered(bars, values, start, end)
    report['selection'] = selection
    checkpoint = datetime.fromisoformat(manifest['next_from']).timestamp()
    features = []; outcomes = []; episodes = []; statuses = Counter(); phases = Counter()
    for row in selected:
        at = row['decision_epoch']; record = dict(row)
        if at+7203 >= end: status = 'OUTSIDE_REGISTERED_HORIZON'
        elif at+7203 > checkpoint: status = 'PENDING_HORIZON'
        elif not alignment_ok: status = 'ALIGNMENT_UNRESOLVED'
        else:
            # Preserve page order; do not sort or fill gaps in the path. Existing
            # episode_rows censors gaps/conflicts before they can produce a label.
            window = ticks[(ticks['time_msc'] >= at*1000) & (ticks['time_msc'] <= (at+7203)*1000)]
            a,b,quality = dynamic_exit_dataset.episode_rows(window, row, bars, values, 'PROSPECTIVE_OBSERVATION')
            for f in a:
                f['provenance'] = report['provenance']
                f['feature_bar_received_at'] = receipts[f['feature_bar_closed_epoch']-60]
                # Decision time is reconstructed. Actual retrieval can be later;
                # never claim the features were available live at that decision.
                f['live_receipt_parity'] = False
                phases[f['phase']] += 1
            features.extend(a); outcomes.extend(b); record['quality'] = quality
            status = 'ASSEMBLED' if a else 'NO_USABLE_DECISIONS'
        record['status'] = status; episodes.append(record); statuses[status] += 1
    report.update(status='PROSPECTIVE_PROXY_DATASET_BUILT' if alignment_ok else 'WAITING_FOR_RELATIVE_ALIGNMENT',
        selected_episodes=len(selected), decisions=len(features), phases=dict(phases), episode_statuses=dict(statuses),
        resolved_labels=sum(r['choice'] is not None for r in outcomes),
        censored_labels=sum(r['choice'] is None for r in outcomes))
    return report, features, outcomes, episodes


def render(report):
    return '<!doctype html><meta charset="utf-8"><title>P2 prospective exit dataset</title><style>body{font:17px system-ui;max-width:1050px;margin:32px auto}pre{white-space:pre-wrap}</style><h1>Prospective exit dataset</h1><p>' + escape(report['status']) + '</p><p>' + f'{report["source_pages"]} saved pages; {report["source_ticks"]} ticks; {report["decisions"]} decision rows; {report["resolved_labels"]} resolved and {report["censored_labels"]} censored comparisons.' + '</p><p>Registered-window reconstruction, not live decisions or account profit. Zero orders and training fits. Pending/gappy paths are not losses. No data means collection still needs to run.</p><pre>' + escape(json.dumps(report, indent=2)) + '</pre>'


def build(root):
    root = Path(root); folder = local_path(root, OUTPUT)
    protocol = local_path(root, PROTOCOL).read_bytes()
    if json.loads(protocol)['orders_enabled'] or json.loads(protocol)['training_enabled']:
        raise ValueError('P2_PROSPECTIVE_DATASET_RESEARCH_ONLY')
    with WriterLock(local_path(root, '.secrets/p2/prospective_dataset.lock')):
        # Brief source lock takes a committed prefix; immutable page hashes are
        # rechecked when loaded. Collection may append afterwards without mixing it.
        with WriterLock(local_path(root, LOCK)):
            manifest = inspect(root)
            plan_raw = local_path(root, SOURCE+'/plan.json').read_bytes()
        binding = dict(plan=digest(plan_raw), protocol=digest(protocol), numpy=np.__version__,
            code={Path(m.__file__).name:digest(Path(m.__file__).read_bytes()) for m in
                (dynamic_exit_dataset, market_features, market_outcomes)}, assembler=digest(Path(__file__).read_bytes()))
        binding_path = folder/'binding.json'
        if binding_path.exists() and json.loads(binding_path.read_bytes()) != binding:
            raise ValueError('P2_PROSPECTIVE_DATASET_BINDING_CHANGED')
        atomic_json(binding_path, binding)
        prefix = dict(plan=manifest['plan_sha256'], identity=manifest['source_identity'], pages=manifest['pages'])
        last_path = folder/'prefix.json'
        if last_path.exists():
            last = json.loads(last_path.read_bytes())
            if (last['pages'] != prefix['pages'][:len(last['pages'])] or
                    last['identity'] is not None and last['identity'] != prefix['identity']):
                raise ValueError('P2_PROSPECTIVE_DATASET_PREFIX_CHANGED')
        key = digest(json.dumps(prefix,sort_keys=True).encode())
        snapshot = folder/'snapshots'/key
        if (snapshot/'report.json').exists():
            report = json.loads((snapshot/'report.json').read_bytes())
            if any(digest((snapshot/n).read_bytes()) != h for n,h in report['outputs'].items()):
                raise ValueError('P2_PROSPECTIVE_DATASET_OUTPUT_CHANGED')
        else:
            report, features, outcomes, episodes = assemble(root,manifest,json.loads(plan_raw))
            report.update(snapshot=key, generated_at=datetime.now(UTC).isoformat(),outputs={})
            snapshot.mkdir(parents=True,exist_ok=True)
            for name, rows in (('decisions',features),('outcomes',outcomes),('episodes',episodes)):
                raw = ''.join(json.dumps(r,allow_nan=False)+'\n' for r in rows).encode()
                temp = snapshot/(name+'.tmp');temp.write_bytes(raw)
                replace_with_retry(temp,snapshot/(name+'.jsonl'));report['outputs'][name+'.jsonl']=digest(raw)
            atomic_json(snapshot/'source_prefix.json',prefix)
            report['outputs']['source_prefix.json']=digest((snapshot/'source_prefix.json').read_bytes())
            atomic_json(snapshot/'report.json',report)
        atomic_json(last_path,prefix)
        atomic_json(folder/'report.json',report)
        temp = folder/'index.html.tmp'; temp.write_text(render(report),encoding='utf-8'); replace_with_retry(temp,folder/'index.html')
        return report
