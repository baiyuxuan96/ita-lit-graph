"""Model versioning: frozen archives and per-model-set manifests.

A *model set* is a group of fitted models (A, A-verse, A-prose, B, C) that share
one corpus selection, one feature definition and one configuration. Sets are
declared in config/model_sets.yaml. Two kinds exist:

* frozen sets: results kept exactly as validated, never refitted. Their inputs
  (features, segments, passages, units, reports) are archived under
  data/archive/<set>/ so that they can be reproduced and so that later texts can
  be *projected* into them with the original transformations.
* live sets: refitted by `python -m atlante reduce`; outputs go to
  data/reductions/<set>/<model>/ together with model_set.json, which records the
  corpus version, the hashes of every configuration file and the list of works.

Nothing in this module changes a coordinate.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import shutil

import pandas as pd
import yaml

from .paths import CONFIG, DATA, EMBEDDINGS, FEATURES, REDUCTIONS, REPORTS

ARCHIVE = DATA / "archive"


def sha(path, n: int = 16) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:n]


def text_hash(s: str) -> str:
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:16]


def model_sets() -> dict:
    return yaml.safe_load((CONFIG / "model_sets.yaml").read_text(encoding="utf-8"))


def corpus_version(segs: pd.DataFrame) -> str:
    """Content hash of the analysed corpus: every segment id and its text."""
    h = hashlib.sha256()
    for sid, t in zip(segs.segment_id, segs.text_orig):
        h.update(sid.encode())
        h.update(text_hash(t).encode())
    return h.hexdigest()[:16]


def config_hashes() -> dict:
    return {p.name: sha(p) for p in sorted(CONFIG.glob("*.yaml"))}


def write_set_manifest(set_name: str, info: dict) -> None:
    d = REDUCTIONS / set_name
    d.mkdir(parents=True, exist_ok=True)
    (d / "model_set.json").write_text(json.dumps({"set": set_name, "created": dt.datetime.now().isoformat(timespec="seconds"),
                                                  "config_sha": config_hashes(), **info},
                                                 ensure_ascii=False, indent=1), encoding="utf-8")


def write_embedding_ids(model: str, segs: pd.DataFrame, version: str = "normalised") -> None:
    """Record which segment (and which text) each row of an embedding array belongs to."""
    col = "text_norm" if version == "normalised" else "text_orig"
    ids = [{"id": s, "h": text_hash(t)} for s, t in zip(segs.segment_id, segs[col])]
    (EMBEDDINGS / model / f"{version}.ids.json").write_text(json.dumps(ids), encoding="utf-8")


def archive_dir(set_name: str):
    """Archive holding a frozen set's inputs. Sets fitted on the same corpus state share one
    archive (config/model_sets.yaml `archive:`), e.g. medieval-v2 and renaissance-v2 use global-v2's."""
    spec = model_sets()["sets"][set_name]
    return ARCHIVE / spec.get("archive", set_name)


