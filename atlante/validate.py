"""Stage 7 — validation. Writes reports/validation.json (all numbers) and
reports/VALIDATION.md (readable summary generated from the same numbers).

`python -m atlante validate embeddings` runs only the embedding-model comparison
(reports/embedding_eval.json), which is used to choose the model for B/C.
"""
from __future__ import annotations

import json
from collections import Counter

import numpy as np
import pandas as pd
import yaml
from scipy.stats import spearmanr
from sklearn.cluster import AgglomerativeClustering
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score

from .analysis import (STYLE_BLOCKS, StyleMatrix, WeightedPCA, distance_matrix, group_mean, knn_overlap,
                       procrustes_disparity, work_weights)
from .features import compute_table, cfg as fcfg
from .paths import CONFIG, CORPUS, DATA, EMBEDDINGS, FEATURES, REDUCTIONS, REPORTS

RNG = np.random.default_rng(0)


def _cfg():
    return yaml.safe_load((CONFIG / "pipeline.yaml").read_text(encoding="utf-8"))


def manifest() -> pd.DataFrame:
    from .corpus import works
    df = pd.DataFrame(works()).set_index("id")
    df["date_mid"] = [(d["from"] + d["to"]) / 2 for d in df.date]
    return df


def _r(x, n=3):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), n)


def upper(D):
    i = np.triu_indices(len(D), 1)
    return D[i]


def mantel(D1, D2, perms=999):
    a, b = upper(D1), upper(D2)
    r = spearmanr(a, b).correlation
    n = len(D1)
    cnt = 0
    for _ in range(perms):
        p = RNG.permutation(n)
        if spearmanr(a, upper(D2[np.ix_(p, p)])).correlation >= r:
            cnt += 1
    return r, (cnt + 1) / (perms + 1)


# --------------------------------------------------------------------------- embeddings
def evaluate_embeddings() -> dict:
    c = _cfg()
    segs = pd.read_parquet(DATA / "segments.parquet")
    # "substantive" change: at least 3% of word tokens differ after ignoring apostrophe/accent-only rules
    from .textutil import tokens
    import unicodedata

    def fold(t):
        return "".join(c for c in unicodedata.normalize("NFD", t) if unicodedata.category(c) != "Mn")
    share = []
    for a, b in zip(segs.text_orig, segs.text_norm):
        ta, tb = [fold(x) for x in tokens(a)], [fold(x) for x in tokens(b)]
        share.append(sum(x != y for x, y in zip(ta, tb)) / max(len(ta), 1))
    share = np.array(share)
    changed = share >= 0.03
    out = {"n_segments": len(segs), "n_segments_substantively_changed": int(changed.sum()),
           "mean_token_change_share_in_those": _r(share[changed].mean()) if changed.any() else None,
           "works_with_substantive_changes": segs[changed].work_id.value_counts().to_dict(), "models": {}}
    names = [m["name"] for m in c["embeddings"]["candidates"]] + ["lsa"]
    work_D = {}
    for name in names:
        d = EMBEDDINGS / name
        if not (d / "original.npy").exists():
            continue
        Eo, En = np.load(d / "original.npy"), np.load(d / "normalised.npy")
        res = {}
        # 1. spelling robustness on segments the normalisation changed
        idx = np.where(changed)[0]
        cos = (Eo[idx] * En[idx]).sum(1)
        res["orig_norm_cosine_mean"] = _r(cos.mean(), 4)
        sub = RNG.choice(idx, size=min(2000, len(idx)), replace=False)
        S = Eo[sub] @ En[sub].T
        res["orig_to_norm_top1_retrieval"] = _r((S.argmax(1) == np.arange(len(sub))).mean())
        # 2. work coherence: share of 10 nearest segments (other sections) from the same work,
        #    compared with the share expected from the same-form pool
        for version, E in [("original", Eo), ("normalised", En)]:
            samp = RNG.choice(len(segs), size=min(3000, len(segs)), replace=False)
            S = E[samp] @ E.T
            same_work, same_form_other = [], []
            wid, sec, form = segs.work_id.to_numpy(), segs.section_id.to_numpy(), segs.form.to_numpy()
            for row, i in enumerate(samp):
                s = S[row].copy()
                s[sec == sec[i]] = -np.inf
                nn = np.argpartition(-s, 10)[:10]
                same_work.append((wid[nn] == wid[i]).mean())
                same_form_other.append(((form[nn] == form[i]) & (wid[nn] != wid[i])).mean())
            res[f"{version}_knn10_same_work"] = _r(np.mean(same_work))
            res[f"{version}_knn10_same_form_other_work"] = _r(np.mean(same_form_other))
        work_ids, We = group_mean(En, segs.work_id)
        work_D[name] = distance_matrix(We)
        out["models"][name] = res
    if "lsa" in work_D:
        for name in work_D:
            if name != "lsa":
                out["models"][name]["work_distance_spearman_vs_lsa"] = _r(spearmanr(upper(work_D[name]),
                                                                                     upper(work_D["lsa"])).correlation)
    # same-work knn rate as a function of segment-pairs being from the same author is reported in the main report
    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "embedding_eval.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    return out


