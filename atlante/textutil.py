"""Tokenisation and orthographic normalisation shared by all stages."""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from functools import lru_cache

import yaml

from .paths import CONFIG

# A word is a run of letters, optionally with one leading apostrophe (proclitic
# 'l, 'n) or one trailing apostrophe (elision: l', ch', i').
WORD_RX = re.compile(r"'?[^\W\d_]+'?")
APOS_RX = re.compile(r"[’‘`]")


def tokens(text: str) -> list[str]:
    """Lower-cased word tokens. Apostrophes are unified to ASCII first."""
    return WORD_RX.findall(APOS_RX.sub("'", text).lower())


@lru_cache(maxsize=1)
def _rules() -> list[dict]:
    cfg = yaml.safe_load((CONFIG / "normalisation.yaml").read_text(encoding="utf-8"))
    out = []
    for r in cfg["rules"]:
        r = dict(r)
        r["rx"] = re.compile(r["pattern"], re.I)
        out.append(r)
    return out


def rules_version() -> int:
    return yaml.safe_load((CONFIG / "normalisation.yaml").read_text(encoding="utf-8"))["version"]


def _strip_diaeresis(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if c != "̈")


def _apply_word(word: str, rules: list[dict], uv: bool, log: Counter) -> str:
    cap = word[:1].isupper()
    w = word.lower()
    for r in rules:
        if r.get("scope") == "char" or (r.get("when") == "uv" and not uv):
            continue
        new = r["rx"].sub(r["repl"], w)
        if new != w:
            log[r["id"]] += 1
            w = new
    if cap and w:
        w = w[0].upper() + w[1:]
    return w


def normalise(text: str, uv: bool = False, log: Counter | None = None, dialect: bool = False) -> str:
    """Apply the documented spelling rules to a string; returns the new string. For dialect
    works only the character-level rules apply (see config/normalisation.yaml, version 2)."""
    log = log if log is not None else Counter()
    rules = _rules()
    for r in rules:
        if r.get("scope") == "char":
            if r["id"] == "diaeresis":
                n = len(r["rx"].findall(text))
                if n:
                    text = unicodedata.normalize("NFC", _strip_diaeresis(text))
                    log[r["id"]] += n
                continue
            n = len(r["rx"].findall(text))
            if n:
                text = r["rx"].sub(r["repl"], text)
                log[r["id"]] += n
    if dialect:
        return text
    word_rules = [r for r in rules if r.get("scope") != "char"]
    return re.sub(r"[^\W\d_]+|&", lambda m: _apply_word(m.group(0), word_rules, uv, log), text)
