"""Comparability between model sets (reports/comparability.json).

Coordinates of independently fitted models are not in a common system. This stage
compares sets only through quantities that are meaningful across fits, always on
the works the two sets share:

  * Procrustes disparity of the 3D work layouts (after optimal rotation/scaling);
  * Mantel correlation (Spearman, 199 permutations) of work-to-work distance
    matrices computed in each set's FULL space;
  * overlap (Jaccard) of each work's 5 nearest neighbours in full space.

Comparisons
  vocabulary   medieval-v1 vs medieval-v2: same works, same method; only the feature
               vocabulary differs (v1 chosen on medieval works, v2 on the whole corpus)
  growth       each frozen global set vs the current global set (config default) on
               the works they share: effect of adding a batch of later works
  refit_wider  every period set vs the current global set on that period's works:
               effect of fitting the axes on the whole historical range instead of one period
  projection   later works projected into a frozen set vs the same works in the
               current global set: agreement of their nearest works of the frozen set

Full-space work vectors are rebuilt deterministically with the same code as the
reduction stage (refits reproduce the stored coordinates; see tests).
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

from .analysis import distance_matrix, group_mean, knn_overlap, procrustes_disparity
from .paths import DATA, FEATURES, REDUCTIONS, REPORTS
from .reduce import cfg, fit_style, semantic_matrix, style_subset
from .versioning import archive_dir, model_sets

RNG = np.random.default_rng(0)


def _r(x, n=3):
    return None if x is None or not np.isfinite(x) else round(float(x), n)


def _mantel(D1, D2, perms=199):
    iu = np.triu_indices_from(D1, 1)
    r = spearmanr(D1[iu], D2[iu]).correlation
    n = len(D1)
    null = []
    for _ in range(perms):
        p = RNG.permutation(n)
        null.append(spearmanr(D1[iu], D2[p][:, p][iu]).correlation)
    return r, (1 + sum(x >= r for x in null)) / (perms + 1)


def work_space(set_name: str, model: str, c: dict) -> tuple[list[str], np.ndarray, np.ndarray, str]:
    """(works, full-space work vectors, 3D work coordinates, metric) of a set's model."""
    spec = model_sets()["sets"][set_name]
    pts = pd.read_parquet(REDUCTIONS / set_name / model / "points.parquet")
    wp = pts[pts.level == "work"].set_index("id")
    ms = json.loads((REDUCTIONS / set_name / "model_set.json").read_text(encoding="utf-8"))
    wids = ms["works"]
    if model.startswith("A"):
        pf = pd.read_parquet((archive_dir(set_name) / "features" if spec.get("frozen") else FEATURES) / "passage_features.parquet")
        pf = pf[pf.work_id.isin(wids)]
        sub, blocks = style_subset(pf, model)
        _, _, Z = fit_style(sub, blocks, c["reduction"]["pca_components"], c["features"]["corr_drop_threshold"])
        works, V = group_mean(Z, sub.work_id)
        metric = "euclidean"
    else:
        segs = pd.read_parquet((archive_dir(set_name) if spec.get("frozen") else DATA) / "segments.parquet")
        segs = segs[segs.work_id.isin(wids)].reset_index(drop=True)
        E, _, _ = semantic_matrix(c, segs, arch=archive_dir(set_name) if spec.get("frozen") else None)
        works, V = group_mean(E, segs.work_id)
        metric = "cosine"
    cols = [x for x in ["pc1", "pc2", "pc3", "u1", "u2", "u3"] if x in wp.columns]
    return list(works), V, wp.loc[list(works), cols].to_numpy(), metric


def compare_sets(a: tuple, b: tuple, restrict: list[str] | None = None) -> dict:
    wa, Va, Xa, metric = a
    wb, Vb, Xb, _ = b
    common = [w for w in wa if w in wb and (restrict is None or w in restrict)]
    if len(common) < 6:
        return {"n_common_works": len(common), "note": "too few common works"}
    ia, ib = [wa.index(w) for w in common], [wb.index(w) for w in common]
    Da, Db = distance_matrix(Va[ia], metric), distance_matrix(Vb[ib], metric)
    r, p = _mantel(Da, Db)
    return {"n_common_works": len(common), "procrustes_disparity_3d": _r(procrustes_disparity(Xa[ia], Xb[ib])),
            "mantel_spearman_full_space": _r(r), "mantel_p": _r(p, 4), "knn5_jaccard_full_space": _r(knn_overlap(Da, Db, 5))}


def covariates(cat: dict) -> pd.DataFrame:
    """Work-level covariates used only to describe axes (never to build them)."""
    segs = pd.read_parquet(DATA / "segments.parquet", columns=["work_id", "n_words", "form", "segment_id"])
    probes = pd.read_parquet(FEATURES / "probes.parquet")
    words = segs.groupby("work_id").n_words.sum()
    wk = pd.DataFrame(index=sorted(words.index))
    wk["log_words"] = np.log(words)
    wk["verse_share"] = segs.groupby("work_id").apply(lambda d: float((d.n_words * (d.form == "verse")).sum() / d.n_words.sum()))
    wk["date_mid"] = [(cat[w]["date"]["from"] + cat[w]["date"]["to"]) / 2 for w in wk.index]
    pr = probes.groupby("work_id").mean(numeric_only=True)
    for col in pr.columns:
        wk[col] = pr[col]
    return wk


