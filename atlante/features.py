"""Stage 4 — stylistic / linguistic features (Model A input) and interpretive probes.

All features in the coordinate-producing matrix are tier M (deterministic
measurements on the ORIGINAL text of the edition). Tier-A features (POS tags,
parsing) are deferred until a tagger has been evaluated on Old Italian.

Outputs
  data/features/passage_features.parquet   one row per pooled passage (blocks below)
  data/features/section_features.parquet   same features for sections >= min_section_words_for_style
  data/features/feature_catalog.json       every feature: block, tier, flags, description
  data/features/probes.parquet             tier-I lexicon densities (never used for coordinates)

Blocks
  lex     lexical richness and word length
  struct  punctuation-based structure (flag: depends on the modern editor's punctuation)
  rhet    simple repetition / apostrophe patterns
  mfw     relative frequencies of the most frequent words (z-scored later)
  chr     relative frequencies of the most frequent character 3-grams
  verse   prosody proxies, verse passages only (separate analysis; never imputed for prose)
"""
from __future__ import annotations

import json
import re
import unicodedata
from collections import Counter

import numpy as np
import pandas as pd
import yaml

from .paths import CONFIG, DATA, FEATURES
from .textutil import tokens

VOWELS = set("aeiouàèéìíòóùúäëïöü")


def cfg() -> dict:
    return yaml.safe_load((CONFIG / "pipeline.yaml").read_text(encoding="utf-8"))["features"]


# ---------------------------------------------------------------- lexical
def mattr(toks: list[str], w: int) -> float:
    if len(toks) < w:
        return len(set(toks)) / max(len(toks), 1)
    counts = Counter(toks[:w])
    total = len(counts)
    acc = total
    for i in range(w, len(toks)):
        out, inn = toks[i - w], toks[i]
        counts[out] -= 1
        if counts[out] == 0:
            del counts[out]
        counts[inn] += 1
        acc += len(counts)
    return acc / (len(toks) - w + 1) / w


def _letters(t: str) -> str:
    return t.replace("'", "")


def lex_features(toks: list[str], w: int) -> dict:
    lens = np.array([len(_letters(t)) for t in toks]) if toks else np.array([0])
    return {
        "lex_mattr": mattr(toks, w),
        "lex_wordlen_mean": float(lens.mean()),
        "lex_wordlen_sd": float(lens.std()),
        "lex_long_words": float((lens >= 8).mean()),
        "lex_short_words": float((lens <= 2).mean()),
    }


# ---------------------------------------------------------------- structure
def struct_features(text: str, toks: list[str]) -> dict:
    n = max(len(toks), 1)
    sents = [s for s in re.split(r"[.?!;:]+", text) if tokens(s)]
    slen = np.array([len(tokens(s)) for s in sents]) if sents else np.array([n])
    return {
        "struct_sent_len_mean": float(slen.mean()),
        "struct_sent_len_sd": float(slen.std()),
        "struct_comma_rate": text.count(",") / n,
        "struct_question_rate": text.count("?") / n,
        "struct_exclam_rate": text.count("!") / n,
    }


# ---------------------------------------------------------------- rhetoric
def rhet_features(text: str, toks: list[str]) -> dict:
    n = max(len(toks), 1)
    lines = [l for l in text.split("\n") if tokens(l)]
    firsts = [tokens(l)[0] for l in lines]
    anaph = sum(1 for a, b in zip(firsts, firsts[1:]) if a == b) / max(len(firsts) - 1, 1)
    voc = len(re.findall(r"(?:^|[\s,;:.!?])(?:o|oh|deh|ahi|oi|ohimè|oimè)\s", text.lower())) / n
    elided = sum(1 for t in toks if t.endswith("'") or t.startswith("'")) / n
    # local repetition: share of tokens of length >= 4 that already occurred in the previous 50 tokens
    rep = 0
    for i, t in enumerate(toks):
        if len(t) >= 4 and t in toks[max(0, i - 50):i]:
            rep += 1
    return {"rhet_anaphora": anaph, "rhet_vocative": voc, "rhet_elision": elided, "rhet_local_repetition": rep / n}


