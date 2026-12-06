"""Build the intermediate report (HTML) from data/processed/{stats,eda}.json. Render to PDF with Chrome."""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
S = json.loads((ROOT / "data/processed/stats.json").read_text())
E = json.loads((ROOT / "data/processed/eda.json").read_text())
RAW = ROOT / "data/raw"
C = ["chicago", "nyc", "seattle"]


def n(x):
    return f"{int(x):,}"


def pct(x, d=1):
    return f"{x * 100:.{d}f}%"


def trio(fn, sep=" / "):
    """Chicago / NYC / Seattle values in one string."""
    return sep.join(fn(c) for c in C)


poi = pd.read_csv(RAW / "poi.csv")
poi_by_cat = poi["category"].value_counts()
n_poi = len(poi)
n_tracts = len(pd.read_csv(RAW / "acs.csv"))
n_hol = len(pd.read_csv(RAW / "holidays.csv"))
raw_total = sum(S[c]["raw_records"] for c in C)
rows_total = sum(S[c]["panel_rows"] for c in C)

abstract = (
    "Crime clusters in space and time, so forecasts can help cities plan patrols and outreach, but models "
    "trained on police records can reinforce enforcement bias. This project builds a fairness-aware weekly "
    "crime forecasting system for Chicago, New York City, and Seattle. We have collected "
    f"{raw_total / 1e6:.2f} million crime records (2019&ndash;2025) from the three cities' open-data APIs and fused "
    f"them with NOAA weather, census data for {n(n_tracts)} tracts, {n(n_poi)} OpenStreetMap points of interest, "
    "and public holidays. After cleaning and integration, each city is a panel of 500 m grid cells by week "
    f"({rows_total / 1e6:.2f} million rows in total), labeled with the next week's crime count per cell. Next, we "
    "will implement our own self-exciting (Hawkes) point-process model with covariates and a fairness penalty, "
    "compare it with four baselines, and build an interactive web map of forecasts and fairness metrics."
)
abstract_words = len(abstract.replace("&ndash;", "-").split())


def rowf(label, fn, handled=None):
    cells = "".join(f'<td class="r">{fn(S[c])}</td>' for c in C)
    tail = f"<td>{handled}</td>" if handled is not None else ""
    return f"<tr><td>{label}</td>{cells}{tail}</tr>"


issues = "".join([
    rowf("Duplicate record ids", lambda s: n(s["raw_records"] - s["after_dedup"]), "Dropped (kept first copy)"),
    rowf("Outside the full-week window", lambda s: n(s["after_dedup"] - s["after_time_filter"]),
         "Dropped partial first and last weeks"),
    rowf("Missing or zero coordinates", lambda s: n(s["missing_coords"]), "Dropped (cannot be placed in a cell)"),
    rowf("Redacted locations", lambda s: n(s["redacted_coords"]),
         "Dropped; Seattle hides most sex-offense and homicide locations, so these are under-counted"),
    rowf("Coordinates outside the city", lambda s: n(s["out_of_city_coords"]), "Dropped (bounding-box check)"),
    rowf("Non-crime records", lambda s: n(s["dropped_non_crime"]), "Dropped (e.g., Seattle code 999)"),
    rowf("Distinct raw offense labels", lambda s: n(s["distinct_raw_labels"]),
         "Mapped to 12 shared categories with ordered rules"),
    rowf("Missing daily weather values", lambda s: n(sum(s["weather_missing_days"].values())),
         "Temperature interpolated; rain/snow set to 0"),
    rowf("Tracts with no median income", lambda s: n(s["tracts_missing_income"]), "Filled with the city median"),
    rowf("Sparse cells (&lt;10 crimes in 7 years)", lambda s: n(s["cells_with_any_crime"] - s["active_cells"]),
         "Removed (water, parks, city edges)"),
])

