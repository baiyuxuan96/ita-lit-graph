"""Stage 6 — dimensionality reduction, per model set.

Model A  stylistic features -> work-weighted PCA   (fit on pooled passages)
           + within-form variants A-verse (adds the verse block) and A-prose
Model B  semantic embeddings -> work-weighted PCA  (fit on segments)
Model C  semantic embeddings -> UMAP 3D            (fit on segments)

Model sets (config/model_sets.yaml) select the works a set is fitted on: the global
set uses every period; period sets use one period. Frozen sets (medieval-v1) are
never refitted here; texts can be projected into them with atlante.project.

Coordinates of higher levels are means of the coordinates of their lower-level
units (sections = mean of their segments/passages; works = mean of all of their
passages/segments). For PCA this equals projecting the mean vector; for UMAP it
is only a visual approximation, flagged as such.

Neighbour lists are computed in the FULL space (all standardised features for A;
full embedding vectors for B/C), never from the 3D coordinates.

Outputs: data/reductions/<set>/<model>/{points.parquet, model.json}, data/reductions/<set>/model_set.json
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import yaml

from .analysis import STYLE_BLOCKS, StyleMatrix, WeightedPCA, group_mean, knn, length_residualise, work_weights
from .paths import CONFIG, DATA, EMBEDDINGS, FEATURES, REDUCTIONS

MODELS = ["A", "A-verse", "A-prose", "B", "C"]


def cfg() -> dict:
    return yaml.safe_load((CONFIG / "pipeline.yaml").read_text(encoding="utf-8"))


def _save(set_name: str, name: str, points: pd.DataFrame, model: dict) -> None:
    d = REDUCTIONS / set_name / name
    d.mkdir(parents=True, exist_ok=True)
    points.to_parquet(d / "points.parquet", index=False)
    (d / "model.json").write_text(json.dumps(model, ensure_ascii=False, indent=1), encoding="utf-8")


def fit_style(pf: pd.DataFrame, blocks: list[str], k: int, thr: float):
    w = work_weights(pf.work_id)
    sm = StyleMatrix(blocks, thr).fit(pf, w)
    Z = sm.transform(pf)
    pca = WeightedPCA(k).fit(Z, w)
    return sm, pca, Z


def style_subset(pf: pd.DataFrame, name: str) -> tuple[pd.DataFrame, list[str]]:
    """The passages and feature blocks a stylistic model is fitted on."""
    if name == "A-verse":
        v = pf[pf.form == "verse"].dropna(axis=1, how="all")
        return v[v[[x for x in v.columns if x.startswith("verse_")]].notna().all(1)], STYLE_BLOCKS + ["verse"]
    if name == "A-prose":
        return pf[pf.form == "prose"], STYLE_BLOCKS
    return pf, STYLE_BLOCKS


def loadings(sm: StyleMatrix, pca: WeightedPCA) -> list[dict]:
    out = []
    for i, comp in enumerate(pca.components_):
        order = np.argsort(comp)
        out.append({
            "component": f"pc{i + 1}", "explained_variance": float(pca.explained_variance_ratio_[i]),
            "top_positive": [{"feature": sm.columns[j], "loading": round(float(comp[j]), 4)} for j in order[::-1][:15]],
            "top_negative": [{"feature": sm.columns[j], "loading": round(float(comp[j]), 4)} for j in order[:15]],
            "block_share": {b: round(float((comp[[c_.split("_")[0] == b for c_ in sm.columns]] ** 2).sum()), 4)
                            for b in sm.block_weight},
        })
    return out


def model_a(set_name: str, name: str, pf: pd.DataFrame, sf: pd.DataFrame, blocks: list[str], c: dict) -> dict:
    k = c["reduction"]["pca_components"]
    sm, pca, Z = fit_style(pf, blocks, k, c["features"]["corr_drop_threshold"])
    P = pca.transform(Z)
    works, Wz = group_mean(Z, pf.work_id)
    _, Wp = group_mean(P, pf.work_id)
    rows = [{"level": "passage", "id": pid, "work_id": wid, **{f"pc{i + 1}": P[j, i] for i in range(P.shape[1])}}
            for j, (pid, wid) in enumerate(zip(pf.passage_id, pf.work_id))]
    rows += [{"level": "work", "id": wid, "work_id": wid, **{f"pc{i + 1}": Wp[j, i] for i in range(P.shape[1])}}
             for j, wid in enumerate(works)]
    sec = sf[sf.work_id.isin(works) & sf.form.isin(pf.form.unique())]
    if len(sec):
        Sz = sm.transform(sec)
        ok = np.isfinite(Sz).all(1)
        Sp = pca.transform(Sz[ok])
        rows += [{"level": "section", "id": sid, "work_id": wid, **{f"pc{i + 1}": Sp[j, i] for i in range(P.shape[1])}}
                 for j, (sid, wid) in enumerate(zip(sec.section_id[ok], sec.work_id[ok]))]
    model = {
        "name": name, "set": set_name, "kind": "pca", "fit_on": "passages", "blocks": blocks,
        "n_fit_rows": int(len(pf)), "n_works": len(works), "n_features": len(sm.columns),
        "dropped_correlated": sm.dropped, "block_weight": sm.block_weight,
        "explained_variance_ratio": [float(x) for x in pca.explained_variance_ratio_],
        "loadings": loadings(sm, pca),
        "neighbours_work": knn(Wz, works, c["reduction"]["knn"], metric="euclidean"),
        "neighbour_space": "full standardised feature space (euclidean)",
    }
    _save(set_name, name, pd.DataFrame(rows), model)
    return model


def semantic_matrix(c: dict, segs: pd.DataFrame | None = None, length_adjust: bool | None = None,
                    version: str | None = None, arch=None) -> tuple[np.ndarray, str, str]:
    """Embeddings used by Models B/C, row order = segs. With reduction.length_adjust (default
    true) the segment-length signal is regressed out (see analysis.length_residualise),
    fitted on exactly the segments passed in."""
    r = c["reduction"]
    m, v = r["semantic_model"], version or r["semantic_text"]
    all_segs = pd.read_parquet(DATA / "segments.parquet", columns=["segment_id"])
    E = np.load(EMBEDDINGS / m / f"{v}.npy")
    if arch is not None and (arch / "embeddings" / m / f"{v}.npy").exists():
        # frozen set with archived embeddings (rows = the archive's segments)
        all_segs = pd.read_parquet(arch / "segments.parquet", columns=["segment_id"])
        E = np.load(arch / "embeddings" / m / f"{v}.npy")
    if segs is None:
        segs = pd.read_parquet(DATA / "segments.parquet")
    else:
        pos = pd.Series(range(len(all_segs)), index=all_segs.segment_id)
        E = E[pos.loc[segs.segment_id].to_numpy()]
    adj = r.get("length_adjust", True) if length_adjust is None else length_adjust
    if adj:
        E = length_residualise(E, segs.n_words.to_numpy(), work_weights(segs.work_id))
        v = v + "+length-adjusted"
    return E, m, v


def model_b(set_name: str, c: dict, segs: pd.DataFrame, E: np.ndarray, mname: str, version: str) -> dict:
    k = c["reduction"]["pca_components"]
    w = work_weights(segs.work_id)
    pca = WeightedPCA(k).fit(E, w)
    P = pca.transform(E)
    rows = [{"level": "segment", "id": s, "work_id": wid, "section_id": sec,
             **{f"pc{i + 1}": P[j, i] for i in range(k)}}
            for j, (s, wid, sec) in enumerate(zip(segs.segment_id, segs.work_id, segs.section_id))]
    secs, Sp = group_mean(P, segs.section_id)
    sec_work = dict(zip(segs.section_id, segs.work_id))
    rows += [{"level": "section", "id": s, "work_id": sec_work[s], **{f"pc{i + 1}": Sp[j, i] for i in range(k)}}
             for j, s in enumerate(secs)]
    works, Wp = group_mean(P, segs.work_id)
    rows += [{"level": "work", "id": wid, "work_id": wid, **{f"pc{i + 1}": Wp[j, i] for i in range(k)}}
             for j, wid in enumerate(works)]
    _, We = group_mean(E, segs.work_id)
    model = {"name": "B", "set": set_name, "kind": "pca", "fit_on": "segments", "embedding_model": mname,
             "text_version": version, "n_fit_rows": int(len(segs)), "n_works": len(works),
             "explained_variance_ratio": [float(x) for x in pca.explained_variance_ratio_],
             "neighbours_work": knn(We, works, c["reduction"]["knn"], metric="cosine"),
             "neighbour_space": f"mean {mname} embedding of the work's segments (cosine)"}
    _save(set_name, "B", pd.DataFrame(rows), model)
    return model


def umap_embed(E: np.ndarray, seed: int, uc: dict) -> np.ndarray:
    import umap
    return umap.UMAP(n_components=3, n_neighbors=uc["n_neighbors"], min_dist=uc["min_dist"], metric=uc["metric"],
                     random_state=seed).fit_transform(E)


def model_c(set_name: str, c: dict, segs: pd.DataFrame, E: np.ndarray, mname: str, version: str) -> dict:
    uc = c["reduction"]["umap"]
    Y = umap_embed(E, uc["seeds"][0], uc)
    rows = [{"level": "segment", "id": s, "work_id": wid, "section_id": sec, "u1": Y[j, 0], "u2": Y[j, 1], "u3": Y[j, 2]}
            for j, (s, wid, sec) in enumerate(zip(segs.segment_id, segs.work_id, segs.section_id))]
    secs, Sy = group_mean(Y, segs.section_id)
    sec_work = dict(zip(segs.section_id, segs.work_id))
    rows += [{"level": "section", "id": s, "work_id": sec_work[s], "u1": v[0], "u2": v[1], "u3": v[2]}
             for s, v in zip(secs, Sy)]
    works, Wy = group_mean(Y, segs.work_id)
    rows += [{"level": "work", "id": w, "work_id": w, "u1": v[0], "u2": v[1], "u3": v[2]} for w, v in zip(works, Wy)]
    _, We = group_mean(E, segs.work_id)
    model = {"name": "C", "set": set_name, "kind": "umap", "fit_on": "segments", "embedding_model": mname,
             "text_version": version, "n_fit_rows": int(len(segs)), "n_works": len(works),
             "params": {k: uc[k] for k in ("n_neighbors", "min_dist", "metric")}, "seed": uc["seeds"][0],
             "centroid_note": "Section and work points are means of segment coordinates in UMAP space: a visual "
                              "approximation only, because UMAP is non-linear.",
             "neighbours_work": knn(We, works, c["reduction"]["knn"], metric="cosine"),
             "neighbour_space": f"mean {mname} embedding of the work's segments (cosine) - identical to Model B"}
    _save(set_name, "C", pd.DataFrame(rows), model)
    return model


def set_works(spec: dict, catalogue: dict, available: set[str]) -> list[str]:
    """Works of a model set: every analysed work whose catalogue period is in the set's periods."""
    periods = spec.get("periods", "all")
    return sorted(w for w in available if periods == "all" or catalogue[w]["period"] in periods)