def freeze_set(set_name: str, also: list[str] | None = None) -> None:
    """Archive the current inputs of live set `set_name` (and of the sets in `also`, which were
    fitted on the same corpus state) so that the set can be marked frozen and never refitted.

    Copies data/features, segments/passages/units and reports into data/archive/<set_name>/;
    the fitted results already in data/reductions/<set>/ are left in place untouched. The
    corpus version recorded in each set's model_set.json must match the current corpus,
    otherwise the archive would not be the state the set was fitted on."""
    dst = ARCHIVE / set_name
    if dst.exists():
        print(f"[versioning] {set_name} already archived")
        return
    segs = pd.read_parquet(DATA / "segments.parquet")
    for s in [set_name, *(also or [])]:
        ms = json.loads((REDUCTIONS / s / "model_set.json").read_text(encoding="utf-8"))
        cur = corpus_version(segs[segs.work_id.isin(ms["works"])].reset_index(drop=True))
        assert cur == ms["corpus_version"], f"{s}: corpus changed since the set was fitted ({cur} != {ms['corpus_version']})"
    (dst / "features").mkdir(parents=True)
    for p in FEATURES.glob("*"):
        shutil.copy2(p, dst / "features" / p.name)
    for name in ["segments.parquet", "passages.parquet", "units.parquet"]:
        shutil.copy2(DATA / name, dst / name)
    (dst / "reports").mkdir()
    for p in REPORTS.glob("*"):
        if p.is_file():
            shutil.copy2(p, dst / "reports" / p.name)
    today = dt.date.today().isoformat()
    for s in [set_name, *(also or [])]:
        mp = REDUCTIONS / s / "model_set.json"
        ms = json.loads(mp.read_text(encoding="utf-8"))
        ms.update({"frozen": True, "frozen_on": today, "archive": f"data/archive/{set_name}",
                   "features": f"data/archive/{set_name}/features"})
        mp.write_text(json.dumps(ms, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[versioning] archived {set_name} (+{also or []}) to {dst}")


def archive_embeddings(set_name: str, model: str = "e5-large", version: str = "normalised") -> None:
    """Copy the embedding rows of an archived set's segments into its archive, so that the
    frozen set stays reproducible when a segment's text is later corrected in the live corpus.
    The rows are checked against the archived text (sha1 per segment) before copying."""
    import numpy as np
    dst = ARCHIVE / set_name / "embeddings" / model
    if (dst / f"{version}.npy").exists():
        print(f"[versioning] embeddings of {set_name} already archived")
        return
    segs = pd.read_parquet(ARCHIVE / set_name / "segments.parquet")
    ids = json.loads((EMBEDDINGS / model / f"{version}.ids.json").read_text(encoding="utf-8"))
    E = np.load(EMBEDDINGS / model / f"{version}.npy")
    pos = {d["id"]: (i, d["h"]) for i, d in enumerate(ids)}
    col = "text_norm" if version == "normalised" else "text_orig"
    rows = []
    for sid, t in zip(segs.segment_id, segs[col]):
        i, h = pos[sid]
        assert h == text_hash(t), f"embedding of {sid} does not match the archived text"
        rows.append(i)
    dst.mkdir(parents=True, exist_ok=True)
    np.save(dst / f"{version}.npy", E[rows])
    (dst / f"{version}.ids.json").write_text(json.dumps([{"id": s, "h": text_hash(t)} for s, t in zip(segs.segment_id, segs[col])]),
                                            encoding="utf-8")
    print(f"[versioning] archived {len(rows)} {model} embeddings of {set_name}")


def freeze_medieval_v1() -> None:
    """One-time archive of the Phase 2 results (33 medieval works) as the frozen set medieval-v1."""
    dst = ARCHIVE / "medieval-v1"
    if dst.exists():
        print("[versioning] medieval-v1 already archived")
        return
    segs = pd.read_parquet(DATA / "segments.parquet")
    (dst / "features").mkdir(parents=True)
    for p in FEATURES.glob("*"):
        shutil.copy2(p, dst / "features" / p.name)
    for name in ["segments.parquet", "passages.parquet", "units.parquet"]:
        shutil.copy2(DATA / name, dst / name)
    (dst / "reports").mkdir()
    for p in REPORTS.glob("*"):
        if p.is_file():
            shutil.copy2(p, dst / "reports" / p.name)
    # reductions: old flat layout data/reductions/<model>/ -> data/reductions/medieval-v1/<model>/
    rd = REDUCTIONS / "medieval-v1"
    rd.mkdir(parents=True, exist_ok=True)
    for m in ["A", "A-verse", "A-prose", "B", "C"]:
        if (REDUCTIONS / m).exists():
            shutil.move(str(REDUCTIONS / m), str(rd / m))
    if (REDUCTIONS / "C_seed0.npy").exists():
        shutil.move(str(REDUCTIONS / "C_seed0.npy"), str(rd / "C" / "umap_seed0.npy"))
    # embeddings: every existing array belongs to the medieval-v1 segments
    for m in ["e5-large", "bge-m3", "mpnet-para", "lsa"]:
        for v in ["normalised", "original"]:
            if (EMBEDDINGS / m / f"{v}.npy").exists():
                write_embedding_ids(m, segs, v)
    # the encoder comparison (bge-m3, mpnet, LSA) was run on medieval-v1 only: archive it
    ev = dst / "embeddings_eval"
    ev.mkdir()
    for m in ["bge-m3", "mpnet-para", "lsa"]:
        if (EMBEDDINGS / m).exists():
            shutil.move(str(EMBEDDINGS / m), str(ev / m))
    write_set_manifest("medieval-v1", {
        "frozen": True, "corpus_version": corpus_version(segs), "n_works": int(segs.work_id.nunique()),
        "works": sorted(segs.work_id.unique()), "features": "data/archive/medieval-v1/features (medieval-only vocabulary)",
        "note": "Phase 2 results, archived unchanged on " + dt.date.today().isoformat() + ". Never refitted; later "
                "texts can be projected into it with the archived transformations (atlante.project)."})
    print(f"[versioning] archived medieval-v1 ({segs.work_id.nunique()} works) to {dst}")


if __name__ == "__main__":
    import sys
    if len(sys.argv) > 1:
        freeze_set(sys.argv[1], sys.argv[2:])
    else:
        freeze_medieval_v1()