# ---------------------------------------------------------------- verse
def _syllables(word: str) -> int:
    """Orthographic syllable approximation: vowel groups, with i/u + vowel counted as one
    nucleus (diphthong) unless the editor marked a diaeresis."""
    w = unicodedata.normalize("NFC", word.lower())
    n, prev_v = 0, False
    for i, ch in enumerate(w):
        v = ch in VOWELS
        if v and not prev_v:
            n += 1
        elif v and prev_v and ch in "ïü":
            n += 1  # editorial diaeresis = hiatus
        prev_v = v
    return max(n, 1) if any(c in VOWELS for c in w) else 0


def line_syllables(line: str) -> int:
    """Metrical-syllable approximation: orthographic syllables, minus synalepha when a
    word ends in a vowel and the next begins with a vowel (or h + vowel); the final
    stressed-syllable position is approximated by treating every line as feminine
    (paroxytone) and correcting for final accented vowels (oxytone, +1)."""
    ws = tokens(line)
    if not ws:
        return 0
    total = sum(_syllables(w.strip("'")) for w in ws)
    for a, b in zip(ws, ws[1:]):
        a2, b2 = a.strip("'"), b.strip("'")
        if a.endswith("'") or b.startswith("'"):
            continue  # elision already in the spelling
        if a2 and b2 and a2[-1] in VOWELS and (b2[0] in VOWELS or (b2[0] == "h" and len(b2) > 1 and b2[1] in VOWELS)):
            total -= 1
    last = ws[-1].strip("'")
    if last and last[-1] in "àèéìòù":
        total += 1
    return total


def verse_features(text: str) -> dict:
    lines = [l for l in text.split("\n") if tokens(l)]
    if len(lines) < 4:
        return {}
    syl = np.array([line_syllables(l) for l in lines])
    keys = []
    for l in lines:
        t = tokens(l)
        w = unicodedata.normalize("NFD", t[-1].strip("'"))
        w = "".join(c for c in w if unicodedata.category(c) != "Mn")
        # rhyme key: from the penultimate vowel group to the end (approximate)
        m = re.search(r"[aeiou][^aeiou]*[aeiou]?[^aeiou]*$", w)
        keys.append(m.group(0) if m else w[-3:])
    rhymed = sum(1 for i, k in enumerate(keys) if k in keys[max(0, i - 6):i] + keys[i + 1:i + 7])
    return {
        "verse_words_per_line": float(np.mean([len(tokens(l)) for l in lines])),
        "verse_syll_mean": float(syl.mean()),
        "verse_syll_sd": float(syl.std()),
        "verse_share_10_12": float(((syl >= 10) & (syl <= 12)).mean()),
        "verse_share_6_9": float(((syl >= 6) & (syl <= 9)).mean()),
        "verse_rhyme_density": rhymed / len(lines),
    }


# ---------------------------------------------------------------- editorial accents
# Modern editions differ in how they mark final stressed vowels (più / piú, sì / sí,
# perché / perchè, né / nè): Laterza "Scrittori d'Italia" volumes use acutes, others
# graves, others the modern é/è opposition. In early printed texts these marks are the
# editor's, not the author's. With features.fold_final_accents (feature version 2) the
# style features read every accented word-final vowel as the grave form. Frozen sets
# were computed without folding and keep that definition (see feature_catalog.json).
_FINAL_ACCENT = re.compile(r"[áéíóúÁÉÍÓÚ](?![^\W\d_])")
_GRAVE = str.maketrans("áéíóúÁÉÍÓÚ", "àèìòùÀÈÌÒÙ")


