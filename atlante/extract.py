"""Stage 2 — extraction of the literary text from cached Wikisource HTML.

For every work, reads data/raw/crawl/<work_id>.json and the cached raw pages, and
writes data/texts/<work_id>/original.json: a tree of units whose leaves carry the
text as ordered blocks:

    {"type": "verse",   "stanzas": [[line, line, ...], ...]}
    {"type": "prose",   "text": "..."}
    {"type": "heading", "text": "..."}      # rubrics, titles: kept, NOT analysed

What is removed (and counted in the unit's `extraction_log`):
  Wikisource header/navigation/metadata boxes; page-number markers ([p. 28]);
  line numbers in the margin; footnote calls (<sup>) and note sections;
  editorial commentary sections ("Commento", "Note"); images.
Nothing in the text itself is altered except whitespace (non-breaking spaces ->
space; runs of spaces collapsed). Spelling, accents and punctuation are kept.
"""
from __future__ import annotations

import json
import re
import unicodedata

from bs4 import BeautifulSoup, NavigableString, Tag

from . import wikisource as ws
from .acquire import load_recipes, CRAWL
from .paths import TEXTS

# an editorial apparatus heading: the word alone, or followed by "al/ai/del/dell'..." (Note ai Sepolcri,
# Varianti dell'autografo); a title such as "Note di Serafino Gubbio" does not stop extraction
STOP_HEADINGS = re.compile(r"^(Commento|Note|Note al testo|Annotazioni|Varianti|Apparato|Altri progetti)"
                           r"(\s*[.:]?\s*$|\s+(al|ai|alla|alle|agli|allo|del|dell['’]|della|dei|degli|delle)\b)", re.I)
HEADING_CLASSES = {"centertext", "ct", "smaller-block", "center", "Titolo", "titolo", "mw-heading"}
DROP_SELECTORS = ", ".join([
    "#box_intestazione", "#barra_navigazione", ".ws-noexport", ".noprint", "style", "link", "script",
    "span.numeroriga", "span.numeropagina", "sup", "ol.references", ".mw-references-wrap", ".reflist",
    ".Sezione_note", "img", "figure", ".mw-editsection", "#interProject", "#toc", ".toc",
])


def _clean(s: str) -> str:
    s = unicodedata.normalize("NFC", s.replace("\xa0", " ").replace("​", ""))
    # editorial integrations inside a word, e.g. preg[h]emo -> preghemo (the editor's reading is kept)
    s = re.sub(r"(?<=[^\W\d_])\[([^\W\d_]{1,4})\]|\[([^\W\d_]{1,4})\](?=[^\W\d_])",
               lambda m: m.group(1) or m.group(2), s)
    return re.sub(r"[ \t]+", " ", s).strip()


# Links to scan pages that are not transcribed yet render as their bare titles
# ("Pagina:<file>.djvu/83"); they are not text. Their count is logged per unit as
# `untranscribed_pages` (the unit is then incomplete at source).
_PAGE_REF = re.compile(r"Pagina:[^\n]*?\.(?:djvu|pdf|tif)/\d+")


def _strip_page_refs(blocks: list[dict]) -> tuple[list[dict], int]:
    n = 0
    out = []
    for b in blocks:
        if b["type"] in ("prose", "heading"):
            t, k = _PAGE_REF.subn("", b["text"])
            n += k
            t = re.sub(r"[ \t]+", " ", t).strip()
            if t:
                out.append({**b, "text": t})
        elif b["type"] == "verse":
            st2 = []
            for st in b["stanzas"]:
                ls = []
                for line in st:
                    t, k = _PAGE_REF.subn("", line)
                    n += k
                    if t.strip():
                        ls.append(re.sub(r"[ \t]+", " ", t).strip())
                if ls:
                    st2.append(ls)
            if st2:
                out.append({**b, "stanzas": st2})
        else:
            out.append(b)
    return out, n


