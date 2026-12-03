from collections import Counter

from atlante.analysis import WeightedPCA, work_weights
from atlante.extract import blocks_from_html
from atlante.features import line_syllables, mattr
from atlante.textutil import normalise, tokens

import numpy as np


def test_tokens_keep_elision_apostrophes():
    assert tokens("Sí travïato è 'l folle mi’ desio, l’amor") == ["sí", "travïato", "è", "'l", "folle", "mi'", "desio", "l'", "amor"]


def test_normalisation_is_orthographic_only():
    log = Counter()
    out = normalise("Et chosa ke huomo hora fa gratia della natione", False, log)
    assert out == "E cosa che uomo ora fa grazia della nazione"
    assert log["initial-h"] == 2
    # morphology and lexicon untouched
    assert normalise("lo core dissemi feruto", False) == "lo core dissemi feruto"
    # modern forms of avere keep their h
    assert normalise("ho hai ha hanno", False) == "ho hai ha hanno"


def test_uv_rules_only_when_enabled():
    assert normalise("uoi uenuto auere uomo", True) == "voi venuto avere uomo"
    assert normalise("uoi uenuto auere uomo", False) == "uoi uenuto auere uomo"


def test_hendecasyllables_are_counted_near_eleven():
    lines = ["Nel mezzo del cammin di nostra vita", "Voi ch'ascoltate in rime sparse il suono",
             "Tanto gentile e tanto onesta pare", "Amor, ch'a nullo amato amar perdona,"]
    assert all(line_syllables(l) == 11 for l in lines)


def test_mattr_bounds():
    assert mattr(["a"] * 200, 100) == 0.01
    assert mattr([str(i) for i in range(200)], 100) == 1.0


def test_extraction_drops_apparatus_and_keeps_verse_lines():
    html = """<div class="mw-parser-output"><div id="box_esterno"><div id="box_intestazione">HEADER</div>
    <div class="poem"><p>Nel mezzo del cammin di nostra vita<br />
    mi ritrovai per una selva oscura,<br />
    ché la diritta via era smarrita. <span class="numeroriga">3</span><br />
    <br />
    Ahi quanto a dir<sup class="reference">[1]</sup> qual era è cosa dura<br /></p></div>
    <span class="numeropagina ws-noexport">[p. 2]</span><p>Prosa finale.</p>
    <div class="mw-heading mw-heading2">Note</div><p>nota editoriale</p></div></div>"""
    blocks, log = blocks_from_html(html)
    verse = [b for b in blocks if b["type"] == "verse"][0]
    assert verse["stanzas"][0] == ["Nel mezzo del cammin di nostra vita", "mi ritrovai per una selva oscura,",
                                   "ché la diritta via era smarrita."]
    assert verse["stanzas"][1] == ["Ahi quanto a dir qual era è cosa dura"]
    texts = " ".join(b.get("text", "") for b in blocks)
    assert "HEADER" not in texts and "nota editoriale" not in texts and "[p. 2]" not in texts
    assert "Prosa finale." in texts


def test_weighted_pca_gives_each_work_equal_weight():
    w = work_weights(np.array(["a"] * 90 + ["b"] * 10))
    assert np.isclose(w[:90].sum(), 0.5) and np.isclose(w[90:].sum(), 0.5)
    rng = np.random.default_rng(0)
    X = np.vstack([rng.normal(0, 1, (90, 3)), rng.normal(5, 1, (10, 3))])
    p = WeightedPCA(2).fit(X, w)
    # weighted mean lies halfway between the two groups, not near the big one
    assert np.allclose(p.mean_, X[:90].mean(0) / 2 + X[90:].mean(0) / 2)


def test_length_residualise_removes_length_signal():
    from scipy.stats import spearmanr
    from atlante.analysis import length_residualise
    rng = np.random.default_rng(1)
    n = rng.integers(50, 600, 500)
    E = rng.normal(size=(500, 16))
    E[:, 0] += 2.0 * np.log(n)        # a length artefact on dimension 0
    R = length_residualise(E, n, np.full(500, 1 / 500))
    assert abs(spearmanr(E[:, 0], n).correlation) > 0.5
    assert abs(spearmanr(R[:, 0], n).correlation) < 0.15
    assert np.allclose(np.linalg.norm(R, axis=1), 1, atol=1e-5)
