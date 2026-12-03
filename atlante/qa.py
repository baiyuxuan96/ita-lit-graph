"""Data-quality scan of extracted texts (reports/qa_<batch>.md).

Flags sections that are probably not literary text or not clean text, so that a
batch is not integrated with unresolved problems (docs/PHASE4_STRATEGY.md §8):

  index      a heading "Indice"/"Indice dei nomi" followed by a list
  short      fewer than 40 words
  editorial  headings or openings typical of editorial matter (Nota, Avvertenza, Commento...)
  apparatus  bracketed sigla or line references typical of a critical apparatus
  digits     more than 3% of tokens are numbers (page or line references left in the text)
  duplicate  the same text (hash) appears in another section of the corpus
  prose_in_verse  a verse work (verse_only) that still has prose blocks
  uncrawled  (work level) subpages that exist on Wikisource, are not excluded by the
             recipe and are neither crawled nor ancestors of crawled pages

Run: python -m atlante.qa <batch>
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from collections import defaultdict

from .corpus import batches, recipes
from .paths import REPORTS, TEXTS

EDITORIAL = re.compile(r"^(nota|note|avvertenza|avvertimento|commento|introduzione|prefazione|indice|errata|"
                       r"bibliografia|notizia|argomento dell'editore)\b", re.I)
APPARATUS = re.compile(r"\[(?:[A-Z][a-z]?-?){1,3}\s*\d|\b(?:cod\.|ms\.|var\.|lez\.)\s", re.I)


def _text(u: dict) -> str:
    out = []
    for b in u["blocks"]:
        if b["type"] == "verse":
            out += [" ".join(st) for st in b["stanzas"]]
        elif b["type"] != "heading":
            out.append(b.get("text", ""))
    return "\n".join(out)


def scan(batch: str) -> dict:
    rec = recipes()
    wids = [w for w, r in rec.items() if r["_batch"] == batch]
    seen = defaultdict(list)
    flags = defaultdict(list)
    stats = {}
    for wid in wids:
        p = TEXTS / wid / "original.json"
        if not p.exists():
            flags[wid].append(("—", "missing", "no extracted text"))
            continue
        doc = json.loads(p.read_text(encoding="utf-8"))
        leaves = [u for u in doc["units"] if "blocks" in u]
        stats[wid] = {"sections": len(leaves), "words": doc["n_words"]}
        for u in leaves:
            t = _text(u)
            toks = t.split()
            heads = [b.get("text", "") for b in u["blocks"] if b["type"] == "heading"]
            if any(h.strip().lower().startswith("indice") for h in heads):
                flags[wid].append((u["label"], "index", "heading 'Indice'"))
            if (u.get("extraction_log") or {}).get("untranscribed_pages"):
                flags[wid].append((u["label"], "untranscribed", f"{u['extraction_log']['untranscribed_pages']} scan pages not transcribed at source"))
            if len(toks) < 40:
                flags[wid].append((u["label"], "short", f"{len(toks)} words"))
            first = (heads[0] if heads else t[:40]).strip()
            if EDITORIAL.match(first) or EDITORIAL.match(u["label"]):
                flags[wid].append((u["label"], "editorial", first[:60]))
            n_app = len(APPARATUS.findall(t))
            if n_app >= 3:
                flags[wid].append((u["label"], "apparatus", f"{n_app} apparatus-like references"))
            if toks:
                dig = sum(bool(re.fullmatch(r"[\[\(]?\d+[\]\).,;:]?", x)) for x in toks) / len(toks)
                if dig > 0.03:
                    flags[wid].append((u["label"], "digits", f"{dig:.0%} numeric tokens"))
            if len(toks) >= 40:
                seen[hashlib.sha1(" ".join(toks).encode()).hexdigest()].append((wid, u["label"]))
            if rec[wid].get("verse_only") and any(b["type"] == "prose" for b in u["blocks"]):
                flags[wid].append((u["label"], "prose_in_verse", "prose kept in a verse-only work"))
    # pages that exist under the root but were not reached by the crawl
    from .acquire import CRAWL, _excluded
    from .wikisource import _load
    for wid in wids:
        r = rec[wid]
        cp = CRAWL / f"{wid}.json"
        if r.get("mode") not in ("tree", "subpages") or not cp.exists():
            continue
        cached = _load("allpages", r["root"] + "/")
        if not cached:
            continue
        crawled = {n["title"] for n in json.loads(cp.read_text(encoding="utf-8"))["nodes"] if n.get("title")}
        prefix = r["root"] + "/"
        missing = []
        for t in cached["titles"]:
            rel = t[len(prefix):]
            if t in crawled or any(c.startswith(t + "/") for c in crawled):
                continue
            if _excluded(rel, r.get("exclude", [])) or any(_excluded(a, r.get("exclude", []))
                                                           for a in ["/".join(rel.split("/")[:i]) for i in range(1, rel.count("/") + 1)]):
                continue
            from .acquire import DEFAULT_EXCLUDE
            if _excluded(rel, DEFAULT_EXCLUDE) or any(_excluded("/".join(rel.split("/")[:i]), DEFAULT_EXCLUDE)
                                                      for i in range(1, rel.count("/") + 1)):
                continue
            if r.get("mode") == "subpages" and not re.fullmatch(r["leaf_pattern"], rel):
                continue
            missing.append(rel)
        if missing:
            flags[wid].append(("(work)", "uncrawled", f"{len(missing)} subpages not crawled, e.g. " + "; ".join(missing[:4])))
    for h, where in seen.items():
        if len(where) > 1:
            for wid, lab in where:
                flags[wid].append((lab, "duplicate", "; ".join(f"{w}: {l}" for w, l in where if (w, l) != (wid, lab))[:120]))
    return {"batch": batch, "stats": stats, "flags": {k: v for k, v in flags.items()}}


def run(only=None) -> None:
    for b in (only or [x["batch"]["id"] for x in batches() if x["batch"]["id"] != "medieval"]):
        rep = scan(b)
        lines = [f"# Data-quality scan: batch `{b}` (generated)", "",
                 "Generated by `python -m atlante.qa`. Flags are prompts for inspection, not errors: each was "
                 "checked and either fixed in the batch recipe or accepted (see the batch report).", "",
                 "| Work | Sections | Words | Flags |", "|---|---:|---:|---|"]
        for wid, s in rep["stats"].items():
            f = rep["flags"].get(wid, [])
            kinds = defaultdict(int)
            for _, k, _ in f:
                kinds[k] += 1
            lines.append(f"| {wid} | {s['sections']} | {s['words']:,} | {', '.join(f'{k} {n}' for k, n in kinds.items()) or '—'} |")
        lines += ["", "## Flagged sections", ""]
        for wid, f in rep["flags"].items():
            if f:
                lines.append(f"**{wid}**")
                lines += [f"- {lab} — {kind}: {why}" for lab, kind, why in f[:25]]
                if len(f) > 25:
                    lines.append(f"- … {len(f) - 25} more")
                lines.append("")
        REPORTS.mkdir(exist_ok=True)
        (REPORTS / f"qa_{b}.md").write_text("\n".join(lines), encoding="utf-8")
        (REPORTS / f"qa_{b}.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
        n = sum(len(v) for v in rep["flags"].values())
        print(f"[qa] {b}: {len(rep['stats'])} works scanned, {n} flags -> reports/qa_{b}.md", flush=True)


if __name__ == "__main__":
    run(sys.argv[1:] or None)