def axis_correlations(works: list[str], W: np.ndarray, wk: pd.DataFrame, n_boot: int = 300) -> dict:
    """Spearman rho of each of the first three axes with each covariate, 95% bootstrap CI over works."""
    out = {}
    X = wk.reindex(works)
    for i in range(min(3, W.shape[1])):
        res = {}
        for cov in X.columns:
            x, y = X[cov].to_numpy(), W[:, i]
            ok = np.isfinite(x)
            if ok.sum() < 6 or np.nanstd(x[ok]) == 0:
                continue
            rho = spearmanr(y[ok], x[ok]).correlation
            idx = np.where(ok)[0]
            bs = [spearmanr(y[b], x[b]).correlation for b in (RNG.choice(idx, len(idx)) for _ in range(n_boot))]
            lo, hi = np.nanpercentile(bs, [2.5, 97.5])
            res[cov] = {"rho": _r(rho), "ci95": [_r(lo), _r(hi)]}
        out[f"pc{i + 1}"] = res
    return out


def axes_report(sets: dict, cat: dict) -> dict:
    """Computed axis descriptions for every PCA model of every set (reports/axes.json)."""
    wk = covariates(cat)
    out = {}
    for s in sets["sets"]:
        for m in ["A", "A-verse", "A-prose", "B"]:
            p = REDUCTIONS / s / m / "points.parquet"
            if not p.exists():
                continue
            pts = pd.read_parquet(p)
            wp = pts[pts.level == "work"].set_index("id")
            works = list(wp.index)
            out.setdefault(s, {})[m] = {"n_works": len(works),
                                        "probe_correlations_work_level": axis_correlations(works, wp[["pc1", "pc2", "pc3"]].to_numpy(), wk)}
    return out


def run(only=None) -> None:
    from .corpus import works_by_id
    c = cfg()
    cat = works_by_id()
    sets = model_sets()
    live = [s for s, v in sets["sets"].items() if (REDUCTIONS / s / "model_set.json").exists()]
    G = sets["default"]
    rep: dict = {"global_set": G, "note": __doc__.split("\n\n")[1].strip(), "comparisons": {}}
    cache = {}

    def ws(s, m):
        if (s, m) not in cache:
            cache[(s, m)] = work_space(s, m, c) if (REDUCTIONS / s / m / "points.parquet").exists() else None
        return cache[(s, m)]

    for m in ["A", "A-verse", "A-prose", "B", "C"]:
        out = {}
        if "medieval-v1" in live and "medieval-v2" in live and ws("medieval-v1", m) and ws("medieval-v2", m):
            out["vocabulary: medieval-v1 vs medieval-v2"] = compare_sets(ws("medieval-v1", m), ws("medieval-v2", m))
        if G in live and ws(G, m):
            for s in live:
                spec = sets["sets"][s]
                if s == G or not ws(s, m):
                    continue
                if spec.get("periods") == "all":
                    out[f"growth: {s} vs {G} (works of {s})"] = compare_sets(ws(s, m), ws(G, m))
                    continue
                period_works = [w for w in ws(G, m)[0] if cat[w]["period"] in spec["periods"]]
                out[f"refit_wider: {s} vs {G} ({', '.join(spec['periods'])} works)"] = \
                    compare_sets(ws(s, m), ws(G, m), restrict=period_works)
        rep["comparisons"][m] = out
    # projections: nearest frozen-set works of each projected work vs the same in the global set
    proj = {}
    for spec in sets.get("projections", []):
        for m in spec["models"]:
            p = REDUCTIONS / spec["into"] / m / f"projected_{spec['id']}.json"
            if not p.exists() or not ws(G, m):
                continue
            pj = json.loads(p.read_text(encoding="utf-8"))
            gw, gV, _, metric = ws(G, m)
            ref = set(json.loads((REDUCTIONS / spec["into"] / "model_set.json").read_text(encoding="utf-8"))["works"])
            agree1, jac3 = [], []
            per_work = {}
            for w, nb in pj["neighbours_work"].items():
                if w not in gw:
                    continue
                i = gw.index(w)
                refs = [x for x in gw if x in ref]
                D = distance_matrix(np.vstack([gV[i][None], gV[[gw.index(x) for x in refs]]]), metric)[0, 1:]
                g_order = [refs[j] for j in np.argsort(D)]
                p_order = [x["id"] for x in nb]
                agree1.append(g_order[0] == p_order[0])
                jac3.append(len(set(g_order[:3]) & set(p_order[:3])) / len(set(g_order[:3]) | set(p_order[:3])))
                per_work[w] = {"projection_top3": p_order[:3], "global_top3_among_frozen_set": g_order[:3]}
            proj[f"{spec['id']}/{m}"] = {"into": spec["into"], "global_set": G, "n_works": len(agree1), "top1_agreement": _r(np.mean(agree1)),
                                         "top3_jaccard_mean": _r(np.mean(jac3)), "per_work": per_work}
    rep["projection_vs_global"] = proj
    (REPORTS / "axes.json").write_text(json.dumps(axes_report(sets, cat), ensure_ascii=False, indent=1), encoding="utf-8")
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "comparability.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    print("comparability written", flush=True)
