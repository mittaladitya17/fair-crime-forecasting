"""Collect crime incident records (2019-2025) from city open-data portals via the Socrata API.

Usage: python src/collect_crime.py [chicago|nyc|seattle ...]
       python src/collect_crime.py nyc 2019   (one year; used for NYC's 10M-row dataset)
Writes data/raw/crime_<city>.csv (or crime_<city>_<year>.csv)
"""
import io
import sys
import time
from pathlib import Path

import pandas as pd
import requests

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
PAGE = 200_000

CITIES = {
    "chicago": dict(
        url="https://data.cityofchicago.org/resource/ijzp-q8t2.csv",
        select="id,date,primary_type,description,location_description,arrest,domestic,"
               "beat,district,community_area,latitude,longitude",
        where="date between '2019-01-01T00:00:00' and '2025-12-31T23:59:59'",
        order="id",
    ),
    "nyc": dict(
        url="https://data.cityofnewyork.us/resource/qgea-i56i.csv",
        select="cmplnt_num,cmplnt_fr_dt,cmplnt_fr_tm,rpt_dt,ofns_desc,law_cat_cd,boro_nm,"
               "addr_pct_cd,prem_typ_desc,latitude,longitude",
        where="cmplnt_fr_dt between '2019-01-01T00:00:00' and '2025-12-31T23:59:59'",
        order="cmplnt_num",
    ),
    "seattle": dict(
        url="https://data.seattle.gov/resource/tazs-3rd5.csv",
        select="offense_id,report_number,offense_date,report_date_time,nibrs_crime_against_category,"
               "offense_category,offense_sub_category,nibrs_offense_code,nibrs_offense_code_description,"
               "precinct,sector,beat,latitude,longitude",
        where="offense_date between '2019-01-01T00:00:00' and '2025-12-31T23:59:59'",
        order="offense_id",
    ),
}


def fetch_page(cfg, offset, retries=5):
    params = {"$select": cfg["select"], "$where": cfg["where"], "$order": cfg["order"],
              "$limit": PAGE, "$offset": offset}
    for attempt in range(retries):
        try:
            r = requests.get(cfg["url"], params=params, timeout=300)
            r.raise_for_status()
            return pd.read_csv(io.StringIO(r.text), dtype=str)
        except Exception as e:  # network hiccups, rate limits
            wait = 2 ** attempt * 5
            print(f"  retry {attempt + 1} after error: {e} (sleep {wait}s)", flush=True)
            time.sleep(wait)
    raise RuntimeError(f"failed at offset {offset}")


def collect(city, year=None):
    cfg = dict(CITIES[city])
    if year:  # one year per request series keeps offsets small on very large datasets
        date_col = cfg["where"].split(" between")[0]
        cfg["where"] = f"{date_col} between '{year}-01-01T00:00:00' and '{year}-12-31T23:59:59'"
        city_tag = f"{city}_{year}"
    else:
        city_tag = city
    pages, offset = [], 0
    while True:
        df = fetch_page(cfg, offset)
        print(f"{city_tag}: offset {offset:,} -> {len(df):,} rows", flush=True)
        if df.empty:
            break
        pages.append(df)
        if len(df) < PAGE:
            break
        offset += PAGE
    out = pd.concat(pages, ignore_index=True)
    out.to_csv(RAW / f"crime_{city_tag}.csv", index=False)
    print(f"{city_tag}: saved {len(out):,} rows", flush=True)


if __name__ == "__main__":
    RAW.mkdir(parents=True, exist_ok=True)
    args = sys.argv[1:]
    if len(args) == 2 and args[1].isdigit():
        collect(args[0], args[1])
    else:
        for c in args or CITIES:
            collect(c)