def _is_heading(el: Tag) -> bool:
    if el.name in {"h1", "h2", "h3", "h4", "h5", "h6"}:
        return True
    cls = set(el.get("class") or [])
    return bool(cls & HEADING_CLASSES) or any(c.startswith("mw-heading") for c in cls)


def _verse_stanzas(poem: Tag) -> list[list[str]]:
    # source newlines are layout only; line breaks are the <br> elements
    for s in list(poem.find_all(string=True)):
        if "\n" in s:
            s.replace_with(s.replace("\n", ""))
    for p in poem.find_all("p"):
        p.insert_after("\n\n")  # paragraph boundary inside a poem = stanza break
    for br in poem.find_all("br"):
        br.replace_with("\n")
    raw = poem.get_text()
    stanzas, cur = [], []
    for line in raw.split("\n"):
        line = _clean(line)
        if line:
            cur.append(line)
        elif cur:
            stanzas.append(cur)
            cur = []
    if cur:
        stanzas.append(cur)
    return stanzas


def _is_line_broken(p: Tag) -> bool:
    lines = [l for l in re.split(r"<br\s*/?>", str(p)) if BeautifulSoup(l, "html.parser").get_text().strip()]
    lens = [len(BeautifulSoup(l, "html.parser").get_text().strip()) for l in lines]
    return len(lens) >= 3 and sum(lens) / len(lens) < 70


def _dl_verse(dl: Tag) -> tuple[list[dict], int]:
    """A dramatic speech in verse typed as <dl><dt>speaker</dt><dd>line</dd>...</dl>: the speaker
    becomes a heading block and every <dd> (or <br>-separated part of one) a verse line."""
    out, lines, n = [], [], 0
    for el in dl.find_all(["dt", "dd"], recursive=False):
        for br in el.find_all("br"):
            br.replace_with("\n")
        if el.name == "dt":
            if lines:
                out.append({"type": "verse", "stanzas": [lines]})
                lines = []
            t = _clean(el.get_text(""))
            if t:
                out.append({"type": "heading", "text": t})
        else:
            for line in el.get_text("").split("\n"):
                line = _clean(line)
                if line:
                    lines.append(line)
                    n += 1
    if lines:
        out.append({"type": "verse", "stanzas": [lines]})
    return out, n


def blocks_from_html(html: str, dl_verse: bool = False) -> tuple[list[dict], dict]:
    soup = BeautifulSoup(html, "html.parser")
    root = soup.select_one("#box_esterno") or soup.select_one(".mw-parser-output") or soup
    log = {}
    for sel in DROP_SELECTORS.split(", "):
        found = root.select(sel)
        if found:
            log[sel] = len(found)
        for el in found:
            el.decompose()
    blocks: list[dict] = []
    stop = [False]
    pending_text: list[str] = []

    def flush():
        t = _clean(" ".join(pending_text))
        pending_text.clear()
        if t:
            blocks.append({"type": "prose", "text": t})

    def walk(el: Tag):
        for ch in el.children:
            if stop[0]:
                return
            if isinstance(ch, NavigableString):
                if ch.strip():
                    pending_text.append(str(ch))
                continue
            if not isinstance(ch, Tag):
                continue
            if "poem" in (ch.get("class") or []):
                flush()
                st = _verse_stanzas(ch)
                if st:
                    blocks.append({"type": "verse", "stanzas": st})
            elif _is_heading(ch):
                flush()
                t = _clean(ch.get_text(" "))
                if STOP_HEADINGS.match(t):
                    stop[0] = True
                    log["stopped_at_heading"] = t
                    return
                if t:
                    blocks.append({"type": "heading", "text": t})
            elif ch.name == "p":
                flush()
                if ch.find(class_="poem"):
                    walk(ch)
                    flush()
                elif len(ch.find_all("br")) >= 3 and _is_line_broken(ch):
                    # verse typed as a paragraph with <br> line breaks (no <poem> tag)
                    st = _verse_stanzas(ch)
                    if st:
                        blocks.append({"type": "verse", "stanzas": st})
                        log["paragraph_read_as_verse"] = log.get("paragraph_read_as_verse", 0) + 1
                else:
                    for br in ch.find_all("br"):
                        br.replace_with("\n")
                    t = ch.get_text()
                    if t.strip():
                        blocks.append({"type": "prose", "text": t.strip("\n")})
            elif dl_verse and ch.name == "dl":
                # verse drama: one <dd> per line (recipe flag dl_verse)
                flush()
                bl, nl = _dl_verse(ch)
                blocks.extend(bl)
                log["dl_read_as_verse_lines"] = log.get("dl_read_as_verse_lines", 0) + nl
            elif ch.name in {"div", "blockquote", "section", "center", "dl", "dd", "ul", "ol", "li", "table",
                             "tbody", "tr", "td", "span"}:
                if ch.name in {"div", "blockquote", "section", "table", "dl", "ul", "ol"}:
                    flush()
                walk(ch)
                if ch.name in {"div", "blockquote", "section", "table"}:
                    flush()
            else:  # inline: i, b, a, small, ...
                pending_text.append(ch.get_text())
    walk(root)
    flush()
    # normalise whitespace in prose, keep internal newlines only for split detection
    for b in blocks:
        if b["type"] == "prose":
            b["raw_first_line"] = _clean(b["text"].split("\n")[0])
            b["text"] = _clean(b["text"].replace("\n", " "))
    return blocks, log


