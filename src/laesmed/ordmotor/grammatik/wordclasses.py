"""Ordklasser: er et ord et navneord, et udsagnsord, et tillægsord …?

Fra data/ordklasser_<sprog>.tsv.gz, der bygges på forhånd af scripts/byg_ordklasser.py
ud fra Wiktionary (via kaikki.org, CC BY-SA 4.0). Et ord kan have flere klasser
("løber" er både navneord og udsagnsord). Ukendte ord har ingen klasser, og så retter
reglerne ikke.
"""

from __future__ import annotations

import functools
import gzip
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"

NOUN = "N"
VERB = "V"
ADJECTIVE = "A"
ADVERB = "D"
PREPOSITION = "P"
PRONOUN = "R"  # også kendeord og stedord (den, det, min …)
CONJUNCTION = "C"
NUMERAL = "T"
INTERJECTION = "I"
FUNCTION_WORDS = frozenset([PREPOSITION, PRONOUN, CONJUNCTION, NUMERAL, INTERJECTION])

# Wiktionarys ordklasser -> bogstaverne her
CLASSES_FROM_WIKTIONARY = {
    "noun": NOUN,
    "verb": VERB,
    "adj": ADJECTIVE,
    "adv": ADVERB,
    "prep": PREPOSITION,
    "pron": PRONOUN,
    "det": PRONOUN,
    "article": PRONOUN,
    "conj": CONJUNCTION,
    "num": NUMERAL,
    "intj": INTERJECTION,
}


def classes_path(language: str) -> Path:
    return DATA / f"ordklasser_{language}.tsv.gz"


@functools.cache
def load(language: str) -> dict[str, frozenset[str]]:
    path = classes_path(language)
    if not path.is_file():
        return {}
    result: dict[str, frozenset[str]] = {}
    with gzip.open(path, "rt", encoding="utf-8") as lines:
        for line in lines:
            if line.startswith("#"):
                continue
            word, _, letters = line.rstrip("\n").partition("\t")
            result[word] = frozenset(letters)
    return result


def classes(word: str, language: str = "da") -> frozenset[str]:
    """Ordets klasser (tom: ukendt ord)."""
    return load(language).get(word.lower(), frozenset())