def style_text(text: str, c: dict) -> str:
    """The text the stylistic features are computed on: original spelling, optionally with
    editorial final-vowel accents folded to one form."""
    if not c.get("fold_final_accents"):
        return text
    return _FINAL_ACCENT.sub(lambda m: m.group(0).translate(_GRAVE), unicodedata.normalize("NFC", text))


# ---------------------------------------------------------------- frequencies
def char_ngrams(text: str, k: int) -> Counter:
    t = re.sub(r"\s+", " ", re.sub(r"[^\w' ]", " ", text.lower().replace("’", "'")))
    return Counter(t[i:i + k] for i in range(len(t) - k + 1))


# ---------------------------------------------------------------- probes (tier I)
def probe_scores(norm_text: str, lexicons: dict) -> dict:
    toks = tokens(norm_text)
    n = max(len(toks), 1)
    out = {}
    for name, spec in lexicons.items():
        # stems of <= 3 letters match exactly (re, cor, dio), longer ones as prefixes
        exact = {s for s in spec["stems"] if len(s) <= 3}
        stems = tuple(s for s in spec["stems"] if len(s) > 3)
        out[f"probe_{name}"] = sum(1 for t in toks if (w := t.strip("'")) in exact or w.startswith(stems)) / n * 1000
    return out


def compute_table(df: pd.DataFrame, id_col: str, c: dict, mfw: list[str], grams: list[str], lexicons: dict) -> pd.DataFrame:
    rows = []
    for r in df.itertuples(index=False):
        text = style_text(r.text_orig, c)
        toks = tokens(text)
        n = max(len(toks), 1)
        row = {id_col: getattr(r, id_col), "work_id": r.work_id, "n_tokens": len(toks), "form": r.form}
        row.update(lex_features(toks, c["mattr_window"]))
        row.update(struct_features(text, toks))
        row.update(rhet_features(text, toks))
        if r.form == "verse":
            row.update(verse_features(text))
        cnt = Counter(toks)
        row.update({f"mfw_{w}": cnt[w] / n for w in mfw})
        cg = char_ngrams(text, c["char_ngram_k"])
        tot = max(sum(cg.values()), 1)
        row.update({f"chr_{g}": cg[g] / tot for g in grams})
        row.update(probe_scores(r.text_norm, lexicons))
        rows.append(row)
    return pd.DataFrame(rows)


def catalog(columns: list[str]) -> dict:
    desc = {
        "lex_mattr": "Moving-average type/token ratio (window in config).",
        "lex_wordlen_mean": "Mean word length in letters.", "lex_wordlen_sd": "SD of word length.",
        "lex_long_words": "Share of words with >= 8 letters.", "lex_short_words": "Share of words with <= 2 letters.",
        "struct_sent_len_mean": "Mean words per sentence (sentence = text between . ? ! ; :).",
        "struct_sent_len_sd": "SD of sentence length.", "struct_comma_rate": "Commas per word.",
        "struct_question_rate": "Question marks per word.", "struct_exclam_rate": "Exclamation marks per word.",
        "rhet_anaphora": "Share of consecutive lines (verse) / paragraphs-lines starting with the same word.",
        "rhet_vocative": "Interjections/vocative particles (o, deh, ahi, oimè...) per word.",
        "rhet_elision": "Share of tokens with elision/proclisis apostrophe.",
        "rhet_local_repetition": "Share of words (>=4 letters) repeated within the previous 50 words.",
        "verse_words_per_line": "Mean words per line.", "verse_syll_mean": "Mean approximate metrical syllables per line.",
        "verse_syll_sd": "SD of approximate syllables per line.",
        "verse_share_10_12": "Share of lines with 10-12 approximate syllables (hendecasyllable range).",
        "verse_share_6_9": "Share of lines with 6-9 approximate syllables (settenario/ottonario range).",
        "verse_rhyme_density": "Share of lines whose approximate rhyme ending recurs within 6 lines.",
    }
    out = {}
    for col in columns:
        block = col.split("_")[0]
        if block not in {"lex", "struct", "rhet", "verse", "mfw", "chr", "probe"}:
            continue
        flags = []
        if block == "struct":
            flags.append("punctuation-dependent (editorial)")
        if block in {"chr", "rhet"} and col in ("rhet_elision",) or block == "chr":
            flags.append("orthography/edition-sensitive")
        out[col] = {
            "block": block,
            "tier": "I" if block == "probe" else "M",
            "flags": flags,
            "description": desc.get(col) or (f"Relative frequency of the word '{col[4:]}'" if block == "mfw" else
                                              f"Relative frequency of the character 3-gram '{col[4:]}'" if block == "chr" else
                                              f"Lexicon density per 1000 words: {col[6:]}" if block == "probe" else ""),
        }
    return out


