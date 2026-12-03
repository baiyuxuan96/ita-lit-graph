"""Build the public static site: the atlas with a single model set.

    python -m atlante.site [set] [out_dir]      (defaults: the default set, site/)

Copies the front end (web/*.html, *.js, *.css) and, from web/data/ (written by
`python -m atlante export`), only what the chosen set needs:

- meta.json, reduced to that set: other sets, their archived validations and the
  comparisons between sets are left out (the full reports stay in the repository);
- sections.json and sections/<work>.json for the works of the set;
- data/sets/<set>/ (points of every model and section neighbours);
- catalogue.json (coverage page).

Nothing is recomputed: the files are the exported ones, filtered. The set must not be
frozen with projections only it can show (a frozen set's projected layers are dropped).
The output is a plain static folder (relative paths), suitable for GitHub Pages.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

from .paths import WEB_DATA

WEB = WEB_DATA.parent
ROOT = WEB.parent


def _load(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def _dump(p: Path, obj) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False), encoding="utf-8")


def build(set_name: str | None = None, out: Path | None = None) -> Path:
    meta = _load(WEB_DATA / "meta.json")
    set_name = set_name or meta["default_set"]
    if set_name not in meta["sets"]:
        raise SystemExit(f"unknown set {set_name!r}; exported sets: {', '.join(meta['sets'])}")
    out = Path(out or ROOT / "site")
    if out.resolve() in (ROOT.resolve(), WEB.resolve()):
        raise SystemExit("refusing to write the site over the project or web/ folder")
    shutil.rmtree(out, ignore_errors=True)
    (out / "data").mkdir(parents=True)

    for f in sorted(WEB.iterdir()):
        if f.is_file() and f.suffix in (".html", ".js", ".css"):
            shutil.copy2(f, out / f.name)

    st = meta["sets"][set_name]
    if st.get("periods") == "all":  # public label: what the map is first, the version second
        st["label"] = f"Global model, all periods ({set_name.rsplit('-', 1)[-1]})"
    for m in st["models"].values():  # projected layers belong to frozen sets; the site shows the set alone
        m["projections"] = []
    small = {k: v for k, v in meta.items() if k not in ("sets", "validation_sets", "comparability")}
    small["sets"] = {set_name: st}
    small["default_set"] = set_name
    if set_name in (meta.get("validation_sets") or {}):
        small["validation_sets"] = {set_name: meta["validation_sets"][set_name]}
    small["build"] = {**meta["build"], "site_set": set_name}
    _dump(out / "data" / "meta.json", small)

    # sections: the index keeps global section numbering (points and neighbours refer to it),
    # so it is copied whole; detail files only for the set's works
    shutil.copy2(WEB_DATA / "sections.json", out / "data" / "sections.json")
    ids = {meta["works"][i]["id"] for i in st["works"]}
    (out / "data" / "sections").mkdir()
    for wid in sorted(ids):
        src = WEB_DATA / "sections" / f"{wid}.json"
        if src.exists():
            shutil.copy2(src, out / "data" / "sections" / src.name)

    dst = out / "data" / "sets" / set_name
    dst.mkdir(parents=True)
    for f in (WEB_DATA / "sets" / set_name).glob("*.json"):
        if not f.name.startswith("projected_"):
            shutil.copy2(f, dst / f.name)
    if (WEB_DATA / "catalogue.json").exists():
        shutil.copy2(WEB_DATA / "catalogue.json", out / "data" / "catalogue.json")
    (out / ".nojekyll").write_text("", encoding="utf-8")  # serve files as they are on GitHub Pages

    files = [p for p in out.rglob("*") if p.is_file()]
    print(f"[site] {set_name}: {len(files)} files, {sum(p.stat().st_size for p in files) / 1e6:.1f} MB in {out}")
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    build(a[0] if a else None, Path(a[1]) if len(a) > 1 else None)
