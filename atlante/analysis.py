"""Shared numerical helpers: feature-matrix construction, work-weighted PCA, k-NN."""
from __future__ import annotations

import numpy as np
import pandas as pd

STYLE_BLOCKS = ["lex", "struct", "rhet", "mfw", "chr"]
FREQ_BLOCKS = {"mfw", "chr"}


def work_weights(work_ids: pd.Series | np.ndarray) -> np.ndarray:
    """Weight 1/n_rows(work), normalised to sum 1: every work counts equally."""
    s = pd.Series(np.asarray(work_ids))
    w = 1.0 / s.map(s.value_counts()).to_numpy(dtype=float)
    return w / w.sum()


def _wmean_sd(X: np.ndarray, w: np.ndarray):
    mu = (w[:, None] * X).sum(0)
    sd = np.sqrt((w[:, None] * (X - mu) ** 2).sum(0))
    return mu, sd


class StyleMatrix:
    """Transforms raw passage features into the standardised, block-weighted matrix.

    1. frequency blocks (mfw, chr): log(1 + 10000 * f), i.e. log of per-10k-word rate;
    2. drop constant features; work-weighted z-scores;
    3. drop one feature of every pair with |r| > threshold (lowest-variance-loading kept order);
    4. divide each block by sqrt(block size) so every block has equal total variance.
    The fitted object can transform new rows (sections) with the same parameters.
    """

    def __init__(self, blocks: list[str], corr_threshold: float = 0.95):
        self.blocks = blocks
        self.thr = corr_threshold

    def _raw(self, df: pd.DataFrame) -> pd.DataFrame:
        cols = [c for c in df.columns if c.split("_")[0] in self.blocks]
        X = df[cols].astype(float).copy()
        for c in cols:
            if c.split("_")[0] in FREQ_BLOCKS:
                X[c] = np.log1p(10000 * X[c])
        return X

    def fit(self, df: pd.DataFrame, w: np.ndarray):
        X = self._raw(df)
        X = X.loc[:, X.notna().all(0)]
        mu, sd = _wmean_sd(X.to_numpy(), w)
        keep = sd > 1e-9
        X = X.loc[:, keep]
        mu, sd = mu[keep], sd[keep]
        Z = (X.to_numpy() - mu) / sd
        # correlation pruning (weighted correlation of z-scores)
        C = (w[:, None] * Z).T @ Z
        cols = list(X.columns)
        dropped = []
        alive = np.ones(len(cols), bool)
        for i in range(len(cols)):
            if not alive[i]:
                continue
            for j in range(i + 1, len(cols)):
                if alive[j] and abs(C[i, j]) > self.thr:
                    alive[j] = False
                    dropped.append({"dropped": cols[j], "kept": cols[i], "r": round(float(C[i, j]), 3)})
        self.columns = [c for c, a in zip(cols, alive) if a]
        self.mu = pd.Series(mu, index=cols)[self.columns]
        self.sd = pd.Series(sd, index=cols)[self.columns]
        self.dropped = dropped
        sizes = pd.Series([c.split("_")[0] for c in self.columns]).value_counts()
        self.block_weight = {b: 1 / np.sqrt(n) for b, n in sizes.items()}
        self.col_weight = np.array([self.block_weight[c.split("_")[0]] for c in self.columns])
        return self

    def transform(self, df: pd.DataFrame) -> np.ndarray:
        X = self._raw(df)[self.columns].to_numpy()
        return (X - self.mu.to_numpy()) / self.sd.to_numpy() * self.col_weight


class WeightedPCA:
    def __init__(self, k: int = 10):
        self.k = k

    def fit(self, Z: np.ndarray, w: np.ndarray):
        self.mean_ = (w[:, None] * Z).sum(0)
        Xc = (Z - self.mean_) * np.sqrt(w)[:, None]
        U, S, Vt = np.linalg.svd(Xc, full_matrices=False)
        var = S ** 2
        self.total_var_ = var.sum()
        k = min(self.k, len(S))
        self.components_ = Vt[:k]
        # deterministic sign: largest-|loading| entry positive
        for i in range(k):
            j = np.argmax(np.abs(self.components_[i]))
            if self.components_[i, j] < 0:
                self.components_[i] *= -1
        self.explained_variance_ratio_ = var[:k] / self.total_var_
        return self

    def transform(self, Z: np.ndarray) -> np.ndarray:
        return (Z - self.mean_) @ self.components_.T


