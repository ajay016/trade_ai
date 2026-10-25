"""Bounded numerical market forecasts; no positions, broker or order access."""

import warnings
from dataclasses import dataclass

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression, Ridge

GROUPS = {'BASIC': ('BASIC',), 'GRAPH': ('BASIC', 'GRAPH'), 'SETUP': ('BASIC', 'GRAPH', 'SETUP')}
MODEL_SETTINGS = {
    'ridge_alpha': 1000.0, 'logistic_C': 0.01, 'linear_max_iter': 500,
    'tree_max_iter': 60, 'tree_learning_rate': 0.05, 'tree_leaf_nodes': 7,
    'tree_min_samples_leaf': 200, 'tree_l2': 10.0, 'seed': 1729,
}


class Encoder:
    """FIT-only column selection, median imputation, scaling and category encoding."""

    def fit(self, X, schema, group):
        self.rules = []
        for j, column in enumerate(schema):
            if column['group'] not in GROUPS[group]:
                continue
            v = X[:, j]
            finite = np.isfinite(v)
            if not finite.any():
                continue
            if column['categories']:
                # IDs are nominal categories, not ascending trading strength.
                for category in np.unique(v[finite]):
                    indicator = v == category
                    if indicator.any() and not indicator.all():
                        self.rules.append(('category', j, float(category), 1.0))
            else:
                median = float(np.median(v[finite]))
                scale = float(np.std(v[finite], dtype=np.float64))
                if scale > 1e-12:
                    self.rules.append(('numeric', j, median, scale))
            if not finite.all():
                self.rules.append(('missing', j, 0.0, 1.0))
        if not self.rules:
            raise ValueError('no usable FIT features')
        return self

    def transform(self, X):
        out = np.empty((len(X), len(self.rules)), dtype=np.float32)
        for i, (kind, j, center, scale) in enumerate(self.rules):
            v = X[:, j]
            if kind == 'category':
                out[:, i] = v == center
            elif kind == 'missing':
                out[:, i] = ~np.isfinite(v)
            else:
                out[:, i] = np.clip((np.where(np.isfinite(v), v, center)-center)/scale, -10, 10)
        return out


def logit(p):
    p = np.clip(p, .001, .999)
    return np.log(p/(1-p)).reshape(-1, 1)


@dataclass
class ForecastModel:
    encoder: Encoder
    regressors: list
    classifier: object
    prior: float
    residual_quantiles: np.ndarray
    calibrator: object

    def raw(self, X):
        z = self.encoder.transform(X)
        if len(self.regressors) == 1:
            point = self.regressors[0].predict(z)
        else:
            point = np.column_stack([m.predict(z) for m in self.regressors])
        p = self.classifier.predict_proba(z)[:, 1] if self.classifier is not None else np.full(len(X), self.prior)
        return point, p

    def predict(self, X, scale):
        point, p = self.raw(X)
        q = (point[:, :, None] + self.residual_quantiles[None, :, :]) * scale[:, None, None]
        # These are marginal uncertainty bands, not a joint price trajectory.
        q[:, 1:, :] = np.maximum(q[:, 1:, :], 0)
        if self.calibrator is not None:
            p = self.calibrator.predict_proba(logit(p))[:, 1]
        return q, np.clip(p, .001, .999)


def fit_model(family, group, schema, Xfit, yfit, sfit, Xcal, ycal, scal, fit_call, settings=None):
    """Fit on FIT; adjust residual bands and probability mapping on CAL only."""
    settings = settings or MODEL_SETTINGS
    encoder = Encoder().fit(Xfit, schema, group)
    z = encoder.transform(Xfit)
    normalized = yfit / sfit[:, None]
    nonflat = np.abs(yfit[:, 0]) > 1e-9
    labels = (yfit[nonflat, 0] > 0).astype(int)
    prior = float((labels.sum()+1)/(len(labels)+2))
    kwargs = dict(max_iter=settings['tree_max_iter'], learning_rate=settings['tree_learning_rate'],
                  max_leaf_nodes=settings['tree_leaf_nodes'], min_samples_leaf=settings['tree_min_samples_leaf'],
                  l2_regularization=settings['tree_l2'], early_stopping=False, random_state=settings['seed'])
    if family == 'LINEAR':
        reg = Ridge(alpha=settings['ridge_alpha'], solver='lsqr', tol=1e-4, max_iter=settings['linear_max_iter'])
        fit_call(reg, z, normalized)
        regressors = [reg]
        classifier = LogisticRegression(C=settings['logistic_C'], solver='liblinear', max_iter=settings['linear_max_iter'], random_state=settings['seed'])
    elif family == 'TREE':
        regressors = []
        for target in range(3):
            reg = HistGradientBoostingRegressor(loss='absolute_error', **kwargs)
            fit_call(reg, z, normalized[:, target])
            regressors.append(reg)
        classifier = HistGradientBoostingClassifier(**kwargs)
    else:
        raise ValueError('unknown model family')
    if len(np.unique(labels)) == 2:
        fit_call(classifier, z[nonflat], labels)
    else:
        classifier = None
    model = ForecastModel(encoder, regressors, classifier, prior, np.zeros((3, 3)), None)
    point, p = model.raw(Xcal)
    # Scaling by current past volatility permits changing band width. Residual
    # quantiles are calibrated marginally, not claimed distribution-free under drift.
    model.residual_quantiles = np.quantile(ycal/scal[:, None]-point, [.1, .5, .9], axis=0).T
    mask = np.abs(ycal[:, 0]) > 1e-9
    labels = (ycal[mask, 0] > 0).astype(int)
    if len(np.unique(labels)) == 2:
        model.calibrator = LogisticRegression(C=1.0, solver='lbfgs', max_iter=500)
        fit_call(model.calibrator, logit(p[mask]), labels)
    return model


def fit_checked(estimator, X, y):
    """A failed convergence check must not masquerade as a completed candidate."""
    with warnings.catch_warnings():
        warnings.simplefilter('error', ConvergenceWarning)
        estimator.fit(X, y)


def baseline_forecasts(yfit, scale_fit, scale_val, momentum_val):
    normalized = yfit/scale_fit[:, None]
    q = np.quantile(normalized, [.1, .5, .9], axis=0).T
    nonflat = np.abs(yfit[:, 0]) > 1e-9
    prior = float(((yfit[nonflat, 0] > 0).sum()+1)/(nonflat.sum()+2))
    empirical = np.broadcast_to(q, (len(scale_val), 3, 3)).copy()*scale_val[:, None, None]
    zero = empirical.copy()
    zero[:, 0, 0] = np.minimum(zero[:, 0, 0], 0)
    zero[:, 0, 1] = 0
    zero[:, 0, 2] = np.maximum(zero[:, 0, 2], 0)
    momentum = zero.copy()
    momentum[:, 0, :] += momentum_val[:, None]
    # A weak fixed directional probability, not an optimized confidence claim.
    mp = np.where(momentum_val > 0, .55, np.where(momentum_val < 0, .45, prior))
    return {'EMPIRICAL': (empirical, np.full(len(scale_val), prior)),
            'ZERO': (zero, np.full(len(scale_val), prior)), 'MOMENTUM': (momentum, mp)}
