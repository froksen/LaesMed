"""Ordforslag: fuldfør ord og ret stavefejl – også fonetiske.

Veje til kandidater, som derefter rangeres samlet:
1. Begyndelsen passer:   "sko"    → skole, skoen, sko …
2. Lyden passer:         "sgole"  → skole,  "vordan" → hvordan
3. Stavningen er tæt på: "fotbol" → fodbold
4. Beslægtet første lyd: "dak"    → tak,    "ekke"   → ikke
5. Kendt stavemåde:      "osse"   → også,   "dæ"     → der   (data/udtale.tsv)
"""

from __future__ import annotations

import bisect
import math
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from rapidfuzz.distance import Levenshtein

from laesmed.ordmotor.languages import DANISH, WordLanguage
from laesmed.ordmotor.lexicon import Entry
from laesmed.ordmotor.next_word import NextWords, load_model

MAX_SCAN = 4000  # højst så mange ord gennemgås pr. vej (holder det hurtigt)
SAME_SOUND_BONUS = 1.0  # hele ordet lyder som det skrevne (ikke kun begyndelsen)
# Første lyde, der let forveksles, står i ordmotor/languages.py: på dansk b/p, d/t og g/k
# (dak = tak, bige = pige) og vokaler, der ligger tæt (ekke = ikke, søtten = sytten).
RELATED_FIRST_PENALTY = 0.8  # et ord med en anden første lyd er et dårligere bud
# Hyppige ord, der staves helt anderledes, end de lyder (osse = også, dæ = der)
SPELLINGS = DANISH.spellings
# Samme bonus som et ord, der begynder med det skrevne: skriver man et rigtigt ord, der
# også er en kendt stavemåde (fx "te"), står det hyppigste af de to først. Begge foreslås.
SPELLING_BONUS = 2.0
SPELLING_PREFIX_BONUS = 1.0  # det skrevne er begyndelsen af en kendt stavemåde ("oss")
# Det skrevne er præcis en kendt stavemåde og ikke selv et ord: "tho" → though, "eny" → any.
# Ellers vinder hyppige ord, der begynder ens (the, they), på korte ord.
EXACT_SPELLING_BONUS = 2.0
# Vægt på modellens tal for næste ord (log10 af, hvor meget hyppigere ordet er efter det
# forrige ord). Afprøvet på tekst, modellen ikke har set: scripts/proev_naeste_ord.py
# December 2026, 4.000 ordpar, rigtigt første forslag efter 1 / 2 bogstaver:
# uden 18 % / 35 %, vægt 1,0: 28 % / 45 %, vægt 1,5: 31 % / 47 %, vægt 2,0: samme som 1,5.
NEXT_WORD_WEIGHT = 1.5


def load_spellings(path: Path = SPELLINGS) -> dict[str, list[str]]:
    """Ord -> stavemåder efter lyden (tom ordbog, hvis filen mangler)."""
    spellings: dict[str, list[str]] = {}
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return spellings
    for line in text.splitlines():
        if not line.strip() or line.startswith("#") or "\t" not in line:
            continue
        word, variants = line.split("\t", 1)
        spellings[word.strip().lower()] = [v.strip().lower() for v in variants.split(",")]
    return spellings


@dataclass(frozen=True)
class Suggestion:
    word: str
    score: float
    exact_prefix: bool  # True hvis det, eleven har skrevet, er begyndelsen af ordet


