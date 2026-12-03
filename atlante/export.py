"""Export compact JSON for the static web atlas (web/).

Nothing here computes coordinates. The stage repackages, for every model set
(config/model_sets.yaml) that has results:
  * coordinates from data/reductions/<set>/<model>/points.parquet (rounded);
  * projected coordinates (projections into frozen sets);
  * work-level neighbour lists from the model files, plus, for the global set,
    each work's nearest works in every OTHER period (full space);
  * section-level neighbour lists, computed here in the same FULL spaces the
    reduction stage uses (standardised style features for A*, length-adjusted
    e5 embeddings for B/C), never from the 3D coordinates;
  * axis statistics: reports/validation.json (global set), the archived validation
    (medieval-v1) and reports/axes.json (every set); human interpretations from
    config/axis_interpretations.yaml, attached to one set and flagged;
  * the catalogue and coverage report (reports/coverage.json);
  * provenance from the catalogue, corpus/editions.json and docs/CORPUS_TABLE.md.

Texts: only a short excerpt (first EXCERPT_WORDS words of the original text) of
each section is exported, with a link to the Wikisource page.

Before writing a set, the stage refits its stylistic models and ASSERTS that the
refit reproduces the stored coordinates (the full-space vectors used for
neighbours must be those of the stored model).

Outputs: web/data/{meta.json, sections.json (index), catalogue.json}, web/data/sections/<work>.json (section detail)
         web/data/sets/<set>/{points_<model>.json, neighbours_sections.json, projected_<proj>_<model>.json}
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import re
import shutil

import numpy as np
import pandas as pd
import yaml

from .analysis import group_mean
from .paths import CONFIG, DATA, DOCS, FEATURES, REDUCTIONS, REPORTS, WEB_DATA
from .reduce import MODELS, cfg, fit_style, semantic_matrix, style_subset
from .versioning import ARCHIVE, archive_dir, model_sets

EXCERPT_WORDS = 60
SECTION_K = 8
R = 4  # decimals for coordinates


def _sha(path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def _json(path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # allow_nan=False: a NaN or infinite value is a bug upstream, never valid JSON for the browser
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")


def _corpus_table() -> dict[tuple[str, str], dict]:
    """Rows of docs/CORPUS_TABLE.md (medieval works) keyed by (title, author prefix)."""
    rows = {}
    for line in (DOCS / "CORPUS_TABLE.md").read_text(encoding="utf-8").splitlines():
        if not line.startswith("| ") or line.startswith("| Author") or line.startswith("|---"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split(" | ")]
        if len(cells) < 6:
            continue
        author, title, _, _, edition, notes = cells[:6]
        rows[(title.strip("*"), author[:8])] = {"edition": edition, "notes": notes}
    return rows


def _md_links_to_text(s: str) -> str:
    return re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", s)


def _works(segs: pd.DataFrame, probes: pd.DataFrame) -> list[dict]:
    from .corpus import works
    from .editions import edition_string
    eds = json.loads((DATA.parent / "corpus" / "editions.json").read_text(encoding="utf-8"))
    table = _corpus_table()
    words = segs.groupby("work_id").n_words.sum()
    nsec = segs.groupby("work_id").section_id.nunique()
    verse_share = segs.groupby("work_id").apply(lambda d: float((d.n_words * (d.form == "verse")).sum() / d.n_words.sum()))
    pcols = [c for c in probes.columns if c.startswith("probe_")]
    pmean = probes.groupby("work_id")[pcols].mean()
    out = []
    for w in works():
        if w["id"] not in words.index:
            continue
        e = eds.get(w["id"], {})
        t = table.get((w["title"], w["author"][:8]), {})
        notes = _md_links_to_text(t.get("notes", ""))
        out.append({
            "id": w["id"], "author": w["author"], "title": w["title"], "genre": w.get("genre"),
            "tradition": w.get("tradition"), "movement": w.get("movement"), "period": w.get("period"),
            "century": w.get("century"), "form": w.get("form"), "variety": w.get("variety"), "region": w.get("region"),
            "date": w.get("date"), "flags": w.get("flags") or [], "batch": w.get("batch"),
            "n_words": int(words[w["id"]]), "n_sections": int(nsec.get(w["id"], 0)),
            "verse_share": round(float(verse_share[w["id"]]), 3),
            "source_url": e.get("root_url"), "source_title": e.get("root_title"),
            "rights": e.get("rights") or ["CC BY-SA 3.0", "GFDL"],
            "edition": t.get("edition") or edition_string(e),
            "notes": notes or w.get("status_note") or "",
            "partial": w["status"] == "partial" or "PARTIAL" in notes,
            "probes": {c.replace("probe_", ""): round(float(pmean.loc[w["id"], c]), 2) for c in pcols},
        })
    return out


def _section_paths(units: pd.DataFrame) -> dict[str, str]:
    lab = dict(zip(units.unit_id, units.label))
    par = dict(zip(units.unit_id, units.parent_id))
    dep = dict(zip(units.unit_id, units.depth))
    out = {}
    for u in units[units.is_section].unit_id:
        parts, x = [], u
        while isinstance(x, str) and dep.get(x, 0) > 0:
            parts.append(str(lab[x]))
            x = par.get(x)
        out[u] = " › ".join(reversed(parts))
    return out


def _excerpt(text: str, n: int = EXCERPT_WORDS) -> str:
    count, out = 0, []
    for ln in text.split("\n"):
        ws = ln.split()
        if not ws:
            continue
        if count + len(ws) > n:
            out.append(" ".join(ws[: n - count]) + " …")
            break
        out.append(" ".join(ws))
        count += len(ws)
    return "\n".join(out)


def _topk(X: np.ndarray, ids: list[str], work_of: dict[str, str], metric: str, k: int = SECTION_K, chunk: int = 1500):
    """For every row: k nearest overall and k nearest in OTHER works (full space), in chunks."""
    X = np.asarray(X, dtype=np.float32)
    if metric == "cosine":
        X = X / np.linalg.norm(X, axis=1, keepdims=True)
    sq = (X ** 2).sum(1)
    works = np.array([work_of[i] for i in ids])
    res = {}
    for s in range(0, len(ids), chunk):
        B = X[s:s + chunk]
        if metric == "cosine":
            D = 1 - B @ X.T
        else:
            D = np.sqrt(np.maximum((B ** 2).sum(1)[:, None] + sq[None, :] - 2 * B @ X.T, 0))
        for r in range(len(B)):
            j = s + r
            d = D[r]
            d[j] = np.inf
            kk = min(k, len(ids) - 1)
            o = np.argpartition(d, kk - 1)[:kk] if kk > 0 else np.array([], int)
            o = o[np.argsort(d[o])]
            dd = np.where(works == works[j], np.inf, d)
            o2 = np.argpartition(dd, kk - 1)[:kk] if kk > 0 else np.array([], int)
            o2 = o2[np.argsort(dd[o2])]
            res[ids[j]] = {"all": [(ids[i], round(float(d[i]), 4)) for i in o if np.isfinite(d[i])],
                           "other": [(ids[i], round(float(dd[i]), 4)) for i in o2 if np.isfinite(dd[i])]}
    return res


def _by_period(works: list[str], V: np.ndarray, metric: str, period_of: dict, k: int = 5) -> dict:
    """For every work, its k nearest works in each OTHER period (full space)."""
    Xn = V / np.linalg.norm(V, axis=1, keepdims=True) if metric == "cosine" else V
    if metric == "cosine":
        D = 1 - Xn @ Xn.T
    else:
        sq = (V ** 2).sum(1)
        D = np.sqrt(np.maximum(sq[:, None] + sq[None, :] - 2 * V @ V.T, 0))
    per = np.array([period_of[w] for w in works])
    out = {}
    for i, w in enumerate(works):
        d = {}
        for p in sorted(set(per)):
            if p == per[i]:
                continue
            idx = np.where(per == p)[0]
            o = idx[np.argsort(D[i, idx])[:k]]
            d[p] = [(works[j], round(float(D[i, j]), 4)) for j in o]
        out[w] = d
    return out


def _axes(set_name: str, name: str, model: dict, val: dict | None, axes_rep: dict, interp: dict) -> list[dict]:
    ev = model.get("explained_variance_ratio")
    v = (val or {}).get(name) if name in ("A", "B") else None
    probes = (v or {}).get("probe_correlations_work_level") or \
        ((axes_rep.get(set_name) or {}).get(name) or {}).get("probe_correlations_work_level", {})
    boot = (v or {}).get("bootstrap_loading_congruence", {})
    loads = {L["component"]: L for L in model.get("loadings", [])}
    axes = []
    for i in range(10 if ev else 3):
        key = f"pc{i + 1}" if model["kind"] == "pca" else f"u{i + 1}"
        ax = {"key": key, "name": key.upper() if model["kind"] == "pca" else f"UMAP {i + 1}",
              "explained_variance": round(ev[i], 4) if ev and i < len(ev) else None}
        corr = probes.get(key)
        if corr:
            ax["correlates"] = sorted(
                [{"covariate": c, "rho": x["rho"], "ci95": x["ci95"]} for c, x in corr.items()
                 if x["rho"] is not None and abs(x["rho"]) >= 0.35 and x["ci95"][0] is not None
                 and x["ci95"][0] * x["ci95"][1] > 0],
                key=lambda d: -abs(d["rho"]))
        if key in boot:
            ax["loading_stability"] = boot[key]
        if key in loads:
            L = loads[key]
            ax["loadings"] = {"positive": L["top_positive"][:8], "negative": L["top_negative"][:8],
                              "block_share": L["block_share"]}
        it = ((interp.get(set_name) or {}).get(name) or {}).get(key)
        if it:
            ax["interpretation"] = it
        axes.append(ax)
    return axes


def _points_json(pts: pd.DataFrame, widx: dict, sidx: dict, passages: pd.DataFrame, segs: pd.DataFrame, name: str) -> dict:
    cols = [x for x in pts.columns if re.fullmatch(r"(pc|u)\d+", x)]
    out = {"columns": cols}
    for level, key in [("work", widx), ("section", sidx)]:
        p = pts[(pts.level == level) & pts.id.isin(key)]
        out[level] = {"idx": [key[x] for x in p.id], "xyz": np.round(p[cols].to_numpy(), R).tolist()}
    fine = "passage" if name.startswith("A") else "segment"
    p = pts[pts.level == fine]
    if fine == "passage":
        pm = passages.set_index("passage_id")
        secs_of = [[sidx[s] for s in pm.section_ids[x] if s in sidx] for x in p.id]
        words = [int(pm.n_words[x]) for x in p.id]
    else:
        sm = segs.set_index("segment_id")
        secs_of = [[sidx[sm.section_id[x]]] for x in p.id]
        words = [int(sm.n_words[x]) for x in p.id]
    out["fine"] = {"level": fine, "id": p.id.tolist(), "w": [widx[x] for x in p.work_id], "sections": secs_of,
                   "n_words": words, "xyz": np.round(p[cols].to_numpy(), R).tolist()}
    return out


def _section_neighbours(set_name: str, spec: dict, wids: list[str], c: dict, segs_all: pd.DataFrame,
                        work_of: dict, models: list[str]) -> tuple[dict, dict]:
    """Full-space section neighbours and full-space work vectors for one set."""
    frozen = spec.get("frozen")
    fdir = archive_dir(set_name) / "features" if frozen else FEATURES
    pf = pd.read_parquet(fdir / "passage_features.parquet")
    sf = pd.read_parquet(fdir / "section_features.parquet")
    pf, sf = pf[pf.work_id.isin(wids)], sf[sf.work_id.isin(wids)]
    nb, wvec = {}, {}
    k, thr = c["reduction"]["pca_components"], c["features"]["corr_drop_threshold"]
    for name in [m for m in models if m.startswith("A")]:
        sub, blocks = style_subset(pf, name)
        sm, pca, Z = fit_style(sub, blocks, k, thr)
        ref = pd.read_parquet(REDUCTIONS / set_name / name / "points.parquet")
        rp = ref[ref.level == "passage"].set_index("id").loc[sub.passage_id]
        err = float(np.abs(pca.transform(Z)[:, :3] - rp[["pc1", "pc2", "pc3"]].to_numpy()).max())
        assert err < 1e-6, f"refit of {set_name}/{name} does not reproduce stored coordinates ({err})"
        works, Wz = group_mean(Z, sub.work_id)
        wvec[name] = (list(works), Wz, "euclidean")
        sec = sf[sf.form.isin(sub.form.unique())]
        Sz = sm.transform(sec)
        ok = np.isfinite(Sz).all(1)
        nb[name] = _topk(Sz[ok], list(sec.section_id[ok]), work_of, "euclidean")
    if "B" in models or "C" in models:
        sdir = archive_dir(set_name) if frozen else DATA
        segs = pd.read_parquet(sdir / "segments.parquet")
        segs = segs[segs.work_id.isin(wids)].reset_index(drop=True)
        E, _, _ = semantic_matrix(c, segs, arch=archive_dir(set_name) if frozen else None)
        works, We = group_mean(E, segs.work_id)
        wvec["B"] = (list(works), We, "cosine")
        secs, Se = group_mean(E, segs.section_id)
        nb["B"] = _topk(Se, list(secs), work_of, "cosine")
    return nb, wvec


def run(only=None) -> None:
    from .corpus import periods
    c = cfg()
    WEB_DATA.mkdir(parents=True, exist_ok=True)
    for old in WEB_DATA.glob("points_*.json"):  # Phase 3 flat layout
        old.unlink()
    if (WEB_DATA / "neighbours_sections.json").exists():
        (WEB_DATA / "neighbours_sections.json").unlink()
    segs = pd.read_parquet(DATA / "segments.parquet")
    units = pd.read_parquet(DATA / "units.parquet")
    passages = pd.read_parquet(DATA / "passages.parquet")
    probes = pd.read_parquet(FEATURES / "probes.parquet")
    interp_doc = yaml.safe_load((CONFIG / "axis_interpretations.yaml").read_text(encoding="utf-8"))
    interp = interp_doc.get("sets", {})
    ms = model_sets()
    val_global = json.loads((REPORTS / "validation.json").read_text(encoding="utf-8")) \
        if (REPORTS / "validation.json").exists() else None
    val_v1 = json.loads((ARCHIVE / "medieval-v1" / "reports" / "validation.json").read_text(encoding="utf-8"))

    def set_validation(set_name: str, spec: dict) -> dict | None:
        """Validation report of a set: the archived one for frozen global sets (written when the set
        was live), the current reports/validation.json for the live default set."""
        if set_name == "medieval-v1":
            return val_v1
        if spec.get("periods") != "all":
            return None
        if spec.get("frozen"):
            p = archive_dir(set_name) / "reports" / "validation.json"
            return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None
        return val_global if set_name == ms.get("default") else None
    axes_rep = json.loads((REPORTS / "axes.json").read_text(encoding="utf-8")) if (REPORTS / "axes.json").exists() else {}

    works = _works(segs, probes)
    widx = {w["id"]: i for i, w in enumerate(works)}
    period_of = {w["id"]: w["period"] for w in works}

    # ---- sections (all analysed sections, catalogue order of works, then reading order)
    paths = _section_paths(units)
    uinfo = units.set_index("unit_id")
    first_seg = segs.sort_values("seq").groupby("section_id").first()
    sec_words = segs.groupby("section_id").n_words.sum()
    sec_form = segs.groupby("section_id").form.agg(lambda s: s.mode().iloc[0])
    sec_list = sorted((u for u in units[units.is_section].unit_id if u in sec_words.index and uinfo.work_id[u] in widx),
                      key=lambda u: (widx[uinfo.work_id[u]], uinfo.order[u]))
    sidx = {s: i for i, s in enumerate(sec_list)}
    pcols = [x for x in probes.columns if x.startswith("probe_")]
    pr = probes.merge(segs[["segment_id", "section_id"]], on="segment_id")
    sec_probe = pr.groupby("section_id")[pcols].mean().round(2)
    # sections.json is the index loaded at start (everything needed to draw, colour, search and
    # label sections); the text-derived detail of each section (excerpt, source link, transcription
    # quality) goes to sections/<work id>.json, fetched only when a section of that work is opened.
    # The list order inside a detail file is the order of that work's sections in the index.
    sections, details = [], {}
    for s in sec_list:
        u = uinfo.loc[s]
        sections.append({
            "id": s, "w": widx[u.work_id], "label": paths.get(s) or str(u.label), "n_words": int(sec_words[s]),
            "form": sec_form[s], "probes": sec_probe.loc[s].tolist(),
        })
        details.setdefault(u.work_id, []).append({
            "id": s, "url": u.source_url if isinstance(u.source_url, str) else None,
            "quality": u.quality if isinstance(u.quality, str) else None,
            "excerpt": _excerpt(first_seg.text_orig[s]),
        })
    work_of = {s: uinfo.work_id[s] for s in sec_list}

    # ---- model sets
    sets_meta, val_sets = {}, {}
    shutil.rmtree(WEB_DATA / "sets", ignore_errors=True)
    for set_name, spec in ms["sets"].items():
        mpath = REDUCTIONS / set_name / "model_set.json"
        if not mpath.exists():
            continue
        mset = json.loads(mpath.read_text(encoding="utf-8"))
        wids = [w for w in mset["works"] if w in widx]
        models = [m for m in MODELS if (REDUCTIONS / set_name / m / "points.parquet").exists()]
        val = set_validation(set_name, spec)
        if val is not None:
            val_sets[set_name] = val
        nb, wvec = _section_neighbours(set_name, spec, wids, c, segs, work_of, models)
        out_dir = WEB_DATA / "sets" / set_name
        mm = {}
        for name in models:
            pts = pd.read_parquet(REDUCTIONS / set_name / name / "points.parquet")
            src_passages = pd.read_parquet(archive_dir(set_name) / "passages.parquet") if spec.get("frozen") else passages
            src_segs = pd.read_parquet(archive_dir(set_name) / "segments.parquet") if spec.get("frozen")                 and (archive_dir(set_name) / "segments.parquet").exists() else segs
            _json(out_dir / f"points_{name}.json", {"set": set_name, "model": name,
                                                   **_points_json(pts, widx, sidx, src_passages, src_segs, name)})
            model = json.loads((REDUCTIONS / set_name / name / "model.json").read_text(encoding="utf-8"))
            d = interp_doc["descriptions"][name]
            entry = {
                "name": name, "kind": model["kind"], "fit_on": model["fit_on"],
                "n_fit_rows": model.get("n_fit_rows") or int((pts.level != "work").sum()),
                "n_works": model.get("n_works") or int((pts.level == "work").sum()),
                "n_features": model.get("n_features"), "blocks": model.get("blocks"),
                "embedding_model": model.get("embedding_model"), "text_version": model.get("text_version"),
                "params": model.get("params"), "seed": model.get("seed"), "centroid_note": model.get("centroid_note"),
                "neighbour_space": model["neighbour_space"],
                "neighbours_work": {w: [(n["id"], n["distance"]) for n in v] for w, v in model["neighbours_work"].items()},
                "axes": _axes(set_name, name, model, val, axes_rep, interp), **d,
            }
            key = name if name.startswith("A") else "B"
            if spec.get("periods") == "all" and key in wvec and len({period_of[w] for w in wvec[key][0]}) > 1:
                entry["neighbours_work_by_period"] = _by_period(*wvec[key], period_of)
            # projections into this (frozen) set
            entry["projections"] = []
            for pspec in ms.get("projections", []):
                pp = REDUCTIONS / set_name / name / f"projected_{pspec['id']}.parquet"
                if pspec["into"] != set_name or not pp.exists():
                    continue
                ppts = pd.read_parquet(pp)
                pj = json.loads((REDUCTIONS / set_name / name / f"projected_{pspec['id']}.json").read_text(encoding="utf-8"))
                _json(out_dir / f"projected_{pspec['id']}_{name}.json",
                      {"set": set_name, "model": name, "projection": pspec["id"],
                       **_points_json(ppts, widx, sidx, passages, segs, name)})
                entry["projections"].append({"id": pspec["id"], "periods": pspec["periods"], "n_works": pj["n_works"],
                                             "neighbours_space": pj["neighbours_space"],
                                             "neighbours_work": {w: [(n["id"], n["distance"]) for n in v]
                                                                 for w, v in pj["neighbours_work"].items()}})
            mm[name] = entry
        compact = {m: {sidx[s]: {kk: [[sidx[x], dd] for x, dd in v[kk] if x in sidx] for kk in ("all", "other")}
                       for s, v in d.items() if s in sidx} for m, d in nb.items()}
        compact["C"] = "B"
        _json(out_dir / "neighbours_sections.json", compact)
        sets_meta[set_name] = {"id": set_name, "label": spec.get("label") or set_name, "frozen": bool(spec.get("frozen")),
                               "periods": spec.get("periods"), "description": spec.get("description", "").strip(),
                               "corpus_version": mset.get("corpus_version"), "created": mset.get("created"),
                               "works": [widx[w] for w in wids], "models": mm}
        print(f"[export] {set_name}: {len(wids)} works, models {models}", flush=True)

    def vsummary(v: dict) -> dict:
        out = {k: v[k] for k in ("set", "model_comparison", "clusters_vs_labels", "neighbour_rank_checks",
                                 "neighbour_rank_note", "C", "leave_one_author_out", "period_structure") if k in v}
        out["corpus"] = {k: x for k, x in v["corpus"].items() if k != "words_per_work"}
        out["A_confounds"] = v["A"]["passage_level_confounds"]
        out["B_confounds"] = v["B"]["passage_level_confounds"]
        return out

    vs = {s: vsummary(v) for s, v in val_sets.items()}
    vsum = vs.get(ms.get("default"))
    v1 = vs.get("medieval-v1") or vsummary(val_v1)
    comp = json.loads((REPORTS / "comparability.json").read_text(encoding="utf-8")) \
        if (REPORTS / "comparability.json").exists() else None
    if comp:
        for v in comp.get("projection_vs_global", {}).values():
            v.pop("per_work", None)
    meta = {
        "build": {"date": dt.date.today().isoformat(), "pipeline_config_sha": _sha(CONFIG / "pipeline.yaml"),
                  "model_sets_sha": _sha(CONFIG / "model_sets.yaml"), "normalisation_sha": _sha(CONFIG / "normalisation.yaml"),
                  "validation_sha": _sha(REPORTS / "validation.json") if val_global else None,
                  "excerpt_words": EXCERPT_WORDS},
        "default_set": ms.get("default") if ms.get("default") in sets_meta else next(iter(sets_meta)),
        "periods": periods()["periods"],
        "covariate_labels": interp_doc["covariate_labels"], "interpretation_note": interp_doc["note"],
        "works": works, "sets": sets_meta, "validation": vsum, "validation_medieval_v1": v1, "validation_sets": vs, "comparability": comp,
        "probe_keys": [x.replace("probe_", "") for x in pcols],
        "probe_lexicons": yaml.safe_load((CONFIG / "probe_lexicons.yaml").read_text(encoding="utf-8"))["lexicons"],
    }
    _json(WEB_DATA / "meta.json", meta)
    _json(WEB_DATA / "sections.json", sections)
    shutil.rmtree(WEB_DATA / "sections", ignore_errors=True)
    for wid, d in details.items():
        _json(WEB_DATA / "sections" / f"{wid}.json", d)
    if (REPORTS / "coverage.json").exists():
        shutil.copy2(REPORTS / "coverage.json", WEB_DATA / "catalogue.json")
    sizes = {str(p.relative_to(WEB_DATA)): f"{p.stat().st_size / 1e6:.2f} MB" for p in sorted(WEB_DATA.rglob("*.json"))
             if p.parent.name != "sections"}
    det = [p.stat().st_size for p in (WEB_DATA / "sections").glob("*.json")]
    sizes["sections/<work>.json"] = f"{len(det)} files, {sum(det) / 1e6:.2f} MB in all, largest {max(det, default=0) / 1e6:.2f} MB"
    print("[export]", sizes, flush=True)
