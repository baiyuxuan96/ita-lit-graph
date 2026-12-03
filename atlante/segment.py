"""Stage 3 — normalisation, segmentation, unit tables.

Inputs : data/texts/<work>/original.json (from extract)
Outputs: data/texts/<work>/normalised.json   same tree, normalised text + per-unit rule log
         data/units.parquet      every unit of every work (work/book/section), with parent links
         data/segments.parquet   section-bounded chunks (<= max_words), the unit for embeddings
         data/passages.parquet   pooled consecutive segments (>= min_words), the unit for stylometry

Rules (config/pipeline.yaml -> segmentation):
  * segments never cross a section (leaf unit) boundary;
  * verse is cut only at stanza boundaries, or - for stanzas longer than the
    target - at multiples of the recipe's `line_group` (3 = terza rima, 8 = ottava);
  * prose is cut at paragraph ends, or inside very long paragraphs at a sentence end;
  * passages pool consecutive segments of one work (never across works) until they
    reach min_words; long segments are passages on their own.
"""
from __future__ import annotations

import json
import re
from collections import Counter

import pandas as pd
import yaml

from .acquire import load_recipes
from .paths import CONFIG, DATA, TEXTS
from .textutil import normalise, rules_version


def cfg() -> dict:
    return yaml.safe_load((CONFIG / "pipeline.yaml").read_text(encoding="utf-8"))


def _wc(s: str) -> int:
    return len(s.split())


def _block_text(b: dict) -> str:
    if b["type"] == "verse":
        return "\n\n".join("\n".join(st) for st in b["stanzas"])
    return b["text"]


def _normalise_work(doc: dict, uv: bool, dialect: bool = False) -> dict:
    out = json.loads(json.dumps(doc))
    out["text_version"] = "normalised"
    out["normalisation_rules_version"] = rules_version()
    total = Counter()
    for u in out["units"]:
        if "blocks" not in u:
            continue
        log = Counter()
        for b in u["blocks"]:
            if b["type"] == "verse":
                b["stanzas"] = [[normalise(l, uv, log, dialect) for l in st] for st in b["stanzas"]]
            else:
                b["text"] = normalise(b["text"], uv, log, dialect)
        u["normalisation_log"] = dict(log)
        total.update(log)
    out["normalisation_totals"] = dict(total)
    return out


def _pieces(blocks: list[dict], max_words: int, line_group: int) -> list[dict]:
    """Break a section's blocks into atomic pieces that segments are built from."""
    pieces = []
    for b in blocks:
        if b["type"] == "heading":
            continue
        if b["type"] == "verse":
            for st in b["stanzas"]:
                if sum(_wc(l) for l in st) <= max_words:
                    pieces.append({"form": "verse", "lines": st})
                else:  # split long stanza at multiples of line_group
                    cur, n = [], 0
                    for i, l in enumerate(st):
                        cur.append(l)
                        n += _wc(l)
                        if n >= max_words * 0.8 and (i + 1) % line_group == 0:
                            pieces.append({"form": "verse", "lines": cur})
                            cur, n = [], 0
                    if cur:
                        pieces.append({"form": "verse", "lines": cur})
        else:
            t = b["text"]
            if _wc(t) <= max_words:
                pieces.append({"form": "prose", "text": t})
            else:
                sents = re.split(r"(?<=[.;:?!])\s+", t)
                cur = []
                for s in sents:
                    cur.append(s)
                    if _wc(" ".join(cur)) >= max_words * 0.8:
                        pieces.append({"form": "prose", "text": " ".join(cur)})
                        cur = []
                if cur:
                    pieces.append({"form": "prose", "text": " ".join(cur)})
    return pieces


def _piece_text(p: dict) -> str:
    return "\n".join(p["lines"]) if p["form"] == "verse" else p["text"]


def _segments_for_section(orig_blocks, norm_blocks, target, max_words, line_group):
    po = _pieces(orig_blocks, max_words, line_group)
    pn = _pieces(norm_blocks, max_words, line_group)
    assert len(po) == len(pn), "normalisation must not change block structure"
    segs, cur_o, cur_n, n = [], [], [], 0
    for a, b in zip(po, pn):
        w = _wc(_piece_text(a))
        if cur_o and n + w > max_words:
            segs.append((cur_o, cur_n))
            cur_o, cur_n, n = [], [], 0
        cur_o.append(a)
        cur_n.append(b)
        n += w
        if n >= target:
            segs.append((cur_o, cur_n))
            cur_o, cur_n, n = [], [], 0
    if cur_o:
        # attach a short tail to the previous segment of the same section if it fits
        if segs and n < target * 0.4 and sum(_wc(_piece_text(p)) for p in segs[-1][0]) + n <= max_words * 1.25:
            segs[-1] = (segs[-1][0] + cur_o, segs[-1][1] + cur_n)
        else:
            segs.append((cur_o, cur_n))
    out = []
    for o, nn in segs:
        forms = {p["form"] for p in o}
        sep = lambda ps: "\n".join(_piece_text(p) for p in ps)  # noqa: E731
        out.append({"text_orig": sep(o), "text_norm": sep(nn),
                    "form": forms.pop() if len(forms) == 1 else "mixed",
                    "n_lines": sum(len(p["lines"]) for p in o if p["form"] == "verse")})
    return out


