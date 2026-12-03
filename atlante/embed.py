"""Stage 5 — semantic embeddings (Models B/C input) and the LSA baseline.

Every segment is embedded in both text versions (original and normalised) with
each candidate model. Segments longer than a model's context are cut into
word windows that fit, embedded separately and averaged (weighted by window
length). Vectors are L2-normalised.

Outputs
  data/embeddings/<model>/{original,normalised}.npy   (n_segments x dim), row order = segments.parquet
  data/embeddings/lsa/{original,normalised}.npy       TF-IDF + truncated SVD baseline (no neural model)
  data/embeddings/meta.json                           model ids, dims, timings
"""
from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd
import yaml

from .paths import CONFIG, DATA, EMBEDDINGS


def cfg() -> dict:
    return yaml.safe_load((CONFIG / "pipeline.yaml").read_text(encoding="utf-8"))["embeddings"]


def _windows(text: str, tok, max_tokens: int) -> list[tuple[str, int]]:
    words = text.split()
    out, start = [], 0
    budget = max_tokens - 8
    while start < len(words):
        # grow greedily in steps; tokenizer counts are exact
        lo, hi = start + 1, len(words)
        best = lo
        while lo <= hi:
            mid = (lo + hi) // 2
            n = len(tok(" ".join(words[start:mid]), add_special_tokens=False)["input_ids"])
            if n <= budget:
                best, lo = mid, mid + 1
            else:
                hi = mid - 1
        out.append((" ".join(words[start:best]), best - start))
        start = best
    return out


def embed_texts(model, texts: list[str], prefix: str, max_tokens: int, batch: int) -> np.ndarray:
    tok = model.tokenizer
    flat, owner, weight = [], [], []
    for i, t in enumerate(texts):
        for w, n in _windows(t.replace("\n", " "), tok, max_tokens):
            flat.append(prefix + w)
            owner.append(i)
            weight.append(n)
    model.max_seq_length = max_tokens
    vecs = model.encode(flat, batch_size=batch, normalize_embeddings=True, show_progress_bar=False,
                        convert_to_numpy=True)
    out = np.zeros((len(texts), vecs.shape[1]), dtype=np.float32)
    owner, weight = np.array(owner), np.array(weight, dtype=np.float32)
    np.add.at(out, owner, vecs * weight[:, None])
    out /= np.linalg.norm(out, axis=1, keepdims=True)
    return out


def lsa(fit_texts: list[str], other_texts: list[str], dim: int = 256) -> tuple[np.ndarray, np.ndarray]:
    """TF-IDF + SVD fitted on fit_texts (normalised); other_texts (original) are projected
    into the same space, so the two versions are directly comparable."""
    from sklearn.decomposition import TruncatedSVD
    from sklearn.feature_extraction.text import TfidfVectorizer
    from .textutil import tokens
    vec = TfidfVectorizer(tokenizer=tokens, lowercase=False, token_pattern=None, min_df=3, max_df=0.5,
                          sublinear_tf=True)
    svd = TruncatedSVD(n_components=dim, random_state=0)
    Zf = svd.fit_transform(vec.fit_transform(fit_texts))
    Zo = svd.transform(vec.transform(other_texts))
    nz = lambda Z: (Z / np.maximum(np.linalg.norm(Z, axis=1, keepdims=True), 1e-12)).astype(np.float32)  # noqa: E731
    return nz(Zf), nz(Zo)


def _cached(model_name: str, version: str, segs: pd.DataFrame, col: str):
    """Rows of an existing array whose segment id and text hash still match; None if no cache."""
    from .versioning import text_hash
    d = EMBEDDINGS / model_name
    ids_p, npy_p = d / f"{version}.ids.json", d / f"{version}.npy"
    if not (ids_p.exists() and npy_p.exists()):
        return None, None
    old = {(r["id"], r["h"]): i for i, r in enumerate(json.loads(ids_p.read_text(encoding="utf-8")))}
    E_old = np.load(npy_p)
    rows = [old.get((s, text_hash(t))) for s, t in zip(segs.segment_id, segs[col])]
    return E_old, rows


