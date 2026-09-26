"""Offline causal market inputs and sampled relative bar/tick clock audit."""
from collections import deque
from datetime import UTC, datetime
import hashlib
import json
from html import escape
from pathlib import Path
import re
import zipfile

import numpy as np

from trading_app.p2.config import local_path
from trading_app.p2.market_bar_extension import summarize, OUTPUT as SOURCE
from trading_app.p2.ml_preparation import read_metadata, digest
from trading_app.p2.storage.journal import WriterLock, atomic_json, replace_with_retry

PROTOCOL = 'docs/p2_market_features_protocol.json'
OUTPUT = 'data/p2/reports/market_features'
NAMES = ('atr14', 'return1', 'return5', 'ema20_distance_atr', 'ema60_distance_atr',
         'ema20_slope_atr', 'ema60_slope_atr', 'sma20_distance_atr', 'sma60_distance_atr',
         'sma20_slope_atr', 'sma60_slope_atr', 'rsi14', 'rsi14_slope', 'body_atr', 'range_atr')


def render(report):
    best = report['alignment']['best']
    finding = ('No supported relative alignment found.' if best is None else
               f"Best relative offset: {best['offset_minutes']} minutes; "
               f"{best['matched']:,} / {best['compared']:,} sampled minute OHLC matches "
               f"across {best['dates']} source dates.")
    rows = ''.join('<tr><td>'+escape(name)+'</td><td>'+f'{report["rows"]-missing:,}'
                   +'</td><td>'+f'{missing:,}'+'</td></tr>'
                   for name,missing in report['missing_by_feature'].items())
    return '''<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>P2 market features</title>
<style>body{font:17px system-ui;max-width:1000px;margin:30px auto;padding:0 20px;line-height:1.6}
table{border-collapse:collapse;width:100%}td,th{padding:8px;border:1px solid #ddd;text-align:left}
pre{white-space:pre-wrap;overflow-wrap:anywhere}.note{padding:15px;background:#fff2cc}</style>
<h1>P2: one year of causal market features</h1>''' + f'''
<p class="note">Inputs built; no model training, trade outcome labels or orders.
This does not establish profitability or change demo trading.</p>
<p>{report['rows']:,} source bars; <strong>{report['complete_feature_rows']:,} rows with all
15 features available</strong>; {report['history_resets']} gap resets.</p>
<h2>Timestamp comparison</h2><p>{escape(finding)}</p>
<p>Status: {escape(report['alignment']['status'])}. This checks agreement with saved
Exness ticks on sampled dates only. It does not certify absolute UTC, earlier DST,
the full year's alignment or a complete market-hours calendar.</p>
<h2>Available inputs</h2><table><tr><th>Feature</th><th>Available rows</th><th>Missing rows</th></tr>{rows}</table>
<h2>What these numbers mean</h2><p>A row describes the market after a candle closes.
It is not an independent trade or a labeled training example. EMA/SMA and RSI histories
restart at gaps. Missing values remain missing. Original live receipt times are unknown;
the stored availability time is a historical reconstruction.</p>
<h2>Next step</h2><p>Build a bounded, independent setup and target dataset under an
explicit exploratory protocol. Use tick-covered periods for intrabar exit labels;
do not invent SL/TP ordering from minute bars. Trading continues under the existing policy.</p>
<details><summary>Complete machine-readable evidence</summary><pre>{escape(json.dumps(report,indent=2))}</pre></details>
<p><a href="report.json">Report JSON</a> · <a href="binding.json">Source binding</a></p></html>'''


def load_array(path, expected_hash, key):
    if path.stat().st_size > 100_000_000:
        raise ValueError('P2_FEATURE_ARCHIVE_BOUND')
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_hash:
        raise ValueError('P2_FEATURE_SOURCE_HASH_MISMATCH')
    from io import BytesIO
    with zipfile.ZipFile(BytesIO(raw)) as archive:
        if sum(item.file_size for item in archive.infolist()) > 100_000_000:
            raise ValueError('P2_FEATURE_DECODED_BOUND')
    with np.load(BytesIO(raw), allow_pickle=False) as archive:
        return archive[key]