final = "".join([
    rowf("Clean crime records", lambda s: n(s["clean_records"])),
    rowf("Grid cells (500 m) &times; labeled weeks", lambda s: f'{n(s["active_cells"])} &times; {s["weeks"] - 5}'),
    rowf("Rows: total (train / test)",
         lambda s: f'{n(s["panel_rows"])} ({n(s["split_rows"]["train"])} / {n(s["split_rows"]["test"])})'),
    rowf("Label mean: train / test",
         lambda s: f'{E[s["city"]]["label_by_split"]["train"]["mean"]:.2f} / {E[s["city"]]["label_by_split"]["test"]["mean"]:.2f}'),
    rowf("Label max; share of zero weeks", lambda s: f'{s["label_max"]}; {pct(s["zero_label_share"])}'),
    rowf("Violent / property share of crimes",
         lambda s: f'{pct(E[s["city"]]["violent_share"])} / {pct(E[s["city"]]["property_share"])}'),
    rowf("Cells by majority group (W / B / H / A)",
         lambda s: " / ".join(n(s["group_race_cells"].get(g, 0)) for g in ["white", "black", "hispanic", "asian"])),
])

eda = {c: E[c] for c in C}
other_share = {c: S[c]["category_counts"]["other"] / S[c]["clean_records"] for c in C}

