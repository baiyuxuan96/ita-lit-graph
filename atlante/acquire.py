"""Stage 1 — acquisition.

Reads corpus/recipes.yaml, crawls the Wikisource page structure of each work and
caches every page's raw API response (see wikisource.py). Writes a crawl
manifest per work to data/raw/crawl/<work_id>.json, which lists the ordered tree
of pages (path, title, leaf/internal), page-level quality and provenance.

Recipe modes
------------
tree    : root page; children are linked subpages (title starts with "<node>/").
          Intermediate path segments without their own page become virtual nodes.
pages   : explicit ordered list of standalone page titles.
linked  : subpages of root matching index_pattern are index pages; leaves are the
          standalone main-namespace pages they link (in link order).
authors : standalone (no "/") main-namespace pages linked from Autore: pages,
          grouped by author. Optional `prefer` resolves duplicate editions of the
          same poem, e.g. "Titolo (Contini)" vs "Titolo (Lucas)".
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import yaml
from bs4 import BeautifulSoup

from . import wikisource as ws
from .paths import CORPUS, RAW

CRAWL = RAW / "crawl"

# Front/back matter that is never part of the literary text.
DEFAULT_EXCLUDE = [
    r"(^|/)Frontespizio( [IVX]+)?$", r"(^|/)Indice( .*)?$", r"(^|/)Tavola\b.*", r"(^|/)Prefazione\b.*",
    r"(^|/)Avvertimento\b.*", r"(^|/)Avvertenza\b.*", r"(^|/)Note\b.*", r"(^|/)Nota\b.*", r"(^|/)Lessico\b.*",
    r"(^|/)Grammatica\b.*", r"(^|/)Appendice\b.*", r"(^|/)Dedica\b.*", r"(^|/)Ai [Ll]ettori\b.*",
    r"(^|/)Al discreto lettore\b.*", r"(^|/)Introduzione dell'editore\b.*", r"(^|/)Errata\b.*",
    r"(^|/)Bibliografia\b.*", r"(^|/)Glossario\b.*", r"(^|/)Elogio\b.*", r"(^|/)Elenco\b.*",
]

_SKIP_SELECTORS = "#dati, .ws-noexport, table.barraCapitolo, #barra_navigazione, #box_intestazione"


def load_recipes() -> dict:
    """Recipes of every batch (corpus/recipes.yaml + corpus/batches/*.yaml), medieval first."""
    from .corpus import recipes
    return recipes()


ACQ_LOG = CORPUS / "acquisition_log.jsonl"


def log_event(work_id: str, event: str, **info) -> None:
    """Append one line to the persistent acquisition log (resumable across sessions)."""
    import datetime as dt
    rec = {"time": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "work_id": work_id, "event": event, **info}
    with ACQ_LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + chr(10))


def _soup(title: str) -> BeautifulSoup | None:
    html = ws.page_html(title)
    return None if html is None else BeautifulSoup(html, "html.parser")


def _linked_titles(soup: BeautifulSoup) -> list[str]:
    body = BeautifulSoup(str(soup), "html.parser")
    for el in body.select(_SKIP_SELECTORS):
        el.decompose()
    out: list[str] = []
    for a in body.select("a[href^='/wiki/']"):
        t = a.get("title")
        if t and t not in out and "action=edit" not in a.get("href", ""):
            out.append(t)
    return out


def page_meta(title: str) -> dict:
    """Wikisource-declared metadata for a page: quality, Dublin Core fields, revision."""
    rec = ws.parse(title)
    resp = rec["response"]
    if "error" in resp:
        return {"title": title, "missing": True}
    html = resp["parse"]["text"]
    soup = BeautifulSoup(html, "html.parser")
    q = soup.select_one("#textquality")
    dc = {}
    for m in re.finditer(r"&lt;dc:(\w+)[^&]*?&gt;(.*?)&lt;/dc:\1&gt;", html, re.S):
        dc.setdefault(m.group(1), []).append(BeautifulSoup(m.group(2), "html.parser").get_text(" ", strip=True))
    for m in re.finditer(r"<dc:(\w+)[^>]*>(.*?)</dc:\1>", soup.get_text(), re.S):
        dc.setdefault(m.group(1), []).append(m.group(2).strip())
    return {
        "title": resp["parse"]["title"],
        "revid": resp["parse"].get("revid"),
        "quality": (q.get("class") or [None])[0] if q else None,
        "dc": {k: sorted(set(v)) for k, v in dc.items()},
        "retrieved_utc": rec["retrieved_utc"],
        "sha256": rec["sha256"],
        "url": "https://it.wikisource.org/wiki/" + resp["parse"]["title"].replace(" ", "_"),
    }


_ROMAN = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}


_ORD = {"primo": 1, "secondo": 2, "terzo": 3, "quarto": 4, "quinto": 5, "sesto": 6, "settimo": 7, "ottavo": 8,
        "nono": 9, "decimo": 10, "undecimo": 11, "undicesimo": 11, "duodecimo": 12, "dodicesimo": 12,
        "tredicesimo": 13, "quattordicesimo": 14, "quindicesimo": 15, "sedicesimo": 16, "diciassettesimo": 17,
        "diciasettesimo": 17, "diciottesimo": 18, "diciannovesimo": 19, "ventesimo": 20, "vigesimo": 20,
        "trentesimo": 30, "trigesimo": 30, "quarantesimo": 40, "cinquantesimo": 50}
_ORD_TENS = [("decimo", 10), ("vigesimo", 20), ("ventesimo", 20), ("trigesimo", 30), ("trentesimo", 30)]


def _ordinal(tok: str) -> int | None:
    """Italian ordinal word -> number (prima, decimaterza, vigesimoprimo...)."""
    t = tok.lower()
    t = t[:-1] + "o" if t.endswith("a") else t
    if t in _ORD:
        return _ORD[t]
    for pre, v in _ORD_TENS:
        if t.startswith(pre) and t[len(pre):] in _ORD and _ORD[t[len(pre):]] < 10:
            return v + _ORD[t[len(pre):]]
        if t.startswith(pre[:-1] + "a") and (t[len(pre):] in _ORD) and _ORD[t[len(pre):]] < 10:
            return v + _ORD[t[len(pre):]]
    return None


def _num(tok):
    if tok.isdigit():
        return (0, int(tok), "")
    o = _ordinal(tok)
    if o is not None:
        return (0, o, "")
    if tok and all(ch in _ROMAN for ch in tok):
        v = sum(_ROMAN[a] if _ROMAN[a] >= _ROMAN.get(b, 0) else -_ROMAN[a] for a, b in zip(tok, tok[1:] + " "))
        return (0, v, "")
    return (1, 0, tok)

def natural(s: str) -> list:  # numbers and Roman numerals in numeric order
    return [_num(t) for t in re.split(r"[\s/]+", s)]


def _excluded(rel: str, patterns: list[str]) -> bool:
    return any(re.search(p, rel) for p in patterns)


def crawl_tree(root: str, exclude: list[str], max_depth: int = 5) -> list[dict]:
    """Tree from list=allpages (which pages exist) + link order on internal pages."""
    pages = set(ws.allpages(root + "/")) | {root}
    nodes: list[dict] = []

    def has_desc(t: str) -> bool:
        p = t + "/"
        return any(x.startswith(p) for x in pages)

    def leaf(title, rel, depth):
        nodes.append({"path": rel, "title": title, "kind": "leaf", "depth": depth})

    def visit(title: str, rel: str, depth: int, links: list[str] | None = None):
        if links is None:
            if not has_desc(title) or depth >= max_depth:
                return leaf(title, rel, depth)
            soup = _soup(title)
            if soup is None:
                nodes.append({"path": rel, "title": title, "kind": "missing", "depth": depth})
                return
            links = _linked_titles(soup)
            virtual = False
        else:
            virtual = True
        prefix = title + "/"
        groups: dict[str, list[str]] = {}
        for l in links:
            if l.startswith(prefix):
                groups.setdefault(l[len(prefix):].split("/")[0], []).append(l)
        if not virtual:
            # existing subpages the page does not link (reachable only through the navigation
            # box, or not linked at all) follow the linked ones, in natural order
            segs = sorted({p[len(prefix):].split("/")[0] for p in pages if p.startswith(prefix)} - set(groups), key=natural)
            for s_ in segs:
                groups[s_] = [prefix + s_]
        kids = [s for s in groups if not _excluded((rel + "/" if rel else "") + s, exclude)]
        if not kids:
            return leaf(title, rel, depth)
        nodes.append({"path": rel, "title": title, "kind": "virtual" if virtual else "node", "depth": depth})
        for seg in kids:
            child = prefix + seg
            crel = (rel + "/" if rel else "") + seg
            if child in groups[seg] or child in pages:
                visit(child, crel, depth + 1)
            else:
                visit(child, crel, depth + 1, links=groups[seg])

    visit(root, "", 0)
    return nodes


def crawl_authors(authors: list[str], exclude: list[str], prefer: list[str]) -> list[dict]:
    nodes = [{"path": "", "title": None, "kind": "virtual", "depth": 0}]
    for author in authors:
        soup = _soup("Autore:" + author)
        if soup is None:
            nodes.append({"path": author, "title": "Autore:" + author, "kind": "missing", "depth": 1})
            continue
        titles = [t for t in _linked_titles(soup)
                  if ":" not in t.split("/")[0] and "/" not in t and not _excluded(t, exclude)]
        # resolve duplicate editions "Poem (Editor)"
        by_base: dict[str, list[str]] = {}
        for t in titles:
            base = re.sub(r"\s*\((%s)\)$" % "|".join(map(re.escape, prefer)), "", t) if prefer else t
            by_base.setdefault(base, []).append(t)
        chosen = []
        for base, cands in by_base.items():
            if len(cands) > 1:
                rank = {f"{base} ({p})": i for i, p in enumerate(prefer)}
                cands = sorted(cands, key=lambda c: rank.get(c, len(prefer)))
            chosen.append(cands[0])
        nodes.append({"path": author, "title": "Autore:" + author, "kind": "virtual", "depth": 1})
        for t in chosen:
            nodes.append({"path": f"{author}/{t}", "title": t, "kind": "leaf", "depth": 2})
    return nodes


def crawl_subpages(root: str, leaf_pattern: str, exclude: list[str]) -> list[dict]:
    """Every existing subpage of root whose relative title matches leaf_pattern, in natural
    order. For editions whose root page does not link the text pages (e.g. numbered poems)."""

    rels = [t[len(root) + 1:] for t in ws.allpages(root + "/")]
    keep = sorted((r for r in rels if re.fullmatch(leaf_pattern, r) and not _excluded(r, exclude)), key=natural)
    nodes = [{"path": "", "title": root, "kind": "node", "depth": 0}]
    nodes += [{"path": r, "title": f"{root}/{r}", "kind": "leaf", "depth": 1} for r in keep]
    return nodes


def crawl_linked(root: str, index_pattern: str, exclude: list[str]) -> list[dict]:
    """Editions whose subpages are index pages that link standalone text pages (e.g. Belli's
    sonnets: "Sonetti romaneschi/Sonetti del 1830" links "Ar dottor Cafone", ...). Index pages
    are the root's subpages matching index_pattern (natural order); leaves are the standalone
    main-namespace pages each index links, in link order, each taken once."""
    rels = [t[len(root) + 1:] for t in ws.allpages(root + "/")]
    idx = sorted((r for r in rels if re.fullmatch(index_pattern, r) and not _excluded(r, exclude)), key=natural)
    nodes = [{"path": "", "title": root, "kind": "node", "depth": 0}]
    seen: set[str] = {root}
    for r in idx:
        soup = _soup(f"{root}/{r}")
        if soup is None:
            nodes.append({"path": r, "title": f"{root}/{r}", "kind": "missing", "depth": 1})
            continue
        nodes.append({"path": r, "title": f"{root}/{r}", "kind": "virtual", "depth": 1})
        for t in _linked_titles(soup):
            if ":" in t or "/" in t or t in seen or _excluded(t, exclude):
                continue
            seen.add(t)
            nodes.append({"path": f"{r}/{t}", "title": t, "kind": "leaf", "depth": 2})
    return nodes


def crawl_pages(titles: list[str]) -> list[dict]:
    nodes = [{"path": "", "title": None, "kind": "virtual", "depth": 0}]
    nodes += [{"path": t, "title": t, "kind": "leaf", "depth": 1} for t in titles]
    return nodes


def acquire_work(work_id: str, recipe: dict) -> dict:
    exclude = DEFAULT_EXCLUDE + recipe.get("exclude", [])
    mode = recipe["mode"]
    if mode == "tree":
        nodes = crawl_tree(recipe["root"], exclude, recipe.get("max_depth", 5))
    elif mode == "authors":
        nodes = crawl_authors(recipe["authors"], exclude, recipe.get("prefer", []))
    elif mode == "pages":
        nodes = crawl_pages(recipe["pages"])
    elif mode == "subpages":
        nodes = crawl_subpages(recipe["root"], recipe["leaf_pattern"], exclude)
    elif mode == "linked":
        nodes = crawl_linked(recipe["root"], recipe["index_pattern"], exclude)
    else:
        raise ValueError(mode)
    leaf_titles = [n["title"] for n in nodes if n["kind"] == "leaf" and n["title"]]
    ws.parse_batch(leaf_titles)
    truncated = ws.repair_truncated(leaf_titles)
    for n in nodes:
        if n["kind"] == "leaf" and n["title"]:
            n["meta"] = page_meta(n["title"])
            if n["meta"].get("missing"):
                n["kind"] = "missing"
    root_title = recipe.get("root") or (recipe.get("pages") or [None])[0]
    out = {
        "work_id": work_id,
        "recipe": recipe,
        "root_meta": page_meta(root_title) if root_title else None,
        "nodes": nodes,
        "n_leaves": sum(n["kind"] == "leaf" for n in nodes),
        "n_missing": sum(n["kind"] == "missing" for n in nodes),
        "truncated_at_source": truncated,
    }
    CRAWL.mkdir(parents=True, exist_ok=True)
    (CRAWL / f"{work_id}.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def run(only: list[str] | None = None) -> None:
    """Acquire the given works, or every work whose crawl manifest does not exist yet
    (`all` re-crawls nothing that is already cached; pass ids to force)."""
    for wid, recipe in load_recipes().items():
        if only and wid not in only and recipe.get("_batch") not in only:
            continue
        if recipe.get("skip"):
            print(f"[skip] {wid}: {recipe.get('skip')}")
            continue
        if not only and (CRAWL / f"{wid}.json").exists():
            continue
        try:
            r = acquire_work(wid, {k: v for k, v in recipe.items() if k != "_batch"})
        except Exception as e:  # noqa: BLE001 - logged and reported, the batch continues
            log_event(wid, "acquire_failed", batch=recipe.get("_batch"), error=repr(e)[:300])
            print(f"[fail] {wid}: {e!r}", flush=True)
            continue
        log_event(wid, "acquired", batch=recipe.get("_batch"), root=recipe.get("root"), n_leaves=r["n_leaves"],
                  n_missing=r["n_missing"], truncated_at_source=len(r["truncated_at_source"]))
        print(f"[ok] {wid}: {r['n_leaves']} leaves, {r['n_missing']} missing", flush=True)
