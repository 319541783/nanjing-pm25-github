"""Small, dependency-free machine-learning toolkit (NumPy only).

The project environment ships without scikit-learn, so every model used in the
study is implemented here from scratch (histogram-based CART, random forest,
gradient boosting, ridge regression, logistic regression, k-means, PCA) together
with the evaluation metrics.  All routines are deterministic given a seed.
"""
from __future__ import annotations

import numpy as np

# ----------------------------------------------------------------------------
# metrics
# ----------------------------------------------------------------------------


def rmse(y, yhat) -> float:
    return float(np.sqrt(np.mean((np.asarray(y) - np.asarray(yhat)) ** 2)))


def mae(y, yhat) -> float:
    return float(np.mean(np.abs(np.asarray(y) - np.asarray(yhat))))


def r2(y, yhat) -> float:
    y = np.asarray(y, dtype=float)
    yhat = np.asarray(yhat, dtype=float)
    ss_res = np.sum((y - yhat) ** 2)
    ss_tot = np.sum((y - y.mean()) ** 2)
    return float(1.0 - ss_res / ss_tot)


def accuracy(y, yhat) -> float:
    return float(np.mean(np.asarray(y) == np.asarray(yhat)))


def confusion(y, yhat):
    y = np.asarray(y, dtype=int)
    yhat = np.asarray(yhat, dtype=int)
    tp = int(np.sum((y == 1) & (yhat == 1)))
    tn = int(np.sum((y == 0) & (yhat == 0)))
    fp = int(np.sum((y == 0) & (yhat == 1)))
    fn = int(np.sum((y == 1) & (yhat == 0)))
    return np.array([[tn, fp], [fn, tp]])


def precision_recall_f1(y, yhat):
    cm = confusion(y, yhat)
    tn, fp = cm[0]
    fn, tp = cm[1]
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return float(prec), float(rec), float(f1)


def roc_auc(y, score) -> float:
    """Rank-based AUC (Mann-Whitney U), ties handled by average ranks."""
    y = np.asarray(y, dtype=int)
    score = np.asarray(score, dtype=float)
    order = np.argsort(score, kind="mergesort")
    ranks = np.empty(len(score), dtype=float)
    s_sorted = score[order]
    i = 0
    while i < len(score):
        j = i
        while j + 1 < len(score) and s_sorted[j + 1] == s_sorted[i]:
            j += 1
        ranks[order[i : j + 1]] = 0.5 * (i + j) + 1.0
        i = j + 1
    n_pos = int(y.sum())
    n_neg = len(y) - n_pos
    if n_pos == 0 or n_neg == 0:
        return float("nan")
    return float((ranks[y == 1].sum() - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg))


def silhouette_score(X, labels) -> float:
    X = np.asarray(X, dtype=float)
    labels = np.asarray(labels)
    uniq = np.unique(labels)
    if len(uniq) < 2:
        return float("nan")
    sq = np.sum(X**2, axis=1)
    D = np.sqrt(np.maximum(sq[:, None] + sq[None, :] - 2 * X @ X.T, 0.0))
    s = np.zeros(len(X))
    for k in uniq:
        mask = labels == k
        if mask.sum() <= 1:
            continue
        own = D[np.ix_(mask, mask)]
        a = own.sum(axis=1) / (mask.sum() - 1)
        b = np.full(mask.sum(), np.inf)
        for k2 in uniq:
            if k2 == k:
                continue
            b = np.minimum(b, D[np.ix_(mask, labels == k2)].mean(axis=1))
        s[mask] = (b - a) / np.maximum(a, b)
    return float(s.mean())


# ----------------------------------------------------------------------------
# preprocessing
# ----------------------------------------------------------------------------


class StandardScaler:
    def fit(self, X):
        X = np.asarray(X, dtype=float)
        self.mu = X.mean(axis=0)
        self.sd = X.std(axis=0)
        self.sd[self.sd < 1e-12] = 1.0
        return self

    def transform(self, X):
        return (np.asarray(X, dtype=float) - self.mu) / self.sd

    def fit_transform(self, X):
        return self.fit(X).transform(X)