html = f"""<!doctype html>
<html><head><meta charset="utf-8"><title>CSE 881 Intermediate Report</title>
<style>
@page {{ size: letter; margin: 0.55in 0.65in; }}
body {{ font-family: "Times New Roman", Times, serif; font-size: 10pt; line-height: 1.22; color: #000; margin: 0; }}
.course {{ text-align: center; font-size: 9.5pt; margin: 0; }}
h1 {{ font-size: 14pt; text-align: center; margin: 4pt 0 3pt; }}
.team {{ text-align: center; font-size: 9.5pt; margin: 0 0 4pt; }}
h2 {{ font-size: 11pt; margin: 7pt 0 2.5pt; border-bottom: 0.75pt solid #000; padding-bottom: 1pt; break-after: avoid; page-break-after: avoid; }}
p {{ margin: 0 0 3.5pt; text-align: justify; }}
ul, ol {{ margin: 0 0 3.5pt; padding-left: 15pt; }}
li {{ margin: 0 0 1.5pt; text-align: justify; }}
table {{ border-collapse: collapse; width: 100%; font-size: 8.7pt; margin: 2pt 0 4pt; }}
tr {{ break-inside: avoid; page-break-inside: avoid; }}
th, td {{ border: 0.75pt solid #000; padding: 1.3pt 3pt; vertical-align: top; text-align: left; }}
th {{ background: #e8e8e8; }}
td.r, th.r {{ text-align: right; white-space: nowrap; }}
td.c, th.c {{ text-align: center; white-space: nowrap; }}
tr.total td {{ font-weight: bold; background: #f3f3f3; }}
.refs li {{ font-size: 8.7pt; margin: 0; }}
</style></head><body>

<p class="course">Intermediate Project Report &middot; CSE 881 Data Mining, Fall 2026<br>Submitted November 1, 2026</p>
<h1>Fair and Context-Aware Spatio-Temporal Crime Forecasting Across U.S. Cities</h1>
<p class="team"><b>Authors:</b> Aditya Mittal (mittala5@msu.edu) &middot; Bhaavya Koneru (konerubh@msu.edu)</p>

<h2>Project Summary (Abstract)</h2>
<p>{abstract}</p>

<h2>1. Project Difficulty Rating &mdash; Hard, 5.0 Points</h2>
<p>Our rating is unchanged from the proposal. The total stays above 4 even if one 0.5-point item is not awarded.</p>
<table>
<tr><th>Rubric item</th><th>How the project meets it</th><th class="c">Progress</th><th class="c">Score</th></tr>
<tr><td>Data collection</td><td>Two scripts pull {n(raw_total)} crime records and four context sources from 7 public APIs, with paging and retries. No prepared or competition dataset is used.</td><td class="c">Done</td><td class="c">1</td></tr>
<tr><td>Data preprocessing</td><td>Five heterogeneous sources joined for 3 cities: cleaning, a shared crime taxonomy, gridding, weekly aggregation, spatial joins, and missing values (Section 3).</td><td class="c">Done</td><td class="c">1</td></tr>
<tr><td>Algorithm development</td><td>Our own NumPy Hawkes point-process model with covariates and a fairness penalty, fitted by EM, based on [8, 9]. No public code exists for this combination.</td><td class="c">Next</td><td class="c">1</td></tr>
<tr><td>Ground truth labels</td><td>No labels are provided. We built next-week counts per cell and fused census data to label each cell's demographic and income group (Section 2.2).</td><td class="c">Done</td><td class="c">0.5</td></tr>
<tr><td>Evaluation</td><td>3 city datasets and 4 baselines: historical average, KDE hotspots, XGBoost, LSTM.</td><td class="c">Planned</td><td class="c">0.5</td></tr>
<tr><td>Prototype development</td><td>Interactive Flask + Leaflet web map: pick a city and week to see live forecasts, risk factors, and fairness metrics.</td><td class="c">Planned</td><td class="c">1</td></tr>
<tr class="total"><td colspan="3">Overall rating</td><td class="c">5.0 (Hard)</td></tr>
</table>

<h2>2. Data Acquisition (Complete)</h2>
<p>Our scripts <i>collect_crime.py</i> and <i>collect_context.py</i> downloaded everything on October 31, 2026 for January 1, 2019 to December 31, 2025 (325 MB raw). Raw files are stored as fixed snapshots, which makes every downstream result reproducible. NYC's 10-million-row history timed out at deep page offsets, so the script fetches it one year at a time; the total matches the API's own count exactly.</p>
<h3 style="display:none"></h3>
<p><b>2.1 Collected datasets.</b></p>
<table>
<tr><th>Dataset</th><th class="r">Rows</th><th>Fields kept</th></tr>
<tr><td>Chicago crimes, 2001&ndash;present [1]</td><td class="r">{n(S["chicago"]["raw_records"])}</td><td>id, date, primary type, description, location type, arrest, domestic, beat, district, community area, latitude/longitude</td></tr>
<tr><td>NYPD complaints, historic [2]</td><td class="r">{n(S["nyc"]["raw_records"])}</td><td>complaint id, occurrence date/time, report date, offense, law category (felony/misdemeanor/violation), borough, precinct, premises type, latitude/longitude</td></tr>
<tr><td>Seattle SPD offenses [3]</td><td class="r">{n(S["seattle"]["raw_records"])}</td><td>offense id, offense and report dates, NIBRS crime-against group, offense category and sub-category, NIBRS code, precinct, sector, beat, latitude/longitude</td></tr>
<tr><td>NOAA daily weather [4] (O'Hare, Central Park, Sea-Tac)</td><td class="r">7,671</td><td>max/min temperature (&deg;C), precipitation and snowfall (mm); 2,557 days per city</td></tr>
<tr><td>ACS 2020&ndash;2024 5-year census [5] and 2024 Gazetteer [6]</td><td class="r">{n(n_tracts)}</td><td>per tract: population, median household income, poverty, housing vacancy, race and Hispanic origin; land area and internal-point location</td></tr>
<tr><td>OpenStreetMap points of interest [7]</td><td class="r">{n(n_poi)}</td><td>transit stops ({n(poi_by_cat["transit_stop"])}), schools ({n(poi_by_cat["school"])}), parks ({n(poi_by_cat["park"])}), bars ({n(poi_by_cat["bar"])}), liquor stores ({n(poi_by_cat["liquor_store"])}), rail stations ({n(poi_by_cat["rail_station"])}). Places like these draw crowds and have been linked to crime [10].</td></tr>
<tr><td>U.S. public holidays (Nager.Date API)</td><td class="r">{n_hol}</td><td>date, name, national or regional flag</td></tr>
</table>
<p><b>Deviations from the proposal.</b> The Census API now requires a key, so we used Census Reporter, which serves the same ACS tables. We dropped the planned sports and event-calendar scraping, so national holidays are the only calendar feature.</p>

<p><b>2.2 Target variable and fairness labels.</b> None of the sources provide a forecasting target; it is derived from the crime records. For grid cell <i>i</i> and week <i>t</i>, the label is <i>y</i><sub>i,t</sub> = the number of crimes in cell <i>i</i> during week <i>t</i>+1. It counts all 12 categories; violent and property counts are kept for sub-analyses. We chose 500 m cells and weekly steps as a trade-off. Smaller cells or daily steps would make most labels zero, while larger cells are too coarse to guide patrols. Even at this size, {trio(lambda c: pct(S[c]["zero_label_share"], 0))} of Chicago / NYC / Seattle cell-weeks have zero crimes. For fairness evaluation, we also built two group labels per cell from its nearest census tract: the majority racial/ethnic group, and the city income tercile (low, mid or high, about one-third of cells each).</p>

<h2>3. Preprocessing Pipeline (Complete)</h2>
<p><b>3.1 Data quality issues and fixes</b> (counts of affected records, values, tracts or cells):</p>
<table>
<tr><th>Issue</th><th class="r">Chicago</th><th class="r">NYC</th><th class="r">Seattle</th><th>Fix applied</th></tr>
{issues}
</table>
<p><b>3.2 Processing steps</b> (<i>preprocess.py</i>):</p>
<ol>
<li><b>Shared crime taxonomy.</b> The cities use 32, 70 and 28 labels; Chicago's &ldquo;BATTERY&rdquo; and NYC's &ldquo;ASSAULT 3&rdquo; both become <i>assault</i>. We map them to homicide, sex offense, robbery, assault, burglary, vehicle theft, theft, vandalism, drugs, weapons, fraud and other. &ldquo;Other&rdquo; is large in NYC ({pct(other_share["nyc"], 0)}, mostly harassment), so we will also test a target without it.</li>
<li><b>Grid and weeks.</b> We project coordinates to meters, assign each crime to a 500 m cell, and count crimes per Monday&ndash;Sunday week. Weeks with no crimes get 0.</li>
<li><b>Integration.</b> We join weekly weather (mean temperatures, total rain and snow, rainy days) and holidays by week, and point-of-interest counts by cell. Census features come from the nearest tract; the median cell-to-tract distance is {trio(lambda c: str(S[c]["cell_to_tract_km_median"]))} km.</li>
<li><b>No look-ahead.</b> History features use only past weeks: last week's count and the average of the previous 4 weeks. The label's own week never appears in the features. We split by time: 2019&ndash;2023 for training, 2024&ndash;2025 for testing. One limitation remains: census and OpenStreetMap data are single recent snapshots. They change slowly, but we will check how sensitive the results are to them.</li>
</ol>
<p><b>3.3 Resulting cell-week dataset.</b> One table per city with 25 features, the label, and 2 fairness group labels:</p>
<table>
<tr><th>Measure</th><th class="r">Chicago</th><th class="r">NYC</th><th class="r">Seattle</th></tr>
{final}
</table>

<h2>4. Exploratory Analysis</h2>
<ul>
<li><b>Persistence:</b> Next week's count correlates with the previous 4-week average at {trio(lambda c: f'{eda[c]["corr_lag4_y"]:.2f}')} (Chicago / NYC / Seattle). This supports a self-exciting model. Using that average as the forecast gives a test MAE of {trio(lambda c: f'{eda[c]["mae_lag4_test"]:.2f}')} crimes per cell-week, which is the first bar our model must beat.</li>
<li><b>Concentration:</b> The top 5% of cells hold {trio(lambda c: pct(S[c]["top5pct_cells_crime_share"], 0))} of all crime, so hotspot metrics (hit rate, PAI) suit the task.</li>
<li><b>Context effects:</b> Cells with at least one bar average {trio(lambda c: f'{eda[c]["mean_y_bar"] / eda[c]["mean_y_nobar"]:.1f}&times;')} the weekly crime of cells without one. Citywide weekly crime correlates with temperature at {trio(lambda c: f'{eda[c]["corr_temp_citywide"]:.2f}')}.</li>
<li><b>Fairness concern:</b> Low-income cells average {trio(lambda c: f'{eda[c]["mean_y_by_income"]["low"] / eda[c]["mean_y_by_income"]["high"]:.1f}&times;')} the recorded crime of high-income cells. An accuracy-only model will flag them more, so we need to separate real risk from over-flagging [11]. In Seattle only {S["seattle"]["group_race_cells"].get("black", 0)} cells are majority Black, so race-majority groups are too unbalanced there. We will use income terciles and continuous group shares instead.</li>
<li><b>Temporal drift:</b> From 2019 to 2020, recorded crime changed by {trio(lambda c: f'{eda[c]["dip2020_vs_2019"] * 100:+.0f}%')}. NYC's test-period mean ({eda["nyc"]["label_by_split"]["test"]["mean"]:.2f}) is above its training mean ({eda["nyc"]["label_by_split"]["train"]["mean"]:.2f}), so models must handle drift.</li>
</ul>

<h2>5. Plan and Schedule for Remaining Work</h2>
<table>
<tr><th>Window</th><th>Work item</th><th>Lead</th></tr>
<tr><td>Nov 2 &ndash; Nov 15</td><td>Hawkes model with covariates and EM fitting in NumPy; validate on Chicago first</td><td>Aditya</td></tr>
<tr><td>Nov 2 &ndash; Nov 15</td><td>Baselines: historical average, KDE hotspots, XGBoost, LSTM</td><td>Bhaavya</td></tr>
<tr><td>Nov 16 &ndash; Nov 22</td><td>Fairness penalty; sweep its weight &lambda; and plot the accuracy&ndash;fairness trade-off</td><td>Aditya</td></tr>
<tr><td>Nov 16 &ndash; Nov 29</td><td>All models on 3 cities: MAE, RMSE, hit rate, PAI, fairness gaps; error analysis (sparse cells, drift, crime type)</td><td>Both</td></tr>
<tr><td>Nov 20 &ndash; Dec 5</td><td>Flask + Leaflet web prototype on precomputed forecasts; deploy publicly until Dec 22</td><td>Bhaavya</td></tr>
<tr><td>Dec 1 &ndash; Dec 10</td><td>Slides emailed the day before; class presentation on Dec 8 or 10</td><td>Both</td></tr>
<tr><td>Dec 8 &ndash; Dec 13</td><td>Final ACM-format report; code, data and README on GitHub</td><td>Both</td></tr>
</table>

<h2>6. Roles and Work Completed So Far</h2>
<ul>
<li><b>Aditya Mittal.</b> Co-wrote the proposal and presented the project motivation and modeling approach at the proposal meeting. Wrote <i>collect_crime.py</i> to download 5.82 million crime records from the Chicago, NYC and Seattle portals, with paging, retries, and the per-year NYC download, and checked the totals against each API's count. In <i>preprocess.py</i>, handled cleaning (duplicates, bad timestamps, missing, redacted and out-of-city coordinates, non-crime records) and built the shared 12-category crime taxonomy, the 500 m grid, and the weekly crime counts.</li>
<li><b>Bhaavya Koneru.</b> Co-wrote the proposal and presented the data and evaluation plan at the proposal meeting. Wrote <i>collect_context.py</i> to collect NOAA weather, ACS census tables (through Census Reporter), Gazetteer tract locations, OpenStreetMap points of interest, and public holidays. In <i>preprocess.py</i>, handled data integration (weekly weather and holiday joins, point-of-interest counts, nearest-tract census features, missing-value filling), built the lag features, labels and fairness groups, made the time-based split, and ran the first-findings analysis.</li>
</ul>

<h2>Bibliography</h2>
<ol class="refs">
<li>City of Chicago. Crimes &ndash; 2001 to Present (ijzp-q8t2). Chicago Data Portal, Socrata API.</li>
<li>New York City Police Department. NYPD Complaint Data Historic (qgea-i56i). NYC Open Data, Socrata API.</li>
<li>Seattle Police Department. SPD Crime Data: 2008&ndash;Present (tazs-3rd5). Seattle Open Data, Socrata API.</li>
<li>NOAA National Centers for Environmental Information. GHCN-Daily summaries, NCEI Access Data Service.</li>
<li>U.S. Census Bureau. American Community Survey 2020&ndash;2024 5-year estimates, accessed through the Census Reporter API.</li>
<li>U.S. Census Bureau. 2024 Gazetteer Files: Census Tracts.</li>
<li>OpenStreetMap contributors. OpenStreetMap data via the Overpass API.</li>
<li>G. O. Mohler, M. B. Short, P. J. Brantingham, F. P. Schoenberg, G. E. Tita. Self-exciting point process modeling of crime. <i>Journal of the American Statistical Association</i>, 106(493), 2011.</li>
<li>G. Mohler, R. Raje, J. Carter, M. Valasik, J. Brantingham. A penalized likelihood method for balancing accuracy and fairness in predictive policing. <i>IEEE SMC</i>, 2018.</li>
<li>H. Wang, D. Kifer, C. Graif, Z. Li. Crime rate inference with big data. <i>KDD</i>, 2016.</li>
<li>K. Lum, W. Isaac. To predict and serve? <i>Significance</i>, 13(5), 2016.</li>
</ol>
</body></html>
"""

html = html.replace('<h3 style="display:none"></h3>\n', "")
out = ROOT / "report" / "intermediate_report.html"
out.write_text(html)
print("abstract words:", abstract_words)
print("wrote", out)
