"""The public single-set site (python -m atlante.site): built from the export, nothing recomputed."""
import json

import pytest

from atlante.paths import WEB_DATA
from atlante.site import build

pytestmark = pytest.mark.skipif(not (WEB_DATA / "meta.json").exists(), reason="web export not built")


def _j(p):
    return json.loads(p.read_text(encoding="utf-8"))


def test_site_holds_one_set_and_every_file_it_needs(tmp_path):
    out = build(None, tmp_path / "site")
    meta, full = _j(out / "data" / "meta.json"), _j(WEB_DATA / "meta.json")
    (name, st), = meta["sets"].items()
    assert name == full["default_set"] == meta["default_set"]
    assert "comparability" not in meta and set(meta.get("validation_sets", {})) <= {name}
    for model in st["models"]:
        # coordinates are the exported ones, byte for byte
        f = f"sets/{name}/points_{model}.json"
        assert (out / "data" / f).read_bytes() == (WEB_DATA / f).read_bytes()
        assert st["models"][model]["projections"] == []
    assert (out / "data" / "sets" / name / "neighbours_sections.json").exists()
    secs = _j(out / "data" / "sections.json")
    need = {meta["works"][secs[i]["w"]]["id"] for i in range(len(secs)) if secs[i]["w"] in set(st["works"])}
    assert {p.stem for p in (out / "data" / "sections").glob("*.json")} == need
    assert (out / "index.html").exists() and (out / ".nojekyll").exists()
