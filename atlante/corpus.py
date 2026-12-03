"""The corpus catalogue: works, recipes and acquisition status across batches.

Sources
-------
corpus/manifest.yaml + corpus/recipes.yaml   batch "medieval" (Phases 1-2)
corpus/batches/<batch>.yaml                  later batches; each file holds
                                             `batch` (metadata), `works` (catalogue
                                             entries) and `recipes` (Wikisource
                                             locations of the acquirable works)

Every catalogue entry gets a `status`:
  acquired            full text in the corpus
  partial             text in the corpus but incomplete at source (flag `partial`)
  metadata_only       listed for coverage; no text processed (reason in `status_note`)
  excluded_copyright  text exists but may not be processed or redistributed
  excluded_source     no reliable, legally reusable digital text found
  excluded_quality    text found but unusable (e.g. special alphabet, broken OCR)
  not_attempted       candidate not yet researched
Conventional labels (period, movement, genre) are catalogue data: used for colour,
filters and evaluation, never as analysis input.
"""
from __future__ import annotations

import functools

import yaml

from .paths import CONFIG, CORPUS, TEXTS

BATCHES = CORPUS / "batches"


@functools.lru_cache(maxsize=1)
def periods() -> dict:
    return yaml.safe_load((CONFIG / "periods.yaml").read_text(encoding="utf-8"))


def _medieval_batch() -> dict:
    man = yaml.safe_load((CORPUS / "manifest.yaml").read_text(encoding="utf-8"))
    rec = yaml.safe_load((CORPUS / "recipes.yaml").read_text(encoding="utf-8"))["works"]
    return {"batch": {"id": "medieval", "order": 0, "period": "medieval",
                      "title": "Origins to c. 1400 (Phases 1-2)"},
            "works": man["works"], "recipes": rec}


@functools.lru_cache(maxsize=1)
def batches() -> list[dict]:
    out = [_medieval_batch()]
    for p in sorted(BATCHES.glob("*.yaml")):
        b = yaml.safe_load(p.read_text(encoding="utf-8"))
        b.setdefault("recipes", {})
        out.append(b)
    return sorted(out, key=lambda b: b["batch"]["order"])


def recipes() -> dict:
    """All acquirable recipes, in batch order (medieval first, so medieval segment order never changes)."""
    out = {}
    for b in batches():
        for wid, r in b["recipes"].items():
            if wid in out:
                raise ValueError(f"duplicate work id across batches: {wid}")
            ex = list(b["batch"].get("exclude", [])) + list(r.get("exclude", []))
            out[wid] = {**r, "exclude": ex, "_batch": b["batch"]["id"]}
    return out


def _century(year: float) -> int:
    return int(year // 100) + 1


def works() -> list[dict]:
    """Every catalogue entry with derived fields: batch, period, century, status."""
    rec = recipes()
    out, seen = [], set()
    for b in batches():
        meta = b["batch"]
        for w in b["works"]:
            w = dict(w)
            if w["id"] in seen:
                raise ValueError(f"duplicate work id in catalogue: {w['id']}")
            seen.add(w["id"])
            w["batch"] = meta["id"]
            w.setdefault("period", meta.get("period"))
            if meta["id"] == "medieval":  # Phase 1 labels: the tradition doubles as the movement
                w.setdefault("movement", w.get("tradition"))
            mid = (w["date"]["from"] + w["date"]["to"]) / 2
            w["century"] = _century(mid)
            r = rec.get(w["id"])
            if "status" not in w:
                if r is None:
                    w["status"] = "not_attempted"
                elif r.get("skip"):
                    w["status"] = "excluded_source"
                    w.setdefault("status_note", r["skip"])
                elif (TEXTS / w["id"] / "original.json").exists():
                    w["status"] = "partial" if "partial" in (w.get("flags") or []) else "acquired"
                else:
                    w["status"] = "pending"
            out.append(w)
    return out


def works_by_id() -> dict:
    return {w["id"]: w for w in works()}
