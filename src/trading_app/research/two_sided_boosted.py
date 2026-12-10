"""Fixed-complexity nonlinear LONG/SHORT forecast models."""

from __future__ import annotations

import os
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

# Keep Windows process discovery deterministic and avoid unnecessary worker
# startup for these deliberately small, single-process research fits.
os.environ.setdefault("LOKY_MAX_CPU_COUNT", "1")

from sklearn.ensemble import (  # noqa: E402
    HistGradientBoostingClassifier,
    HistGradientBoostingRegressor,
)

from trading_app.research.two_sided_linear import TwoSidedPredictions


@dataclass(frozen=True, slots=True)
class BoostedConfig:
    """One bounded model configuration, not a hyperparameter search."""

    max_iter: int = 120
    learning_rate: float = 0.05
    max_leaf_nodes: int = 15
    min_samples_leaf: int = 200
    l2_regularization: float = 1.0
    random_state: int = 0

    def __post_init__(self) -> None:
        if self.max_iter <= 0 or self.max_leaf_nodes < 2 or self.min_samples_leaf <= 0:
            raise ValueError("boosted iteration, leaf, and sample limits must be positive")
        if self.learning_rate <= 0 or self.l2_regularization < 0:
            raise ValueError("boosted learning rate must be positive and L2 cannot be negative")


@dataclass(frozen=True, slots=True)
class BoostedSideModel:
    """Serializable expected-net regressor and positive-utility classifier."""

    regressor: HistGradientBoostingRegressor
    classifier: HistGradientBoostingClassifier
    residual_mae_ticks: float
    training_rows: int

    def predict(
        self, values: NDArray[np.float64]
    ) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
        expected_net = np.asarray(self.regressor.predict(values), dtype=np.float64)
        positive_probability = np.asarray(
            self.classifier.predict_proba(values)[:, 1], dtype=np.float64
        )
        return expected_net, positive_probability


def train_boosted_side_model(
    values: NDArray[np.float64],
    target_net_ticks: NDArray[np.float64],
    *,
    config: BoostedConfig,
) -> BoostedSideModel:
    """Fit one side using only the chronological TRAIN rows supplied."""

    if values.ndim != 2 or target_net_ticks.shape != (len(values),):
        raise ValueError("boosted side training shapes do not match")
    if not len(values) or not np.all(np.isfinite(values)) or not np.all(
        np.isfinite(target_net_ticks)
    ):
        raise ValueError("boosted side training data is empty or non-finite")
    positive = (target_net_ticks > 0).astype(np.int8)
    if len(np.unique(positive)) != 2:
        raise ValueError("boosted probability model requires both target classes")
    common = {
        "learning_rate": config.learning_rate,
        "max_iter": config.max_iter,
        "max_leaf_nodes": config.max_leaf_nodes,
        "min_samples_leaf": config.min_samples_leaf,
        "l2_regularization": config.l2_regularization,
        "early_stopping": False,
        "random_state": config.random_state,
    }
    regressor = HistGradientBoostingRegressor(loss="squared_error", **common)
    classifier = HistGradientBoostingClassifier(loss="log_loss", **common)
    regressor.fit(values, target_net_ticks)
    classifier.fit(values, positive)
    fitted = np.asarray(regressor.predict(values), dtype=np.float64)
    return BoostedSideModel(
        regressor=regressor,
        classifier=classifier,
        residual_mae_ticks=float(np.mean(np.abs(target_net_ticks - fitted))),
        training_rows=len(values),
    )


def predict_two_sided_boosted(
    long_model: BoostedSideModel,
    short_model: BoostedSideModel,
    values: NDArray[np.float64],
) -> TwoSidedPredictions:
    """Forecast each side independently before deterministic arbitration."""

    long_net, long_probability = long_model.predict(values)
    short_net, short_probability = short_model.predict(values)
    return TwoSidedPredictions(
        long_expected_net=long_net,
        short_expected_net=short_net,
        long_positive_probability=long_probability,
        short_positive_probability=short_probability,
    )
