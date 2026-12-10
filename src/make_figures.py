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


# ---- versions drawn at the width of one report column, so the text stays readable -----------------
def column_figures(R):
    short = {"chicago": "Chicago", "nyc": "New York City", "seattle": "Seattle"}
    with plt.rc_context({"font.size": 7.5, "axes.titlesize": 8, "axes.labelsize": 7.5, "legend.fontsize": 6.5,
                         "xtick.labelsize": 7, "ytick.labelsize": 7, "savefig.dpi": 300}):
        # accuracy: one panel, grouped by model
        fig, ax = plt.subplots(figsize=(3.35, 2.7))
        ms = MODELS[1:]
        for k, c in enumerate(CITIES):
            base = R[c]["models"]["HistAvg"]["MAE"]
            v = [100 * (R[c]["models"][m]["MAE"] / base - 1) for m in ms]
            pos = np.arange(len(ms)) + (k - 1) * 0.27
            ax.barh(pos, v, 0.25, color=COL[c], label=short[c])
            for x, yy in zip(v, pos):
                ax.text(x + (0.3 if x >= 0 else -0.3), yy, f"{x:+.1f}", va="center", ha="left" if x >= 0 else "right",
                        fontsize=6)
        ax.set_yticks(range(len(ms)), [LABEL[m].replace(" (ours)", "") for m in ms])
        ax.invert_yaxis()
        ax.axvline(0, color=INK, lw=0.8)
        ax.set_xlim(-9, 14)
        ax.set_xlabel("MAE vs historical average, % (lower is better)", fontsize=7)
        fig.legend(*ax.get_legend_handles_labels(), frameon=False, loc="upper center", ncol=3)
        fig.tight_layout(rect=(0, 0, 1, 0.94))
        fig.savefig(FIG / "col_accuracy.png")
        plt.close(fig)
        # trade-off: one row per city
        fig, axes = plt.subplots(3, 1, figsize=(3.35, 4.5))
        for ax, c in zip(axes, CITIES):
            sw = R[c]["hawkes_sweep"]
            ax.plot([s["FlagRatio_low_high"] for s in sw], [100 * s["HitRate"] for s in sw], "-o", color=COL[c], ms=3,
                    lw=1.4, label="Hawkes, η sweep")
            for s in sw:
                if s["eta"] in (0.0, 0.5, R[c]["eta_fair"], 5.0):
                    ax.annotate(f"η={s['eta']:g}", (s["FlagRatio_low_high"], 100 * s["HitRate"]),
                                textcoords="offset points", fontsize=6.5,
                                xytext=(8, -2) if s["eta"] == 5.0 else (4, -9), color=INK)
            f = R[c]["models"]["FairHawkes"]
            ax.plot(f["FlagRatio_low_high"], 100 * f["HitRate"], "*", color=COL[c], ms=11, mec=INK, mew=0.6,
                    label="chosen Fair Hawkes")
            for m, mk in zip(["HistAvg", "KDE", "XGBoost", "LSTM"], ["s", "^", "D", "v"]):
                r = R[c]["models"][m]
                ax.plot(r["FlagRatio_low_high"], 100 * r["HitRate"], mk, color=GREY, ms=4, label=LABEL[m])
            ax.set_title(short[c], loc="left")
            ax.set_ylabel("Hit rate (%)")
            ax.margins(x=0.08, y=0.14)
            ax.grid(alpha=0.25)
        axes[0].legend(frameon=False, loc="lower right", ncol=2)
        axes[-1].set_xlabel("Flag ratio, low vs high income (1 = parity)")
        fig.tight_layout(h_pad=0.6)
        fig.savefig(FIG / "col_tradeoff.png")
        plt.close(fig)
        # shares of crime and flags: one row per city
        fig, axes = plt.subplots(3, 1, figsize=(3.35, 3.4), sharex=True)
        for ax, c in zip(axes, CITIES):
            h, f = R[c]["models"]["Hawkes"], R[c]["models"]["FairHawkes"]
            for k, (src, col, lab) in enumerate([(h["crime_share"], "#cfcfcf", "recorded crime"),
                                                 (h["flag_share"], GREY, "flags, Hawkes"),
                                                 (f["flag_share"], COL[c], "flags, Fair Hawkes")]):
                v = [100 * src[g] for g in ("low", "mid", "high")]
                ax.bar(np.arange(3) + (k - 1) * 0.28, v, 0.27, color=col, label=lab)
                for x, t in zip(np.arange(3) + (k - 1) * 0.28, v):
                    ax.text(x, t + 1, f"{t:.0f}", ha="center", fontsize=6)
            ax.set_title(short[c], loc="left")
            ax.set_ylabel("% of total")
            ax.set_ylim(0, 92)
            ax.legend(frameon=False, loc="upper right", ncol=3, columnspacing=0.6, handlelength=0.8,
                      handletextpad=0.4, fontsize=6)
        axes[-1].set_xticks(range(3), ["low income", "middle income", "high income"])
        fig.tight_layout(h_pad=0.5)
        fig.savefig(FIG / "col_shares.png")
        plt.close(fig)


