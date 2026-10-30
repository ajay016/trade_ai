"""S1 causal candle banks and indexed windows; no labels or neural dependency."""

import copy
from datetime import timedelta

import numpy as np

from trading_app.decision_episodes.chart_features import Bar, utc
from trading_app.decision_episodes.forecast_research import SPEC as FORECAST_SPEC

FRAMES = {'M5': (5, 96), 'H1': (60, 48)}
CHANNELS = ['open_relative', 'high_relative', 'low_relative', 'close_relative',
            'log1p_age_in_frame_units', 'log1p_gap_in_frame_units', 'observed_mask']
EXPERIMENT = {
    'version': 'ordered_candle_forecasts_v1',
    'horizons_minutes': [15, 60, 240], 'primary_horizon_minutes': 60,
    'fold_ids': [1, 10, 20], 'max_fit_rows_per_fold': 20000,
    'sampling': 'Evenly spaced chronological FIT indices eligible for at least one horizon; one shared pool; horizon validity masks in every loss/control',
    'calibration_validation': 'Original boundaries/purge; all eligible rows per horizon, no sequence-availability row selection',
    'models': ['LINEAR_SEQUENCE', 'TCN_SEQUENCE'],
    'references': ['ZERO', 'EMPIRICAL', 'MOMENTUM', 'FAIR', 'CAL_PRIOR', 'MATCHED_TREE_GRAPH_CONTEXT'],
    'control': 'Refit fixed C3 WITH configuration on exactly the same shared FIT pool/per-horizon masks; do not compare different training samples',
    'linear': {'ridge_alpha': 1000., 'logistic_C': .01, 'max_iter': 500,
               'encoding': 'Flatten ordered channels, FIT-only constant removal/standardization; no learned time pooling'},
    'tcn': {'branches': 2, 'input_channels': 7, 'channels': 32, 'kernel_size': 3,
            'dilations': [1, 2, 4, 8, 16, 32], 'convolutions_per_block': 2,
            'padding': 'CAUSAL_LEFT_ONLY', 'activation': 'ReLU', 'dropout': .1,
            'residual': '1x1 projection only when channel counts differ',
            'readout': 'Last time step per branch, zero embedding when entire frame absent; concatenate; linear 64-to-12 head',
            'outputs': '3 normalized movement medians and 1 UP logit per horizon; nine regressions/three logits jointly',
            'parameter_count': 70988, 'max_parameters': 100000,
            'optimizer': 'AdamW', 'learning_rate': .001, 'weight_decay': .01,
            'gradient_clip_norm': 1., 'batch_size': 256, 'epochs': 20,
            'loss': 'Mean masked normalized L1 across 9 targets + mean masked binary cross entropy across 3 nonflat directions',
            'seeds': [1729, 1730, 1731], 'neural_training_runs': 9,
            'epoch_selection': 'Fixed final epoch; no validation early stopping or best-seed selection',
            'ensemble': 'Arithmetic mean raw normalized medians/probabilities over all 3 seeds before CAL calibration',
            'batch_order': 'Seeded permutation within FIT only; never randomly split chronology'},
    'scale': copy.deepcopy(FORECAST_SPEC['scale']),
    'calibration': copy.deepcopy(FORECAST_SPEC['uncertainty']),
    'probability_calibration': copy.deepcopy(FORECAST_SPEC['probability']),
    'gates': copy.deepcopy(FORECAST_SPEC['gate']),
    'threads': 2, 'device': 'CPU', 'max_training_elapsed_seconds': 7200,
    'revisions': 0, 'final_test': 'UNASSIGNED_UNOPENED; all inherited data remains inspected DEVELOPMENT',
    'decision': 'Original combined primary gates versus strongest relevant reference; TCN must justify complexity against LINEAR_SEQUENCE; no promotion for range-only/direction-only gains',
}
CONTRACT = {
    'version': 'indexed_observed_candle_sequences_v1',
    'frames': {f: {'minutes': m, 'length': n} for f, (m, n) in FRAMES.items()},
    'channels': CHANNELS, 'historical_role': 'PREVIOUSLY_INSPECTED_DEVELOPMENT_ONLY',
    'time_basis': 'RECONSTRUCTED_COMPLETED_BAR_CLOSE_NOT_LIVE_ARRIVAL',
    'cutoff_inclusive': '2026-07-03T00:00:00+00:00',
    'storage': 'Unique raw completed OHLC candles + global last indices per parent checkpoint; no duplicated rolling windows',
    'ordering': 'Oldest to newest observed candles; no invented intervals or closure classification',
    'missing': 'Left padding zero with observed_mask=0; missing current expected frame hides whole branch; internal bank retained',
    'normalization': '(OHLC-current M1 close)/positive supplied past-volatility scale; no price clipping or validation-fitted transforms',
    'join': 'All parent timestamps, same order; original targets/admission/folds unchanged',
}