# --------------------------------------------------------------------------- helpers for model A
def fit_A(pf: pd.DataFrame, blocks, k=10, thr=0.95):
    w = work_weights(pf.work_id)
    sm = StyleMatrix(blocks, thr).fit(pf, w)
    Z = sm.transform(pf)
    pca = WeightedPCA(k).fit(Z, w)
    works, Wz = group_mean(Z, pf.work_id)
    _, Wp = group_mean(pca.transform(Z), pf.work_id)
    return {"sm": sm, "pca": pca, "Z": Z, "works": works, "Wz": Wz, "Wp": Wp}


def fit_B(E, segs, k=10):
    w = work_weights(segs.work_id)
    pca = WeightedPCA(k).fit(E, w)
    works, We = group_mean(E, segs.work_id)
    _, Wp = group_mean(pca.transform(E), segs.work_id)
    return {"pca": pca, "works": works, "We": We, "Wp": Wp}


def congruence(ref: np.ndarray, new: np.ndarray, k=3) -> list[float]:
    """Tucker congruence of each reference component with its best-matching new one."""
    C = np.abs(ref[:k] @ new[:k * 2].T) / (np.linalg.norm(ref[:k], axis=1)[:, None] * np.linalg.norm(new[:k * 2], axis=1)[None])
    return list(C.max(1))


def align(works_ref, X_ref, works_new, X_new):
    common = [w for w in works_ref if w in works_new]
    ia = [works_ref.index(w) for w in common]
    ib = [works_new.index(w) for w in common]
    return common, X_ref[ia], X_new[ib]


def compare_maps(works_a, Wa_full, Wa3, works_b, Wb_full, Wb3, k=5, metric="euclidean"):
    common, A3, B3 = align(works_a, Wa3, works_b, Wb3)
    _, Af, Bf = align(works_a, Wa_full, works_b, Wb_full)
    return {"n_common_works": len(common),
            "procrustes_disparity_3d": _r(procrustes_disparity(A3, B3)),
            f"knn{k}_jaccard_full_space": _r(knn_overlap(distance_matrix(Af, metric), distance_matrix(Bf, metric), k))}