def length_residualise(E: np.ndarray, n_words: np.ndarray, w: np.ndarray) -> np.ndarray:
    """Remove the part of every embedding dimension that is predictable from segment length
    (work-weighted least squares on [1, log n, (log n)^2]), keep the weighted mean, renormalise.
    Motivation: validation showed raw e5 embeddings carry a strong segment-length signal
    (short lyric segments vs long prose segments) that is not a semantic property."""
    beta, mean = length_fit(E, n_words, w)
    return length_apply(E, n_words, beta, mean)


def _length_design(n_words: np.ndarray) -> np.ndarray:
    L = np.log(np.asarray(n_words, dtype=float))
    return np.column_stack([np.ones_like(L), L, L ** 2])


def length_fit(E: np.ndarray, n_words: np.ndarray, w: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Fit the length regression of length_residualise (so new rows can be adjusted
    with the parameters of an existing model, e.g. when projecting into a frozen set)."""
    X = _length_design(n_words)
    sw = np.sqrt(w)[:, None]
    beta, *_ = np.linalg.lstsq(X * sw, E * sw, rcond=None)
    return beta, (w[:, None] * E).sum(0)


def length_apply(E: np.ndarray, n_words: np.ndarray, beta: np.ndarray, mean: np.ndarray) -> np.ndarray:
    R = E - _length_design(n_words) @ beta + mean
    return (R / np.linalg.norm(R, axis=1, keepdims=True)).astype(np.float32)


def group_mean(values: np.ndarray, groups: pd.Series | np.ndarray) -> tuple[list, np.ndarray]:
    g = pd.Series(np.asarray(groups))
    order = list(dict.fromkeys(g))
    idx = {k: i for i, k in enumerate(order)}
    out = np.zeros((len(order), values.shape[1]))
    cnt = np.zeros(len(order))
    for i, k in enumerate(g):
        out[idx[k]] += values[i]
        cnt[idx[k]] += 1
    return order, out / cnt[:, None]


def knn(V: np.ndarray, ids: list[str], k: int, metric: str = "cosine") -> dict:
    if metric == "cosine":
        U = V / np.linalg.norm(V, axis=1, keepdims=True)
        D = 1 - U @ U.T
    else:
        sq = (V ** 2).sum(1)
        D = np.sqrt(np.maximum(sq[:, None] + sq[None, :] - 2 * V @ V.T, 0))
    np.fill_diagonal(D, np.inf)
    out = {}
    for i, a in enumerate(ids):
        nn = np.argsort(D[i])[:min(k, len(ids) - 1)]  # never the work itself, even when n <= k
        out[a] = [{"id": ids[j], "distance": round(float(D[i, j]), 4)} for j in nn]
    return out


def distance_matrix(V: np.ndarray, metric: str = "cosine") -> np.ndarray:
    if metric == "cosine":
        U = V / np.linalg.norm(V, axis=1, keepdims=True)
        return 1 - U @ U.T
    sq = (V ** 2).sum(1)
    return np.sqrt(np.maximum(sq[:, None] + sq[None, :] - 2 * V @ V.T, 0))


def knn_overlap(D1: np.ndarray, D2: np.ndarray, k: int) -> float:
    """Mean Jaccard overlap of k-NN sets under two distance matrices (same row order)."""
    D1, D2 = D1.copy(), D2.copy()
    np.fill_diagonal(D1, np.inf)
    np.fill_diagonal(D2, np.inf)
    s = []
    for i in range(len(D1)):
        a, b = set(np.argsort(D1[i])[:k]), set(np.argsort(D2[i])[:k])
        s.append(len(a & b) / len(a | b))
    return float(np.mean(s))


def procrustes_disparity(A: np.ndarray, B: np.ndarray) -> float:
    from scipy.spatial import procrustes
    return float(procrustes(A, B)[2])
