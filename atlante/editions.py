"""Edition provenance: for every acquired work, collect the source edition that
Wikisource declares (the scanned book behind the transcription, `Indice:` page)
and the text-quality level. Output: corpus/editions.json.

Run: python -m atlante.editions
"""
from __future__ import annotations

import json
import re
from collections import Counter

from . import wikisource as ws
from .acquire import CRAWL
from .paths import CORPUS

FIELDS = ["Autore", "NomePagina", "Titolo", "Anno", "Editore", "Città", "Curatore", "Traduttore", "Fonte", "Progetto",
          "Argomento", "Qualità"]


def _index_wikitext(titles: list[str]) -> dict[str, str]:
    out = {}
    for i in range(0, len(titles), 50):
        chunk = titles[i:i + 50]
        data, _, _ = ws._request({"action": "query", "prop": "revisions", "titles": "|".join(chunk),
                                  "rvprop": "content", "rvslots": "main"})
        for p in data["query"]["pages"]:
            if "revisions" in p:
                out[p["title"]] = p["revisions"][0]["slots"]["main"]["content"]
    return out


def _fields(wt: str) -> dict:
    res = {}
    for f in FIELDS:
        m = re.search(r"\|\s*%s\s*=\s*(.*?)\n\s*\|" % f, wt, re.S)
        if m:
            v = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", m.group(1)).strip()
            v = re.sub(r"\{\{[^}]*\}\}|<[^>]+>|'''?", "", v).strip()
            if v:
                res[f.lower()] = v[:300]
    return res


def _infotesto(wt: str) -> dict:
    """Fields of the {{Infotesto}} template on a talk page: declared edition and digital source."""
    out = {}
    for f in ["Edizione", "Fonte", "Note"]:
        m = re.search(r"\|\s*%s\s*=\s*(.*?)\n\s*(?:\||\}\})" % f, wt, re.S)
        if m:
            v = re.sub(r"<br\s*/?>|</br>", "; ", m.group(1))
            v = re.sub(r"\[(https?://\S+)\s+([^\]]*)\]", r"\2 <\1>", v)
            v = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", v)
            v = v.replace("'''", "").replace("''", "").strip()
            if v:
                out[f.lower()] = v[:400]
    return out


def edition_string(e: dict) -> str | None:
    """Readable declared edition of a work: scanned source, else Infotesto, else the most common per-page edition."""
    if e.get("editions"):
        f = e["editions"][0]
        parts = [f.get("curatore"), f.get("editore"), f.get("città"), f.get("anno")]
        s = ", ".join(p.strip() for p in parts if p and "=" not in p and p.strip())
        if s:
            return s
    it = (e.get("infotesto") or {}).get("edizione")
    if it:
        return re.sub(r"\s+", " ", it.replace("/Editore=", "")).strip(" ;")
    per = e.get("infotesto_per_page_editions") or {}
    if per:
        top = next(iter(per))
        return None if top == "(none declared)" else re.sub(r"\s+", " ", top).strip(" ;")
    return None


def run() -> dict:
    works = {}
    rel_titles = set()
    for p in sorted(CRAWL.glob("*.json")):
        c = json.loads(p.read_text(encoding="utf-8"))
        rm = c.get("root_meta") or {}
        rels = [r for r in rm.get("dc", {}).get("relation", []) if r.startswith("Indice:")]
        q = Counter(n.get("meta", {}).get("quality") for n in c["nodes"] if n["kind"] == "leaf")
        works[c["work_id"]] = {
            "root_title": rm.get("title"), "root_url": rm.get("url"), "root_quality": rm.get("quality"),
            "dc_date": rm.get("dc", {}).get("date"), "rights": rm.get("dc", {}).get("rights"),
            "index_pages": rels, "leaf_quality_counts": {str(k): v for k, v in q.items()},
            "n_leaves": c["n_leaves"],
        }
        rel_titles.update(rels)
    wt = _index_wikitext(sorted(rel_titles))
    # Infotesto on talk pages: the root page's, and for collections assembled from
    # standalone pages (authors/pages modes) every leaf page's
    talk_titles, leaf_titles = set(), {}
    for p in sorted(CRAWL.glob("*.json")):
        c = json.loads(p.read_text(encoding="utf-8"))
        root = (c.get("root_meta") or {}).get("title")
        if c["recipe"]["mode"] == "tree" and root:
            talk_titles.add("Discussione:" + root)
        else:
            leaf_titles[c["work_id"]] = [n["title"] for n in c["nodes"] if n["kind"] == "leaf"]
            talk_titles.update("Discussione:" + t for t in leaf_titles[c["work_id"]])
    talk = _index_wikitext(sorted(talk_titles))
    for wid, w in works.items():
        w["editions"] = [{"index": r, **_fields(wt.get(r, ""))} for r in w["index_pages"]]
        if w["root_title"] and ("Discussione:" + w["root_title"]) in talk:
            w["infotesto"] = _infotesto(talk["Discussione:" + w["root_title"]])
        if wid in leaf_titles:
            eds = Counter(_infotesto(talk.get("Discussione:" + t, "")).get("edizione", "(none declared)")
                          for t in leaf_titles[wid])
            w["infotesto_per_page_editions"] = dict(eds.most_common())
        if not w["editions"]:
            w["editions_note"] = "No scanned source (Indice:) declared on the root page; edition must be checked on " \
                                 "the page history / talk page."
    (CORPUS / "editions.json").write_text(json.dumps(works, ensure_ascii=False, indent=1), encoding="utf-8")
    return works


if __name__ == "__main__":
    for k, v in run().items():
        e = v["editions"][0] if v["editions"] else {}
        print(f"{k:30s} scan: {e.get('curatore', '')} {e.get('editore', '')} {e.get('anno', '')} | "
              f"infotesto: {v.get('infotesto', {}).get('edizione', '')[:110]} | "
              f"{str(v.get('infotesto_per_page_editions', ''))[:160]}")