def run(only=None) -> None:
    c = cfg()
    passages = pd.read_parquet(DATA / "passages.parquet")
    segs = pd.read_parquet(DATA / "segments.parquet")
    lexicons = yaml.safe_load((CONFIG / "probe_lexicons.yaml").read_text(encoding="utf-8"))["lexicons"]

    # vocabulary chosen with equal weight per work: average of per-work relative frequencies
    per_work_tok, per_work_chr = {}, {}
    for wid, g in passages.groupby("work_id"):
        t = Counter()
        ch = Counter()
        for txt in g.text_orig:
            txt = style_text(txt, c)
            t.update(tokens(txt))
            ch.update(char_ngrams(txt, c["char_ngram_k"]))
        per_work_tok[wid] = {k: v / sum(t.values()) for k, v in t.items()}
        per_work_chr[wid] = {k: v / sum(ch.values()) for k, v in ch.items()}

    def top(per_work, n):
        agg = Counter()
        for d in per_work.values():
            for k, v in d.items():
                agg[k] += v
        # require presence in at least a third of the works so the list is not dominated by one author
        present = Counter(k for d in per_work.values() for k in d)
        thr = max(2, len(per_work) // 3)
        return [k for k, _ in agg.most_common() if present[k] >= thr][:n]

    mfw = top(per_work_tok, c["mfw_n"])
    grams = [g for g in top(per_work_chr, c["char_ngram_n"] + 50) if g.strip()][:c["char_ngram_n"]]

    FEATURES.mkdir(parents=True, exist_ok=True)
    pf = compute_table(passages, "passage_id", c, mfw, grams, lexicons)
    pf.to_parquet(FEATURES / "passage_features.parquet", index=False)

    # section-level stylistic features: sections long enough to measure on their own
    sec = (segs.groupby(["section_id", "work_id"], sort=False)
           .agg(text_orig=("text_orig", "\n".join), text_norm=("text_norm", "\n".join), n_words=("n_words", "sum"),
                form=("form", lambda s: s.iloc[0] if s.nunique() == 1 else "mixed"))
           .reset_index())
    sec = sec[sec.n_words >= c["min_section_words_for_style"]]
    sf = compute_table(sec, "section_id", c, mfw, grams, lexicons)
    sf.to_parquet(FEATURES / "section_features.parquet", index=False)

    # probes on every segment (used to interpret semantic axes too)
    probes = compute_table(segs.assign(form=segs.form), "segment_id", {**c, "mattr_window": c["mattr_window"]}, [], [], lexicons)
    probes = probes[["segment_id", "work_id"] + [k for k in probes.columns if k.startswith("probe_")]]
    probes.to_parquet(FEATURES / "probes.parquet", index=False)

    (FEATURES / "feature_catalog.json").write_text(json.dumps({"mfw": mfw, "char_ngrams": grams,
                                                               "feature_config": {"fold_final_accents": bool(c.get("fold_final_accents"))},
                                                               "features": catalog(list(pf.columns))},
                                                              ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"passage features {pf.shape}, section features {sf.shape}, probes {probes.shape}")