def run(only: list[str] | None = None) -> None:
    c = cfg()["segmentation"]
    recipes = load_recipes()
    from .corpus import works_by_id
    manifest = works_by_id()
    unit_rows, seg_rows = [], []
    for wid, recipe in recipes.items():
        if recipe.get("skip"):
            continue
        p = TEXTS / wid / "original.json"
        if not p.exists():
            print(f"[missing text] {wid}")
            continue
        doc = json.loads(p.read_text(encoding="utf-8"))
        m = manifest.get(wid, {})
        norm = _normalise_work(doc, bool(recipe.get("normalise_uv")), "dialect" in (m.get("flags") or []))
        (TEXTS / wid / "normalised.json").write_text(json.dumps(norm, ensure_ascii=False, indent=1), encoding="utf-8")
        line_group = recipe.get("line_group", 1)
        m = manifest.get(wid, {})
        nseg_work = 0
        for uo, un in zip(doc["units"], norm["units"]):
            is_leaf = "blocks" in uo
            unit_rows.append({
                "unit_id": uo["unit_id"], "work_id": wid, "parent_id": uo["parent_id"], "depth": uo["depth"],
                "label": uo["label"], "order": uo["order"], "is_section": is_leaf,
                "n_words": uo.get("n_words"), "source_url": uo.get("source_url"), "revid": uo.get("revid"),
                "quality": uo.get("quality"),
            })
            if not is_leaf:
                continue
            for i, s in enumerate(_segments_for_section(uo["blocks"], un["blocks"], c["target_words"],
                                                        c["max_words"], line_group)):
                seg_rows.append({"segment_id": f"{uo['unit_id']}#{i + 1}", "section_id": uo["unit_id"], "work_id": wid,
                                 "seq": i, "n_words": _wc(s["text_orig"]), **s,
                                 "work_form": m.get("form")})
                nseg_work += 1
        print(f"[ok] {wid}: {nseg_work} segments; normalisation {norm['normalisation_totals']}", flush=True)

    units = pd.DataFrame(unit_rows)
    segs = pd.DataFrame(seg_rows)
    segs["seg_index"] = range(len(segs))
    # pooled passages for stylometry
    pas_rows = []
    for wid, g in segs.groupby("work_id", sort=False):
        cur, n = [], 0
        for _, r in g.iterrows():
            cur.append(r)
            n += r.n_words
            if n >= c["min_passage_words"]:
                pas_rows.append(cur)
                cur, n = [], 0
        if cur:
            if pas_rows and pas_rows[-1][0].work_id == wid and n < c["min_passage_words"] * 0.5:
                pas_rows[-1] = pas_rows[-1] + cur
            else:
                pas_rows.append(cur)
    passages = []
    for i, rows in enumerate(pas_rows):
        forms = {r.form for r in rows}
        passages.append({
            "passage_id": f"{rows[0].work_id}~p{i:05d}", "work_id": rows[0].work_id,
            "segment_ids": [r.segment_id for r in rows], "section_ids": list(dict.fromkeys(r.section_id for r in rows)),
            "pooled": len({r.section_id for r in rows}) > 1,
            "text_orig": "\n".join(r.text_orig for r in rows), "text_norm": "\n".join(r.text_norm for r in rows),
            "n_words": int(sum(r.n_words for r in rows)), "n_lines": int(sum(r.n_lines for r in rows)),
            "form": forms.pop() if len(forms) == 1 else "mixed",
        })
    passages = pd.DataFrame(passages)
    DATA.mkdir(exist_ok=True)
    units.to_parquet(DATA / "units.parquet", index=False)
    segs.to_parquet(DATA / "segments.parquet", index=False)
    passages.to_parquet(DATA / "passages.parquet", index=False)
    print(f"units={len(units)} sections={int(units.is_section.sum())} segments={len(segs)} passages={len(passages)}")
