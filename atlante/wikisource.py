"""Polite client for the Italian Wikisource API with an on-disk raw cache.

Request budget matters: Wikimedia rate-limits unauthenticated API clients, so
  * the page tree is listed with list=allpages (500 titles per request),
  * leaf pages are rendered in batches: one action=parse call renders ~15 pages
    transcluded as {{:Title}}, separated by marker elements, and the HTML is split
    back into one cached record per page;
  * revision ids come from prop=info (50 titles per request);
  * 429/503 responses are retried after the server's Retry-After delay.

Every cached record stores the request URL, UTC retrieval time and SHA-256 of the
response body. Batched records also store the batch's sha and the list of titles.
"""
from __future__ import annotations

import hashlib
import http.client
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

from .paths import RAW

API = "https://it.wikisource.org/w/api.php"
UA = {"User-Agent": "atlante-corpus-builder/0.1 (academic research; non-commercial)"}
CACHE = RAW / "wikisource"
_last = [0.0]
MIN_INTERVAL = 2.0  # seconds between live requests
BATCH = 15


def _key(kind: str, title: str) -> str:
    h = hashlib.sha1(title.encode("utf-8")).hexdigest()[:16]
    safe = "".join(c if c.isalnum() else "_" for c in title)[:80]
    return f"{kind}__{safe}__{h}.json"