def _split_blocks(blocks: list[dict], pattern: str) -> list[tuple[str, list[dict]]]:
    """Split a long page into chapters at prose paragraphs/headings matching pattern."""
    rx = re.compile(pattern)
    parts: list[tuple[str, list[dict]]] = []
    label, cur = None, []
    for b in blocks:
        head = b.get("raw_first_line") if b["type"] == "prose" else b.get("text") if b["type"] == "heading" else None
        if head is not None and rx.match(head):
            if cur:
                parts.append((label or "preamble", cur))
            label, cur = head, []
            if b["type"] == "prose":
                rest = b["text"][len(head):].strip()
                cur.append({"type": "heading", "text": head})
                if rest:
                    cur.append({"type": "heading", "text": rest})
                continue
        cur.append(b)
    if cur:
        parts.append((label or "preamble", cur))
    return parts


def _slug(s: str) -> str:
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-").lower()[:60] or "x"


def _word_count(blocks: list[dict]) -> int:
    n = 0
    for b in blocks:
        if b["type"] == "prose":
            n += len(b["text"].split())
        elif b["type"] == "verse":
            n += sum(len(l.split()) for st in b["stanzas"] for l in st)
    return n


def extract_work(work_id: str, recipe: dict) -> dict:
    crawl = json.loads((CRAWL / f"{work_id}.json").read_text(encoding="utf-8"))
    units: list[dict] = []
    ids: dict[str, str] = {}
    used: set[str] = set()

    def uid_for(path: str) -> str:
        base = work_id + (":" + "/".join(_slug(p) for p in path.split("/")) if path else "")
        u, i = base, 2
        while u in used:
            u, i = f"{base}-{i}", i + 1
        used.add(u)
        return u

    order = 0
    for n in crawl["nodes"]:
        if n["kind"] == "missing":
            continue
        path = n["path"]
        parent_path = path.rsplit("/", 1)[0] if "/" in path else ("" if path else None)
        uid = uid_for(path)
        ids[path] = uid
        unit = {
            "unit_id": uid,
            "parent_id": ids.get(parent_path) if parent_path is not None else None,
            "depth": n["depth"],
            "label": path.split("/")[-1] if path else recipe.get("root", work_id),
            "order": order,
            "ws_title": n["title"],
        }
        order += 1
        if n["kind"] == "leaf":
            blocks, log = blocks_from_html(ws.page_html(n["title"]), recipe.get("dl_verse", False))
            vo = recipe.get("verse_only")
            if ws.parse(n["title"]).get("batched") and not _word_count([b for b in blocks if not vo or b["type"] == "verse"]):
                # some templates/relative links only render under the page's own title: re-render it alone
                ws.parse(n["title"], refresh=True)
                blocks, log = blocks_from_html(ws.page_html(n["title"]), recipe.get("dl_verse", False))
                log["re_rendered_individually"] = True
            if recipe.get("verse_only"):
                dropped = [b for b in blocks if b["type"] == "prose"]
                if dropped:
                    log["verse_only_dropped_prose_blocks"] = len(dropped)
                    log["verse_only_dropped_prose_sample"] = dropped[0]["text"][:120]
                blocks = [b for b in blocks if b["type"] != "prose"]
            blocks, n_refs = _strip_page_refs(blocks)
            if n_refs:
                log["untranscribed_pages"] = n_refs
            meta = n.get("meta", {})
            unit.update({"source_url": meta.get("url"), "revid": meta.get("revid"), "quality": meta.get("quality"),
                         "extraction_log": log})
            if recipe.get("split_regex"):
                parts = _split_blocks(blocks, recipe["split_regex"])
                unit["n_words"] = 0
                units.append(unit)
                for label, bl in parts:
                    if not _word_count(bl):
                        continue
                    child = {"unit_id": uid_for(path + "/" + label.split()[0] if label else path + "/x"),
                             "parent_id": uid, "depth": n["depth"] + 1, "label": label, "order": order,
                             "ws_title": n["title"], "source_url": meta.get("url"), "revid": meta.get("revid"),
                             "quality": meta.get("quality"), "blocks": bl, "n_words": _word_count(bl)}
                    order += 1
                    units.append(child)
                continue
            unit["blocks"] = blocks
            unit["n_words"] = _word_count(blocks)
        units.append(unit)

    # leaves are units carrying blocks; drop empty leaves but keep a record of them
    empty = [u["unit_id"] for u in units if "blocks" in u and u["n_words"] == 0]
    units = [u for u in units if not ("blocks" in u and u["n_words"] == 0)]
    # a leaf whose text is identical to an earlier leaf of the same work is a repeat at source
    # (e.g. one page showing a whole sonnet sequence under each sonnet's title): keep the first
    seen_text: dict[str, str] = {}
    dup = []
    for u in units:
        if "blocks" not in u:
            continue
        key = json.dumps(u["blocks"], ensure_ascii=False, sort_keys=True)
        if key in seen_text:
            dup.append({"unit_id": u["unit_id"], "same_as": seen_text[key]})
        else:
            seen_text[key] = u["unit_id"]
    dropped = {d["unit_id"] for d in dup}
    units = [u for u in units if u["unit_id"] not in dropped]
    # prune internal nodes with no descendants left
    has_child = {u["parent_id"] for u in units}
    units = [u for u in units if "blocks" in u or u["unit_id"] in has_child or u["parent_id"] is None]
    out = {
        "work_id": work_id,
        "text_version": "original",
        "root_meta": crawl.get("root_meta"),
        "units": units,
        "empty_leaves_dropped": empty,
        "duplicate_leaves_dropped": dup,
        "n_words": sum(u.get("n_words", 0) for u in units if "blocks" in u),
    }
    d = TEXTS / work_id
    d.mkdir(parents=True, exist_ok=True)
    (d / "original.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def run(only: list[str] | None = None) -> None:
    for wid, recipe in load_recipes().items():
        if (only and wid not in only) or recipe.get("skip"):
            continue
        if not (CRAWL / f"{wid}.json").exists():
            print(f"[missing crawl] {wid}")
            continue
        r = extract_work(wid, recipe)
        leaves = [u for u in r["units"] if "blocks" in u]
        print(f"[ok] {wid}: {len(leaves)} text units, {r['n_words']} words, {len(r['empty_leaves_dropped'])} empty dropped",
              flush=True)
