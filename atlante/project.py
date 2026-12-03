"""Projection of later texts into a frozen model set (config/model_sets.yaml, `projections`).

A projection reads new texts on the axes of an existing, frozen model, with that
model's own fitted transformations:

  A, A-verse, A-prose  features computed with the frozen set's vocabulary (its most
                       frequent words and character 3-grams), standardised with its
                       means/SDs, weighted with its block weights, multiplied by its
                       PCA loadings;
  B                    the same e5 embeddings, length-corrected with the frozen set's
                       regression, multiplied by its PCA loadings.

The frozen fit is reconstructed from the archived inputs (data/archive/<set>/) and
the module ASSERTS that the reconstruction reproduces the archived coordinates
before projecting anything. UMAP (C) is not projected: UMAP's out-of-sample
transform does not preserve the global layout reliably enough to read.

Projected points never change the frozen axes. They answer "where would these
texts fall on the medieval axes?", which is comparable across time; the price is
that variation which only exists in the later texts is invisible on those axes.

Outputs: data/reductions/<set>/<model>/projected_<projection>.parquet (+ .json with
neighbours of every projected work among the frozen set's works, in full space).
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from .analysis import WeightedPCA, group_mean, length_apply, length_fit, work_weights
from .paths import DATA, EMBEDDINGS, FEATURES, REDUCTIONS
from .reduce import cfg, fit_style, style_subset
from .versioning import archive_dir, model_sets

TOL = 1e-6


def _features_with_vocab(df: pd.DataFrame, id_col: str, vocab: dict, c: dict) -> pd.DataFrame:
    import yaml

    from .features import compute_table
    from .paths import CONFIG
    lex = yaml.safe_load((CONFIG / "probe_lexicons.yaml").read_text(encoding="utf-8"))["lexicons"]
    # the frozen set's own feature definition (sets archived before feature version 2 did not fold accents)
    fc = {**c["features"], "fold_final_accents": (vocab.get("feature_config") or {}).get("fold_final_accents", False)}
    return compute_table(df, id_col, fc, vocab["mfw"], vocab["char_ngrams"], lex)


def _check(name: str, got: np.ndarray, ref: np.ndarray) -> float:
    err = float(np.abs(got - ref).max())
    assert err < TOL, f"projection base {name}: refit differs from archived coordinates by {err}"
    return err


def _neighbours(V_new: np.ndarray, new_ids: list[str], V_ref: np.ndarray, ref_ids: list[str], metric: str, k: int = 10):
    if metric == "cosine":
        a = V_new / np.linalg.norm(V_new, axis=1, keepdims=True)
        b = V_ref / np.linalg.norm(V_ref, axis=1, keepdims=True)
        D = 1 - a @ b.T
    else:
        D = np.sqrt(((V_new[:, None, :] - V_ref[None, :, :]) ** 2).sum(-1))
    return {w: [{"id": ref_ids[j], "distance": round(float(D[i, j]), 4)} for j in np.argsort(D[i])[:k]]
            for i, w in enumerate(new_ids)}


def project_style(spec: dict, proj_id: str, new_works: list[str], c: dict, report: dict) -> None:
    into = spec["into"]
    arch = archive_dir(into)
    vocab = json.loads((arch / "features" / "feature_catalog.json").read_text(encoding="utf-8"))
    pf_ref = pd.read_parquet(arch / "features" / "passage_features.parquet")
    passages = pd.read_parquet(DATA / "passages.parquet")
    segs = pd.read_parquet(DATA / "segments.parquet")
    new_p = passages[passages.work_id.isin(new_works)]
    pf_new = _features_with_vocab(new_p, "passage_id", vocab, c)
    # sections long enough for their own stylistic point
    sec = (segs[segs.work_id.isin(new_works)].groupby(["section_id", "work_id"], sort=False)
           .agg(text_orig=("text_orig", "\n".join), text_norm=("text_norm", "\n".join), n_words=("n_words", "sum"),
                form=("form", lambda s: s.iloc[0] if s.nunique() == 1 else "mixed")).reset_index())
    sec = sec[sec.n_words >= c["features"]["min_section_words_for_style"]]
    sf_new = _features_with_vocab(sec, "section_id", vocab, c)
    k = c["reduction"]["pca_components"]
    for name in [m for m in spec["models"] if m.startswith("A")]:
        ref_sub, blocks = style_subset(pf_ref, name)
        sm, pca, Z = fit_style(ref_sub, blocks, k, c["features"]["corr_drop_threshold"])
        stored = pd.read_parquet(REDUCTIONS / into / name / "points.parquet")
        sp = stored[stored.level == "passage"].set_index("id").loc[ref_sub.passage_id]
        err = _check(f"{into}/{name}", pca.transform(Z)[:, :3], sp[["pc1", "pc2", "pc3"]].to_numpy())
        new_sub, _ = style_subset(pf_new.reindex(columns=pf_new.columns.union(pf_ref.columns)), name)
        new_sub = new_sub.dropna(subset=sm.columns)
        if new_sub.empty:
            continue
        Zn = sm.transform(new_sub)
        Pn = pca.transform(Zn)
        cols = [f"pc{i + 1}" for i in range(Pn.shape[1])]
        rows = [{"level": "passage", "id": p, "work_id": w, **dict(zip(cols, v))}
                for p, w, v in zip(new_sub.passage_id, new_sub.work_id, Pn)]
        works, Wp = group_mean(Pn, new_sub.work_id)
        _, Wz = group_mean(Zn, new_sub.work_id)
        rows += [{"level": "work", "id": w, "work_id": w, **dict(zip(cols, v))} for w, v in zip(works, Wp)]
        s_sub = sf_new[sf_new.form.isin(ref_sub.form.unique())]
        if len(s_sub):
            Sz = sm.transform(s_sub.reindex(columns=s_sub.columns.union(sm.columns)))
            ok = np.isfinite(Sz).all(1)
            Sp = pca.transform(Sz[ok])
            rows += [{"level": "section", "id": s, "work_id": w, **dict(zip(cols, v))}
                     for s, w, v in zip(s_sub.section_id[ok], s_sub.work_id[ok], Sp)]
        out = pd.DataFrame(rows)
        out.to_parquet(REDUCTIONS / into / name / f"projected_{proj_id}.parquet", index=False)
        ref_works, Wz_ref = group_mean(Z, ref_sub.work_id)
        nb = _neighbours(Wz, works, Wz_ref, ref_works, "euclidean")
        (REDUCTIONS / into / name / f"projected_{proj_id}.json").write_text(json.dumps({
            "projection": proj_id, "into": into, "model": name, "n_works": len(works),
            "base_reproduction_max_abs_error": err,
            "neighbours_space": "frozen set's standardised feature space (euclidean); neighbours among the frozen set's works",
            "neighbours_work": nb}, ensure_ascii=False, indent=1), encoding="utf-8")
        report[name] = {"n_works": len(works), "n_passages": int(len(new_sub)), "base_error": err}
        print(f"[project {proj_id}/{name}] {len(works)} works, {len(new_sub)} passages; base check {err:.1e}", flush=True)


def project_semantic(spec: dict, proj_id: str, new_works: list[str], c: dict, report: dict) -> None:
    into = spec["into"]
    arch = archive_dir(into)
    r = c["reduction"]
    segs_ref = pd.read_parquet(arch / "segments.parquet")
    segs = pd.read_parquet(DATA / "segments.parquet")
    E_all = np.load(EMBEDDINGS / r["semantic_model"] / f"{r['semantic_text']}.npy")
    pos = pd.Series(range(len(segs)), index=segs.segment_id)
    ae = arch / "embeddings" / r["semantic_model"] / f"{r['semantic_text']}.npy"
    if ae.exists():
        # embeddings archived with the set: independent of later corrections to the live corpus
        E_ref = np.load(ae)
    else:
        # the frozen set's segments must still be in the corpus with identical text
        cur = segs.set_index("segment_id")
        assert (cur.loc[segs_ref.segment_id, "text_norm"].to_numpy() == segs_ref.text_norm.to_numpy()).all(), \
            f"segments of {into} changed since the set was archived"
        E_ref = E_all[pos.loc[segs_ref.segment_id].to_numpy()]
    w = work_weights(segs_ref.work_id)
    beta, mean = length_fit(E_ref, segs_ref.n_words.to_numpy(), w)
    Er = length_apply(E_ref, segs_ref.n_words.to_numpy(), beta, mean)
    pca = WeightedPCA(r["pca_components"]).fit(Er, w)
    stored = pd.read_parquet(REDUCTIONS / into / "B" / "points.parquet")
    sp = stored[stored.level == "segment"].set_index("id").loc[segs_ref.segment_id]
    err = _check(f"{into}/B", pca.transform(Er)[:, :3], sp[["pc1", "pc2", "pc3"]].to_numpy())
    new = segs[segs.work_id.isin(new_works)]
    En = length_apply(E_all[pos.loc[new.segment_id].to_numpy()], new.n_words.to_numpy(), beta, mean)
    Pn = pca.transform(En)
    cols = [f"pc{i + 1}" for i in range(Pn.shape[1])]
    rows = [{"level": "segment", "id": s, "work_id": wd, "section_id": sc, **dict(zip(cols, v))}
            for s, wd, sc, v in zip(new.segment_id, new.work_id, new.section_id, Pn)]
    secs, Sp = group_mean(Pn, new.section_id)
    sw = dict(zip(new.section_id, new.work_id))
    rows += [{"level": "section", "id": s, "work_id": sw[s], **dict(zip(cols, v))} for s, v in zip(secs, Sp)]
    works, Wp = group_mean(Pn, new.work_id)
    rows += [{"level": "work", "id": wd, "work_id": wd, **dict(zip(cols, v))} for wd, v in zip(works, Wp)]
    pd.DataFrame(rows).to_parquet(REDUCTIONS / into / "B" / f"projected_{proj_id}.parquet", index=False)
    _, We = group_mean(En, new.work_id)
    ref_works, We_ref = group_mean(Er, segs_ref.work_id)
    nb = _neighbours(We, works, We_ref, ref_works, "cosine")
    (REDUCTIONS / into / "B" / f"projected_{proj_id}.json").write_text(json.dumps({
        "projection": proj_id, "into": into, "model": "B", "n_works": len(works), "base_reproduction_max_abs_error": err,
        "neighbours_space": "mean length-corrected (frozen regression) e5 embedding (cosine); neighbours among the frozen set's works",
        "neighbours_work": nb}, ensure_ascii=False, indent=1), encoding="utf-8")
    report["B"] = {"n_works": len(works), "n_segments": int(len(new)), "base_error": err}
    print(f"[project {proj_id}/B] {len(works)} works, {len(new)} segments; base check {err:.1e}", flush=True)


def run(only=None) -> None:
    from .corpus import works_by_id
    c = cfg()
    cat = works_by_id()
    segs = pd.read_parquet(DATA / "segments.parquet", columns=["work_id"])
    for spec in model_sets().get("projections", []):
        if only and spec["id"] not in only:
            continue
        frozen = set(json.loads((REDUCTIONS / spec["into"] / "model_set.json").read_text(encoding="utf-8"))["works"])
        new_works = sorted(w for w in set(segs.work_id) if cat[w]["period"] in spec["periods"] and w not in frozen)
        if not new_works:
            continue
        report: dict = {"projection": spec["id"], "into": spec["into"], "works": new_works}
        project_style(spec, spec["id"], new_works, c, report)
        if "B" in spec["models"]:
            project_semantic(spec, spec["id"], new_works, c, report)
        (REDUCTIONS / spec["into"] / f"projection_{spec['id']}.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    run()