def pipeline():
    """Schematic of all project steps (Figure 1 of the report)."""
    from matplotlib.patches import FancyBboxPatch
    fig, ax = plt.subplots(figsize=(3.35, 4.55))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 136)
    ax.axis("off")

    def box(x, y, w, h, title, body, fc="#f3f3f3", ec="#777777"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=1.6", fc=fc, ec=ec, lw=0.9))
        ax.text(x + w / 2, y + h - 2.2, title, ha="center", va="top", fontsize=7, fontweight="bold", color=INK)
        ax.text(x + w / 2, y + h - 7.4, body, ha="center", va="top", fontsize=5.7, color=INK, linespacing=1.25)

    def arrow(x0, y0, x1, y1):
        ax.annotate("", (x1, y1), (x0, y0), arrowprops=dict(arrowstyle="-|>", color="#555", lw=1, shrinkA=0, shrinkB=0))

    box(1, 115, 47, 20, "Crime records", "Chicago, NYC, Seattle\nopen-data portals\n5.82 million, 2019–2025")
    box(52, 115, 47, 20, "Context data", "weather, census,\npoints of interest,\nholidays")
    box(1, 89, 98, 20, "Preprocessing", "clean, map to 12 crime categories,\ncount per 500 m cell and week, "
                                          "join context,\nadd next-week labels and income groups")
    box(1, 69, 98, 14, "Cell-by-week panel", "2.17 million rows: train 2019–2023, test 2024–2025")
    box(1, 36, 28, 26, "Baselines", "historical avg.\nKDE hotspots\nXGBoost\nLSTM")
    box(32, 36, 67, 26, "Hawkes model, fitted by EM", "background + self and neighbor effects\n"
                                                        "fairness penalty η inside the M-step\n"
                                                        "η = 0: Hawkes;  η > 0: Fair Hawkes\nη chosen on 2023 forecasts",
        fc="#e3eef7", ec="#0072B2")
    box(1, 14, 98, 15, "Weekly forecasts for 104 test weeks", "flag the top 10% of cells each week")
    box(1, -1, 47, 9.5, "", "")
    box(52, -1, 47, 9.5, "", "")
    ax.text(24.5, 3.7, "Accuracy, hotspot and\nfairness evaluation", ha="center", va="center", fontsize=6.5, fontweight="bold")
    ax.text(75.5, 3.7, "Flask + Leaflet\nweb map", ha="center", va="center", fontsize=6.5, fontweight="bold")
    ax.set_ylim(-2, 136)
    for a in ((24.5, 115, 24.5, 109), (75.5, 115, 75.5, 109), (50, 89, 50, 83), (16, 69, 16, 62), (67, 69, 67, 62),
              (16, 36, 16, 29), (67, 36, 67, 29), (24.5, 14, 24.5, 8.5), (75.5, 14, 75.5, 8.5)):
        arrow(*a)
    fig.savefig(FIG / "pipeline.png", dpi=300)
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
    column_figures(R)
    pipeline()
    summary(R)
    print("figures written to", FIG)