def quantile_bins(X, n_bins: int = 32):
    """Map every column to ordinal bin indices 0..n_bins-1 (edges from X).

    Binary / low-cardinality columns yield fewer edges than requested, so the
    edges are kept as a ragged list (one array per feature).
    """
    X = np.asarray(X, dtype=float)
    d = X.shape[1]
    qs = np.linspace(0, 100, n_bins + 1)[1:-1]
    edges = [np.unique(np.percentile(X[:, j], qs)) for j in range(d)]
    return apply_bins(X, edges), edges


def apply_bins(X, edges) -> np.ndarray:
    X = np.asarray(X, dtype=float)
    out = np.empty(X.shape, dtype=np.uint16)
    for j in range(X.shape[1]):
        out[:, j] = np.searchsorted(edges[j], X[:, j], side="left")
    return out


# ----------------------------------------------------------------------------
# histogram CART (regression + binary classification)
# ----------------------------------------------------------------------------


class Tree:
    """CART grown on pre-binned features, stored as flat arrays."""

    def __init__(self):
        self.feat, self.thr, self.left, self.right, self.value = [], [], [], [], []
        self.importance = None
        self.n_bins = 32

    def predict_binned(self, Xb):
        n = Xb.shape[0]
        node = np.zeros(n, dtype=np.int32)
        active = np.asarray(self.left)[node] != -1
        while active.any():
            idx = np.flatnonzero(active)
            nd = node[idx]
            f = np.asarray(self.feat)[nd]
            go_left = Xb[idx, f] <= np.asarray(self.thr)[nd]
            node[idx] = np.where(go_left, np.asarray(self.left)[nd],
                                 np.asarray(self.right)[nd])
            active[:] = False
            active[idx] = np.asarray(self.left)[node[idx]] != -1
        return np.asarray(self.value)[node]

    def predict_proba_binned(self, Xb):
        return self.predict_binned(Xb)


def fit_tree(Xb, y, task="regression", max_depth=20, min_samples_leaf=5,
             min_samples_split=10, max_features=None, rng=None):
    """Grow one CART tree on binned features.

    For every node the split search aggregates the samples into ordered bins and
    evaluates all cut points with cumulative sums, which keeps the Python loop
    over features (not over samples).
    """
    y = np.asarray(y, dtype=float)
    n, d = Xb.shape
    tree = Tree()
    tree.n_bins = int(Xb.max()) + 1
    tree.importance = np.zeros(d)

    def new_node():
        tree.feat.append(-1)
        tree.thr.append(0)
        tree.left.append(-1)
        tree.right.append(-1)
        tree.value.append(0.0)
        return len(tree.feat) - 1

    root = new_node()
    # stack entries: (sample_idx, depth, node_id)
    stack = [(np.arange(n), 0, root)]
    while stack:
        idx, depth, node_id = stack.pop()
        ys = y[idx]
        tree.value[node_id] = float(ys.mean()) if len(ys) else 0.0
        if depth >= max_depth or len(idx) < min_samples_split:
            continue
        base = _impurity(ys, task)
        if base <= 1e-9:
            continue
        if max_features is None or max_features >= d:
            cand = None
        else:
            cand = rng.choice(d, size=max_features, replace=False)
        best = _best_split(Xb, y, idx, cand, tree.n_bins, task,
                           min_samples_leaf, base)
        if best is None:
            continue
        j, cut, gain = best
        mask = Xb[idx, j] <= cut
        if mask.all() or not mask.any():
            continue
        li, ri = idx[mask], idx[~mask]
        left_id, right_id = new_node(), new_node()
        tree.feat[node_id] = int(j)
        tree.thr[node_id] = int(cut)
        tree.left[node_id] = left_id
        tree.right[node_id] = right_id
        tree.importance[j] += gain
        stack.append((ri, depth + 1, right_id))
        stack.append((li, depth + 1, left_id))
    if tree.importance.sum() > 0:
        tree.importance /= tree.importance.sum()
    return tree


def _impurity(y, task):
    if len(y) == 0:
        return 0.0
    if task == "regression":
        return float(np.sum((y - y.mean()) ** 2))
    p = float(y.mean())
    return float(len(y) * 2.0 * p * (1.0 - p))


