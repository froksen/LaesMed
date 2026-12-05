"""Ordforslag på hvert sprog: ordliste, lydregler og kendte stavemåder.

Et nyt sprog får sin egen post her, en lydnøgle i phonetic.py, en ordliste
(data/ordliste_<kode>.json, bygges af scripts/byg_ordliste.py) og gerne en liste over
kendte stavemåder efter lyden (data/udtale_<kode>.tsv) og en samling stavefejl til
testen (tests/ordmotor/fejlkorpus_<kode>.tsv).
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from laesmed.ordmotor.phonetic import danish_key, english_key

DATA = Path(__file__).with_name("data")


@dataclass(frozen=True)
class WordLanguage:
    code: str  # samme kode som i laesmed.languages, fx "da"
    wordfreq: str  # sproget i wordfreq
    hunspell: str  # ordbogen til Hunspell, fx "da_DK"
    word: re.Pattern[str]  # hvad der regnes for et ord i ordlisten
    short_words: tuple[str, ...]  # ord på ét bogstav, der skal med
    key: Callable[[str], str]  # lydnøglen
    # Første lyde, der let forveksles (b/p, d/t …). Nøglerne er lydnøglens bogstaver.
    related_first_sounds: dict[str, str]
    spellings: Path  # kendte stavemåder efter lyden
    next_words: Path | None  # modellen over næste ord (None: ingen endnu)
    # Ord, der er meget hyppigere på dette sprog, sorteres fra (engelske ord på dansk
    # fra sociale medier). None: intet filter.
    foreign: str | None = None

    @property
    def learned_file(self) -> str:
        """Filen med elevens egne ord i LæsMeds datamappe."""
        return "egne_ord.json" if self.code == "da" else f"egne_ord_{self.code}.json"

    @property
    def lexicon_file(self) -> str:
        """Ordlisten: følger med i data/, og bygges hos eleven, hvis den mangler."""
        return "ordliste.json" if self.code == "da" else f"ordliste_{self.code}.json"


DANISH = WordLanguage(
    code="da",
    wordfreq="da",
    hunspell="da_DK",
    word=re.compile(r"[a-zæøåéü]+(?:-[a-zæøåéü]+)?"),
    short_words=("i", "å", "ø"),
    key=danish_key,
    related_first_sounds={
        "b": "p",
        "p": "b",
        "d": "t",
        "t": "d",
        "g": "k",
        "k": "g",
        "i": "e",
        "e": "i",
        "y": "ø",
        "ø": "y",
        "u": "o",
        "o": "u",
    },
    spellings=DATA / "udtale.tsv",
    next_words=DATA / "naeste_ord.json.gz",
    foreign="en",
)

ENGLISH = WordLanguage(
    code="en",
    wordfreq="en",
    hunspell="en_GB",
    word=re.compile(r"[a-z]+(?:-[a-z]+)?"),
    short_words=("a", "i"),
    key=english_key,
    # Vokaler er allerede ens i den engelske nøgle (kun skelettet af medlyde)
    related_first_sounds={"b": "p", "p": "b", "d": "t", "t": "d", "g": "k", "k": "g"},
    spellings=DATA / "udtale_en.tsv",
    next_words=None,
)

WORD_LANGUAGES: dict[str, WordLanguage] = {w.code: w for w in (DANISH, ENGLISH)}


def word_language(code: str) -> WordLanguage:
    """Ordforslag på sproget. Ukendte koder giver dansk."""
    return WORD_LANGUAGES.get(code, DANISH)
