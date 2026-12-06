"""Udsagnsordenes former (nutid, datid og navneform) fra data/verbumsformer_<sprog>.tsv.

Listen bygges på forhånd af scripts/byg_verbumsformer.py med Hunspell og følger med
programmet.
"""

from __future__ import annotations

import functools
from dataclasses import dataclass
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"


def verbs_path(language: str) -> Path:
    return DATA / f"verbumsformer_{language}.tsv"


@dataclass(frozen=True)
class Verbs:
    present: dict[str, str]  # nutid -> navneform ("lærer" -> "lære")
    past: frozenset[str]  # datid ("lærte", "kom")
    infinitive: dict[str, str]  # navneform -> nutid ("spise" -> "spiser")
    also_other: frozenset[str]  # nutid, der også er et andet ord ("lærer": navneord)

    def is_finite(self, word: str) -> bool:
        return word in self.present or word in self.past


@functools.cache
def load(language: str) -> Verbs:
    present: dict[str, str] = {}
    past: set[str] = set()
    other: set[str] = set()
    for line in verbs_path(language).read_text(encoding="utf-8").splitlines():
        if not line or line.startswith("#"):
            continue
        kind, word, infinitive, also = line.split("\t")
        if kind == "nutid":
            present[word] = infinitive
            if also == "1":
                other.add(word)
        else:
            past.add(word)
    # Navneform -> nutid. Har en navneform flere nutidsformer, vælges den, der kun er udsagnsord
    infinitive: dict[str, str] = {}
    for word, inf in sorted(present.items(), key=lambda item: item[0] in other):
        infinitive.setdefault(inf, word)
    return Verbs(present, frozenset(past), infinitive, frozenset(other))