# --------------------------------------------------------------------------- main report
def run(only=None) -> None:
    if only and "embeddings" in only:
        res = evaluate_embeddings()
        print(json.dumps(res, indent=1))
        return
    c = _cfg()
    man = manifest()
    rep: dict = {}
    pf = pd.read_parquet(FEATURES / "passage_features.parquet")
    passages = pd.read_parquet(DATA / "passages.parquet")
    segs = pd.read_parquet(DATA / "segments.parquet")
    units = pd.read_parquet(DATA / "units.parquet")
    probes = pd.read_parquet(FEATURES / "probes.parquet")
    k = c["reduction"]["knn"]

    # ---- corpus summary
    words = segs.groupby("work_id").n_words.sum()
    tre = words[[w for w in words.index if w.split("-")[0] in ("dante", "petrarca", "boccaccio")]].sum()
    from .versioning import model_sets
    rep["set"] = f"{model_sets()['default']} (every analysed work; see config/model_sets.yaml)"
    rep["corpus"] = {
        "n_works": int(words.size), "n_words": int(words.sum()), "n_sections": int(units.is_section.sum()),
        "n_segments": len(segs), "n_passages": len(passages), "n_pooled_passages": int(passages.pooled.sum()),
        "tre_corone_share_of_words": _r(tre / words.sum()),
        "tre_corone_share_of_works": _r(sum(w.split("-")[0] in ("dante", "petrarca", "boccaccio") for w in words.index) / words.size),
        "words_per_work": {w: int(n) for w, n in words.sort_values(ascending=False).items()},
        "works_per_period": {k: int(v) for k, v in man.period.reindex(words.index).value_counts().items()},
        "words_per_period": {k: int(v) for k, v in words.groupby(man.period.reindex(words.index)).sum().items()},
    }

    # ---- work-level covariates for probing axes
    wk = pd.DataFrame(index=sorted(words.index))
    wk["log_words"] = np.log(words)
    wk["verse_share"] = pf.groupby("work_id").form.apply(lambda s: (s == "verse").mean())
    wk["date_mid"] = man.date_mid.reindex(wk.index)
    # year of the source edition (edition confound): scanned source first, else Infotesto, else
    # the most common per-page edition; the first 4-digit year 1500-2099 found
    import re as _re
    eds = json.loads((CORPUS / "editions.json").read_text(encoding="utf-8"))

    def ed_year(e):
        cands = [x.get("anno", "") for x in e.get("editions", [])] + [e.get("infotesto", {}).get("edizione", "")] + \
                list(e.get("infotesto_per_page_editions", {}).keys())
        for s in cands:
            m = _re.findall(r"\b(1[5-9]\d\d|20\d\d)\b", s or "")
            if m:
                return float(m[-1])
        return np.nan
    wk["edition_year"] = [ed_year(eds.get(w, {})) for w in wk.index]
    pr = probes.groupby("work_id").mean(numeric_only=True)
    for col in pr.columns:
        wk[col] = pr[col]
    q = units[units.is_section].groupby("work_id").quality.agg(lambda s: s.dropna().iloc[0] if s.notna().any() else None)
    rep["covariates_note"] = "Work-level covariates used ONLY to interpret axes: verse share, log length, date (manifest), " \
                             "probe lexicon densities (tier I)."

    def probe_axes(works, Wp, ncomp=3):
        out = {}
        W = pd.DataFrame(Wp[:, :ncomp], index=works, columns=[f"pc{i + 1}" for i in range(ncomp)])
        X = wk.reindex(works)
        for pc in W.columns:
            res = {}
            for cov in X.columns:
                ok = X[cov].notna()
                rho = spearmanr(W.loc[ok, pc], X.loc[ok, cov]).correlation
                # bootstrap CI over works
                bs = []
                idx = np.where(ok)[0]
                for _ in range(300):
                    b = RNG.choice(idx, len(idx))
                    bs.append(spearmanr(W[pc].to_numpy()[b], X[cov].to_numpy()[b]).correlation)
                lo, hi = np.nanpercentile(bs, [2.5, 97.5])
                res[cov] = {"rho": _r(rho), "ci95": [_r(lo), _r(hi)]}
            out[pc] = res
        return out

    # ---- Model A
    A = fit_A(pf, STYLE_BLOCKS, 10, c["features"]["corr_drop_threshold"])
    rep["A"] = {"explained_variance": [_r(x) for x in A["pca"].explained_variance_ratio_],
                "probe_correlations_work_level": probe_axes(A["works"], A["Wp"])}
    # passage-level confounds: form (eta^2) and length
    P = A["pca"].transform(A["Z"])
    conf = {}
    for i in range(3):
        y = P[:, i]
        g = pf.form.to_numpy()
        grand = y.mean()
        eta2 = sum((g == f).sum() * (y[g == f].mean() - grand) ** 2 for f in np.unique(g)) / ((y - grand) ** 2).sum()
        conf[f"pc{i + 1}"] = {"eta2_form": _r(eta2), "spearman_log_tokens": _r(spearmanr(y, np.log(pf.n_tokens)).correlation)}
    rep["A"]["passage_level_confounds"] = conf

    # bootstrap stability over works
    works_all = sorted(pf.work_id.unique())
    cong = []
    for _ in range(100):
        bw = RNG.choice(works_all, len(works_all))
        parts = [pf[pf.work_id == w].assign(work_id=f"{w}#{j}") for j, w in enumerate(bw)]
        bpf = pd.concat(parts)
        Ab = fit_A(bpf, STYLE_BLOCKS, 6, c["features"]["corr_drop_threshold"])
        # compare loadings on the reference feature set
        ref_cols = A["sm"].columns
        comp_new = pd.DataFrame(Ab["pca"].components_, columns=Ab["sm"].columns).reindex(columns=ref_cols).fillna(0).to_numpy()
        cong.append(congruence(A["pca"].components_, comp_new, 3))
    cong = np.array(cong)
    rep["A"]["bootstrap_loading_congruence"] = {f"pc{i + 1}": {"mean": _r(cong[:, i].mean()), "p05": _r(np.percentile(cong[:, i], 5))}
                                                for i in range(3)}

    # feature-set sensitivity
    sens = {}
    for name, blocks in {"no_freq_blocks(lex,struct,rhet)": ["lex", "struct", "rhet"],
                         "no_punctuation(struct removed)": ["lex", "rhet", "mfw", "chr"],
                         "no_char_ngrams": ["lex", "struct", "rhet", "mfw"],
                         "mfw_only": ["mfw"]}.items():
        V = fit_A(pf, blocks, 10, c["features"]["corr_drop_threshold"])
        sens[name] = compare_maps(A["works"], A["Wz"], A["Wp"][:, :3], V["works"], V["Wz"], V["Wp"][:, :3])
    rep["A"]["feature_set_sensitivity"] = sens

    # original vs normalised text for the stylistic features
    fc = fcfg()
    cat = json.loads((FEATURES / "feature_catalog.json").read_text(encoding="utf-8"))
    lex = yaml.safe_load((CONFIG / "probe_lexicons.yaml").read_text(encoding="utf-8"))["lexicons"]
    from .textutil import tokens
    # recompute vocabulary on normalised text with the same procedure (equal weight per work)
    per = {}
    for wid, g in passages.groupby("work_id"):
        t = Counter()
        for txt in g.text_norm:
            t.update(tokens(txt))
        tot = sum(t.values())
        per[wid] = {kk: v / tot for kk, v in t.items()}
    agg, present = Counter(), Counter()
    for d in per.values():
        agg.update(d)
        present.update(d.keys())
    mfw_n = [w for w, _ in agg.most_common() if present[w] >= max(2, len(per) // 3)][:fc["mfw_n"]]
    pfn = compute_table(passages.assign(text_orig=passages.text_norm), "passage_id", fc, mfw_n, cat["char_ngrams"], lex)
    An = fit_A(pfn, STYLE_BLOCKS, 10, c["features"]["corr_drop_threshold"])
    rep["A"]["original_vs_normalised"] = compare_maps(A["works"], A["Wz"], A["Wp"][:, :3], An["works"], An["Wz"], An["Wp"][:, :3])

    # ---- Model B
    from .reduce import semantic_matrix
    from .analysis import length_residualise
    E, mname, version = semantic_matrix(c, segs)
    base_version = c["reduction"]["semantic_text"]
    B = fit_B(E, segs)
    rep["B"] = {"embedding_model": mname, "text_version": version, "length_adjusted": "length-adjusted" in version,
                "explained_variance": [_r(x) for x in B["pca"].explained_variance_ratio_],
                "probe_correlations_work_level": probe_axes(B["works"], B["Wp"])}
    Pb = B["pca"].transform(E)
    rep["B"]["passage_level_confounds"] = {
        f"pc{i + 1}": {"spearman_log_words": _r(spearmanr(Pb[:, i], np.log(segs.n_words)).correlation)} for i in range(3)}
    cong = []
    wl = sorted(segs.work_id.unique())
    for _ in range(100):
        bw = RNG.choice(wl, len(wl))
        idx = np.concatenate([np.where(segs.work_id.to_numpy() == w)[0] for w in bw])
        ids = np.concatenate([[f"{w}#{j}"] * int((segs.work_id == w).sum()) for j, w in enumerate(bw)])
        pca = WeightedPCA(6).fit(E[idx], work_weights(ids))
        cong.append(congruence(B["pca"].components_, pca.components_, 3))
    cong = np.array(cong)
    rep["B"]["bootstrap_loading_congruence"] = {f"pc{i + 1}": {"mean": _r(cong[:, i].mean()), "p05": _r(np.percentile(cong[:, i], 5))}
                                                for i in range(3)}
    other = "original" if base_version == "normalised" else "normalised"
    Eo, _, _ = semantic_matrix(c, segs, version=other)
    Bo = fit_B(Eo, segs)
    rep["B"][f"{base_version}_vs_{other}_text"] = compare_maps(B["works"], B["We"], B["Wp"][:, :3], Bo["works"], Bo["We"],
                                                               Bo["Wp"][:, :3], metric="cosine")
    # effect of the length adjustment itself
    Er, _, _ = semantic_matrix(c, segs, length_adjust=False)
    Br = fit_B(Er, segs)
    Pr = Br["pca"].transform(Er)
    rep["B"]["raw_embeddings_without_length_adjustment"] = {
        "explained_variance": [_r(x) for x in Br["pca"].explained_variance_ratio_[:5]],
        "segment_level_spearman_log_words": {f"pc{i + 1}": _r(spearmanr(Pr[:, i], np.log(segs.n_words)).correlation)
                                             for i in range(3)},
        "vs_adjusted": compare_maps(B["works"], B["We"], B["Wp"][:, :3], Br["works"], Br["We"], Br["Wp"][:, :3],
                                    metric="cosine")}

    # ---- period structure: how much of each axis is explained by the conventional period
    def eta2(y, g):
        y, g = np.asarray(y, float), np.asarray(g)
        grand = y.mean()
        return sum((g == f).sum() * (y[g == f].mean() - grand) ** 2 for f in np.unique(g)) / ((y - grand) ** 2).sum()
    per = man.period
    rep["period_structure"] = {
        "note": "eta^2 of the conventional period on each axis (share of the axis variance explained by period), "
                "at work level and at unit level (passages for A, segments for B); Spearman rho with the conventional date.",
        "A": {f"pc{i + 1}": {"eta2_period_work": _r(eta2(A["Wp"][:, i], per.reindex(A["works"]).to_numpy())),
                             "eta2_period_passage": _r(eta2(P[:, i], per.reindex(pf.work_id).to_numpy())),
                             "spearman_date_work": _r(spearmanr(A["Wp"][:, i], man.date_mid.reindex(A["works"])).correlation)}
              for i in range(3)},
        "B": {f"pc{i + 1}": {"eta2_period_work": _r(eta2(B["Wp"][:, i], per.reindex(B["works"]).to_numpy())),
                             "eta2_period_segment": _r(eta2(Pb[:, i], per.reindex(segs.work_id).to_numpy())),
                             "spearman_date_work": _r(spearmanr(B["Wp"][:, i], man.date_mid.reindex(B["works"])).correlation)}
              for i in range(3)},
    }

    # ---- model comparison (work-level distance matrices in full space)
    works = A["works"]
    _, Bwe = align(works, A["Wz"], B["works"], B["We"])[1:]
    D = {"A_stylistic": distance_matrix(A["Wz"], "euclidean"), "B_semantic": distance_matrix(Bwe, "cosine")}
    if (EMBEDDINGS / "lsa" / "normalised.npy").exists():
        L = np.load(EMBEDDINGS / "lsa" / "normalised.npy")
        lw, Lw = group_mean(L, segs.work_id)
        D["LSA_bag_of_words"] = distance_matrix(align(works, A["Wz"], lw, Lw)[2], "cosine")
    mc = {}
    names = list(D)
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            r, p = mantel(D[names[i]], D[names[j]])
            mc[f"{names[i]} vs {names[j]}"] = {"mantel_spearman": _r(r), "p": _r(p, 4),
                                               "knn5_jaccard": _r(knn_overlap(D[names[i]], D[names[j]], 5))}
    rep["model_comparison"] = mc

    # ---- leave-one-author-out
    authors = man.author.reindex(works)
    loao = {}
    multi = authors.value_counts()
    for a in [x for x in ["Dante Alighieri", "Francesco Petrarca", "Giovanni Boccaccio", "Niccolò Machiavelli",
                          "Ludovico Ariosto", "Torquato Tasso", "Pietro Bembo",
                          "Carlo Goldoni", "Vittorio Alfieri", "Galileo Galilei",
                          "Alessandro Manzoni", "Giacomo Leopardi",
                          "Giovanni Verga", "Gabriele D'Annunzio", "Giovanni Pascoli",
                          "Luigi Pirandello", "Grazia Deledda"] if multi.get(x, 0) > 0]:
        drop = set(authors[authors == a].index)
        A2 = fit_A(pf[~pf.work_id.isin(drop)], STYLE_BLOCKS, 10, c["features"]["corr_drop_threshold"])
        m = segs.work_id.isin(drop).to_numpy()
        # refit the whole semantic chain (length adjustment + PCA) without the author
        sub = segs[~m]
        E2 = length_residualise(Er[~m], sub.n_words.to_numpy(), work_weights(sub.work_id)) \
            if c["reduction"].get("length_adjust", True) else Er[~m]
        B2 = fit_B(E2, sub)
        loao[a] = {"A": compare_maps(A["works"], A["Wz"], A["Wp"][:, :3], A2["works"], A2["Wz"], A2["Wp"][:, :3]),
                   "B": compare_maps(B["works"], B["We"], B["Wp"][:, :3], B2["works"], B2["We"], B2["Wp"][:, :3], metric="cosine")}
    rep["leave_one_author_out"] = loao

    # ---- clusters vs conventional labels
    lab = man.reindex(works)
    cl = {}
    for model, X, metric in [("A", A["Wz"], "euclidean"), ("B", Bwe, "cosine")]:
        res = {}
        for label in ["genre", "tradition", "form", "period", "movement"]:
            if label not in lab or lab[label].nunique() < 2:
                continue
            y = lab[label].fillna("?").to_numpy()
            n_cl = len(set(y))
            if metric == "euclidean":
                pred = AgglomerativeClustering(n_clusters=n_cl, linkage="ward").fit_predict(X)
            else:
                pred = AgglomerativeClustering(n_clusters=n_cl, metric="cosine", linkage="average").fit_predict(X)
            ari = adjusted_rand_score(y, pred)
            null = [adjusted_rand_score(RNG.permutation(y), pred) for _ in range(500)]
            res[label] = {"n_clusters": n_cl, "ARI": _r(ari), "NMI": _r(normalized_mutual_info_score(y, pred)),
                          "ARI_null_p95": _r(np.percentile(null, 95)),
                          "clusters": {int(c_): [w for w, p_ in zip(works, pred) if p_ == c_] for c_ in sorted(set(pred))}}
        cl[model] = res
    rep["clusters_vs_labels"] = cl

    # ---- control expectations (reported, not used for tuning)
    def rank_of(Dm, a, b):
        if a not in works or b not in works:
            return None
        i, j = works.index(a), works.index(b)
        order = [works[x] for x in np.argsort(Dm[i]) if x != i]
        return order.index(b) + 1
    pairs = [("boccaccio-decameron", "novellino"), ("boccaccio-decameron", "sacchetti-trecentonovelle"),
             ("novellino", "sacchetti-trecentonovelle"), ("villani-nuova-cronica", "compagni-cronica"),
             ("compagni-cronica", "anonimo-romano-cronica"), ("cavalcanti-rime", "guinizzelli-rime"),
             ("cavalcanti-rime", "dante-rime"), ("lentini-rime", "siciliani-rime"), ("guittone-rime", "siciliani-rime"),
             ("dante-commedia", "petrarca-triumphi"), ("fiore", "dante-commedia"), ("fiore", "dante-rime"),
             ("passavanti-specchio", "fioretti"), ("boccaccio-filostrato", "boccaccio-teseida"),
             # Phase 4 (fixed on 2026-12-02 before any Renaissance result was computed)
             ("pulci-morgante", "boiardo-innamorato"), ("boiardo-innamorato", "ariosto-furioso"),
             ("ariosto-furioso", "tasso-liberata"), ("machiavelli-principe", "machiavelli-discorsi"),
             ("machiavelli-istorie", "guicciardini-storia"), ("machiavelli-mandragola", "bibbiena-calandria"),
             ("stampa-rime", "colonna-rime"), ("tasso-rime", "bembo-rime"), ("bruno-cena", "bruno-spaccio"),
             ("straparola-notti", "bandello-novelle"), ("castiglione-cortegiano", "bembo-asolani"),
             # cross-period expectations
             ("bembo-rime", "petrarca-rvf"), ("masuccio-novellino", "boccaccio-decameron"),
             ("bandello-novelle", "boccaccio-decameron"), ("guicciardini-storia", "villani-nuova-cronica"),
             ("tornabuoni-laudi", "jacopone-laude"),
             # Phase 4 batch 2 (fixed on 2026-12-02 before any batch 2 result was computed)
             ("tassoni-secchia", "lippi-malmantile"), ("marino-adone", "marinisti-lirica"),
             ("galilei-saggiatore", "galilei-dialogo"), ("galilei-dialogo", "algarotti-newtonianismo"),
             ("redi-esperienze", "galilei-saggiatore"), ("beccaria-delitti", "verri-tortura"),
             ("muratori-difetti", "beccaria-delitti"), ("goldoni-rusteghi", "goldoni-baruffe"),
             ("goldoni-locandiera", "goldoni-rusteghi"), ("alfieri-saul", "alfieri-mirra"),
             ("metastasio-didone", "metastasio-olimpiade"), ("maffei-merope", "alfieri-saul"),
             ("gozzi-memorie", "alfieri-vita"), ("maratti-rime", "paolini-rime"),
             # batch 2 cross-period expectations
             ("lippi-malmantile", "pulci-morgante"), ("basile-cunto", "straparola-notti"),
             ("marino-adone", "tasso-liberata"), ("andreini-rime", "tasso-rime"),
             ("gasparo-gozzi-novellette", "bandello-novelle"), ("alfieri-vita", "cellini-vita"),
             ("sarpi-concilio", "guicciardini-storia"), ("galilei-dialogo", "bruno-cena"),
             # Phase 4 batch 3 (fixed on 2026-12-02 before any batch 3 text was acquired)
             ("manzoni-adelchi", "manzoni-carmagnola"), ("manzoni-promessi-sposi", "grossi-marco-visconti"),
             ("dazeglio-fieramosca", "grossi-marco-visconti"), ("manzoni-promessi-sposi", "manzoni-colonna-infame"),
             ("leopardi-operette", "leopardi-zibaldone"), ("porta-poesie", "belli-sonetti"),
             ("grossi-ildegonda", "prati-edmenegarda"), ("mazzini-doveri", "gioberti-rinnovamento"),
             ("balbo-speranze", "gioberti-rinnovamento"), ("cuoco-saggio", "colletta-storia-napoli"),
             ("pellico-prigioni", "daponte-memorie"), ("manzoni-morale-cattolica", "rosmini-cinque-piaghe"),
             ("pellico-francesca", "manzoni-carmagnola"),
             # batch 3 cross-period expectations
             ("foscolo-carmi", "parini-giorno"), ("monti-bassvilliana", "dante-commedia"),
             ("nievo-confessioni", "gozzi-memorie"), ("leopardi-operette", "galilei-dialogo"),
             ("leopardi-canti", "petrarca-rvf"), ("colletta-storia-napoli", "guicciardini-storia"),
             ("giusti-versi", "parini-giorno"), ("leopardi-paralipomeni", "tassoni-secchia"),
             # Phase 4 batch 4 (fixed on 2026-12-02 before any batch 4 text was acquired)
             ("verga-malavoglia", "verga-mastro-don-gesualdo"), ("verga-vita-dei-campi", "verga-novelle-rusticane"),
             ("deroberto-vicere", "verga-mastro-don-gesualdo"), ("capuana-giacinta", "capuana-roccaverdina"),
             ("carducci-odi-barbare", "carducci-rime-nuove"), ("pascoli-myricae", "pascoli-castelvecchio"),
             ("dannunzio-alcyone", "dannunzio-paradisiaco"), ("dannunzio-piacere", "tarchetti-fosca"),
             ("svevo-una-vita", "svevo-senilita"), ("fogazzaro-piccolo-mondo", "fogazzaro-malombra"),
             ("deledda-canne-vento", "deledda-elias-portolu"), ("aboito-libro-versi", "praga-penombre"),
             ("tarchetti-fosca", "cboito-senso"), ("neera-teresa", "colombi-matrimonio"),
             ("deamicis-cuore", "collodi-pinocchio"), ("settembrini-ricordanze", "abba-quarto-volturno"),
             ("verga-cavalleria", "verga-vita-dei-campi"),
             # batch 4 cross-period expectations
             ("pascarella-sonetti", "belli-sonetti"), ("carducci-rime-nuove", "foscolo-carmi"),
             ("pascoli-myricae", "leopardi-canti"), ("verga-malavoglia", "manzoni-promessi-sposi"),
             ("fogazzaro-piccolo-mondo", "manzoni-promessi-sposi"), ("deroberto-vicere", "nievo-confessioni"),
             ("verga-capinera", "foscolo-ortis"), ("settembrini-ricordanze", "pellico-prigioni"),
             # Phase 4 batch 5 (fixed on 2026-12-03 before any batch 5 text was acquired)
             ("pirandello-mattia-pascal", "pirandello-serafino-gubbio"), ("pirandello-esclusa", "pirandello-mattia-pascal"),
             ("pirandello-cosi-e", "pirandello-liola"), ("gozzano-colloqui", "gozzano-via-rifugio"),
             ("gozzano-colloqui", "corazzini-liriche"), ("tozzi-occhi-chiusi", "tozzi-tre-croci"),
             ("michelstaedter-persuasione", "serra-esame"), ("panzini-lanterna", "panzini-viaggio"),
             ("deledda-marianna-sirca", "deledda-madre"), ("dannunzio-notturno", "tozzi-bestie"),
             ("corradini-nuovo-impero", "slataper-confini"), ("guglielminetti-ore-inutili", "negri-solitarie"),
             ("marinetti-manifesti", "corradini-nuovo-impero"),
             # batch 5 cross-period expectations
             ("dannunzio-notturno", "dannunzio-piacere"), ("deledda-madre", "deledda-canne-vento"),
             ("pirandello-mattia-pascal", "svevo-senilita"), ("pirandello-liola", "verga-cavalleria"),
             ("gozzano-colloqui", "pascoli-castelvecchio"), ("tozzi-tre-croci", "verga-mastro-don-gesualdo"),
             ("serao-suor-giovanna", "serao-fantasia"), ("negri-esilio", "negri-fatalita"),
             # Phase 4 batch 6 (fixed on 2026-12-03 before any batch 6 text was acquired)
             ("pirandello-sei-personaggi", "pirandello-ciascuno"), ("pirandello-ciascuno", "pirandello-questa-sera"),
             ("pirandello-vestire-ignudi", "pirandello-enrico-iv"), ("pirandello-uno-nessuno", "svevo-coscienza"),
             ("svevo-coscienza", "svevo-novella-vecchio"), ("tozzi-podere", "tozzi-giovani"),
             ("deledda-annalena-bilsini", "deledda-fuga-egitto"), ("deledda-cosima", "negri-stella-mattutina"),
             ("pavese-paesi-tuoi", "pavese-spiaggia"), ("gentile-manifesto", "mussolini-dottrina"),
             ("rosselli-scritti", "turati-pace-disarmo"), ("gramsci-quaderno-1", "rosselli-scritti"),
             ("marinetti-scatole-amore", "marinetti-cucina"), ("vivanti-sorella-messalina", "guglielminetti-porta-gioia"),
             # batch 6 cross-period expectations
             ("svevo-coscienza", "svevo-senilita"), ("pirandello-uno-nessuno", "pirandello-mattia-pascal"),
             ("pirandello-sei-personaggi", "pirandello-cosi-e"), ("tozzi-podere", "tozzi-tre-croci"),
             ("deledda-annalena-bilsini", "deledda-madre"), ("negri-stella-mattutina", "negri-solitarie"),
             ("marinetti-cucina", "marinetti-manifesti"), ("mussolini-dottrina", "corradini-nuovo-impero"),
             ("panzini-io-cerco-moglie", "panzini-lanterna"), ("vivanti-sorella-messalina", "vivanti-naja"),
             ("pavese-paesi-tuoi", "verga-malavoglia"), ("pavese-lavorare-stanca", "gozzano-colloqui")]
    rep["neighbour_rank_checks"] = {f"{a} -> {b}": {m: rank_of(Dm, a, b) for m, Dm in D.items()} for a, b in pairs}
    rep["neighbour_rank_note"] = f"Rank of the second work among the first work's neighbours (1 = nearest, out of {len(works) - 1})."

    # ---- UMAP seed stability
    uc = c["reduction"]["umap"]
    from .reduce import umap_embed
    Ys = [umap_embed(E, s, uc) for s in uc["seeds"][:3]]
    js_seg, js_work = [], []
    samp = RNG.choice(len(E), size=min(2000, len(E)), replace=False)
    for i in range(len(Ys)):
        for j in range(i + 1, len(Ys)):
            js_seg.append(knn_overlap(distance_matrix(Ys[i][samp], "euclidean"), distance_matrix(Ys[j][samp], "euclidean"), 10))
            wi = group_mean(Ys[i], segs.work_id)[1]
            wj = group_mean(Ys[j], segs.work_id)[1]
            js_work.append(knn_overlap(distance_matrix(wi, "euclidean"), distance_matrix(wj, "euclidean"), 5))
    from sklearn.manifold import trustworthiness
    tw = trustworthiness(E[samp], Ys[0][samp], n_neighbors=10, metric="cosine")
    Pw = B["pca"].transform(E[samp])[:, :3]
    tw_pca = trustworthiness(E[samp], Pw, n_neighbors=10, metric="cosine")
    rep["C"] = {"seed_stability_segment_knn10_jaccard": _r(np.mean(js_seg)),
                "seed_stability_work_centroid_knn5_jaccard": _r(np.mean(js_work)),
                "trustworthiness_umap3d_k10": _r(tw), "trustworthiness_pca3d_k10": _r(tw_pca)}

    REPORTS.mkdir(exist_ok=True)
    (REPORTS / "validation.json").write_text(json.dumps(rep, indent=1, ensure_ascii=False), encoding="utf-8")
    print("validation written", flush=True)