def _request(params: dict, post: bool = False) -> tuple[dict, str, str]:
    params = {**params, "format": "json", "formatversion": "2", "maxlag": "5"}
    enc = urllib.parse.urlencode(params)
    url = API if post else API + "?" + enc
    for attempt in range(12):
        wait = MIN_INTERVAL - (time.time() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()
        try:
            req = urllib.request.Request(url, data=enc.encode() if post else None, headers=UA)
            with urllib.request.urlopen(req, timeout=180) as r:
                body = r.read()
            data = json.loads(body)
            if "error" in data and data["error"].get("code") == "maxlag":
                time.sleep(10)
                continue
            return data, (API + "?" + enc[:300]) if post else url, hashlib.sha256(body).hexdigest()
        except urllib.error.HTTPError as e:
            if e.code in (429, 503, 502, 504):
                ra = e.headers.get("Retry-After")
                delay = int(ra) if ra and ra.isdigit() else min(30 * (attempt + 1), 300)
                print(f"    [wikisource] HTTP {e.code}; waiting {delay}s", flush=True)
                time.sleep(delay)
                continue
            raise
        except (urllib.error.URLError, TimeoutError, ConnectionError, http.client.HTTPException):
            # dropped connections (RemoteDisconnected is both) are retried like timeouts
            time.sleep(20 * (attempt + 1))
    raise RuntimeError(f"Wikisource request failed repeatedly: {url[:200]}")


def _path(kind, title):
    return CACHE / _key(kind, title)


def _load(kind: str, title: str) -> dict | None:
    p = _path(kind, title)
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def _store(kind: str, title: str, rec: dict) -> dict:
    CACHE.mkdir(parents=True, exist_ok=True)
    _path(kind, title).write_text(json.dumps(rec, ensure_ascii=False), encoding="utf-8")
    return rec


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def parse(title: str, refresh: bool = False) -> dict:
    """Rendered HTML of one page (single request; used for index/internal pages)."""
    rec = None if refresh else _load("parse", title)
    if rec is not None:
        return rec
    data, url, sha = _request({
        "action": "parse", "page": title, "prop": "text|revid|displaytitle", "redirects": "1",
        "disablelimitreport": "1", "disableeditsection": "1",
    })
    return _store("parse", title, {"title": title, "kind": "parse", "url": url, "retrieved_utc": _now(),
                                   "sha256": sha, "response": data})


def info(titles: list[str]) -> dict[str, dict]:
    """Existence, redirect target and last revision id for many titles (50 per request)."""
    out = {}
    todo = []
    for t in titles:
        rec = _load("info", t)
        if rec:
            out[t] = rec["info"]
        else:
            todo.append(t)
    for i in range(0, len(todo), 50):
        chunk = todo[i:i + 50]
        data, url, sha = _request({"action": "query", "prop": "info", "titles": "|".join(chunk), "redirects": "1"})
        q = data.get("query", {})
        norm = {n["from"]: n["to"] for n in q.get("normalized", [])}
        redir = {r["from"]: r["to"] for r in q.get("redirects", [])}
        pages = {p["title"]: p for p in q.get("pages", [])}
        for t in chunk:
            t1 = norm.get(t, t)
            t2 = redir.get(t1, t1)
            p = pages.get(t2, {})
            rec = {"exists": "missing" not in p and bool(p), "target": t2, "redirect": t2 != t1,
                   "lastrevid": p.get("lastrevid"), "touched": p.get("touched")}
            _store("info", t, {"title": t, "url": url, "retrieved_utc": _now(), "sha256": sha, "info": rec})
            out[t] = rec
    return out


def allpages(prefix: str) -> list[str]:
    """All main-namespace titles starting with prefix (cached)."""
    rec = _load("allpages", prefix)
    if rec:
        return rec["titles"]
    titles, cont = [], {}
    while True:
        data, url, sha = _request({"action": "query", "list": "allpages", "apprefix": prefix, "apnamespace": "0",
                                   "aplimit": "500", **cont})
        titles += [p["title"] for p in data["query"]["allpages"]]
        if "continue" not in data:
            break
        cont = {"apcontinue": data["continue"]["apcontinue"], "continue": data["continue"]["continue"]}
    _store("allpages", prefix, {"prefix": prefix, "retrieved_utc": _now(), "titles": titles})
    return titles


_SPLIT = re.compile(r'<span class="atl-split" data-n="(\d+)"></span>')


def parse_batch(titles: list[str]) -> None:
    """Render and cache many pages, BATCH per request, via transclusion."""
    todo = [t for t in dict.fromkeys(titles) if _load("parse", t) is None]
    if not todo:
        return
    inf = info(todo)
    for i in range(0, len(todo), BATCH):
        chunk = todo[i:i + BATCH]
        text = "".join(f'\n<span class="atl-split" data-n="{j}"></span>\n{{{{:{t}}}}}\n' for j, t in enumerate(chunk))
        data, url, sha = _request({"action": "parse", "text": text, "title": "Wikisource:Sandbox",
                                   "contentmodel": "wikitext", "prop": "text", "disablelimitreport": "1",
                                   "disableeditsection": "1"}, post=True)
        html = data["parse"]["text"]
        parts = _SPLIT.split(html)
        frag = {int(parts[k]): parts[k + 1] for k in range(1, len(parts) - 1, 2)}
        for j, t in enumerate(chunk):
            body = frag.get(j, "")
            # strip the paragraph wrapper the marker sits in
            body = re.sub(r"^\s*</p>", "", body)
            meta = inf.get(t, {})
            resp = ({"error": {"code": "missingtitle"}} if not meta.get("exists") else
                    {"parse": {"title": meta.get("target", t), "revid": meta.get("lastrevid"),
                               "text": f'<div class="mw-parser-output">{body}</div>'}})
            _store("parse", t, {"title": t, "kind": "parse", "batched": True, "batch_titles": chunk, "url": url,
                                "retrieved_utc": _now(), "sha256": sha, "response": resp})
        print(f"    [wikisource] rendered {min(i + BATCH, len(todo))}/{len(todo)}", flush=True)


TRUNCATION = ("post-expand include size too large", "template omitted", "Template omesso")


def repair_truncated(titles: list[str]) -> list[str]:
    """Batched renders can exceed the parser's include-size limit. Re-render those pages
    one by one. Returns titles that are still truncated when rendered alone."""
    still = []
    for t in titles:
        rec = _load("parse", t)
        if rec is None or "error" in rec["response"]:
            continue
        html = rec["response"]["parse"]["text"]
        if any(x in html for x in TRUNCATION):
            if rec.get("batched"):
                rec = parse(t, refresh=True)
                html = rec["response"].get("parse", {}).get("text", "")
            if any(x in html for x in TRUNCATION):
                still.append(t)
    return still


def page_html(title: str) -> str | None:
    r = parse(title)["response"]
    if "error" in r:
        return None
    return r["parse"]["text"]


def page_revid(title: str) -> int | None:
    r = parse(title)["response"]
    return None if "error" in r else r["parse"].get("revid")
