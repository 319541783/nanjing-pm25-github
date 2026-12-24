"""Figures for the Beijing 2023-2025 study."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import plotkit as P  # noqa: E402
from plotkit import (AMBER, CORAL, GRAY, MUTED, NAVY, TEAL, Canvas, Axes)  # noqa: E402

FIG = ROOT / "figures"
FIG.mkdir(exist_ok=True)
R = json.loads((ROOT / "outputs" / "results.json").read_text(encoding="utf-8"))
A = np.load(ROOT / "outputs" / "artifacts.npz", allow_pickle=True)
INK = P.INK
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
TOP = 116


def ramp(t):
    t = float(np.clip(t, 0, 1))
    stops = [(0.0, (248, 245, 238)), (0.35, (240, 190, 110)),
             (0.7, (198, 82, 62)), (1.0, (92, 28, 38))]
    for (t0, c0), (t1, c1) in zip(stops[:-1], stops[1:]):
        if t <= t1:
            f = (t - t0) / (t1 - t0)
            return tuple(int(c0[i] + (c1[i] - c0[i]) * f) for i in range(3))
    return stops[-1][1]


def frame(w, h, title, subtitle=None, legend=None, title_size=27):
    c = Canvas(w, h)
    c.text(44, 24, title, title_size, INK, "la", "bold")
    if subtitle:
        c.text(44, 62, subtitle, 15, MUTED, "la")
    if legend:
        widths = [c.text_width(lbl, 13) + 34 for lbl, _ in legend]
        x = w - 44 - sum(widths) - 14 * (len(legend) - 1)
        for (lbl, col), wd in zip(legend, widths):
            c.line([(x, 36), (x + 20, 36)], col, 2.6)
            c.text(x + 27, 36, lbl, 13, INK, "lm")
            x += wd + 14
    return c


# ---------------------------------------------------------------------------
def fig_years():
    my = A["month_year"]          # month x year
    years = [int(y) for y in A["month_year_cols"]]
    annual = R["eda"]["annual_jan_nov"]
    cols = {2023: NAVY, 2024: AMBER, 2025: CORAL}
    legend = [(f"{y}  ({annual[str(y)]:.0f})", cols[y]) for y in years]
    c = frame(1180, 600, "Three years, no clean break",
              "Mean PM2.5 by month, 2023-2025 (Jan-Nov mean in brackets)",
              legend=legend)
    ax = Axes(c, (95, TOP + 10, 1100, 520), (0, 11), (0, 130),
              xticks=list(range(12)), xfmt=lambda v: MONTHS[int(v)],
              ylabel=None, tick_size=12)
    c.text(99, 92, "PM2.5 (ug/m3)", 11, GRAY, "la")
    for j, y in enumerate(years):
        xs = np.arange(12)
        ys = my[:, j]
        ok = ~np.isnan(ys)
        ax.polyline(xs[ok], ys[ok], cols[y], 3.0)
        ax.point(xs[ok][-1], ys[ok][-1], cols[y], 4)
    c.text(ax.xs(2.0), ax.ys(124), "winter", 12, MUTED, "ma")
    c.text(ax.xs(7.0), ax.ys(124), "summer", 12, MUTED, "ma")
    c.save(FIG / "fig01_years.png")


# ---------------------------------------------------------------------------
def fig_heatmap():
    mh = A["month_hour"]          # hour x month
    c = frame(1300, 640, "Pollution is a winter-night phenomenon",
              "Mean PM2.5 by hour of day and month, 2023-2025")
    left, top, right, bottom = 95, TOP, 1130, 560
    cw = (right - left) / 24
    ch = (bottom - top) / 12
    vmax = float(np.nanmax(mh))
    for m in range(12):
        for h in range(24):
            c.rect([left + h * cw, top + m * ch, left + (h + 1) * cw - 2,
                    top + (m + 1) * ch - 2], fill=ramp(mh[h, m] / vmax))
    for h in range(0, 24, 2):
        c.text(left + (h + 0.5) * cw, top - 12, str(h), 11, MUTED, "ms")
    for m, name in enumerate(MONTHS):
        c.text(left - 12, top + (m + 0.5) * ch, name, 11, MUTED, "rm")
    c.text((left + right) / 2, bottom + 24, "hour of day", 12, MUTED, "ma")
    bx0, bx1 = 1180, 1200
    for k in range(100):
        t = 1 - k / 99
        y = top + (bottom - top) * k / 99
        c.rect([bx0, y, bx1, y + (bottom - top) / 99 + 1], fill=ramp(t))
    c.text(bx1 + 10, top + 6, f"{vmax:.0f}", 12, MUTED, "lm")
    c.text(bx1 + 10, bottom - 6, "0", 12, MUTED, "lm")
    c.text(bx1 + 10, (top + bottom) / 2, "ug/m3", 11, MUTED, "lm")
    c.save(FIG / "fig02_heatmap.png")


# ---------------------------------------------------------------------------
def fig_wind():
    means = A["wind_bin_mean"]
    labels = ["0-5", "5-10", "10-15", "15-20", ">20"]
    sectors = list(A["wind_sectors"])
    sec_mean = A["wind_mean"]
    c = frame(1400, 620, "Mean PM2.5 by wind speed and direction",
              "Left: mean PM2.5 by wind speed (km/h). Right: by direction the wind blows from.")
    ax = Axes(c, (90, TOP + 30, 620, 520), (0, 5), (0, 120), xticks=[],
              tick_size=12)
    c.text(94, 92, "PM2.5 (ug/m3)", 11, GRAY, "la")
    for i, v in enumerate(means):
        ax.c.d.rectangle([ax.xs(i + 0.18) * P.S, ax.ys(v) * P.S,
                          ax.xs(i + 0.82) * P.S, ax.ys(0) * P.S], fill=ramp(v / 120))
        c.text(ax.xs(i + 0.5), ax.ys(v) - 14, f"{v:.0f}", 14, INK, "ms", "semibold")
        c.text(ax.xs(i + 0.5), 540, labels[i], 11, MUTED, "ma")
    c.text((90 + 620) / 2, 575, "wind speed (km/h)", 11, MUTED, "ma")

    ax2 = Axes(c, (780, TOP + 30, 1330, 520), (0, 8), (0, 120), xticks=[],
               tick_size=12)
    order = np.argsort(sec_mean)
    for pos, idx in enumerate(order):
        v = sec_mean[idx]
        col = TEAL if v < 65 else (CORAL if v > 85 else (150, 174, 196))
        ax2.c.d.rectangle([ax2.xs(pos + 0.2) * P.S, ax2.ys(v) * P.S,
                           ax2.xs(pos + 0.8) * P.S, ax2.ys(0) * P.S], fill=col)
        c.text(ax2.xs(pos + 0.5), ax2.ys(v) - 14, f"{v:.0f}", 12, INK, "ms")
        c.text(ax2.xs(pos + 0.5), 540, sectors[idx], 12, MUTED, "ms", "semibold")
    c.text((780 + 1330) / 2, 575, "wind direction (from)", 11, MUTED, "ma")
    c.save(FIG / "fig03_wind.png")


# ---------------------------------------------------------------------------
def fig_models():
    w = {r["model"]: r for r in R["regression_weather"]}
    g = {r["model"]: r for r in R["regression_gases"]}
    order = ["Ridge regression", "Random forest", "Gradient boosting"]
    c = frame(1180, 600, "What weather explains, what chemistry adds",
              "Holdout R-squared on 2025, never used in training",
              legend=[("weather + calendar", (150, 174, 196)), ("+ co-located gases", CORAL)])
    ax = Axes(c, (330, TOP + 10, 1010, 520), (0, 1.0), (0, len(order)),
              yticks=[], xticks=[0, 0.2, 0.4, 0.6, 0.8, 1.0], xlabel="R-squared")
    for pos, name in enumerate(order):
        y = len(order) - 1 - pos
        v1, v2 = w[name]["r2"], g[name]["r2"]
        c.text(320, ax.ys(y + 0.5), name, 14.5, INK, "rm")
        ax.c.d.rectangle([ax.xs(0) * P.S, ax.ys(y + 0.8) * P.S,
                          ax.xs(v1) * P.S, ax.ys(y + 0.56) * P.S], fill=(150, 174, 196))
        ax.c.d.rectangle([ax.xs(0) * P.S, ax.ys(y + 0.44) * P.S,
                          ax.xs(v2) * P.S, ax.ys(y + 0.2) * P.S], fill=CORAL)
        c.text(ax.xs(v1) + 8, ax.ys(y + 0.68), f"{v1:.2f}", 12, MUTED, "lm")
        c.text(ax.xs(v2) + 8, ax.ys(y + 0.32), f"{v2:.2f}", 12, INK, "lm", "semibold")
    c.save(FIG / "fig04_models.png")


# ---------------------------------------------------------------------------
def fig_roc():
    import features as F
    import mllib as M
    df = F.load(ROOT / "data")
    tr, te = F.split_by_year(df)
    Xtr, names, _ = F.design(tr)
    Xte, _, _ = F.design(te)
    sc = M.StandardScaler().fit(Xtr)
    y = (te.pm25.to_numpy() > 75).astype(int)
    lr = M.LogisticRegression(l2=1e-3, lr=0.05, epochs=800).fit(
        sc.transform(Xtr), (tr.pm25.to_numpy() > 75).astype(int))
    p = lr.predict_proba(sc.transform(Xte))
    order = np.argsort(-p)
    y = y[order]
    tpr = np.cumsum(y) / max(y.sum(), 1)
    fpr = np.cumsum(1 - y) / max((1 - y).sum(), 1)
    auc = M.roc_auc((te.pm25.to_numpy() > 75).astype(int), p)

    c = frame(900, 760, "Flagging dirty hours from the weather alone",
              "ROC of PM2.5 > 75 ug/m3 on 2025", title_size=25)
    ax = Axes(c, (100, TOP, 820, 650), (0, 1), (0, 1),
              xticks=[0, 0.25, 0.5, 0.75, 1.0], yticks=[0, 0.25, 0.5, 0.75, 1.0],
              xlabel="false positive rate", grid="y")
    ax.c.line([(ax.xs(0), ax.ys(0)), (ax.xs(1), ax.ys(1))], (200, 208, 216), 1.2)
    ax.polyline(fpr, tpr, CORAL, 3.0)
    c.text(ax.xs(0.42), ax.ys(0.28), f"AUC = {auc:.3f}", 20, INK, "la", "bold")
    c.text(ax.xs(0.42), ax.ys(0.22), "Logistic regression", 12, MUTED)
    c.text(ax.xs(0.06), ax.ys(0.9), "random", 11, (170, 180, 190))
    c.save(FIG / "fig05_roc.png")


# ---------------------------------------------------------------------------
def fig_clusters():
    xy = A["cluster_xy"]
    lab = A["cluster_labels"]
    prof = R["clustering"]["profiles"]
    color_of = {"Clean days": TEAL, "Summer ozone": AMBER,
                "Winter smog": CORAL, "Severe haze": (120, 32, 40)}
    naming = [(f"{p['label']} ({p['n_days']})", color_of[p["label"]]) for p in prof]

    c = Canvas(1200, 745)
    c.text(44, 24, "Four kinds of air", 26, INK, "la", "bold")
    c.text(44, 62, "Each dot is one day (1,065 days), placed by its PM2.5 and ozone "
                   "and coloured by regime", 14, MUTED, "la")
    x = 470
    for i, (label, col) in enumerate(naming):
        cx = x + (i % 2) * 360
        cy = 100 + (i // 2) * 24
        c.circle(cx, cy + 6, 5, fill=col)
        c.text(cx + 14, cy + 6, label, 12.5, INK, "lm")

    ax = Axes(c, (95, 160, 1120, 655), (0, 220), (0, 160),
              xticks=[0, 50, 100, 150, 200], yticks=[0, 40, 80, 120, 160],
              xlabel="daily mean PM2.5 (ug/m3)", grid="y")
    for i in np.sort(np.argsort(xy[:, 1])):
        c.circle(ax.xs(min(xy[i, 0], 218)), ax.ys(min(xy[i, 1], 158)), 2.7,
                 fill=color_of[prof[lab[i]]["label"]])
    c.text(99, 136, "daily mean ozone (ug/m3)", 11, GRAY, "la")
    c.save(FIG / "fig06_clusters.png")


# ---------------------------------------------------------------------------
def fig_daily():
    dates = pd.to_datetime(A["daily_dates"])
    daily = A["daily_mean"]
    roll = pd.Series(daily).rolling(30, min_periods=15).mean().to_numpy()
    c = frame(1500, 520, "Three years of daily air",
              "Daily city mean PM2.5 and its 30-day average, 2023-2025",
              legend=[("daily mean", (226, 210, 204)), ("30-day mean", CORAL)])
    ax = Axes(c, (80, TOP, 1450, 440), (0, len(daily)), (0, 320), xticks=[])
    ax.polyline(np.arange(len(daily)), daily, (226, 210, 204), 1.0)
    mask = ~np.isnan(roll)
    ax.polyline(np.arange(len(daily))[mask], roll[mask], CORAL, 3.0)
    start = dates[0]
    for d in pd.date_range("2023-07-01", "2025-10-01", freq="6MS"):
        t = (d - start).days
        if 0 <= t <= len(daily):
            ax.vline(t, (232, 236, 240), 1)
            c.text(t + 5, 450, d.strftime("%b"), 12, MUTED, "la")
            c.text(t + 5, 468, str(d.year), 10, GRAY, "la")
    c.text(84, 92, "PM2.5 (ug/m3)", 11, GRAY, "la")
    c.save(FIG / "fig07_daily.png")


if __name__ == "__main__":
    fig_years()
    fig_heatmap()
    fig_wind()
    fig_models()
    fig_roc()
    fig_clusters()
    fig_daily()
    print("figures written")
