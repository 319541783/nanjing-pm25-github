"""Run the Beijing 2023-2025 experiment suite.

Usage: python src/run_experiments.py
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import features as F  # noqa: E402
import mllib as M  # noqa: E402

OUT = ROOT / "outputs"
OUT.mkdir(exist_ok=True)
SEED = 42
GASES = ["so2", "no2", "co", "o3"]


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def regression(train, test, tag, with_pollutants=False):
    cols = ["pm25", "temp", "rh", "dew", "pres", "rain", "wspd", "wdir"] + (
        GASES if with_pollutants else [])
    tr = train.dropna(subset=cols)
    te = test.dropna(subset=cols)

    Xtr, names, groups = F.design(tr, with_pollutants=with_pollutants)
    Xte, _, _ = F.design(te, with_pollutants=with_pollutants)
    ytr = np.log1p(tr["pm25"].to_numpy())
    yte = te["pm25"].to_numpy()

    rows, preds = [], {}
    cap = float(np.percentile(tr["pm25"], 99.9))

    def record(model, pred):
        pred = np.clip(np.asarray(pred, dtype=float), 0, cap)
        row = {"model": model, "rmse": M.rmse(yte, pred), "mae": M.mae(yte, pred),
               "r2": M.r2(yte, pred)}
        rows.append(row)
        preds[model] = pred
        log(f"  [{tag}] {model:20s} RMSE={row['rmse']:6.1f} MAE={row['mae']:6.1f} R2={row['r2']:.3f}")

    record("Mean baseline", np.full(len(yte), tr["pm25"].mean()))

    scaler = M.StandardScaler().fit(Xtr)
    nval = int(len(tr) * 0.1)
    best_alpha, best_val = None, np.inf
    for alpha in [0.3, 1.0, 3.0, 10.0, 30.0, 100.0]:
        mdl = M.RidgeRegression(alpha=alpha).fit(scaler.transform(Xtr[:-nval]), ytr[:-nval])
        v = M.rmse(ytr[-nval:], mdl.predict(scaler.transform(Xtr[-nval:])))
        if v < best_val:
            best_alpha, best_val = alpha, v
    if best_alpha is None:
        best_alpha = 1.0
    ridge = M.RidgeRegression(alpha=best_alpha).fit(scaler.transform(Xtr), ytr)
    record("Ridge regression", np.expm1(ridge.predict(scaler.transform(Xte))))

    Xb, edges = M.quantile_bins(Xtr, 24)
    Xb_te = M.apply_bins(Xte, edges)

    rf = M.RandomForest(n_trees=150, max_depth=20, min_samples_leaf=5, seed=SEED)
    rf.fit(Xb, ytr)
    record("Random forest", np.expm1(rf.predict(Xb_te)))

    gbm = M.GradientBoosting(n_trees=300, lr=0.06, max_depth=6, subsample=0.8, seed=SEED)
    gbm.fit(Xb, ytr)
    record("Gradient boosting", np.expm1(gbm.predict(Xb_te)))

    imp = rf.importance(len(names))
    return {"rows": rows, "preds": preds, "y_test": yte, "names": names,
            "importance": {names[i]: float(v) for i, v in enumerate(imp)},
            "groups": groups}


def main():
    t0 = time.time()
    df = F.load(ROOT / "data")
    log(f"loaded {len(df)} hours, {df.date.nunique()} days, "
        f"{df.time.min().date()} .. {df.time.max().date()}")

    train, test = F.split_by_year(df)
    log(f"train {len(train)} (2023-2024) | test {len(test)} (2025)")

    results = {
        "data": {"n": int(len(df)), "n_train": int(len(train)), "n_test": int(len(test)),
                 "days": int(df.date.nunique()),
                 "start": str(df.time.min().date()), "end": str(df.time.max().date())},
        "eda": {},
    }

    # ---------------- regression -------------------------------------------
    log("regression: weather only")
    reg_w = regression(train, test, "weather")
    results["regression_weather"] = reg_w["rows"]

    log("regression: + co-located gases")
    reg_g = regression(train, test, "gases", with_pollutants=True)
    results["regression_gases"] = reg_g["rows"]

    imp = reg_w["importance"]
    total = sum(imp.values())
    group_imp = {}
    for name, g in zip(reg_w["names"], reg_w["groups"]):
        group_imp[g] = group_imp.get(g, 0.0) + imp[name] / total
    results["group_importance"] = group_imp

    # ---------------- classification ---------------------------------------
    thr = 75.0
    log(f"classification: PM2.5 > {thr}")
    Xtr, names, groups = F.design(train)
    Xte, _, _ = F.design(test)
    ytr = (train["pm25"].to_numpy() > thr).astype(int)
    yte = (test["pm25"].to_numpy() > thr).astype(int)
    scaler = M.StandardScaler().fit(Xtr)
    nval = int(len(train) * 0.1)
    Xb, edges = M.quantile_bins(Xtr, 24)
    Xb_te = M.apply_bins(Xte, edges)
    yval = ytr[-nval:]

    def tune(proba):
        best_t, best_f1 = 0.5, -1
        for t in np.linspace(0.05, 0.95, 19):
            _, _, f1 = M.precision_recall_f1(yval, (proba >= t).astype(int))
            if f1 > best_f1:
                best_t, best_f1 = float(t), f1
        return best_t

    probs, tuned, rows_c = {}, {}, []
    lr_v = M.LogisticRegression(l2=1e-3, lr=0.05, epochs=800).fit(
        scaler.transform(Xtr[:-nval]), ytr[:-nval])
    tuned["Logistic regression"] = tune(lr_v.predict_proba(scaler.transform(Xtr[-nval:])))
    lr = M.LogisticRegression(l2=1e-3, lr=0.05, epochs=800).fit(
        scaler.transform(Xtr), ytr)
    probs["Logistic regression"] = lr.predict_proba(scaler.transform(Xte))

    ct_v = M.fit_tree(Xb[:-nval], ytr[:-nval].astype(float), task="classification",
                      max_depth=10, min_samples_leaf=25)
    tuned["Decision tree"] = tune(ct_v.predict_proba_binned(Xb[-nval:]))
    ct = M.fit_tree(Xb, ytr.astype(float), task="classification",
                    max_depth=10, min_samples_leaf=25)
    probs["Decision tree"] = ct.predict_proba_binned(Xb_te)

    rf_v = M.RandomForest(n_trees=60, max_depth=16, min_samples_leaf=10, seed=SEED,
                          task="classification").fit(Xb[:-nval], ytr[:-nval].astype(float))
    tuned["Random forest"] = tune(rf_v.predict_proba(Xb[-nval:]))
    rf = M.RandomForest(n_trees=150, max_depth=16, min_samples_leaf=10, seed=SEED,
                        task="classification").fit(Xb, ytr.astype(float))
    probs["Random forest"] = rf.predict_proba(Xb_te)

    for name, proba in probs.items():
        pred = (proba >= tuned[name]).astype(int)
        prec, rec, f1 = M.precision_recall_f1(yte, pred)
        cm = M.confusion(yte, pred)
        rows_c.append({"model": name, "accuracy": M.accuracy(yte, pred),
                       "precision": prec, "recall": rec, "f1": f1,
                       "auc": M.roc_auc(yte, proba), "cm": cm.tolist(),
                       "threshold": tuned[name]})
        log(f"  {name:20s} acc={rows_c[-1]['accuracy']:.3f} F1={f1:.3f} "
            f"AUC={rows_c[-1]['auc']:.3f}")
    results["classification"] = rows_c
    results["threshold"] = thr

    # ---------------- clustering -------------------------------------------
    log("clustering days by pollutant mix")
    Zv, daily = F.daily_mix(df)
    curve = []
    for k in range(2, 7):
        lab = M.KMeans(k=k, n_init=10, seed=SEED).fit(Zv).labels_
        curve.append((k, float(M.silhouette_score(Zv, lab))))
        log(f"  k={k} silhouette={curve[-1][1]:.3f}")
    K = 4
    km = M.KMeans(k=K, n_init=30, seed=SEED).fit(Zv)
    labels = km.labels_
    order = np.argsort([daily.loc[labels == c, "pm25"].mean() for c in range(K)])
    remap = {int(old): int(new) for new, old in enumerate(order)}
    labels = np.array([remap[int(l)] for l in labels])

    prof = []
    for c in range(K):
        m = daily[labels == c]
        pm = float(m["pm25"].mean())
        o3 = float(m["o3"].mean())
        if pm < 50:
            label = "Clean days"
        elif o3 > 70:
            label = "Summer ozone"
        elif pm > 120:
            label = "Severe haze"
        else:
            label = "Winter smog"
        prof.append({"label": label, "n_days": int(m.shape[0]), "pm25": pm,
                     "pm10": float(m["pm10"].mean()), "so2": float(m["so2"].mean()),
                     "no2": float(m["no2"].mean()), "co": float(m["co"].mean()),
                     "o3": o3,
                     "winter_share": float(m.index.month.isin([12, 1, 2]).mean())})
    results["clustering"] = {"k": K, "silhouette": float(curve[K - 2][1]),
                             "curve": {"k": [c[0] for c in curve],
                                       "score": [c[1] for c in curve]},
                             "profiles": prof}

    # ---------------- EDA ---------------------------------------------------
    month_year = df.pivot_table(index="month", columns="year", values="pm25",
                                aggfunc="mean")
    month_hour = df.pivot_table(index="hour", columns="month", values="pm25",
                                aggfunc="mean")
    sector = df["wdir"].apply(lambda a: ["N", "NE", "E", "SE", "S", "SW", "W", "NW"][
        int(((a + 22.5) % 360) // 45)])
    wind = df.assign(sector=sector).groupby("sector")["pm25"].agg(["mean", "count"])
    bins = pd.cut(df["wspd"], [0, 5, 10, 15, 20, 60])
    wind_bins = df.groupby(bins, observed=False)["pm25"].agg(["mean", "count"])
    daily_city = df.groupby("date")["pm25"].mean()

    jan_nov = df[df.month <= 11]
    annual = jan_nov.groupby("year")["pm25"].mean()

    np.savez(
        OUT / "artifacts.npz",
        month_year=month_year.to_numpy(),
        month_year_cols=month_year.columns.to_numpy(),
        month_hour=month_hour.to_numpy(),
        wind_sectors=list(wind.index),
        wind_mean=wind["mean"].to_numpy(),
        wind_count=wind["count"].to_numpy(),
        wind_bin_mean=wind_bins["mean"].to_numpy(),
        wind_bin_count=wind_bins["count"].to_numpy(),
        daily_dates=daily_city.index.to_numpy(),
        daily_mean=daily_city.to_numpy(),
        annual=annual.to_numpy(),
        annual_years=annual.index.to_numpy(),
        cluster_xy=daily[["pm25", "o3"]].to_numpy(),
        cluster_labels=labels,
        y_test=reg_w["y_test"],
        pred_gbm=reg_w["preds"]["Gradient boosting"],
        pred_ridge=reg_w["preds"]["Ridge regression"],
        y_test_cls=yte,
        proba_rf=probs["Random forest"],
    )

    results["eda"].update({
        "mean_pm25": float(df["pm25"].mean()),
        "median_pm25": float(df["pm25"].median()),
        "share_above_75": float((df["pm25"] > 75).mean()),
        "share_above_150": float((df["pm25"] > 150).mean()),
        "max_pm25": float(df["pm25"].max()),
        "annual_jan_nov": {int(k): float(v) for k, v in annual.items()},
        "share75_jan_nov": {int(k): float(v) for k, v in
                            jan_nov.assign(h=jan_nov.pm25 > 75).groupby("year")["h"].mean().items()},
        "wind_sector": {k: float(v) for k, v in wind["mean"].items()},
        "wind_bin": {str(k): float(v) for k, v in wind_bins["mean"].items()},
        "corr": {k: float(v) for k, v in
                 df[["pm25", "pm10", "so2", "no2", "co", "o3", "temp", "rh", "pres",
                     "rain", "wspd"]].corr()["pm25"].items()},
    })
    results["runtime_s"] = time.time() - t0

    (OUT / "results.json").write_text(
        json.dumps(results, indent=2, default=float), encoding="utf-8")
    log(f"done in {time.time()-t0:.0f}s")


if __name__ == "__main__":
    main()