def _best_split(Xb, y, idx, cand, n_bins, task, min_leaf, base):
    best = None
    n = len(idx)
    feats = range(Xb.shape[1]) if cand is None else cand
    for j in feats:
        b = Xb[idx, j].astype(np.int64)
        cnt = np.bincount(b, minlength=n_bins).astype(float)
        s = np.bincount(b, weights=y[idx], minlength=n_bins)
        c_cnt = np.cumsum(cnt)[:-1]
        c_s = np.cumsum(s)[:-1]
        nL, nR = c_cnt, n - c_cnt
        valid = (nL >= min_leaf) & (nR >= min_leaf)
        if not valid.any():
            continue
        tot_s = s.sum()
        if task == "regression":
            q = np.bincount(b, weights=y[idx] ** 2, minlength=n_bins)
            c_q = np.cumsum(q)[:-1]
            tot_q = q.sum()
            sse = (c_q - c_s**2 / np.maximum(nL, 1e-9)) + (
                (tot_q - c_q) - (tot_s - c_s) ** 2 / np.maximum(nR, 1e-9)
            )
            sse = np.where(valid, sse, np.inf)
            k = int(np.argmin(sse))
            gain = base - sse[k]
        else:
            pL = c_s / np.maximum(nL, 1e-9)
            pR = (tot_s - c_s) / np.maximum(nR, 1e-9)
            gini = (nL / n) * 2 * pL * (1 - pL) + (nR / n) * 2 * pR * (1 - pR)
            gini = np.where(valid, gini, np.inf)
            k = int(np.argmin(gini))
            gain = base / n - gini[k]
        if gain > 1e-10 and (best is None or gain > best[2]):
            best = (int(j), k, float(gain))
    return best


class RandomForest:
    """Bootstrap-aggregated CART ensemble with random feature subsets."""

    def __init__(self, n_trees=150, max_depth=22, min_samples_leaf=4,
                 max_features=None, seed=0, task="regression"):
        self.n_trees = n_trees
        self.max_depth = max_depth
        self.min_samples_leaf = min_samples_leaf
        self.max_features = max_features
        self.seed = seed
        self.task = task
        self.trees = []

    def fit(self, Xb, y):
        rng = np.random.default_rng(self.seed)
        n, d = Xb.shape
        mf = self.max_features or max(1, int(np.sqrt(d) * 1.2))
        self.trees = []
        for _ in range(self.n_trees):
            sample = rng.integers(0, n, n)
            tree = fit_tree(Xb[sample], np.asarray(y)[sample], task=self.task,
                            max_depth=self.max_depth,
                            min_samples_leaf=self.min_samples_leaf,
                            max_features=mf, rng=rng)
            self.trees.append(tree)
        return self

    def predict(self, Xb):
        preds = np.mean([t.predict_binned(Xb) for t in self.trees], axis=0)
        return preds

    def predict_proba(self, Xb):
        return self.predict(Xb)

    def importance(self, d):
        imp = np.zeros(d)
        for t in self.trees:
            imp += t.importance
        return imp / max(len(self.trees), 1)


class GradientBoosting:
    """Least-squares gradient boosting with shrinkage and row subsampling."""

    def __init__(self, n_trees=300, lr=0.05, max_depth=5, subsample=0.8,
                 min_samples_leaf=10, seed=0):
        self.n_trees = n_trees
        self.lr = lr
        self.max_depth = max_depth
        self.subsample = subsample
        self.min_samples_leaf = min_samples_leaf
        self.seed = seed

    def fit(self, Xb, y):
        rng = np.random.default_rng(self.seed)
        y = np.asarray(y, dtype=float)
        self.base = float(y.mean())
        pred = np.full(len(y), self.base)
        self.trees = []
        n = len(y)
        for _ in range(self.n_trees):
            resid = y - pred
            idx = rng.choice(n, size=max(2, int(self.subsample * n)), replace=False)
            tree = fit_tree(Xb[idx], resid[idx], task="regression",
                            max_depth=self.max_depth,
                            min_samples_leaf=self.min_samples_leaf)
            pred += self.lr * tree.predict_binned(Xb)
            self.trees.append(tree)
        return self

    def predict(self, Xb):
        pred = np.full(Xb.shape[0], self.base)
        for t in self.trees:
            pred += self.lr * t.predict_binned(Xb)
        return pred


class RidgeRegression:
    """Closed-form ridge with an unpenalised intercept."""

    def __init__(self, alpha=1.0):
        self.alpha = alpha

    def fit(self, X, y):
        X = np.asarray(X, dtype=float)
        y = np.asarray(y, dtype=float)
        self.x_mu = X.mean(axis=0)
        self.y_mu = y.mean()
        Xc = X - self.x_mu
        A = Xc.T @ Xc + self.alpha * np.eye(X.shape[1])
        self.w = np.linalg.solve(A, Xc.T @ (y - self.y_mu))
        return self

    def predict(self, X):
        return (np.asarray(X, dtype=float) - self.x_mu) @ self.w + self.y_mu


