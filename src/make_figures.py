"""Figures and summary tables for the slides and final report, from results/<city>.json."""
import json
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RES, FIG = ROOT / "results", ROOT / "results" / "figures"
CITIES = ["chicago", "nyc", "seattle"]
NAMES = {"chicago": "Chicago", "nyc": "New York City", "seattle": "Seattle"}
COL = {"chicago": "#0072B2", "nyc": "#D55E00", "seattle": "#009E73"}
MODELS = ["HistAvg", "KDE", "XGBoost", "LSTM", "Hawkes", "FairHawkes"]
LABEL = {"HistAvg": "Hist. avg", "KDE": "KDE", "XGBoost": "XGBoost", "LSTM": "LSTM", "Hawkes": "Hawkes (ours)",
         "FairHawkes": "Fair Hawkes (ours)"}
GREY, INK = "#9a9a9a", "#222222"

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.edgecolor": "#888", "axes.titlesize": 10,
                     "axes.titleweight": "bold", "savefig.dpi": 220, "savefig.bbox": "tight"})


def load():
    return {c: json.loads((RES / f"{c}.json").read_text()) for c in CITIES}


def tradeoff(R):
    fig, axes = plt.subplots(1, 3, figsize=(10, 3.1))
    for ax, c in zip(axes, CITIES):
        sw = R[c]["hawkes_sweep"]
        x = [s["FlagRatio_low_high"] for s in sw]
        y = [100 * s["HitRate"] for s in sw]
        ax.plot(x, y, "-o", color=COL[c], ms=4, lw=1.6, label="Hawkes, η sweep")
        for s, xi, yi in zip(sw, x, y):
            if s["eta"] in (0.0, 0.5, R[c]["eta_fair"], 5.0):
                ax.annotate(f"η={s['eta']:g}", (xi, yi), textcoords="offset points", xytext=(4, 4), fontsize=7.5,
                            color=INK)
        fair = R[c]["models"]["FairHawkes"]
        ax.plot(fair["FlagRatio_low_high"], 100 * fair["HitRate"], "*", color=COL[c], ms=13, mec=INK, mew=0.6,
                label="chosen Fair Hawkes")
        for m, mk in zip(["HistAvg", "KDE", "XGBoost", "LSTM"], ["s", "^", "D", "v"]):
            r = R[c]["models"][m]
            ax.plot(r["FlagRatio_low_high"], 100 * r["HitRate"], mk, color=GREY, ms=5, label=LABEL[m])
        ax.set_title(NAMES[c])
        ax.set_xlabel("Flag ratio, low vs high income (1 = parity)")
        ax.grid(alpha=0.25)
    axes[0].set_ylabel("Hit rate of top-10% cells (%)")
    axes[0].legend(fontsize=7, frameon=False, loc="lower right")
    fig.tight_layout()
    fig.savefig(FIG / "tradeoff.png")
    plt.close(fig)


def shares(R):
    fig, axes = plt.subplots(1, 3, figsize=(10, 2.9), sharey=True)
    groups = ["low", "mid", "high"]
    for ax, c in zip(axes, CITIES):
        h, f = R[c]["models"]["Hawkes"], R[c]["models"]["FairHawkes"]
        xs = np.arange(3)
        ax.bar(xs - 0.27, [100 * h["crime_share"][g] for g in groups], 0.26, color="#cfcfcf", label="share of crime")
        ax.bar(xs, [100 * h["flag_share"][g] for g in groups], 0.26, color=GREY, label="flags: Hawkes (η=0)")
        ax.bar(xs + 0.27, [100 * f["flag_share"][g] for g in groups], 0.26, color=COL[c],
               label=f"flags: Fair Hawkes (η={R[c]['eta_fair']:g})")
        ax.set_xticks(xs, [g + " income" for g in groups])
        ax.set_title(NAMES[c])
        ax.legend(fontsize=7, frameon=False)
        ax.grid(axis="y", alpha=0.25)
    axes[0].set_ylabel("% of test-period total")
    fig.tight_layout()
    fig.savefig(FIG / "flag_shares.png")
    plt.close(fig)


def accuracy(R):
    fig, axes = plt.subplots(1, 3, figsize=(10, 2.8))
    for ax, c in zip(axes, CITIES):
        base = R[c]["models"]["HistAvg"]["MAE"]
        v = [100 * (R[c]["models"][m]["MAE"] / base - 1) for m in MODELS]
        cols = [COL[c] if m in ("Hawkes", "FairHawkes") else GREY for m in MODELS]
        ax.barh(range(len(MODELS)), v, color=cols)
        ax.set_yticks(range(len(MODELS)), [LABEL[m] for m in MODELS] if c == "chicago" else [""] * len(MODELS))
        ax.invert_yaxis()
        ax.axvline(0, color=INK, lw=0.8)
        for i, x in enumerate(v):
            ax.text(x + (0.3 if x >= 0 else -0.3), i, f"{x:+.1f}%", va="center", ha="left" if x >= 0 else "right",
                    fontsize=7.5)
        lo, hi = min(v + [0]), max(v + [0])
        ax.set_xlim(lo - 4, hi + 4)
        ax.set_title(f"{NAMES[c]} (hist. avg MAE {base:.2f})")
        ax.set_xlabel("MAE vs historical average (lower is better)")
    fig.tight_layout()
    fig.savefig(FIG / "accuracy.png")
    plt.close(fig)


def convergence(R):
    fig, ax = plt.subplots(figsize=(4.2, 2.6))
    for c in CITIES:
        h = R[c]["hawkes_sweep"][0]["ll_history"]
        ax.plot(range(1, len(h) + 1), h, color=COL[c], label=NAMES[c])
    ax.set_xlabel("EM iteration")
    ax.set_ylabel("log-likelihood per cell-week")
    ax.legend(frameon=False, fontsize=8)
    ax.grid(alpha=0.25)
    fig.tight_layout()
    fig.savefig(FIG / "em_convergence.png")
    plt.close(fig)


def summary(R):
    rows = {}
    for c in CITIES:
        for m in MODELS:
            r = R[c]["models"][m]
            rows.setdefault(m, {})[c] = {k: r[k] for k in ("MAE", "RMSE", "PoissonDev", "HitRate", "PAI",
                                                          "FlagRatio_low_high", "OverFlag_low", "CrimeRatio_low_high")}
            rows[m][c]["race_flag_rate"] = r["race_flag_rate"]
    out = {"table": rows, "eta_fair": {c: R[c]["eta_fair"] for c in CITIES},
           "params": {c: {k: R[c]["models"][k]["params"] for k in ("Hawkes", "FairHawkes")} for c in CITIES},
           "info": {c: R[c]["info"] for c in CITIES},
           "sweep": {c: [{k: s[k] for k in ("eta", "MAE", "HitRate", "FlagRatio_low_high", "OverFlag_low",
                                            "val_OverFlag_low", "val_HitRate")} for s in R[c]["hawkes_sweep"]] for c in CITIES}}
    (RES / "summary.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    FIG.mkdir(parents=True, exist_ok=True)
    R = load()
    tradeoff(R)
    shares(R)
    accuracy(R)
    convergence(R)
    summary(R)
    print("figures written to", FIG)
