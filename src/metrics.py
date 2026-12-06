"""Accuracy, hotspot and fairness metrics on test rows (cell x week forecasts)."""
import numpy as np

TOP = 0.10  # flag the top 10% of cells each week (a typical patrol budget)


def flags(pred, top=TOP):
    """Boolean (N, W): the top `top` share of cells in each week by forecast."""
    k = max(1, int(round(top * pred.shape[0])))
    order = np.argsort(-pred, axis=0, kind="stable")
    f = np.zeros_like(pred, dtype=bool)
    np.put_along_axis(f, order[:k], True, axis=0)
    return f


def evaluate(pred, y, groups, top=TOP):
    """pred, y: (N cells, W test weeks). groups: (N,) labels such as 'low'/'mid'/'high'."""
    pred = np.maximum(pred, 1e-6)
    err = pred - y
    dev = 2 * np.where(y > 0, y * np.log(np.maximum(y, 1e-12) / pred), 0) - 2 * (y - pred)
    f = flags(pred, top)
    hit = (y * f).sum() / y.sum()
    out = {"MAE": float(np.abs(err).mean()), "RMSE": float(np.sqrt((err ** 2).mean())),
           "PoissonDev": float(dev.mean()), "HitRate": float(hit), "PAI": float(hit / top)}
    flag_rate, crime_share, flag_share, bias = {}, {}, {}, {}
    for g in np.unique(groups):
        m = groups == g
        flag_rate[g] = float(f[m].mean())
        flag_share[g] = float(f[m].sum() / f.sum())
        crime_share[g] = float(y[m].sum() / y.sum())
        bias[g] = float(err[m].mean())
    out["flag_rate"], out["flag_share"], out["crime_share"], out["bias"] = flag_rate, flag_share, crime_share, bias
    if "low" in flag_rate and "high" in flag_rate:
        # how many times more often a low-income cell is flagged than a high-income cell
        out["FlagRatio_low_high"] = float(flag_rate["low"] / max(flag_rate["high"], 1e-9))
        # flag share relative to crime share for low-income cells (>1 = flagged beyond its recorded crime)
        out["OverFlag_low"] = float(flag_share["low"] / crime_share["low"])
        # ratio of recorded crime per cell (low vs high), the 'data' disparity the flags start from
        out["CrimeRatio_low_high"] = float((y[groups == "low"].mean()) / max(y[groups == "high"].mean(), 1e-9))
    return out
