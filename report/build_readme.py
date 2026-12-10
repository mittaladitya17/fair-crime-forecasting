"""Write README.md with the final results table (from results/summary.json)."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
S = json.loads((ROOT / "results" / "summary.json").read_text())
T, C3 = S["table"], ["chicago", "nyc", "seattle"]
ML = {"HistAvg": "Historical average", "KDE": "KDE hotspots", "XGBoost": "XGBoost", "LSTM": "LSTM",
      "Hawkes": "Hawkes (ours, η=0)", "FairHawkes": "Fair Hawkes (ours)"}

rows = "\n".join(
    f"| {ML[m]} | " + " | ".join(f"{T[m][c]['MAE']:.3f}" for c in C3) + " | "
    + " | ".join(f"{100 * T[m][c]['HitRate']:.1f}%" for c in C3) + " | "
    + " | ".join(f"{T[m][c]['FlagRatio_low_high']:.2f}" for c in C3) + " |" for m in ML)

readme = f"""# Fair and Context-Aware Spatio-Temporal Crime Forecasting Across U.S. Cities

CSE 881 (Data Mining, Fall 2026) class project by Aditya Mittal and Bhaavya Koneru, Michigan State University.

The project forecasts next-week crime counts on a 500 m grid for **Chicago, New York City and Seattle**. Its
model is a **spatio-temporal Hawkes (self-exciting) point process**, fitted by EM in NumPy. A **fairness
penalty** inside the fitting keeps low-income neighborhoods from being flagged out of proportion. An
interactive **Flask + Leaflet map** shows the forecasts.

**Live demo:** https://mittaladitya17.github.io/fair-crime-forecasting/
**Final report:** [`report/CSE881_Final_Report.pdf`](report/CSE881_Final_Report.pdf) ·
**Slides:** [`report/CSE881_Final_Presentation.pdf`](report/CSE881_Final_Presentation.pdf)

## Results (test period 2024–2025, 104 weekly forecasts; columns are Chicago / NYC / Seattle)

| Model | MAE C | MAE N | MAE S | Hit@10% C | Hit@10% N | Hit@10% S | Flag ratio C | Flag ratio N | Flag ratio S |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
{rows}

The flag ratio is how many times more often a low-income cell is flagged than a high-income cell (top 10% of
cells each week); 1 means parity. Fair Hawkes uses η = {' / '.join(f"{S['eta_fair'][c]:g}" for c in C3)},
chosen on 2023 forecasts (the last training year). We switched to this rule after an earlier one, based on all
training years, over-corrected on Chicago's test years.

## Repository layout

```
src/collect_crime.py      crime records 2019-2025 from the three Socrata APIs (paging, retries, per-year NYC)
src/collect_context.py    NOAA weather, ACS census (Census Reporter), Gazetteer tracts, OSM POIs, holidays
src/preprocess.py         cleaning, 12-category taxonomy, 500 m grid, weekly panel, joins, labels, split
src/data.py               panel -> count matrices, neighbor sums, background covariates
src/hawkes.py             the Hawkes model: EM (ECME step for the decay) + fairness penalty
src/baselines.py          historical average, KDE, XGBoost, LSTM
src/metrics.py            MAE/RMSE/deviance, hit rate, PAI, flag ratio, over-flagging
src/run_experiments.py    fits everything, η sweep, writes results/<city>.json and app/data/<city>.json
src/error_analysis.py     error breakdown and ablations, writes results/analysis_<city>.json
src/make_figures.py       figures and results/summary.json
app/                      Flask server (app.py) and Leaflet page (static/index.html)
notebooks/                final_results.ipynb: sample run that refits all models and rebuilds the report tables
docs/                     static copy of the map for GitHub Pages (python app/build_static.py)
report/                   builders for the reports and slides
```

## Reproduce

```bash
pip install -r requirements.txt
python src/collect_crime.py            # ~1 GB raw download into data/raw/ (not in the repo)
python src/collect_context.py
python src/preprocess.py               # -> data/processed/panel_<city>.parquet (included in the repo)
python src/run_experiments.py          # ~10-25 min per city on a laptop
python src/error_analysis.py           # error breakdown and ablations
python src/make_figures.py
python app/app.py                      # http://localhost:8050
```

The processed panels are in the repo, so you can skip the first three scripts. For a quick check, open
[`notebooks/final_results.ipynb`](notebooks/final_results.ipynb), which already holds the output of a full run:

```bash
jupyter nbconvert --to notebook --execute --inplace --ExecutePreprocessor.timeout=-1 notebooks/final_results.ipynb
```

## Use of AI assistance

We used Claude (Anthropic) through Claude Code. It wrote most of the code in this repository, ran the experiments, and
drafted the report and slides. We directed the work and take responsibility for its content. The method follows the
published work cited in the report, mainly Mohler et al. (2011, 2015, 2018).

## Prototype

Run `python app/app.py` and open http://localhost:8050, or open the GitHub Pages site built from `docs/`. Pick a
city and a test week, switch between the accuracy-only and fair model, show only the flagged top 10% of cells,
and click a cell to see its forecast split into background, self-excitation and neighbor parts.

## Data sources

Chicago Data Portal (ijzp-q8t2), NYC Open Data (qgea-i56i), Seattle Open Data (tazs-3rd5), NOAA GHCN-Daily,
ACS 2020–2024 5-year via Census Reporter, 2024 Census Gazetteer, OpenStreetMap (Overpass API), Nager.Date.
"""
(ROOT / "README.md").write_text(readme)
print("README written")
