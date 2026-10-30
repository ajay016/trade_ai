"""S2 fixed sequence models. Import Torch only for the explicitly requested experiment."""

import time
from dataclasses import dataclass

import numpy as np
from sklearn.linear_model import LogisticRegression, Ridge

from trading_app.decision_episodes.forecast_models import fit_checked, logit
from trading_app.decision_episodes.sequence_windows import EXPERIMENT, FRAMES, batch_windows


def torch_runtime():
    import torch
    torch.set_num_threads(EXPERIMENT['threads'])
    torch.use_deterministic_algorithms(True)
    return torch


def make_tcn(seed):
    """Left-only convolutions cannot read later positions inside a window."""
    torch = torch_runtime()
    nn = torch.nn
    torch.manual_seed(seed)
    spec = EXPERIMENT['tcn']

    class Block(nn.Module):
        def __init__(self, inputs, dilation):
            super().__init__()
            self.left = dilation*(spec['kernel_size']-1)
            self.first = nn.Conv1d(inputs, 32, 3, dilation=dilation)
            self.second = nn.Conv1d(32, 32, 3, dilation=dilation)
            self.shortcut = nn.Conv1d(inputs, 32, 1) if inputs != 32 else nn.Identity()
            self.drop = nn.Dropout(spec['dropout'])

        def forward(self, x):
            z = self.drop(torch.relu(self.first(torch.nn.functional.pad(x, (self.left, 0)))))
            z = self.drop(torch.relu(self.second(torch.nn.functional.pad(z, (self.left, 0)))))
            return torch.relu(z+self.shortcut(x))

    class Network(nn.Module):
        def __init__(self):
            super().__init__()
            self.branches = nn.ModuleList([nn.Sequential(*[
                Block(7 if i == 0 else 32, d) for i, d in enumerate(spec['dilations'])]) for _ in FRAMES])
            self.head = nn.Linear(64, 12)

        def forward(self, windows):
            embeddings = []
            for branch, x in zip(self.branches, windows):
                # Biases must not turn a wholly missing frame into fake evidence.
                present = (x[:, :, 6].sum(dim=1) > 0).to(x.dtype)[:, None]
                embeddings.append(branch(x.transpose(1, 2))[:, :, -1]*present)
            return self.head(torch.cat(embeddings, dim=1)).reshape(-1, 3, 4)

    model = Network()
    if sum(p.numel() for p in model.parameters()) != spec['parameter_count']:
        raise ValueError('frozen TCN parameter count changed')
    return model


def masked_loss(prediction, target, valid, nonflat=None):
    """Invalid horizons and flat endpoints never contribute artificial labels."""
    torch = torch_runtime()
    safe = torch.where(valid[:, :, None], target, torch.zeros_like(target))
    losses = []
    for h in range(3):
        for j in range(3):
            if valid[:, h].any():
                losses.append(torch.abs(prediction[valid[:, h], h, j]-safe[valid[:, h], h, j]).mean())
    reg = torch.stack(losses).mean() if losses else prediction.sum()*0
    direction = []
    for h in range(3):
        mask = valid[:, h] & ((safe[:, h, 0].abs() > 1e-9) if nonflat is None else nonflat[:, h])
        if mask.any():
            direction.append(torch.nn.functional.binary_cross_entropy_with_logits(
                prediction[mask, h, 3], (safe[mask, h, 0] > 0).to(prediction.dtype)))
    return reg+(torch.stack(direction).mean() if direction else prediction.sum()*0)


def tensor_batch(sequence, ids, scales):
    torch = torch_runtime()
    return [torch.from_numpy(a) for a in batch_windows(sequence, ids, scales[ids]).values()]


def train_tcn(sequence, ids, scales, y, valid, seed, *, budget, progress, epochs=None):
    torch = torch_runtime()
    model = make_tcn(seed)
    spec = EXPERIMENT['tcn']
    optimizer = torch.optim.AdamW(model.parameters(), lr=spec['learning_rate'], weight_decay=spec['weight_decay'])
    rng = np.random.default_rng(seed)
    losses = []
    model.train()
    for epoch in range(spec['epochs'] if epochs is None else epochs):
        ordered = rng.permutation(ids)  # Shuffle within FIT only, not train/test splitting.
        total, count = 0., 0
        for start in range(0, len(ordered), spec['batch_size']):
            budget()
            batch = ordered[start:start+spec['batch_size']]
            windows = tensor_batch(sequence, batch, scales)
            target = torch.tensor(y[batch]/scales[batch, None, None], dtype=torch.float32)
            mask = torch.tensor(valid[batch], dtype=torch.bool)
            optimizer.zero_grad(set_to_none=True)
            nonflat = torch.tensor(np.abs(y[batch, :, 0]) > 1e-9, dtype=torch.bool)
            loss = masked_loss(model(windows), target, mask, nonflat)
            if not torch.isfinite(loss):
                raise ValueError('nonfinite neural loss')
            loss.backward()
            norm = torch.nn.utils.clip_grad_norm_(model.parameters(), spec['gradient_clip_norm'])
            if not torch.isfinite(norm):
                raise ValueError('nonfinite neural gradient')
            optimizer.step()
            total += loss.item()*len(batch)
            count += len(batch)
        losses.append(total/count)
        progress(epoch+1, losses[-1])
    return model, losses


