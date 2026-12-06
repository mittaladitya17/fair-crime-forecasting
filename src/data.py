"""Turn a city's cell-week panel into the arrays every model uses.

Y[i, t]     crime count of cell i in week t (t indexes the panel's weeks plus one final week)
Rows to predict: (i, t) -> Y[i, t+1], for every week t of the panel. A row is 'train' when
week t falls in 2019-2023 and 'test' when it falls in 2024-2025 (same split as the panel).
"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "data" / "processed"
CELL_M = 500
BBOX = {"chicago": (41.64, -87.94, 42.03, -87.52),
        "nyc": (40.49, -74.26, 40.92, -73.70),
        "seattle": (47.49, -122.44, 47.74, -122.23)}
CITIES = ["chicago", "nyc", "seattle"]
POIS = ["poi_bar", "poi_liquor_store", "poi_park", "poi_rail_station", "poi_school", "poi_transit_stop"]


def cell_latlon(gx, gy, city):
    """Center of a grid cell, inverting preprocess.project()."""
    s, w, n, e = BBOX[city]
    x, y = (gx + 0.5) * CELL_M, (gy + 0.5) * CELL_M
    return s + y / 110_540, w + x / (np.cos(np.radians((s + n) / 2)) * 111_320)


class CityData:
    def __init__(self, city):
        self.city = city
        p = pd.read_parquet(PROC / f"panel_{city}.parquet")
        cells = p.drop_duplicates("cell").set_index("cell")
        self.cell_ids = cells.index.to_numpy()
        weeks = np.sort(p["week"].unique())
        self.weeks = pd.DatetimeIndex(weeks).append(pd.DatetimeIndex([weeks[-1] + np.timedelta64(7, "D")]))
        N, T = len(self.cell_ids), len(self.weeks)
        ci = pd.Series(np.arange(N), index=self.cell_ids)[p["cell"]].to_numpy()
        ti = pd.Series(np.arange(T - 1), index=weeks)[p["week"]].to_numpy()
        Y = np.zeros((N, T))
        Y[ci, ti] = p["crime_count"].to_numpy()
        Y[ci, ti + 1] = p["y_next_week"].to_numpy()  # fills the final week
        self.Y = Y
        self.N, self.T = N, T

        gxy = np.array([c.split("_") for c in self.cell_ids], dtype=int)
        self.gx, self.gy = gxy[:, 0], gxy[:, 1]
        self.lat, self.lon = cell_latlon(self.gx, self.gy, city)
        self.nbr = self._neighbors()
        self.Ynb = np.zeros_like(Y)
        for j in range(8):
            ok = self.nbr[:, j] >= 0
            self.Ynb[ok] += Y[self.nbr[ok, j]]

        # static cell covariates (from the nearest census tract and POI counts)
        c = cells
        self.static = pd.DataFrame({
            "log_income": np.log(c["median_income"].clip(lower=5000)),
            "poverty_rate": c["poverty_rate"], "vacancy_rate": c["vacancy_rate"],
            "share_black": c["share_black"], "share_hispanic": c["share_hispanic"],
            "share_asian": c["share_asian"],
            **{f"log1p_{k}": np.log1p(c[k]) for k in POIS},
        }, index=self.cell_ids).fillna(0.0)
        self.group_income = c["group_income"].to_numpy()
        self.group_race = c["group_race"].to_numpy()

        # weekly covariates (index t = week t)
        w = p.drop_duplicates("week").set_index("week").reindex(self.weeks).ffill()
        woy = self.weeks.isocalendar().week.to_numpy().astype(float)
        self.weekly = pd.DataFrame({
            "tmax": w["tmax_mean"].to_numpy(), "prcp": w["prcp_total"].to_numpy(),
            "holiday": w["holidays"].fillna(0).to_numpy(),
            "sin_woy": np.sin(2 * np.pi * woy / 52.18), "cos_woy": np.cos(2 * np.pi * woy / 52.18),
        }, index=self.weeks)
        # holidays of the final (unlabeled) week are unknown in the panel; assume none
        self.is_train_t = np.asarray(self.weeks[:-1] < pd.Timestamp("2024-01-01"))

    def _neighbors(self):
        lut = {(a, b): i for i, (a, b) in enumerate(zip(self.gx, self.gy))}
        offs = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
        return np.array([[lut.get((a + dx, b + dy), -1) for dx, dy in offs]
                         for a, b in zip(self.gx, self.gy)])

    def background_X(self):
        """Design tensor X[i, t, :] for the background rate of target week t+1 (t = 0..T-2).

        Endemic level (52-week average) + cell covariates + calendar of the target week (known in advance) + weather of the
        last observed week t (no look-ahead). Standardized with training-period statistics.
        """
        S = self.static.to_numpy()
        W = self.weekly.to_numpy()
        Wt = np.column_stack([W[:-1, 0], W[:-1, 1], W[1:, 2], W[1:, 3], W[1:, 4]])  # tmax,prcp of t; calendar of t+1
        # endemic level: log of the cell's average weekly count over the last 52 observed weeks
        cs = np.concatenate([np.zeros((self.N, 1)), np.cumsum(self.Y, axis=1)], axis=1)
        t = np.arange(self.T - 1)
        lo = np.maximum(0, t - 51)
        longrun = (cs[:, t + 1] - cs[:, lo]) / (t + 1 - lo)
        X = np.concatenate([np.log(longrun + 0.1)[:, :, None],
                            np.repeat(S[:, None, :], self.T - 1, axis=1),
                            np.repeat(Wt[None, :, :], self.N, axis=0)], axis=2)
        tr = X[:, self.is_train_t, :].reshape(-1, X.shape[2])
        mu, sd = tr.mean(0), tr.std(0) + 1e-9
        X = (X - mu) / sd
        names = ["log_longrun_rate"] + list(self.static.columns) + ["tmax_last_week", "prcp_last_week", "holiday", "sin_woy", "cos_woy"]
        return np.concatenate([np.ones((self.N, self.T - 1, 1)), X], axis=2), ["intercept"] + names

    def targets(self):
        return self.Y[:, 1:]  # target for row (i, t)
