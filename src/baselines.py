"""Four baselines. Each returns forecasts P[i, t] for target week t+1 (same shape as data.targets())."""
import numpy as np
import pandas as pd
from scipy.ndimage import gaussian_filter


def rolling_mean(Y, w):
    """M[:, t] = mean of Y[:, t-w+1 .. t] (shorter window at the start)."""
    N, T = Y.shape
    cs = np.concatenate([np.zeros((N, 1)), np.cumsum(Y, axis=1)], axis=1)
    t = np.arange(T - 1)
    lo = np.maximum(0, t - w + 1)
    return (cs[:, t + 1] - cs[:, lo]) / (t + 1 - lo)


def historical_average(d, w=4):
    return rolling_mean(d.Y, w)


def kde_hotspot(d, bandwidths=(0.5, 1.0, 1.5, 2.0, 3.0), window=52):
    """Gaussian kernel density of the last `window` weeks of crime, bandwidth (in cells) picked on training weeks."""
    base = rolling_mean(d.Y, window)
    gx, gy = d.gx - d.gx.min(), d.gy - d.gy.min()
    img = np.zeros((gx.max() + 1, gy.max() + 1, base.shape[1]))
    img[gx, gy] = base
    mask = np.zeros(img.shape[:2])
    mask[gx, gy] = 1
    y, tr = d.targets(), d.is_train_t
    best = None
    for h in bandwidths:
        sm = gaussian_filter(img, sigma=(h, h, 0), mode="constant")[gx, gy]
        sm *= base.sum(0, keepdims=True) / np.maximum(sm.sum(0, keepdims=True), 1e-9)  # keep each week's total
        mae = np.abs(sm[:, tr] - y[:, tr]).mean()
        if best is None or mae < best[0]:
            best = (mae, h, sm)
    return best[2], {"bandwidth_cells": best[1]}


def tabular_features(d, X, names):
    """Per-row feature matrix for XGBoost: recent lags, rolling means, neighbors, background covariates."""
    Y, Ynb = d.Y, d.Ynb
    T1 = d.T - 1
    cols = {f"lag{k}": np.concatenate([np.zeros((d.N, k)), Y[:, :T1 - k]], axis=1) for k in range(4)}
    cols.update({"mean4": rolling_mean(Y, 4), "mean12": rolling_mean(Y, 12), "mean52": rolling_mean(Y, 52),
                 "nb_lag0": Ynb[:, :T1], "nb_mean4": rolling_mean(Ynb, 4), "nb_mean52": rolling_mean(Ynb, 52)})
    F = np.stack(list(cols.values()), axis=2)
    F = np.concatenate([F, X[:, :, 1:]], axis=2)  # drop intercept
    return F, list(cols) + names[1:]


def xgboost_model(d, X, names, burn_in=12, seed=0):
    import xgboost as xgb
    F, fn = tabular_features(d, X, names)
    y = d.targets()
    rows = np.zeros_like(y, dtype=bool)
    rows[:, burn_in:] = d.is_train_t[None, burn_in:]
    model = xgb.XGBRegressor(objective="count:poisson", n_estimators=400, max_depth=6, learning_rate=0.05,
                             subsample=0.8, colsample_bytree=0.8, tree_method="hist", random_state=seed, n_jobs=-1)
    model.fit(F[rows], y[rows])
    P = model.predict(F.reshape(-1, F.shape[2])).reshape(y.shape)
    imp = dict(sorted(zip(fn, map(float, model.feature_importances_)), key=lambda kv: -kv[1])[:8])
    return P, {"top_features": imp}


def lstm_model(d, X, seq=16, hidden=32, epochs=4, max_rows=400_000, burn_in=16, seed=0):
    import torch
    import torch.nn as nn
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    Y = np.log1p(d.Y).astype(np.float32)
    Ynb = np.log1p(d.Ynb / 8).astype(np.float32)
    seqs = np.stack([Y, Ynb], axis=2)  # (N, T, 2)
    side = X[:, :, 1:].astype(np.float32)
    y = d.targets().astype(np.float32)

    def batch(ii, tt):
        idx = tt[:, None] + np.arange(-seq + 1, 1)[None, :]
        s = seqs[ii[:, None], np.clip(idx, 0, None)] * (idx >= 0)[..., None]
        return torch.from_numpy(s), torch.from_numpy(side[ii, tt]), torch.from_numpy(y[ii, tt])

    class Net(nn.Module):
        def __init__(self):
            super().__init__()
            self.rnn = nn.LSTM(2, hidden, batch_first=True)
            self.head = nn.Sequential(nn.Linear(hidden + side.shape[2], 32), nn.ReLU(), nn.Linear(32, 1))

        def forward(self, s, z):
            h = self.rnn(s)[0][:, -1]
            return self.head(torch.cat([h, z], 1)).squeeze(1)  # log-rate

    net = Net()
    opt = torch.optim.Adam(net.parameters(), lr=2e-3)
    tr_i, tr_t = np.nonzero(np.broadcast_to(d.is_train_t[None, :], y.shape) &
                            (np.arange(y.shape[1]) >= burn_in)[None, :])
    if len(tr_i) > max_rows:
        pick = rng.choice(len(tr_i), max_rows, replace=False)
        tr_i, tr_t = tr_i[pick], tr_t[pick]
    loss_fn = nn.PoissonNLLLoss(log_input=True)
    for ep in range(epochs):
        perm = rng.permutation(len(tr_i))
        tot = 0.0
        for b in range(0, len(perm), 2048):
            p = perm[b:b + 2048]
            s, z, t = batch(tr_i[p], tr_t[p])
            opt.zero_grad()
            loss = loss_fn(net(s, z), t)
            loss.backward()
            opt.step()
            tot += loss.item() * len(p)
        print(f"    lstm epoch {ep + 1}: train poisson nll {tot / len(perm):.4f}", flush=True)
    P = np.zeros_like(y)
    net.eval()
    with torch.no_grad():
        ii, tt = np.nonzero(np.ones_like(y, dtype=bool))
        for b in range(0, len(ii), 50_000):
            s, z, _ = batch(ii[b:b + 50_000], tt[b:b + 50_000])
            P[ii[b:b + 50_000], tt[b:b + 50_000]] = torch.exp(net(s, z)).numpy()
    return P, {"epochs": epochs, "train_rows": int(len(tr_i))}
