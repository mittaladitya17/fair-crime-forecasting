"""Clean, integrate and aggregate the raw data into a cell x week panel for each city.

Steps per city:
  1. parse timestamps, drop duplicates, drop missing / redacted / out-of-city coordinates
  2. map city-specific offense labels to 11 common categories (drop non-crimes)
  3. project to a local metric plane and assign incidents to 500 m x 500 m grid cells
  4. count crimes per (cell, week); keep cells with >= MIN_CELL_CRIMES over 2019-2025
  5. join weekly weather + holidays, cell-level POI counts, and nearest-tract ACS features
  6. build the label (next-week crime count) and fairness group labels

Usage: python src/preprocess.py   ->  data/processed/panel_<city>.parquet, data/processed/stats.json
"""
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

ROOT = Path(__file__).resolve().parents[1]
RAW, OUT = ROOT / "data" / "raw", ROOT / "data" / "processed"
CELL_M = 500
MIN_CELL_CRIMES = 10
FIRST_WEEK, LAST_WEEK = pd.Timestamp("2019-01-07"), pd.Timestamp("2025-12-22")  # full Mon-Sun weeks

BBOX = {"chicago": (41.64, -87.94, 42.03, -87.52),
        "nyc": (40.49, -74.26, 40.92, -73.70),
        "seattle": (47.49, -122.44, 47.74, -122.23)}

# (unified category, regex on the city's offense label); first match wins
CATEGORY_RULES = [
    ("drop", r"^999$|NOT_A_CRIME|NON-CRIMINAL|JUSTIFIABLE"),
    ("homicide", r"HOMICIDE|MURDER"),
    ("sex_offense", r"SEX|RAPE"),
    ("robbery", r"ROBBERY"),
    ("assault", r"ASSAULT|BATTERY"),
    ("burglary", r"^BURGLARY$"),
    ("vehicle_theft", r"MOTOR VEHICLE|UNAUTHORIZED USE OF A VEHICLE"),
    ("theft", r"THEFT|LARCENY"),
    ("vandalism", r"CRIMINAL DAMAGE|CRIMINAL MISCHIEF|DESTRUCTION|ARSON"),
    ("drugs", r"NARCOTIC|DANGEROUS DRUGS|CANNABIS"),
    ("weapons", r"WEAPON|CONCEALED CARRY"),
    ("fraud", r"DECEPTIVE|FRAUD|FORGERY"),
]
VIOLENT = {"homicide", "sex_offense", "robbery", "assault"}
PROPERTY = {"burglary", "vehicle_theft", "theft", "vandalism"}

FIELDS = {  # id, timestamp builder, offense label
    "chicago": ("id", lambda d: d["date"], "primary_type"),
    "nyc": ("cmplnt_num", lambda d: d["cmplnt_fr_dt"].str[:10] + " " + d["cmplnt_fr_tm"].fillna("00:00:00"),
            "ofns_desc"),
    "seattle": ("offense_id", lambda d: d["offense_date"], "offense_sub_category"),
}


def categorize(labels):
    labels = labels.fillna("").str.upper()
    out = pd.Series("other", index=labels.index)
    done = pd.Series(False, index=labels.index)
    for cat, pat in CATEGORY_RULES:
        hit = labels.str.contains(pat, regex=True) & ~done
        out[hit], done = cat, done | hit
    return out


def project(lat, lon, city):
    s, w, n, e = BBOX[city]
    lat0, lon0 = s, w
    x = (lon - lon0) * np.cos(np.radians((s + n) / 2)) * 111_320
    y = (lat - lat0) * 110_540
    return x, y


