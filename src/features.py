"""Data loading and feature construction for the Beijing 2023-2025 study."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

AQ_COLS = ["time", "pm25", "pm10", "no2", "so2", "co", "o3"]
WX_COLS = ["time", "temp", "rh", "dew", "pres", "rain", "wspd", "wdir"]


def load(data_dir: str | Path) -> pd.DataFrame:
    data_dir = Path(data_dir)
    aq = pd.read_csv(data_dir / "aq.csv", skiprows=3)
    wx = pd.read_csv(data_dir / "weather.csv", skiprows=3)
    aq.columns = AQ_COLS
    wx.columns = WX_COLS
    df = aq.merge(wx, on="time", how="inner")
    df["time"] = pd.to_datetime(df["time"])
    df = df.sort_values("time").reset_index(drop=True)
    df["date"] = df["time"].dt.normalize()
    df["year"] = df["time"].dt.year
    df["month"] = df["time"].dt.month
    df["hour"] = df["time"].dt.hour
    df["weekday"] = df["time"].dt.weekday
    df["dayofyear"] = df["time"].dt.dayofyear
    return df


def design(df: pd.DataFrame, with_pollutants: bool = False):
    """Calendar + weather design matrix (no pollutants by default)."""
    cols, names, groups = [], [], []

    def add(values, name, group):
        cols.append(np.asarray(values, dtype=float))
        names.append(name)
        groups.append(group)

    hr = df["hour"].to_numpy()
    for h in range(24):
        add(hr == h, f"hr_{h}", "hour")
    mo = df["month"].to_numpy()
    for m in range(1, 13):
        add(mo == m, f"month_{m}", "month")
    wd = df["weekday"].to_numpy()
    for d in range(7):
        add(wd == d, f"wd_{d}", "weekday")
    add(df["year"].to_numpy() + (mo - 1) / 12.0, "year_frac", "year")
    add(df["temp"].to_numpy(), "temp", "temp")
    add(df["rh"].to_numpy(), "rh", "humidity")
    add(df["dew"].to_numpy(), "dew", "dew")
    add(df["pres"].to_numpy(), "pres", "pressure")
    add(df["rain"].to_numpy(), "rain", "rain")
    add(df["wspd"].to_numpy(), "wspd", "wind_speed")
    rad = np.deg2rad(df["wdir"].to_numpy(dtype=float))
    add(np.sin(rad), "wdir_sin", "wind_dir")
    add(np.cos(rad), "wdir_cos", "wind_dir")
    if with_pollutants:
        for p in ("so2", "no2", "co", "o3"):
            add(df[p].to_numpy(), f"pol_{p}", "pollutant")

    X = np.column_stack(cols)
    return X, names, groups


def daily_mix(df: pd.DataFrame):
    """Daily means of the six pollutants, standardised across days."""
    daily = df.groupby("date")[["pm25", "pm10", "so2", "no2", "co", "o3"]].mean()
    daily = daily.dropna()
    Z = (daily - daily.mean()) / daily.std()
    return Z.to_numpy(), daily


def split_by_year(df: pd.DataFrame):
    train = df[df["year"] <= 2024].copy()
    test = df[df["year"] == 2025].copy()
    return train, test


def season(month: int) -> str:
    if month in (12, 1, 2):
        return "Winter"
    if month in (3, 4, 5):
        return "Spring"
    if month in (6, 7, 8):
        return "Summer"
    return "Autumn"
