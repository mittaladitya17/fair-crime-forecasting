"""Why does the model make mistakes? Refits both models per city and writes results/analysis_<city>.json.

1. error by how busy a cell is, against the error that remains even if the forecast rate were exact (Poisson noise)
2. error and bias by income group, and the part of Fair Hawkes' extra error that comes from over-predicting the total
3. ablations: the accuracy-only model without context covariates, without neighbors, without the 52-week level
"""
import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy.stats import poisson

sys.path.insert(0, str(Path(__file__).parent))
from data import ROOT, CityData  # noqa: E402
from hawkes import FairHawkes  # noqa: E402
from metrics import evaluate  # noqa: E402


def poisson_mae(lam):
    """E|Y - lam| for Y ~ Poisson(lam): the error left when the rate is exactly right."""
    m = np.floor(lam)
    return 2 * lam * poisson.pmf(m, lam)


def fit(d, X, eta=0.0):
    t = time.time()
    m = FairHawkes(eta=eta, n_iter=150).fit(d, X, d.group_income)
    sec = time.time() - t
    return m.predict(X)[0], sec


def run(city):
    d = CityData(city)
    X, names = d.background_X()
    y, te = d.targets(), ~d.is_train_t
    val = d.is_train_t & np.asarray(d.weeks[:-1] >= np.datetime64("2023-01-01"))
    eta = json.loads((ROOT / "results" / f"{city}.json").read_text())["eta_fair"]
    P, sec = fit(d, X)
    F, sec_f = fit(d, X, eta)
    Y, p, f = y[:, te], P[:, te], F[:, te]
    out = {"fit_seconds": {"hawkes": sec, "fair": sec_f}, "MAE": float(abs(p - Y).mean()),
           "MAE_fair": float(abs(f - Y).mean()), "poisson_floor": float(poisson_mae(p).mean()),
           "dispersion": float(((Y - p) ** 2).sum() / p.sum())}
    # 1. by activity level, defined on training years only
    level = y[:, d.is_train_t].mean(1)
    q = np.quantile(level, [0, .5, .9, 1])
    bins = {"quiet (bottom 50%)": level <= q[1], "middle (50-90%)": (level > q[1]) & (level <= q[2]),
            "busy (top 10%)": level > q[2]}
    tot = abs(p - Y).sum()
    out["by_level"] = {k: {"mean_count": float(Y[m].mean()), "MAE": float(abs(p - Y)[m].mean()),
                           "floor": float(poisson_mae(p[m]).mean()), "error_share": float(abs(p - Y)[m].sum() / tot),
                           "rel": float(abs(p - Y)[m].sum() / Y[m].sum())} for k, m in bins.items()}
    worst = np.sort(abs(p - Y).ravel())[::-1]
    out["top1pct_error_share"] = float(worst[:len(worst) // 100].sum() / tot)
    # 2. by income group, and total over-prediction of the fair model (scale learned on 2023 only)
    out["by_income"] = {g: {"actual": float(Y[m].mean()), "hawkes": float(p[m].mean()), "fair": float(f[m].mean()),
                            "MAE": float(abs(p - Y)[m].mean()), "MAE_fair": float(abs(f - Y)[m].mean())}
                        for g in ("low", "mid", "high") for m in [d.group_income == g]}
    out["total_ratio"] = {"hawkes": float(p.sum() / Y.sum()), "fair": float(f.sum() / Y.sum())}
    s = y[:, val].sum() / F[:, val].sum()
    out["fair_rescaled"] = {"scale_2023": float(s), "MAE": float(abs(s * f - Y).mean())}
    # 3. ablations
    ix = {n: i for i, n in enumerate(names)}
    keep = [ix[n] for n in ("intercept", "log_longrun_rate", "sin_woy", "cos_woy")]
    abl = {"full": evaluate(p, Y, d.group_income)}
    abl["no_context"] = evaluate(fit(d, X[:, :, keep])[0][:, te], Y, d.group_income)
    nolong = [i for n, i in ix.items() if n != "log_longrun_rate"]
    abl["no_longrun"] = evaluate(fit(d, X[:, :, nolong])[0][:, te], Y, d.group_income)
    d.Ynb = np.zeros_like(d.Ynb)
    abl["no_neighbors"] = evaluate(fit(d, X)[0][:, te], Y, d.group_income)
    out["ablation"] = {k: {m: v[m] for m in ("MAE", "RMSE", "PoissonDev", "HitRate")} for k, v in abl.items()}
    (ROOT / "results" / f"analysis_{city}.json").write_text(json.dumps(out, indent=1))
    print("done", city, flush=True)


if __name__ == "__main__":
    for c in sys.argv[1:] or ["seattle", "chicago", "nyc"]:
        run(c)