class LogisticRegression:
    """L2-regularised logistic regression trained with Adam."""

    def __init__(self, l2=1e-3, lr=0.05, epochs=400):
        self.l2 = l2
        self.lr = lr
        self.epochs = epochs

    def fit(self, X, y):
        X = np.asarray(X, dtype=float)
        y = np.asarray(y, dtype=float)
        n, d = X.shape
        self.w = np.zeros(d)
        self.b = 0.0
        mw, vw = np.zeros(d), np.zeros(d)
        mb, vb = 0.0, 0.0
        b1, b2, eps = 0.9, 0.999, 1e-8
        for t in range(1, self.epochs + 1):
            z = X @ self.w + self.b
            p = 1.0 / (1.0 + np.exp(-z))
            g = p - y
            gw = X.T @ g / n + self.l2 * self.w
            gb = float(g.mean())
            mw = b1 * mw + (1 - b1) * gw
            vw = b2 * vw + (1 - b2) * gw**2
            mb = b1 * mb + (1 - b1) * gb
            vb = b2 * vb + (1 - b2) * gb**2
            mw_hat = mw / (1 - b1**t)
            vw_hat = vw / (1 - b2**t)
            mb_hat = mb / (1 - b1**t)
            vb_hat = vb / (1 - b2**t)
            self.w -= self.lr * mw_hat / (np.sqrt(vw_hat) + eps)
            self.b -= self.lr * mb_hat / (np.sqrt(vb_hat) + eps)
        return self

    def predict_proba(self, X):
        z = np.asarray(X, dtype=float) @ self.w + self.b
        return 1.0 / (1.0 + np.exp(-z))

    def predict(self, X, threshold=0.5):
        return (self.predict_proba(X) >= threshold).astype(int)


# ----------------------------------------------------------------------------
# unsupervised
# ----------------------------------------------------------------------------


class KMeans:
    def __init__(self, k=4, n_init=10, max_iter=300, seed=0):
        self.k = k
        self.n_init = n_init
        self.max_iter = max_iter
        self.seed = seed

    def _init_pp(self, X, rng):
        n = len(X)
        centers = [X[rng.integers(n)]]
        d2 = np.sum((X - centers[0]) ** 2, axis=1)
        for _ in range(1, self.k):
            probs = d2 / d2.sum() if d2.sum() > 0 else np.full(n, 1 / n)
            centers.append(X[rng.choice(n, p=probs)])
            d2 = np.minimum(d2, np.sum((X - centers[-1]) ** 2, axis=1))
        return np.array(centers)

    def fit(self, X):
        X = np.asarray(X, dtype=float)
        rng = np.random.default_rng(self.seed)
        best_inertia = np.inf
        for _ in range(self.n_init):
            C = self._init_pp(X, rng)
            for _ in range(self.max_iter):
                D = ((X[:, None, :] - C[None, :, :]) ** 2).sum(axis=2)
                lab = D.argmin(axis=1)
                newC = np.array([
                    X[lab == k].mean(axis=0) if np.any(lab == k) else C[k]
                    for k in range(self.k)
                ])
                if np.allclose(newC, C, atol=1e-6):
                    C = newC
                    break
                C = newC
            inertia = float(((X - C[lab]) ** 2).sum())
            if inertia < best_inertia:
                best_inertia, self.centers_, self.labels_ = inertia, C, lab
        self.inertia_ = best_inertia
        return self

    def predict(self, X):
        X = np.asarray(X, dtype=float)
        D = ((X[:, None, :] - self.centers_[None, :, :]) ** 2).sum(axis=2)
        return D.argmin(axis=1)


def pca(X, k=2):
    X = np.asarray(X, dtype=float)
    mu = X.mean(axis=0)
    Xc = X - mu
    U, S, Vt = np.linalg.svd(Xc, full_matrices=False)
    scores = Xc @ Vt[:k].T
    var = S**2 / max(len(X) - 1, 1)
    ratio = var[:k] / var.sum()
    return scores, ratio, Vt[:k]