def predict_tcn(model, sequence, ids, scales, budget=lambda: None):
    torch = torch_runtime()
    model.eval()
    result = []
    with torch.no_grad():
        for start in range(0, len(ids), 256):
            budget()
            out = model(tensor_batch(sequence, ids[start:start+256], scales))
            out[:, :, 3] = torch.sigmoid(out[:, :, 3])
            result.append(out.numpy())
    a = np.concatenate(result)
    if not np.isfinite(a).all():
        raise ValueError('nonfinite neural forecast')
    return a


class LinearSequence:
    def fit(self, X, y, scale, fit_call=fit_checked):
        # Unlike the old chart encoder, sequence prices are NOT clipped.
        sd = X.std(axis=0, dtype=np.float64)
        self.columns = sd > 1e-12
        if not self.columns.any():
            raise ValueError('no nonconstant FIT sequence channels')
        self.mean, self.sd = X[:, self.columns].mean(axis=0, dtype=np.float64), sd[self.columns]
        z = self.transform(X)
        spec = EXPERIMENT['linear']
        self.reg = Ridge(alpha=spec['ridge_alpha'], solver='lsqr', tol=1e-4, max_iter=spec['max_iter'])
        fit_call(self.reg, z, y/scale[:, None])
        mask = np.abs(y[:, 0]) > 1e-9
        labels = (y[mask, 0] > 0).astype(int)
        self.prior = (labels.sum()+1)/(len(labels)+2)
        self.classifier = None
        if len(np.unique(labels)) == 2:
            self.classifier = LogisticRegression(C=spec['logistic_C'], solver='liblinear', max_iter=spec['max_iter'], random_state=1729)
            fit_call(self.classifier, z[mask], labels)
        return self

    def transform(self, X):
        return ((X[:, self.columns]-self.mean)/self.sd).astype(np.float32)

    def raw(self, X):
        z = self.transform(X)
        return self.reg.predict(z), (self.classifier.predict_proba(z)[:, 1] if self.classifier is not None else np.full(len(z), self.prior))


@dataclass
class Calibration:
    residuals: np.ndarray
    classifier: object

    @classmethod
    def fit(cls, point, p, y, scale, fit_call=fit_checked):
        residuals = np.quantile(y/scale[:, None]-point, [.1, .5, .9], axis=0).T
        mask = np.abs(y[:, 0]) > 1e-9
        labels = (y[mask, 0] > 0).astype(int)
        classifier = None
        if len(np.unique(labels)) == 2:
            classifier = LogisticRegression(C=1., solver='lbfgs', max_iter=500)
            fit_call(classifier, logit(p[mask]), labels)
        return cls(residuals, classifier)

    def predict(self, point, p, scale):
        q = (point[:, :, None]+self.residuals)*scale[:, None, None]
        q[:, 1:] = np.maximum(q[:, 1:], 0)
        p = self.classifier.predict_proba(logit(p))[:, 1] if self.classifier is not None else p
        return q, np.clip(p, .001, .999)


def flatten_windows(sequence, ids, scales):
    return np.concatenate([np.concatenate([a.reshape(len(chunk), -1) for a in
        batch_windows(sequence, chunk, scales[chunk]).values()], axis=1)
        for chunk in (ids[i:i+1024] for i in range(0, len(ids), 1024))])


def runtime_smoke():
    """Synthetic backward pass/causality and speed, never real labels or VAL."""
    torch = torch_runtime()
    model = make_tcn(1729)
    windows = [torch.randn(256, length, 7) for _, length in FRAMES.values()]
    for w in windows:
        w[:, :, 6] = 1
    target = torch.randn(256, 3, 3)
    valid = torch.ones(256, 3, dtype=torch.bool)
    optimizer = torch.optim.AdamW(model.parameters(), lr=.001, weight_decay=.01)
    timings, losses = [], []
    for _ in range(6):
        start = time.monotonic()
        optimizer.zero_grad(set_to_none=True)
        loss = masked_loss(model(windows), target, valid)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.)
        optimizer.step()
        timings.append(time.monotonic()-start)
        losses.append(loss.item())
    if not np.isfinite(losses).all():
        raise ValueError('synthetic runtime failed')
    seconds = float(np.median(timings[1:]))
    # Conservative estimate includes all nine fits, validation inference and controls.
    estimate = seconds*79*20*9*1.3+600
    return dict(torch_version=torch.__version__, parameter_count=sum(p.numel() for p in model.parameters()),
                batch_seconds=seconds, projected_total_seconds=estimate, synthetic_losses=losses,
                budget_feasible=estimate <= EXPERIMENT['max_training_elapsed_seconds'], real_data_used=False)
