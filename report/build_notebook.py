"""Write notebooks/final_results.ipynb (run it with: jupyter nbconvert --to notebook --execute --inplace ...)."""
from pathlib import Path

import nbformat as nbf

ROOT = Path(__file__).resolve().parents[1]
md, code = nbf.v4.new_markdown_cell, nbf.v4.new_code_cell
cells = [
md("""# Final results: fair spatio-temporal crime forecasting
CSE 881, Fall 2026. Aditya Mittal and Bhaavya Koneru.

This notebook is the sample run for the final report. It loads the processed panels, **refits all six models for all
three cities**, and rebuilds Tables 2 to 5 of the report. It takes about 15 to 30 minutes on a laptop.

The fairness weight η of each city was chosen by the sweep in `src/run_experiments.py`. The sweep takes another hour,
so it is loaded from `results/<city>.json` here. Set `RUN_SWEEP = True` to run it again."""),
code("""import json, sys, time
from pathlib import Path
import numpy as np, pandas as pd
from IPython.display import Image, display

ROOT = Path.cwd() if (Path.cwd() / "src").exists() else Path.cwd().parent
sys.path.insert(0, str(ROOT / "src"))
from baselines import historical_average, kde_hotspot, lstm_model, xgboost_model
from data import CityData
from hawkes import FairHawkes
from metrics import evaluate

RUN_SWEEP = False
CITIES = ["chicago", "nyc", "seattle"]
saved = {c: json.loads((ROOT / "results" / f"{c}.json").read_text()) for c in CITIES}"""),
md("## 1. Data (Table 2)"),
code("""panels = {c: pd.read_parquet(ROOT / "data" / "processed" / f"panel_{c}.parquet") for c in CITIES}
pd.DataFrame({c: {"cells": p["cell"].nunique(), "labeled cell-weeks": len(p), "first week": str(p["week"].min())[:10],
                  "last week": str(p["week"].max())[:10], "zero labels %": round(100 * (p["y_next_week"] == 0).mean(), 1)}
              for c, p in panels.items()})"""),
code("""panels["seattle"].head()"""),
md("""## 2. Choosing η
The rule: the smallest η whose 2023 forecasts give low-income cells no more flags than their share of recorded crime
(over-flagging at most 1)."""),
code("""if RUN_SWEEP:
    import run_experiments
    for c in CITIES:
        run_experiments.run(c)
    saved = {c: json.loads((ROOT / "results" / f"{c}.json").read_text()) for c in CITIES}

ETA = {}
for c in CITIES:
    ETA[c] = next(s["eta"] for s in saved[c]["hawkes_sweep"] if s["val_OverFlag_low"] <= 1)
    display(pd.DataFrame([{"city": c, "eta": s["eta"], "2023 over-flagging": s["val_OverFlag_low"],
                           "test MAE": s["MAE"], "test hit rate": s["HitRate"], "test flag ratio": s["FlagRatio_low_high"]}
                          for s in saved[c]["hawkes_sweep"]]).round(3))
ETA"""),
md("## 3. Fit every model on 2019–2023 and forecast 2024–2025"),
code("""runs, params = {}, {}
for c in CITIES:
    d = CityData(c)
    X, names = d.background_X()
    y, te = d.targets(), ~d.is_train_t
    def fit(eta):
        m = FairHawkes(eta=eta, n_iter=150).fit(d, X, d.group_income)
        params[c, eta] = m.params(names)
        return m.predict(X)[0]
    jobs = {"HistAvg": lambda: historical_average(d), "KDE": lambda: kde_hotspot(d)[0],
            "XGBoost": lambda: xgboost_model(d, X, names)[0], "LSTM": lambda: lstm_model(d, X)[0],
            "Hawkes": lambda: fit(0.0), "FairHawkes": lambda: fit(ETA[c])}
    for name, job in jobs.items():
        t = time.time()
        runs[name, c] = evaluate(job()[:, te], y[:, te], d.group_income)
        print(f"{c:8s} {name:11s} {time.time() - t:5.0f} s   MAE {runs[name, c]['MAE']:.3f}", flush=True)"""),
md("## 4. Results (Tables 3, 4 and 5)"),
code("""MODELS = ["HistAvg", "KDE", "XGBoost", "LSTM", "Hawkes", "FairHawkes"]
def tab(key, scale=1, nd=3):
    return pd.DataFrame({c: [round(scale * runs[m, c][key], nd) for m in MODELS] for c in CITIES}, index=MODELS)
for title, args in {"MAE": ("MAE",), "RMSE": ("RMSE", 1, 2), "Hit rate of the top 10% of cells, %": ("HitRate", 100, 1),
                    "PAI": ("PAI", 1, 2), "Flag ratio, low / high income": ("FlagRatio_low_high", 1, 2),
                    "Low-income over-flagging": ("OverFlag_low", 1, 2)}.items():
    print(title); display(tab(*args))"""),
md("### Do these numbers match the report?\nLargest difference between this run and the saved results behind the report."),
code("""diff = pd.DataFrame([{"model": m, "city": c, "metric": k, "difference": abs(runs[m, c][k] - saved[c]["models"][m][k])}
                     for m in MODELS for c in CITIES for k in ("MAE", "HitRate", "FlagRatio_low_high")])
diff.pivot_table(index="model", columns="metric", values="difference", aggfunc="max").round(5)"""),
md("## 5. Learned Hawkes parameters (Table 6)"),
code("""pd.DataFrame({f"{c}, eta={e:g}": {"theta_self": p["theta_self"], "theta_neighbors": p["theta_neighbors"], "decay r": p["decay_r"],
                                  "beta endemic level": p["beta"]["log_longrun_rate"], "beta log income": p["beta"]["log_income"]}
              for (c, e), p in params.items()}).round(3).T"""),
md("## 6. Error analysis (Tables 7 and 8)\nSaved output of `src/error_analysis.py`."),
code("""for c in CITIES:
    a = json.loads((ROOT / "results" / f"analysis_{c}.json").read_text())
    print(c); display(pd.DataFrame(a["by_level"]).T.round(3)); display(pd.DataFrame(a["ablation"]).T.round(4))"""),
md("## 7. Figures"),
code("""for f in ("tradeoff", "flag_shares", "accuracy"):
    display(Image(str(ROOT / "results" / "figures" / f"{f}.png"), width=900))"""),
]
nb = nbf.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"}})
nbf.write(nb, ROOT / "notebooks" / "final_results.ipynb")
print("notebook written")