def run(only=None) -> None:
    from .corpus import works_by_id
    from .versioning import corpus_version, model_sets, write_set_manifest

    c = cfg()
    pf_all = pd.read_parquet(FEATURES / "passage_features.parquet")
    sf_all = pd.read_parquet(FEATURES / "section_features.parquet")
    segs_all = pd.read_parquet(DATA / "segments.parquet")
    cat = works_by_id()
    ms = model_sets()
    for set_name, spec in ms["sets"].items():
        if spec.get("frozen") or (only and set_name not in only):
            continue
        wids = set_works(spec, cat, set(segs_all.work_id))
        if len(wids) < 3:
            print(f"[{set_name}] skipped: only {len(wids)} works")
            continue
        models = spec.get("models", MODELS)
        pf, sf = pf_all[pf_all.work_id.isin(wids)], sf_all[sf_all.work_id.isin(wids)]
        segs = segs_all[segs_all.work_id.isin(wids)].reset_index(drop=True)
        done = {}
        for name in [m for m in models if m.startswith("A")]:
            sub, blocks = style_subset(pf, name)
            if sub.work_id.nunique() < 3:
                print(f"[{set_name}/{name}] skipped: {sub.work_id.nunique()} works")
                continue
            m = model_a(set_name, name, sub, sf, blocks, c)
            done[name] = m["n_works"]
            print(f"[{set_name}/{name}] {m['n_works']} works, explained "
                  f"{[round(x, 3) for x in m['explained_variance_ratio'][:3]]}", flush=True)
        if "B" in models or "C" in models:
            E, mname, version = semantic_matrix(c, segs)
            if "B" in models:
                m = model_b(set_name, c, segs, E, mname, version)
                done["B"] = m["n_works"]
                print(f"[{set_name}/B] explained {[round(x, 3) for x in m['explained_variance_ratio'][:3]]}", flush=True)
            if "C" in models:
                m = model_c(set_name, c, segs, E, mname, version)
                done["C"] = m["n_works"]
                print(f"[{set_name}/C] done", flush=True)
        write_set_manifest(set_name, {
            "frozen": False, "label": spec.get("label"), "periods": spec.get("periods", "all"),
            "corpus_version": corpus_version(segs), "n_works": len(wids), "works": wids, "models": done,
            "features": "data/features (vocabulary chosen on the whole current corpus, equal weight per work)",
            "embedding": f"{c['reduction']['semantic_model']} on {c['reduction']['semantic_text']} text, "
                         f"length_adjust={c['reduction'].get('length_adjust', True)} (fitted within the set)"})