def compute_features(bars):
    values = np.full((len(bars), len(NAMES)), np.nan)
    resets = 0; previous_time = None
    for i, bar in enumerate(bars):
        at = int(bar['time'])
        if previous_time is None or at - previous_time != 60:
            closes = deque(maxlen=61); ranges = deque(maxlen=14)
            gains = deque(maxlen=14); losses = deque(maxlen=14)
            ema = {20: None, 60: None}; previous_sma = {20: None, 60: None}
            average_gain = average_loss = rsi = None
            if previous_time is not None: resets += 1
        close = float(bar['close']); old_rsi = rsi; old_ema = dict(ema)
        if closes:
            change = close - closes[-1]
            ranges.append(max(float(bar['high']-bar['low']), abs(float(bar['high'])-closes[-1]),
                              abs(float(bar['low'])-closes[-1])))
            gain, loss = max(change, 0), max(-change, 0)
            gains.append(gain); losses.append(loss)
            if average_gain is None and len(gains) == 14:
                average_gain, average_loss = sum(gains)/14, sum(losses)/14
            elif average_gain is not None:
                average_gain = (13*average_gain+gain)/14
                average_loss = (13*average_loss+loss)/14
            if average_gain is not None:
                total = average_gain + average_loss
                rsi = 50.0 if total == 0 else 100*average_gain/total
        closes.append(close); history = list(closes)
        atr = sum(ranges)/14 if len(ranges) == 14 else None
        values[i, 0] = atr if atr is not None else np.nan
        for col, lag in ((1, 1), (2, 5)):
            if len(history) > lag: values[i, col] = close/history[-1-lag]-1
        for j, n in enumerate((20, 60)):
            sma = sum(history[-n:])/n if len(history) >= n else None
            if ema[n] is None: ema[n] = sma
            else: ema[n] += 2/(n+1)*(close-ema[n])
            if atr is not None and atr > 0:
                for index, current, previous in ((3+j, ema[n], old_ema[n]), (7+j, sma, previous_sma[n])):
                    if current is not None: values[i, index] = (close-current)/atr
                    if current is not None and previous is not None:
                        values[i, index+2] = (current-previous)/atr
            previous_sma[n] = sma
        if rsi is not None: values[i, 11] = rsi
        if rsi is not None and old_rsi is not None: values[i, 12] = rsi-old_rsi
        if atr is not None and atr > 0:
            values[i, 13] = float(bar['close']-bar['open'])/atr
            values[i, 14] = float(bar['high']-bar['low'])/atr
        previous_time = at
    return values, resets


