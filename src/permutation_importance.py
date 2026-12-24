"""Permutation importance of the weather-only logistic warning model.

For each feature block the block's columns are shuffled in the test year and
the drop in ROC-AUC relative to the untouched scores is recorded.  The mean
over five shuffles is reported.  Writes outputs/permutation_importance.json.

The numbers in slide 7 of the deck (month 0.182, wind speed 0.103, ...) come
from this script.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import features as F  # noqa: E402
import mllib as M  # noqa: E402

SEED = 0
N_SHUFFLES = 5


def main() -> None:
    df = F.load(ROOT / "data")
    train, test = F.split_by_year(df)
    Xtr, names, groups = F.design(train)
    Xte, _, _ = F.design(test)
    ytr = (train["pm25"].to_numpy() > 75).astype(int)
    yte = (test["pm25"].to_numpy() > 75).astype(int)

    scaler = M.StandardScaler().fit(Xtr)
    model = M.LogisticRegression(l2=1e-3, lr=0.05, epochs=800).fit(
        scaler.transform(Xtr), ytr)
    Xs = scaler.transform(Xte)
    base = float(M.roc_auc(yte, model.predict_proba(Xs)))

    rng = np.random.default_rng(SEED)
    out: dict[str, float] = {}
    for g in sorted(set(groups)):
        idx = [i for i, name in enumerate(names) if groups[i] == g]
        drops = []
        for _ in range(N_SHUFFLES):
            Xp = Xs.copy()
            perm = rng.permutation(len(Xp))
            Xp[:, idx] = Xp[perm][:, idx]
            drops.append(base - float(M.roc_auc(yte, model.predict_proba(Xp))))
        out[g] = float(np.mean(drops))

    out = dict(sorted(out.items(), key=lambda kv: -kv[1]))
    payload = {"base_auc": base, "n_shuffles": N_SHUFFLES, "seed": SEED, "delta_auc": out}
    path = ROOT / "outputs" / "permutation_importance.json"
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print("base AUC", round(base, 4))
    for k, v in out.items():
        print(f"{k:12s} {v:+.4f}")
    print("saved", path)


if __name__ == "__main__":
    main()