class Predictor:
    def __init__(
        self,
        entries: Iterable[Entry],
        learned: dict[str, int] | None = None,
        spellings: dict[str, list[str]] | None = None,
        next_words: NextWords | None = None,
        language: WordLanguage = DANISH,
    ) -> None:
        """:param spellings: ord -> stavemåder efter lyden (standard: sprogets, fx
            data/udtale.tsv).
        :param next_words: ord -> {næste ord: bonus} (standard: sprogets, fx
            data/naeste_ord.json.gz).
        :param language: sproget: lydnøgle, beslægtede første lyde og standardfilerne.
        """
        self._key = language.key
        self._related = language.related_first_sounds
        self._spellings = load_spellings(language.spellings) if spellings is None else spellings
        if next_words is None:
            next_words = load_model(language.next_words) if language.next_words else {}
        self._next_words = next_words
        self._learned: dict[str, int] = dict(learned or {})
        self._learned_low: dict[str, int] = {}
        for word, count in self._learned.items():
            self._learned_low[word.lower()] = self._learned_low.get(word.lower(), 0) + count
        self._zipf: dict[str, float] = {}
        self._display: dict[str, str] = {}
        for e in entries:
            low = e.word.lower()
            if low not in self._zipf or e.zipf > self._zipf[low]:
                self._zipf[low] = e.zipf
                self._display[low] = e.word
        for word in self._learned:
            self._add_word(word)
        self._rebuild_indexes()

    # -- offentlig API -------------------------------------------------
    def suggest(self, typed: str, n: int = 5, previous: str = "") -> list[Suggestion]:
        """:param previous: ordet før i sætningen ("" i starten af en sætning)."""
        typed_low = typed.lower()
        if not typed_low.isalpha() and "-" not in typed_low:
            return []
        scores: dict[str, tuple[float, bool]] = {}
        followers = self._next_words.get(previous.lower(), {}) if previous else {}

        def consider(low: str, bonus: float, exact: bool) -> None:
            score = self._base(low) + bonus
            old = scores.get(low)
            if old is None or score > old[0]:
                scores[low] = (score, exact or (old[1] if old else False))

        # 1) begyndelsen passer (korte begyndelser: de hyppigste ord)
        if len(typed_low) <= 2:
            starts = [w for w in self._by_prefix2.get(typed_low[:2], ()) if w.startswith(typed_low)]
        else:
            starts = self._prefix_range(self._sorted, typed_low)
        for low in starts:
            consider(low, 2.0, True)
        # Ord, der ofte kommer efter det forrige ord, også hvis de er for sjældne til at
        # komme med ovenfor ("i g" → går)
        for low in followers:
            if low.startswith(typed_low) and low in self._zipf:
                consider(low, 2.0, True)

        if len(typed_low) >= 2:
            # 2) lyden passer
            key = self._key(typed_low)
            if key:
                for low in self._key_prefix_range(key):
                    sim = Levenshtein.normalized_similarity(typed_low, low[: len(typed_low) + 1])
                    consider(low, 0.8 + sim, False)

        if len(typed_low) >= 3:
            # 3) stavningen er tæt på (samme første lyd)
            typed_key = self._key(typed_low)
            first = typed_key[:1] or typed_low[:1]
            for low in self._by_first_sound.get(first, ()):
                whole = Levenshtein.normalized_similarity(typed_low, low)
                start = Levenshtein.normalized_similarity(typed_low, low[: len(typed_low)])
                sound = Levenshtein.normalized_similarity(typed_key, self._key_of[low])
                sim = max(whole, start * 0.95, sound * 0.95)
                if sim >= 0.7:
                    consider(low, 3.0 * sim - 1.5, False)
            # 4) samme lyd, men en beslægtet første lyd: dak → tak, ekke → ikke
            related = self._related.get(first)
            if related and typed_low not in self._zipf:
                alt_key = related + typed_key[1:]
                for low in self._by_first_sound.get(related, ()):
                    sound = Levenshtein.normalized_similarity(alt_key, self._key_of[low])
                    start = Levenshtein.normalized_similarity(
                        alt_key, self._key_of[low][: len(alt_key)]
                    )
                    sim = max(sound, start * 0.95)
                    if sim >= 0.75:
                        consider(low, 3.0 * sim - 1.5 - RELATED_FIRST_PENALTY, False)

        if len(typed_low) >= 2:
            # 5) en kendt stavemåde efter lyden: osse → også, dæ → der, majet → meget
            key = self._key(typed_low)
            for spelling_key, words in self._spelling_prefix_range(key):
                bonus = SPELLING_BONUS if spelling_key == key else SPELLING_PREFIX_BONUS
                for low in words:
                    consider(low, bonus, False)
            if typed_low not in self._zipf:
                for low in self._exact_spellings.get(typed_low, ()):
                    consider(low, SPELLING_BONUS + EXACT_SPELLING_BONUS, False)

        # Lyder et ord helt som det skrevne, er det et godt bud, også selvom hyppigere ord
        # begynder ens: hau → hav, haun → havn. Kun når det skrevne ikke selv er et ord,
        # så et rigtigt stavet ord (fx "da") bliver ved med at stå først.
        if len(typed_low) >= 2 and typed_low not in self._zipf:
            key = self._key(typed_low)
            for low, (score, exact) in scores.items():
                if self._key_of.get(low) == key:
                    scores[low] = (score + SAME_SOUND_BONUS, exact)

        # Ord, der ofte kommer efter det forrige ord: efter "jeg" er "har" et godt bud
        if followers:
            for low, (score, exact) in scores.items():
                bonus = followers.get(low)
                if bonus:
                    scores[low] = (score + NEXT_WORD_WEIGHT * bonus, exact)

        ranked = sorted(scores.items(), key=lambda kv: kv[1][0], reverse=True)
        return [
            Suggestion(self._cased(low, typed), score, exact) for low, (score, exact) in ranked[:n]
        ]

    def learn(self, word: str) -> None:
        """Husk et ord, eleven har brugt – det bliver foreslået oftere."""
        low = word.lower()
        if not low or not (low.replace("-", "").isalpha()):
            return
        self._learned[word] = self._learned.get(word, 0) + 1
        self._learned_low[low] = self._learned_low.get(low, 0) + 1
        if low not in self._zipf and self._learned[word] >= 2:
            # Nyt ord (fx et navn), brugt mindst to gange → med i ordlisten
            self._add_word(word)
            self._rebuild_indexes()

    @property
    def learned(self) -> dict[str, int]:
        return dict(self._learned)

    def knows(self, word: str) -> bool:
        return word.lower() in self._zipf

    # -- intern ---------------------------------------------------------
    def _add_word(self, word: str) -> None:
        low = word.lower()
        if low not in self._zipf:
            self._zipf[low] = 2.0
            self._display[low] = word

    def _rebuild_indexes(self) -> None:
        self._sorted = sorted(self._zipf)
        self._key_of = {w: self._key(w) for w in self._zipf}
        keyed = sorted((k, w) for w, k in self._key_of.items())
        self._keys = [k for k, _ in keyed]
        self._key_words = [w for _, w in keyed]
        by_first: dict[str, list[str]] = {}
        for word in sorted(self._zipf, key=self._zipf.get, reverse=True):
            first = self._key_of[word][:1] or word[:1]
            by_first.setdefault(first, []).append(word)
        self._by_first_sound = {k: v[:MAX_SCAN] for k, v in by_first.items()}
        by_prefix: dict[str, list[str]] = {}
        for word in sorted(self._zipf, key=self._zipf.get, reverse=True):
            for i in (1, 2):
                if len(word) >= i:
                    lst = by_prefix.setdefault(word[:i], [])
                    if len(lst) < 200:
                        lst.append(word)
        self._by_prefix2 = by_prefix
        by_spelling: dict[str, set[str]] = {}
        exact: dict[str, set[str]] = {}
        for word, variants in self._spellings.items():
            if word not in self._zipf:  # kun ord, der står i ordlisten
                continue
            for variant in variants:
                exact.setdefault(variant, set()).add(word)
                key = self._key(variant)
                if key and key != self._key_of[word]:  # lyder ens: klares allerede af vej 2
                    by_spelling.setdefault(key, set()).add(word)
        self._spelling_keys = sorted(by_spelling)
        self._spelling_words = by_spelling
        self._exact_spellings = exact

    def _base(self, low: str) -> float:
        return self._zipf.get(low, 2.0) + 1.5 * math.log1p(self._learned_low.get(low, 0))

    @staticmethod
    def _prefix_range(sorted_words: list[str], prefix: str) -> list[str]:
        lo = bisect.bisect_left(sorted_words, prefix)
        hi = bisect.bisect_left(sorted_words, prefix + "￿")
        return sorted_words[lo : min(hi, lo + MAX_SCAN)]

    def _spelling_prefix_range(self, key: str) -> list[tuple[str, set[str]]]:
        """Kendte stavemåder, hvis lydnøgle begynder med key."""
        lo = bisect.bisect_left(self._spelling_keys, key)
        hi = bisect.bisect_left(self._spelling_keys, key + "￿")
        return [(k, self._spelling_words[k]) for k in self._spelling_keys[lo:hi]]

    def _key_prefix_range(self, key: str) -> list[str]:
        lo = bisect.bisect_left(self._keys, key)
        hi = bisect.bisect_left(self._keys, key + "￿")
        return self._key_words[lo : min(hi, lo + MAX_SCAN)]

    def _cased(self, low: str, typed: str) -> str:
        word = self._display.get(low, low)
        if typed[:1].isupper():
            return word[:1].upper() + word[1:]
        return word