def tick_minutes(ticks):
    if ticks.dtype.names != ('time_msc', 'bid', 'ask') or len(ticks) > 1_000_000:
        raise ValueError('P2_FEATURE_TICK_SCHEMA')
    if len(ticks) < 2: return np.array([], dtype='i8'), np.empty((0, 4))
    times, bids, asks = ticks['time_msc'], ticks['bid'], ticks['ask']
    if np.any(np.diff(times) < 0): raise ValueError('P2_FEATURE_TICK_ORDER')
    minute, starts, counts = np.unique(times//60000*60, return_index=True, return_counts=True)
    ends = starts+counts-1
    valid = np.isfinite(bids) & np.isfinite(asks) & (bids>0) & (asks>=bids)
    usable = np.logical_and.reduceat(valid, starts)
    # Incomplete page edges and contradictory duplicate boundary ticks cannot
    # establish an opening/closing price, even when their highs/lows agree.
    usable[[0, -1]] = False
    for j, (a, b) in enumerate(zip(starts, ends)):
        first = np.searchsorted(times, times[a], side='right')
        last = np.searchsorted(times, times[b], side='left')
        if np.any(bids[a:first] != bids[a]) or np.any(bids[last:b+1] != bids[b]): usable[j] = False
    ohlc = np.column_stack((bids[starts], np.maximum.reduceat(bids, starts),
                            np.minimum.reduceat(bids, starts), bids[ends]))
    return minute[usable], ohlc[usable]


def alignment(bars, samples, offsets, tolerance):
    if not np.isfinite(tolerance) or tolerance <= 0: raise ValueError('P2_FEATURE_POINT_INVALID')
    scores = []
    for offset in offsets:
        matched = compared = 0; dates = set(); months = {}
        for minute, prices in samples:
            target = minute + offset*60
            positions = np.searchsorted(bars['time'], target)
            valid = positions < len(bars)
            positions = positions[valid]; target = target[valid]; prices = prices[valid]
            exact = bars['time'][positions] == target
            positions, target, prices = positions[exact], target[exact], prices[exact]
            native = np.column_stack([bars[k][positions] for k in ('open','high','low','close')])
            matches = (np.abs(native-prices) <= tolerance).all(axis=1)
            for stamp, match in zip(target, matches):
                day = datetime.fromtimestamp(int(stamp), UTC).strftime('%Y-%m-%d')
                dates.add(day); bucket = months.setdefault(day[:7], [0,0])
                bucket[0] += int(match); bucket[1] += 1
            compared += len(matches); matched += int(matches.sum())
        scores.append(dict(offset_minutes=offset, compared=compared, matched=matched, dates=len(dates),
                           fraction=matched/compared if compared else None,
                           months={k:dict(matched=a,compared=b,fraction=a/b) for k,(a,b) in months.items()}))
    eligible = sorted((s for s in scores if s['compared']>=1000 and s['dates']>=3),
                      key=lambda s:(-s['fraction'],abs(s['offset_minutes'])))
    best = eligible[0] if eligible else None
    lead = best['fraction']-eligible[1]['fraction'] if len(eligible)>1 else 0
    passes = bool(best and best['fraction']>=.95 and lead>=.20
                  and all(m['fraction']>=.95 for m in best['months'].values()))
    return dict(status='SAMPLED_RELATIVE_ALIGNMENT' if passes else 'UNRESOLVED',
                best=best, lead_over_runner_up=lead, candidates=scores,
                absolute_utc_verified=False, full_year_alignment_verified=False)


def build(root):
    root = Path(root).resolve()
    protocol, _, _ = read_metadata(local_path(root, PROTOCOL))
    if protocol['features'] != list(NAMES) or protocol['training_enabled'] or protocol['orders_enabled']:
        raise ValueError('P2_FEATURE_PROTOCOL_INVALID')
    metadata, meta_sha, _ = read_metadata(local_path(root, SOURCE+'/manifest.json'))
    if metadata.get('source') != 'Exness MT5 XAUUSD M1' or metadata.get('state') != 'SAVED_UNVALIDATED':
        raise ValueError('P2_FEATURE_BAR_SOURCE_MISMATCH')
    bars = load_array(local_path(root, SOURCE+'/bars.npz'), metadata['sha256'], 'bars')
    quality = summarize(bars, datetime.fromisoformat(metadata['requested_from']),
                        datetime.fromisoformat(metadata['requested_until_exclusive']))
    if (not len(bars) or any(quality[k] for k in ('invalid_rows','duplicate_or_regressing_times','out_of_requested_range'))
            or np.any(bars['time']%60)):
        raise ValueError('P2_FEATURE_INVALID_BARS')
    tick_path = 'data/p2/market/independent_v1/manifest.json'
    ticks_meta, tick_sha, _ = read_metadata(local_path(root, tick_path))
    if (ticks_meta.get('selection') != 'CONTIGUOUS_CALENDAR_BROKER_ONLY'
            or ticks_meta.get('current_specification_only',{}).get('broker') != 'Exness'):
        raise ValueError('P2_FEATURE_TICK_SOURCE_MISMATCH')
    groups = {}
    for page in sorted(ticks_meta['pages'], key=lambda p:p['requested_from_utc']):
        if page['rows']>=1000: groups.setdefault(page['requested_from_utc'][:7], []).append(page)
    pages = {p['file']:p for group in groups.values() for p in (group[0],group[-1])}
    if not 1<=len(pages)<=24: raise ValueError('P2_FEATURE_SAMPLE_BOUND')
    binding = dict(protocol_digest=digest(protocol), bar_sha256=metadata['sha256'],
                   bar_manifest_sha256=meta_sha, tick_manifest_sha256=tick_sha,
                   tick_pages={name:p['sha256'] for name,p in pages.items()})
    with WriterLock(local_path(root, '.secrets/p2/market_features.lock')):
        target = local_path(root, OUTPUT+'/binding.json')
        if target.exists():
            saved, _, _ = read_metadata(target)
            if saved != binding: raise ValueError('P2_FEATURE_BINDING_CHANGED')
        else: atomic_json(target, binding)
        samples = []
        for name,page in pages.items():
            if not re.fullmatch(r'p[0-9]{4}\.npz', name): raise ValueError('P2_FEATURE_PAGE_NAME')
            ticks = load_array(local_path(root, 'data/p2/market/independent_v1/'+name),page['sha256'],'ticks')
            samples.append(tick_minutes(ticks))
        clock = alignment(bars,samples,protocol['alignment']['candidate_offsets_minutes'],
                          float(ticks_meta['current_specification_only']['point'])*1.5)
        values,resets = compute_features(bars)
        # Raw bar time stays raw: agreement with another historical feed is not
        # evidence of original receipt or absolute UTC throughout the year.
        temporary = local_path(root, OUTPUT+'/features.npz.tmp')
        with temporary.open('wb') as stream:
            np.savez_compressed(stream, source_open_epoch=bars['time'],
                                reconstructed_close_epoch=bars['time']+60, values=values,
                                feature_names=np.array(NAMES))
        archive = local_path(root, OUTPUT+'/features.npz'); replace_with_retry(temporary,archive)
        report = dict(status='EXPLORATORY_FEATURES_BUILT_NOT_TRAINING_READY', rows=len(bars),
                      complete_feature_rows=int(np.isfinite(values).all(axis=1).sum()),
                      missing_by_feature={name:int(np.isnan(values[:,i]).sum()) for i,name in enumerate(NAMES)},
                      history_resets=resets, sampled_tick_pages=len(pages), alignment=clock,
                      source_quality=quality, original_live_receipt_known=False,
                      source_retrieved_at=metadata['received_at'], protocol_version=protocol['version'],
                      generated_at=datetime.now(UTC).isoformat(), feature_sha256=hashlib.sha256(archive.read_bytes()).hexdigest(),
                      orders_sent=0, training_fits=0, training_ready=False,
                      limits=protocol['known_limitations'])
        atomic_json(local_path(root, OUTPUT+'/report.json'),report)
        temporary = local_path(root, OUTPUT+'/index.html.tmp'); temporary.write_text(render(report),encoding='utf-8')
        replace_with_retry(temporary,local_path(root, OUTPUT+'/index.html'))
    return report
