"""Integrity of the web export (skipped until `python -m atlante export` has run).
Checks that the web data reproduce the analysis outputs exactly, i.e. that the
front end shows computed coordinates and nothing else, for every model set."""
import json

import numpy as np
import pandas as pd
import pytest

from atlante.paths import REDUCTIONS, WEB_DATA

pytestmark = pytest.mark.skipif(not (WEB_DATA / "meta.json").exists(), reason="web export not built")


def _load(name):
    return json.loads((WEB_DATA / name).read_text(encoding="utf-8"))


def _sets():
    return list(_load("meta.json")["sets"]) if (WEB_DATA / "meta.json").exists() else []


@pytest.mark.parametrize("set_name", _sets())
def test_exported_coordinates_match_reductions(set_name):
    meta, secs = _load("meta.json"), _load("sections.json")
    for model in meta["sets"][set_name]["models"]:
        P = _load(f"sets/{set_name}/points_{model}.json")
        pts = pd.read_parquet(REDUCTIONS / set_name / model / "points.parquet")
        cols = P["columns"]
        for level, ids in [("work", [meta["works"][i]["id"] for i in P["work"]["idx"]]),
                           ("section", [secs[i]["id"] for i in P["section"]["idx"]])]:
            ref = pts[pts.level == level].set_index("id").loc[ids, cols].to_numpy()
            assert np.abs(ref - np.array(P[level]["xyz"])).max() < 1e-3
            assert len(ids) == (pts.level == level).sum()
        fine = pts[pts.level == P["fine"]["level"]].set_index("id").loc[P["fine"]["id"], cols].to_numpy()
        assert np.abs(fine - np.array(P["fine"]["xyz"])).max() < 1e-3
        for pr in meta["sets"][set_name]["models"][model].get("projections", []):
            Q = _load(f"sets/{set_name}/projected_{pr['id']}_{model}.json")
            qp = pd.read_parquet(REDUCTIONS / set_name / model / f"projected_{pr['id']}.parquet")
            ids = [meta["works"][i]["id"] for i in Q["work"]["idx"]]
            ref = qp[qp.level == "work"].set_index("id").loc[ids, cols].to_numpy()
            assert np.abs(ref - np.array(Q["work"]["xyz"])).max() < 1e-3


@pytest.mark.parametrize("set_name", _sets())
def test_neighbours_and_sections_are_consistent(set_name):
    meta, secs = _load("meta.json"), _load("sections.json")
    st = meta["sets"][set_name]
    ids = {meta["works"][i]["id"] for i in st["works"]}
    for m in st["models"].values():
        assert set(m["neighbours_work"]) <= ids and len(m["neighbours_work"]) == m["n_works"]
        assert all(n[0] in ids and n[0] != w for w, L in m["neighbours_work"].items() for n in L)
    nb = _load(f"sets/{set_name}/neighbours_sections.json")
    for model, d in nb.items():
        if isinstance(d, str):
            continue
        for i, e in d.items():
            w = secs[int(i)]["w"]
            assert all(secs[j]["w"] != w for j, _ in e["other"])
            assert all(int(i) != j for j, _ in e["all"])


def test_section_index_and_detail_files_agree():
    """sections.json (index, loaded at start) carries no text; every section's excerpt, link and
    quality are in sections/<work id>.json, in index order, and are excerpts only."""
    meta, secs = _load("meta.json"), _load("sections.json")
    assert not any({"excerpt", "url", "quality"} & set(s) for s in secs)
    by_work = {}
    for s in secs:
        by_work.setdefault(meta["works"][s["w"]]["id"], []).append(s["id"])
    files = {p.stem for p in (WEB_DATA / "sections").glob("*.json")}
    assert files == set(by_work)
    limit = meta["build"]["excerpt_words"] + 1
    for wid, ids in by_work.items():
        d = _load(f"sections/{wid}.json")
        assert [x["id"] for x in d] == ids
        # excerpts only, never full texts
        assert all(len(x["excerpt"].split()) <= limit for x in d)
