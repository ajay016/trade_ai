"""Publish new concept cells with bounded Windows sharing-violation retries.

The frozen older experiment writers are not modified. Retry only a directory
rename after PermissionError, never fitting, scoring, overwriting or deleting.
"""

import time
from tempfile import TemporaryDirectory

import joblib
import numpy as np

from trading_app.decision_episodes.chart_dataset import _write_json, file_hash
from trading_app.decision_episodes.forecast_metrics import conditions, score


def publish_directory(temporary, target, *, attempts=21, delay=.25):
    for attempt in range(attempts):
        if target.exists():
            raise FileExistsError(f'will not overwrite existing cell: {target}')
        try:
            temporary.rename(target)
            return
        except PermissionError:
            if attempt+1 == attempts:
                raise
            time.sleep(delay)


def save_cell(parent, name, request_hash, y, q, p, times, scale, efficiency, fit_scale,
              metadata, model=None, fit_times=None):
    """Same cell format/math as original writer; only rename retry differs."""
    target = parent/name
    with TemporaryDirectory(prefix='.partial-concept-', dir=parent) as name:
        from pathlib import Path
        tmp = Path(name)
        np.savez_compressed(tmp/'predictions.npz', y=y, q=q, p=p, time=times)
        metrics = {'overall': score(y, q, p), 'conditions': {}, **metadata}
        for condition, mask in conditions(times, scale, efficiency, fit_scale).items():
            n = int(mask.sum())
            metrics['conditions'][condition] = score(y[mask], q[mask], p[mask]) if n >= 100 else {'rows': n, 'status': 'SPARSE_NOT_SCORED'}
        if model is not None:
            joblib.dump(model, tmp/'model.joblib', compress=3)
            np.save(tmp/'fit_times.npy', fit_times, allow_pickle=False)
        _write_json(tmp/'metrics.json', metrics)
        _write_json(tmp/'manifest.json', {'request_sha256': request_hash, 'files': {p.name: file_hash(p) for p in tmp.iterdir()}})
        publish_directory(tmp, target)