def embed_production(names: list[str] | None = None) -> None:
    """Embed every segment with the production encoder(s), reusing cached vectors for
    segments whose text is unchanged (incremental batches never re-embed old texts)."""
    import torch
    from sentence_transformers import SentenceTransformer
    from .versioning import write_embedding_ids

    c = cfg()
    segs = pd.read_parquet(DATA / "segments.parquet")
    device = "cuda" if torch.cuda.is_available() else "cpu"
    for m in c["candidates"]:
        if m["name"] not in (names or c["production"]):
            continue
        d = EMBEDDINGS / m["name"]
        d.mkdir(parents=True, exist_ok=True)
        model = None
        for version, col in [("original", "text_orig"), ("normalised", "text_norm")]:
            E_old, rows = _cached(m["name"], version, segs, col)
            todo = [i for i, r in enumerate(rows)] if rows is None else [i for i, r in enumerate(rows) if r is None]
            t0 = time.time()
            if todo and model is None:
                model = SentenceTransformer(m["hf"], device=device)
                if device == "cuda":
                    model.half()
            new = embed_texts(model, segs[col].iloc[todo].tolist(), m["prefix"], m["max_tokens"], c["batch_size"]) if todo else None
            dim = new.shape[1] if new is not None else E_old.shape[1]
            E = np.zeros((len(segs), dim), dtype=np.float32)
            if rows is not None:
                keep = [i for i, r in enumerate(rows) if r is not None]
                E[keep] = E_old[[rows[i] for i in keep]]
            if todo:
                E[todo] = new
            np.save(d / f"{version}.npy", E)
            write_embedding_ids(m["name"], segs, version)
            print(f"[ok] {m['name']}/{version}: {len(segs) - len(todo)} cached, {len(todo)} embedded "
                  f"in {time.time() - t0:.0f}s", flush=True)
        del model
        if device == "cuda":
            torch.cuda.empty_cache()
    # the LSA baseline is cheap and corpus-dependent: always refitted on the whole corpus
    d = EMBEDDINGS / "lsa"
    d.mkdir(exist_ok=True)
    Zn, Zo = lsa(segs.text_norm.tolist(), segs.text_orig.tolist())
    np.save(d / "normalised.npy", Zn)
    np.save(d / "original.npy", Zo)
    write_embedding_ids("lsa", segs, "normalised")
    print("[ok] lsa refitted", flush=True)


def run(only=None) -> None:
    """Default: production encoder(s) with cache + LSA. `embed compare` re-runs the full
    encoder comparison of Phase 2 (all candidates, no cache) on the current corpus."""
    if not only or only != ["compare"]:
        embed_production(only)
        return
    import torch
    from sentence_transformers import SentenceTransformer

    c = cfg()
    segs = pd.read_parquet(DATA / "segments.parquet")
    EMBEDDINGS.mkdir(parents=True, exist_ok=True)
    meta = {"n_segments": len(segs), "models": {}}
    device = "cuda" if torch.cuda.is_available() else "cpu"
    for m in c["candidates"]:
        d = EMBEDDINGS / m["name"]
        d.mkdir(exist_ok=True)
        t0 = time.time()
        model = SentenceTransformer(m["hf"], device=device)
        if device == "cuda":
            model.half()
        for version, col in [("original", "text_orig"), ("normalised", "text_norm")]:
            E = embed_texts(model, segs[col].tolist(), m["prefix"], m["max_tokens"], c["batch_size"])
            np.save(d / f"{version}.npy", E)
        meta["models"][m["name"]] = {**m, "dim": int(E.shape[1]), "seconds": round(time.time() - t0, 1),
                                     "device": device}
        print(f"[ok] {m['name']} dim={E.shape[1]} in {time.time() - t0:.0f}s", flush=True)
        del model
        torch.cuda.empty_cache()
    if True:
        d = EMBEDDINGS / "lsa"
        d.mkdir(exist_ok=True)
        Zn, Zo = lsa(segs.text_norm.tolist(), segs.text_orig.tolist())
        np.save(d / "normalised.npy", Zn)
        np.save(d / "original.npy", Zo)
        meta["models"]["lsa"] = {"name": "lsa", "dim": 256,
                                 "note": "TF-IDF (min_df=3, max_df=0.5, sublinear) + SVD, fitted on normalised text; "
                                         "original text projected into the same space"}
        print("[ok] lsa", flush=True)
    old = EMBEDDINGS / "meta.json"
    if old.exists():
        prev = json.loads(old.read_text(encoding="utf-8"))
        prev["models"].update(meta["models"])
        meta["models"] = prev["models"]
    old.write_text(json.dumps(meta, indent=1), encoding="utf-8")
