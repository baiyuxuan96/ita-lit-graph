"""Phase 4 infrastructure: catalogue, crawl ordering, length correction split, frozen-set reproduction."""
import json

import numpy as np
import pandas as pd
import pytest

from atlante import acquire, corpus
from atlante.analysis import length_apply, length_fit, length_residualise
from atlante.paths import REDUCTIONS
from atlante.versioning import ARCHIVE

STATUSES = {"acquired", "partial", "metadata_only", "excluded_copyright", "excluded_source", "excluded_quality",
            "pending", "not_attempted"}


def test_italian_ordinals_and_roman_numerals_sort_numerically():
    titles = ["Notte decima/Favola prima", "Notte prima", "Notte seconda/Favola terza", "Notte decimaterza",
              "Notte undecima", "Parte II/Novella IX", "Parte II/Novella IV", "Parte II/Novella XL", "12", "2", "100"]
    order = sorted(titles, key=acquire.natural)
    assert order.index("Notte prima") < order.index("Notte decima/Favola prima") < order.index("Notte undecima") \
        < order.index("Notte decimaterza")
    assert order.index("Parte II/Novella IV") < order.index("Parte II/Novella IX") < order.index("Parte II/Novella XL")
    assert order.index("2") < order.index("12") < order.index("100")
    assert acquire._ordinal("vigesimoprimo") == 21 and acquire._ordinal("Novella") is None


def test_catalogue_is_consistent():
    ws = corpus.works()
    ids = [w["id"] for w in ws]
    assert len(ids) == len(set(ids))
    periods = {p["id"] for p in corpus.periods()["periods"]}
    for w in ws:
        assert w["status"] in STATUSES, w["id"]
        assert w["period"] in periods, w["id"]
        assert w["date"]["from"] <= w["date"]["to"], w["id"]
        if w["status"] in ("excluded_copyright", "excluded_source", "excluded_quality", "metadata_only"):
            assert w.get("status_note"), f"{w['id']}: an exclusion needs a reason"
    # every recipe belongs to a catalogue entry; medieval recipes come first
    rec = corpus.recipes()
    assert set(rec) <= set(ids)
    batches = [r["_batch"] for r in rec.values()]
    assert batches == sorted(batches, key=lambda b: b != "medieval") or batches[0] == "medieval"


def test_length_fit_apply_equals_residualise():
    rng = np.random.default_rng(2)
    n = rng.integers(50, 600, 300)
    E = rng.normal(size=(300, 8)) + np.log(n)[:, None]
    w = np.full(300, 1 / 300)
    beta, mean = length_fit(E, n, w)
    assert np.allclose(length_apply(E, n, beta, mean), length_residualise(E, n, w))


FROZEN = [("medieval-v1", 33), ("global-v2", 80), ("renaissance-v2", 47), ("global-v3", 124), ("baroque-enlightenment-v3", 44), ("global-v4", 163), ("romanticism-v4", 39), ("global-v5", 215), ("realism-decadentism-v5", 52), ("global-v6", 248), ("early-20th-v6", 33)]


@pytest.mark.parametrize("set_name,n_works", FROZEN)
def test_frozen_set_is_reproducible_from_its_archive(set_name, n_works):
    from atlante.reduce import cfg, fit_style, style_subset
    from atlante.versioning import archive_dir
    if not (archive_dir(set_name) / "features").exists():
        pytest.skip(f"{set_name} archive not present")
    c = cfg()
    ms = json.loads((REDUCTIONS / set_name / "model_set.json").read_text(encoding="utf-8"))
    assert ms["frozen"] and ms["n_works"] == n_works
    pf = pd.read_parquet(archive_dir(set_name) / "features" / "passage_features.parquet")
    pf = pf[pf.work_id.isin(ms["works"])]
    sub, blocks = style_subset(pf, "A")
    _, pca, Z = fit_style(sub, blocks, c["reduction"]["pca_components"], c["features"]["corr_drop_threshold"])
    pts = pd.read_parquet(REDUCTIONS / set_name / "A" / "points.parquet")
    ref = pts[pts.level == "passage"].set_index("id").loc[sub.passage_id, ["pc1", "pc2", "pc3"]].to_numpy()
    assert np.abs(pca.transform(Z)[:, :3] - ref).max() < 1e-6


def test_final_accent_folding_only_when_enabled():
    from atlante.features import style_text
    s = "Piú sí, perché né caffé: città, ómbra"
    assert style_text(s, {}) == s
    assert style_text(s, {"fold_final_accents": True}) == "Più sì, perchè nè caffè: città, ómbra"