class CandleIndex:
    """Preserve unique complete candles across month boundaries and outages."""

    def __init__(self):
        self.banks = {f: [] for f in FRAMES}
        self.previous = None

    def push(self, row):
        checkpoint = utc(row['checkpoint_utc'])
        stamp = int(checkpoint.timestamp())
        if (utc(row['available_at']) != checkpoint or checkpoint.second or checkpoint.microsecond
                or checkpoint.minute % 5 or checkpoint > utc(CONTRACT['cutoff_inclusive'])):
            raise ValueError('invalid sequence checkpoint availability/cadence/cutoff')
        if self.previous is not None and checkpoint <= self.previous:
            raise ValueError('duplicate/unordered sequence checkpoints')
        one = row['values']['M1']
        if one['values'] is None or utc(one['input_end']) != checkpoint or utc(one['available_at']) != checkpoint:
            raise ValueError('current M1 reference unavailable')
        reference = float(one['values']['close'])
        atr = one['values']['atr20']
        atr = np.nan if atr is None else float(atr)
        if not np.isfinite(reference) or reference <= 0 or np.isinf(atr) or (np.isfinite(atr) and atr < 0):
            raise ValueError('invalid reference/volatility')
        last, present = [], []
        for frame, (minutes, _) in FRAMES.items():
            snapshot, bank = row['values'][frame], self.banks[frame]
            values = snapshot['values']
            if values is None:
                if snapshot.get('missing_reason') != 'NO_COMPLETE_EXPECTED_BUCKET':
                    raise ValueError('unexpected missing sequence frame')
                present.append(False)
            else:
                end = utc(snapshot['input_end'])
                if (utc(snapshot['available_at']) != end or end > checkpoint
                        or int(end.timestamp()) != stamp//(minutes*60)*(minutes*60)):
                    raise ValueError('future/stale sequence candle')
                bar = Bar(end-timedelta(minutes=minutes), end,
                          *(float(values[k]) for k in ('open', 'high', 'low', 'close', 'spread_price')),
                          values['tick_volume'])
                if bank and bar.end == bank[-1].end:
                    if bank[-1] != bar:
                        raise ValueError('same complete candle changed')
                elif bank and bar.start < bank[-1].end:
                    raise ValueError('overlapping sequence candles')
                else:
                    bank.append(bar)
                present.append(True)
            last.append(len(bank)-1)
        self.previous = checkpoint
        return stamp, reference, atr, last, present


def batch_windows(data, indices, scales):
    """Build bounded batches, not a multi-GB repeated-history tensor.

    Callers must supply FIT-derived fallback/floor scales; this function never
    estimates statistics from validation. Zero padding is a masked tensor slot,
    not an assertion that a missing market candle had price zero.
    """
    indices = np.asarray(indices)
    scales = np.asarray(scales, dtype=np.float64)
    if (indices.ndim != 1 or indices.dtype.kind not in 'iu' or len(indices) > 4096
            or scales.shape != indices.shape or not np.isfinite(scales).all() or (scales <= 0).any()
            or (indices < 0).any() or (indices >= len(data['time_utc_s'])).any()):
        raise ValueError('invalid sequence batch indices/scales/size')
    result = {}
    checkpoint, ref = data['time_utc_s'][indices], data['reference_bid'][indices]
    for fi, (frame, (minutes, length)) in enumerate(FRAMES.items()):
        last = data['last_index'][indices, fi]
        bank = data['banks'][frame]
        offsets = last[:, None] - np.arange(length-1, -1, -1)[None, :]
        mask = (offsets >= 0) & data['frame_present'][indices, fi, None]
        output = np.zeros((len(indices), length, len(CHANNELS)), dtype=np.float32)
        if len(bank['end_utc_s']) and mask.any():
            selected = np.maximum(offsets, 0)
            ends = bank['end_utc_s'][selected]
            if (ends[mask] > np.broadcast_to(checkpoint[:, None], ends.shape)[mask]).any():
                raise ValueError('future candle in batch')
            values = (bank['ohlc'][selected]-ref[:, None, None])/scales[:, None, None]
            output[:, :, :4] = np.where(mask[:, :, None], values, 0)
            ages = np.maximum(0, checkpoint[:, None]-ends)/(minutes*60)
            prev = np.maximum(selected-1, 0)
            gaps = np.where(selected > 0, np.maximum(0, ends-bank['end_utc_s'][prev]-minutes*60), 0)/(minutes*60)
            output[:, :, 4] = np.where(mask, np.log1p(ages), 0)
            output[:, :, 5] = np.where(mask, np.log1p(gaps), 0)
            output[:, :, 6] = mask
        if not np.isfinite(output).all():
            raise ValueError('nonfinite normalized sequence tensor')
        result[frame] = output
    return result