def clean(city, st):
    id_col, ts_fn, label_col = FIELDS[city]
    df = pd.read_csv(RAW / f"crime_{city}.csv", dtype=str)
    st["raw_records"] = len(df)
    df = df.drop_duplicates(subset=id_col)
    st["after_dedup"] = len(df)

    df["ts"] = pd.to_datetime(ts_fn(df).str.replace("T", " ").str[:19], errors="coerce")
    st["bad_timestamp"] = int(df["ts"].isna().sum())
    df = df[(df["ts"] >= FIRST_WEEK) & (df["ts"] < LAST_WEEK + pd.Timedelta(days=7))]
    st["after_time_filter"] = len(df)

    lat = pd.to_numeric(df["latitude"], errors="coerce")
    lon = pd.to_numeric(df["longitude"], errors="coerce")
    st["redacted_coords"] = int(df["latitude"].str.upper().eq("REDACTED").sum())
    st["missing_coords"] = int((lat.isna() | (lat == 0)).sum()) - st["redacted_coords"]
    s, w, n, e = BBOX[city]
    inside = lat.between(s, n) & lon.between(w, e)
    st["out_of_city_coords"] = int((lat.notna() & (lat != 0) & ~inside).sum())
    df = df.assign(lat=lat, lon=lon)[inside]
    st["after_coord_filter"] = len(df)

    df["category"] = categorize(df[label_col])
    st["dropped_non_crime"] = int((df["category"] == "drop").sum())
    df = df[df["category"] != "drop"]
    st["category_counts"] = df["category"].value_counts().to_dict()
    st["clean_records"] = len(df)
    st["distinct_raw_labels"] = int(df[label_col].nunique())
    return df