def test_frozen_feature_definitions_do_not_fold_accents():
    from atlante.versioning import archive_dir
    for s in ["medieval-v1", "global-v2"]:
        p = archive_dir(s) / "features" / "feature_catalog.json"
        if p.exists():
            cfg = json.loads(p.read_text(encoding="utf-8")).get("feature_config") or {}
            assert not cfg.get("fold_final_accents")


def test_untranscribed_page_links_are_stripped():
    from atlante.extract import _strip_page_refs
    blocks = [{"type": "prose", "text": "fine del testo Pagina:Spaccio de la bestia 1863.djvu/83 Pagina:Spaccio de la bestia 1863.djvu/84"},
              {"type": "prose", "text": "Pagina:X.djvu/1"}]
    out, n = _strip_page_refs(blocks)
    assert n == 3 and out == [{"type": "prose", "text": "fine del testo"}]


@pytest.mark.skipif(not (ARCHIVE / "global-v2" / "embeddings").exists(), reason="global-v2 embeddings not archived")
def test_archived_embeddings_match_archived_segments():
    segs = pd.read_parquet(ARCHIVE / "global-v2" / "segments.parquet", columns=["segment_id"])
    E = np.load(ARCHIVE / "global-v2" / "embeddings" / "e5-large" / "normalised.npy", mmap_mode="r")
    ids = json.loads((ARCHIVE / "global-v2" / "embeddings" / "e5-large" / "normalised.ids.json").read_text(encoding="utf-8"))
    assert len(E) == len(segs) == len(ids) and [d["id"] for d in ids] == list(segs.segment_id)


def test_linked_crawl_follows_index_pages_in_order(monkeypatch):
    from bs4 import BeautifulSoup
    pages = {"R/Sonetti del 1831": '<a href="/wiki/B" title="B">B</a><a href="/wiki/R" title="R">R</a>',
             "R/Sonetti del 1830": '<a href="/wiki/A" title="A">A</a><a href="/wiki/B" title="B">B</a>'
                                   '<a href="/wiki/Autore:X" title="Autore:X">X</a>',
             "R/Sonetti italiani": '<a href="/wiki/C" title="C">C</a>'}
    monkeypatch.setattr(acquire.ws, "allpages", lambda prefix: list(pages))
    monkeypatch.setattr(acquire, "_soup", lambda t: BeautifulSoup(pages[t], "html.parser") if t in pages else None)
    nodes = acquire.crawl_linked("R", "Sonetti (dal|del|senza) .*", ["^Sonetti italiani"])
    assert [n["title"] for n in nodes if n["kind"] == "leaf"] == ["A", "B"]


def test_dialect_works_get_character_rules_only():
    from atlante.textutil import normalise
    assert normalise("Er fijjo d’huomo è cittá", dialect=True) == "Er fijjo d'huomo è città"
    assert normalise("Er fijjo d’huomo è cittá") == "Er fiiio d'uomo è città"


def test_dl_verse_reads_speeches_as_verse_lines():
    from atlante.extract import blocks_from_html
    html = ('<div class="mw-parser-output"><p>La scena.</p><dl><dt>Splendore.</dt><dd>Che vuoi tu, Vienda nostra?</dd>'
            '<dt>Favetta.</dt><dd>Vuoi la veste di lana?</dd><dd>o quella di seta</dd></dl></div>')
    plain, _ = blocks_from_html(html)
    assert all(b["type"] != "verse" for b in plain)
    bl, log = blocks_from_html(html, dl_verse=True)
    verse = [b["stanzas"][0] for b in bl if b["type"] == "verse"]
    assert verse == [["Che vuoi tu, Vienda nostra?"], ["Vuoi la veste di lana?", "o quella di seta"]]
    assert [b["text"] for b in bl if b["type"] == "heading"] == ["Splendore.", "Favetta."]
    assert log["dl_read_as_verse_lines"] == 3


def test_stop_headings_match_apparatus_not_titles():
    from atlante.extract import STOP_HEADINGS
    for h in ["Note", "ANNOTAZIONI", "Commento.", "Altri progetti", "Note al testo", "NOTE \n \n AI SEPOLCRI",
              "Varianti dell’autografo Palatino."]:
        assert STOP_HEADINGS.match(h), h
    for h in ["Note di Serafino Gubbio", "Notte di neve", "Commentario"]:
        assert not STOP_HEADINGS.match(h), h
