"""Collect context data for each city: weather (NOAA), census (ACS 5-year), tract locations
(Census Gazetteer), points of interest (OpenStreetMap Overpass), and public holidays (Nager.Date).

Usage: python src/collect_context.py
Writes data/raw/{weather,acs,tracts,poi,holidays}.csv
"""
import io
import time
from pathlib import Path

import pandas as pd
import requests

RAW = Path(__file__).resolve().parents[1] / "data" / "raw"
UA = {"User-Agent": "CSE881-student-project/1.0 (mittala5@msu.edu)"}

CITIES = {
    "chicago": dict(station="USW00094846", state="17", counties=["031"],
                    bbox=(41.64, -87.94, 42.03, -87.52)),
    "nyc": dict(station="USW00094728", state="36", counties=["005", "047", "061", "081", "085"],
                bbox=(40.49, -74.26, 40.92, -73.70)),
    "seattle": dict(station="USW00024233", state="53", counties=["033"],
                    bbox=(47.49, -122.44, 47.74, -122.23)),
}

ACS_TABLES = {
    "B01003": "total population",
    "B19013": "median household income",
    "B17001": "poverty status",
    "B25002": "occupancy status",
    "B03002": "race / Hispanic origin",
}

POI_QUERIES = {
    "bar": '["amenity"~"^(bar|pub|nightclub)$"]',
    "school": '["amenity"="school"]',
    "transit_stop": '["highway"="bus_stop"]',
    "rail_station": '["railway"="station"]',
    "park": '["leisure"="park"]',
    "liquor_store": '["shop"="alcohol"]',
}


def get(url, retries=5, **kw):
    for attempt in range(retries):
        try:
            r = requests.get(url, headers=UA, timeout=300, **kw)
            r.raise_for_status()
            return r
        except Exception as e:
            print(f"  retry {attempt + 1}: {e}", flush=True)
            time.sleep(2 ** attempt * 5)
    raise RuntimeError(url)


def weather():
    frames = []
    for city, c in CITIES.items():
        r = get("https://www.ncei.noaa.gov/access/services/data/v1", params=dict(
            dataset="daily-summaries", stations=c["station"], startDate="2019-01-01",
            endDate="2025-12-31", dataTypes="TMAX,TMIN,PRCP,SNOW", format="csv", units="metric"))
        df = pd.read_csv(io.StringIO(r.text))
        df["city"] = city
        frames.append(df)
        print(f"weather {city}: {len(df)} days", flush=True)
    pd.concat(frames).to_csv(RAW / "weather.csv", index=False)


def acs():
    rows = []
    for city, c in CITIES.items():
        for county in c["counties"]:
            geo = f"140|05000US{c['state']}{county}"
            record = {}
            for table in ACS_TABLES:
                d = get("https://api.censusreporter.org/1.0/data/show/latest",
                        params=dict(table_ids=table, geo_ids=geo)).json()
                release = d["release"]["id"]
                for geoid, tabs in d["data"].items():
                    record.setdefault(geoid, {"geoid": geoid, "city": city, "release": release})
                    record[geoid].update(tabs[table]["estimate"])
                time.sleep(1)
            rows.extend(record.values())
            print(f"acs {city} county {county}: {len(record)} tracts", flush=True)
    pd.DataFrame(rows).to_csv(RAW / "acs.csv", index=False)


def tracts():
    frames = []
    for city, c in CITIES.items():
        r = get(f"https://www2.census.gov/geo/docs/maps-data/data/gazetteer/2024_Gazetteer/"
                f"2024_gaz_tracts_{c['state']}.txt")
        df = pd.read_csv(io.StringIO(r.text), sep="\t", dtype={"GEOID": str})
        df.columns = df.columns.str.strip()
        df = df[df["GEOID"].str[2:5].isin(c["counties"])]
        df["city"] = city
        frames.append(df[["GEOID", "city", "ALAND", "INTPTLAT", "INTPTLONG"]])
    pd.concat(frames).to_csv(RAW / "tracts.csv", index=False)
    print("tracts saved", flush=True)


def poi():
    rows = []
    for city, c in CITIES.items():
        s, w, n, e = c["bbox"]
        for cat, tag in POI_QUERIES.items():
            q = (f"[out:json][timeout:180];(node{tag}({s},{w},{n},{e});"
                 f"way{tag}({s},{w},{n},{e}););out center;")
            for attempt in range(5):
                r = requests.post("https://overpass-api.de/api/interpreter", data={"data": q},
                                  headers=UA, timeout=400)
                if r.status_code == 200:
                    break
                print(f"  overpass {r.status_code}, retrying", flush=True)
                time.sleep(30 * (attempt + 1))
            r.raise_for_status()
            els = r.json()["elements"]
            for el in els:
                lat = el.get("lat", el.get("center", {}).get("lat"))
                lon = el.get("lon", el.get("center", {}).get("lon"))
                if lat is not None:
                    rows.append(dict(city=city, category=cat, osm_id=el["id"], lat=lat, lon=lon))
            print(f"poi {city} {cat}: {len(els)}", flush=True)
            time.sleep(5)
    pd.DataFrame(rows).to_csv(RAW / "poi.csv", index=False)


def holidays():
    rows = []
    for year in range(2019, 2026):
        for h in get(f"https://date.nager.at/api/v3/PublicHolidays/{year}/US").json():
            rows.append(dict(date=h["date"], name=h["name"], national=h["global"],
                             counties=";".join(h["counties"] or [])))
    pd.DataFrame(rows).to_csv(RAW / "holidays.csv", index=False)
    print(f"holidays: {len(rows)}", flush=True)


if __name__ == "__main__":
    RAW.mkdir(parents=True, exist_ok=True)
    for step in (weather, holidays, tracts, acs, poi):
        step()