def to_grid(df, city):
    x, y = project(df["lat"].values, df["lon"].values, city)
    df = df.assign(gx=(x // CELL_M).astype(int), gy=(y // CELL_M).astype(int))
    df["cell"] = df["gx"].astype(str) + "_" + df["gy"].astype(str)
    df["week"] = df["ts"].dt.to_period("W-SUN").dt.start_time
    return df


def weekly_weather(city):
    w = pd.read_csv(RAW / "weather.csv", parse_dates=["DATE"])
    w = w[w["city"] == city].set_index("DATE").sort_index()
    days = pd.date_range(FIRST_WEEK, LAST_WEEK + pd.Timedelta(days=6))
    w = w.reindex(days)
    missing = {c: int(w[c].isna().sum()) for c in ["TMAX", "TMIN", "PRCP", "SNOW"]}
    w[["TMAX", "TMIN"]] = w[["TMAX", "TMIN"]].interpolate(limit_direction="both")
    w[["PRCP", "SNOW"]] = w[["PRCP", "SNOW"]].fillna(0)
    w["rain_day"] = (w["PRCP"] > 1).astype(int)
    agg = w.groupby(w.index.to_period("W-SUN").start_time).agg(
        tmax_mean=("TMAX", "mean"), tmin_mean=("TMIN", "mean"), prcp_total=("PRCP", "sum"),
        snow_total=("SNOW", "sum"), rain_days=("rain_day", "sum"))
    h = pd.read_csv(RAW / "holidays.csv", parse_dates=["date"])
    h = h[h["national"]].drop_duplicates("date")
    agg["holidays"] = h["date"].dt.to_period("W-SUN").dt.start_time.value_counts().reindex(agg.index).fillna(0)
    return agg, missing


def cell_features(cells, city, st):
    cx, cy = (cells["gx"] + 0.5) * CELL_M, (cells["gy"] + 0.5) * CELL_M

    poi = pd.read_csv(RAW / "poi.csv")
    poi = poi[poi["city"] == city].drop_duplicates(["category", "osm_id"])
    px, py = project(poi["lat"].values, poi["lon"].values, city)
    poi["cell"] = [f"{a}_{b}" for a, b in zip((px // CELL_M).astype(int), (py // CELL_M).astype(int))]
    counts = poi.pivot_table(index="cell", columns="category", values="osm_id", aggfunc="count").add_prefix("poi_")
    feats = cells.set_index("cell").join(counts).fillna(0)
    st["poi_counts"] = poi["category"].value_counts().to_dict()

    tr = pd.read_csv(RAW / "tracts.csv", dtype={"GEOID": str})
    tr = tr[(tr["city"] == city) & (tr["ALAND"] > 0)]
    acs = pd.read_csv(RAW / "acs.csv")
    acs["GEOID"] = acs["geoid"].str.replace("14000US", "", regex=False)
    acs = acs[acs["city"] == city]
    a = pd.DataFrame({"GEOID": acs["GEOID"], "population": acs["B01003001"],
                      "median_income": acs["B19013001"].where(acs["B19013001"] > 0),
                      "poverty_rate": acs["B17001002"] / acs["B17001001"].replace(0, np.nan),
                      "vacancy_rate": acs["B25002003"] / acs["B25002001"].replace(0, np.nan)})
    tot = acs["B03002001"].replace(0, np.nan)
    for name, col in [("white", "B03002003"), ("black", "B03002004"), ("asian", "B03002006"), ("hispanic", "B03002012")]:
        a[f"share_{name}"] = (acs[col] / tot).values
    tr = tr.merge(a, on="GEOID", how="inner")
    st["tracts"] = len(tr)
    st["tracts_missing_income"] = int(tr["median_income"].isna().sum())
    tx, ty = project(tr["INTPTLAT"].values, tr["INTPTLONG"].values, city)
    dist, idx = cKDTree(np.c_[tx, ty]).query(np.c_[cx, cy])
    st["cell_to_tract_km_median"] = round(float(np.median(dist)) / 1000, 2)
    acs_cols = [c for c in a.columns if c != "GEOID"]
    joined = tr.iloc[idx][["GEOID"] + acs_cols].reset_index(drop=True)
    joined.index = feats.index
    feats = feats.join(joined)
    for c in acs_cols:
        feats[c] = feats[c].fillna(feats[c].median())

    shares = feats[["share_white", "share_black", "share_asian", "share_hispanic"]]
    feats["group_race"] = shares.idxmax(axis=1).str.replace("share_", "", regex=False)
    feats["group_income"] = pd.qcut(feats["median_income"], 3, labels=["low", "mid", "high"]).astype(str)
    return feats


def build_panel(city):
    st = {"city": city}
    df = to_grid(clean(city, st), city)
    df["violent"] = df["category"].isin(VIOLENT).astype(int)
    df["property"] = df["category"].isin(PROPERTY).astype(int)

    per_cell = df.groupby("cell").size()
    active = per_cell[per_cell >= MIN_CELL_CRIMES].index
    st["cells_with_any_crime"] = int(len(per_cell))
    st["active_cells"] = int(len(active))
    st["records_in_sparse_cells"] = int(per_cell[per_cell < MIN_CELL_CRIMES].sum())
    df = df[df["cell"].isin(active)]

    counts = df.groupby(["cell", "week"]).agg(crime_count=("category", "size"),
                                              violent_count=("violent", "sum"),
                                              property_count=("property", "sum"))
    weeks = pd.date_range(FIRST_WEEK, LAST_WEEK, freq="7D")
    full = pd.MultiIndex.from_product([active, weeks], names=["cell", "week"])
    panel = counts.reindex(full, fill_value=0).reset_index()
    st["weeks"] = len(weeks)

    g = panel.groupby("cell")["crime_count"]
    panel["lag1"] = g.shift(1)
    panel["lag4_mean"] = g.transform(lambda s: s.shift(1).rolling(4).mean())
    panel["y_next_week"] = g.shift(-1)

    weather, st["weather_missing_days"] = weekly_weather(city)
    panel = panel.merge(weather, left_on="week", right_index=True, how="left")

    cells = df.drop_duplicates("cell")[["cell", "gx", "gy"]]
    feats = cell_features(cells, city, st)
    panel = panel.merge(feats.drop(columns=["gx", "gy"]), left_on="cell", right_index=True, how="left")

    panel = panel.dropna(subset=["lag4_mean", "y_next_week"])
    panel["split"] = np.where(panel["week"] < pd.Timestamp("2024-01-01"), "train", "test")
    panel.to_parquet(OUT / f"panel_{city}.parquet", index=False)

    st["panel_rows"] = len(panel)
    st["panel_columns"] = list(panel.columns)
    st["zero_label_share"] = round(float((panel["y_next_week"] == 0).mean()), 3)
    st["label_mean"] = round(float(panel["y_next_week"].mean()), 3)
    st["label_max"] = int(panel["y_next_week"].max())
    st["split_rows"] = panel["split"].value_counts().to_dict()
    st["group_race_cells"] = feats["group_race"].value_counts().to_dict()
    top = panel.groupby("cell")["crime_count"].sum().sort_values(ascending=False)
    st["top5pct_cells_crime_share"] = round(float(top.iloc[: max(1, len(top) // 20)].sum() / top.sum()), 3)
    print(json.dumps({k: v for k, v in st.items() if k != "panel_columns"}, indent=1, default=str), flush=True)
    return st


if __name__ == "__main__":
    import sys
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / "stats.json"
    stats = json.loads(path.read_text()) if path.exists() else {}
    for c in sys.argv[1:] or ["chicago", "nyc", "seattle"]:
        stats[c] = build_panel(c)
        path.write_text(json.dumps(stats, indent=1, default=str))
