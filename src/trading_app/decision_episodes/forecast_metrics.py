"""Forecast scores and conservative development-only decisions, not trade P&L."""

import numpy as np
from sklearn.metrics import roc_auc_score


def score(y, q, p):
    if y.ndim != 2 or y.shape[1] != 3 or q.shape != (len(y), 3, 3) or p.shape != (len(y),):
        raise ValueError('forecast shape mismatch')
    if not len(y) or not all(np.isfinite(a).all() for a in (y, q, p)):
        raise ValueError('empty or nonfinite forecast')
    if (np.diff(q, axis=2) < 0).any() or ((p < 0) | (p > 1)).any():
        raise ValueError('crossing quantiles or invalid probabilities')
    error = y-q[:, :, 1]
    residual = y[:, :, None]-q
    pinball = np.maximum(np.array([.1, .5, .9])*residual, (np.array([.1, .5, .9])-1)*residual)
    mask = np.abs(y[:, 0]) > 1e-9
    actual, prob = y[mask, 0] > 0, p[mask]
    predicted = prob >= .5
    recalls = [float(np.mean(predicted[actual == side] == side)) for side in (False, True) if (actual == side).any()]
    bins, ece = [], 0.0
    for left in np.arange(0, 1, .1):
        selected = (prob >= left) & (prob < left+.1 if left < .89 else prob <= 1)
        n = int(selected.sum())
        if n:
            mean, observed = float(prob[selected].mean()), float(actual[selected].mean())
            ece += n/max(1, len(prob))*abs(mean-observed)
            bins.append({'lower': round(float(left), 1), 'n': n, 'probability': mean, 'observed_up': observed})
    return {'rows': len(y), 'nonflat_rows': int(mask.sum()), 'flat_rows': int((~mask).sum()),
            'mae': np.abs(error).mean(axis=0).tolist(), 'rmse': np.sqrt((error**2).mean(axis=0)).tolist(),
            'pinball': pinball.mean(axis=(0, 2)).tolist(), 'mean_pinball': float(pinball.mean()),
            'coverage80': ((y >= q[:, :, 0]) & (y <= q[:, :, 2])).mean(axis=0).tolist(),
            'width80': (q[:, :, 2]-q[:, :, 0]).mean(axis=0).tolist(),
            'accuracy': float(np.mean(predicted == actual)) if mask.any() else None,
            'balanced_accuracy': float(np.mean(recalls)) if len(recalls) == 2 else None,
            'brier': float(np.mean((prob-actual)**2)) if mask.any() else None,
            'auc': float(roc_auc_score(actual, prob)) if len(recalls) == 2 else None,
            'ece10': ece if mask.any() else None, 'probability_bins': bins}


def conditions(times, volatility, efficiency, fit_volatility):
    hour = (times//3600) % 24
    q1, q2 = np.quantile(fit_volatility, [1/3, 2/3])
    return {'ASIA_00_08': hour < 8, 'LONDON_08_13': (hour >= 8) & (hour < 13),
            'OVERLAP_13_17': (hour >= 13) & (hour < 17), 'NEW_YORK_17_22': (hour >= 17) & (hour < 22),
            'OTHER_22_24': hour >= 22, 'LOW_VOL': volatility <= q1,
            'MID_VOL': (volatility > q1) & (volatility <= q2), 'HIGH_VOL': volatility > q2,
            'PAST_TREND_EFF_GE_0_5': np.isfinite(efficiency) & (efficiency >= .5),
            'PAST_OTHER_EFF_LT_0_5': np.isfinite(efficiency) & (efficiency < .5)}


def weekly_difference_ci(times, difference, seed=1729, iterations=1000):
    # Resample UTC calendar-week blocks, not overlapping five-minute rows.
    weeks = (times//86400+3)//7
    unique, inv = np.unique(weeks, return_inverse=True)
    sums = np.bincount(inv, weights=difference)
    counts = np.bincount(inv)
    rng = np.random.default_rng(seed)
    draws = rng.integers(0, len(unique), size=(iterations, len(unique)))
    means = sums[draws].sum(axis=1)/counts[draws].sum(axis=1)
    return {'weeks': len(unique), 'mean': float(np.mean(difference)),
            'lower95': float(np.quantile(means, .025)), 'upper95': float(np.quantile(means, .975)),
            'interpretation': 'DEVELOPMENT_BLOCK_BOOTSTRAP_NOT_FINAL_TEST_OR_MULTIPLE_SEARCH_CORRECTION'}


def development_gate(candidate, baselines, per_fold, ci):
    best_mae = min(b['mae'][0] for b in baselines.values())
    best_pin = min(b['mean_pinball'] for b in baselines.values())
    best_brier = min(b['brier'] for b in baselines.values())
    checks = {
        'endpoint_mae_improves_2pct': candidate['mae'][0] <= .98*best_mae,
        'all_target_pinball_improves_2pct': candidate['mean_pinball'] <= .98*best_pin,
        'direction_brier_improves_1pct': candidate['brier'] <= .99*best_brier,
        'endpoint_80pct_coverage_each_fold_75_to_85': all(.75 <= f['candidate']['coverage80'][0] <= .85 for f in per_fold),
        'endpoint_mae_beats_best_baseline_in_two_folds': sum(f['candidate']['mae'][0] < min(b['mae'][0] for b in f['baselines'].values()) for f in per_fold) >= 2,
        'balanced_direction_above_half_in_two_folds': sum((f['candidate']['balanced_accuracy'] or 0) > .5 for f in per_fold) >= 2,
        'weekly_ci_positive_at_least_12_weeks': ci['weeks'] >= 12 and ci['lower95'] > 0,
    }
    return {'supported_for_separate_final_test_planning': all(checks.values()), 'checks': checks,
            'endpoint_mae_improvement_fraction': 1-candidate['mae'][0]/best_mae,
            'mean_pinball_improvement_fraction': 1-candidate['mean_pinball']/best_pin,
            'brier_improvement_fraction': 1-candidate['brier']/best_brier}
