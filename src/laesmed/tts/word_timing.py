"""Hvornår hvert ord bliver sagt: til at fremhæve ordet, mens der læses op.

Piper kan fortælle, hvor mange lydprøver hvert fonem varer (alignments). Fonemerne
samles ved mellemrum til de ord, stemmen siger. Men stemmen siger ikke altid lige
så mange ord, som der står i teksten: "123" bliver til "et hundrede treogtyve", og
"2,5" til "to komma fem". Derfor tælles det for hvert ord i teksten, hvor mange ord
stemmen gør det til (`count_spoken`), og de to rækker lægges ved siden af hinanden.

Passer antallet ikke, gives kun sætningen (uden ord), så eleven stadig kan følge med.
Modulet bruger ikke Piper selv, så det kan testes uden stemmen.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass

_TOKEN = re.compile(r"\S+")


@dataclass(frozen=True)
class WordTiming:
    """Et ord i teksten og hvornår det siges i sætningens lyd."""

    start: int  # tegn i teksten (Python-indeks)
    end: int
    first_sample: int  # lydprøver fra sætningens begyndelse
    last_sample: int


def is_spoken_word(phonemes: str) -> bool:
    """Et ord fra stemmen, ikke kun tegnsætning eller start/slut-mærker (^ og $)."""
    return any(ch.isalpha() for ch in phonemes)


def count_phoneme_words(sentences: Iterable[Sequence[str]]) -> int:
    """Antal ord i fonemerne fra Pipers phonemize (en liste pr. sætning)."""
    return sum(
        1 for sentence in sentences for word in "".join(sentence).split(" ") if is_spoken_word(word)
    )


def spoken_words(alignments: Iterable[tuple[str, int]]) -> list[tuple[int, int]]:
    """Del (fonem, antal lydprøver) op i ord. Giver (første, sidste lydprøve) pr. ord.

    Kun ordets egne lyde tæller: start/slut-mærker (^ og $) og tegnsætning (pausen
    efter et punktum) hører ikke med.
    """
    words: list[tuple[int, int]] = []
    first: int | None = None
    last = pos = 0
    for phoneme, samples in alignments:
        if phoneme == " ":
            if first is not None:
                words.append((first, last))
            first = None
        elif is_spoken_word(phoneme):
            if first is None:
                first = pos
            last = pos + samples
        pos += samples
    if first is not None:
        words.append((first, last))
    return words


class WordMapper:
    """Lægger stemmens ord, sætning for sætning, ved siden af ordene i teksten."""

    def __init__(self, text: str, count_spoken: Callable[[str], int]) -> None:
        self._tokens = [(m.start(), m.end()) for m in _TOKEN.finditer(text)]
        self._counts = [count_spoken(text[s:e]) for s, e in self._tokens]
        self._next = 0  # næste ord i teksten
        self._carry = 0  # stemmeord fra et tekstord, der hørte til den forrige sætning

    def next_sentence(
        self, words: Sequence[tuple[int, int]] | None, spoken_count: int | None = None
    ) -> tuple[tuple[int, int] | None, list[WordTiming]]:
        """Næste sætning fra stemmen: (sætningens tegn i teksten, ordene med tider).

        `words` er stemmens ord med lydprøver. Uden dem (ingen alignments) gives
        `spoken_count`, så sætningen alligevel kan findes.
        """
        wanted = len(words) if words is not None else (spoken_count or 0)
        if wanted <= 0 or self._next >= len(self._tokens):
            return None, []
        first = self._next
        # Sætningen kan begynde med resten af et tekstord fra den forrige (fx et tal,
        # der blev delt). De stemmeord springes over
        taken = self._carry
        if taken >= wanted:  # hele sætningen var resten af det delte tekstord
            self._carry = taken - wanted
            return None, []
        timings: list[WordTiming] = []
        while self._next < len(self._tokens) and taken < wanted:
            count = self._counts[self._next]
            if words is not None and count > 0 and taken + count <= wanted:
                s, e = self._tokens[self._next]
                timings.append(WordTiming(s, e, words[taken][0], words[taken + count - 1][1]))
            taken += count
            self._next += 1
        # Tekstord uden stemmeord (fx en tankestreg) til sidst hører også med
        while self._next < len(self._tokens) and self._counts[self._next] == 0:
            self._next += 1
        # Et tekstord, der fortsætter i næste sætning, får ingen tid (det blev ikke
        # taget med ovenfor). Løb teksten tør for ord, passer antallet ikke: kun sætningen
        self._carry = max(0, taken - wanted)
        if taken < wanted:
            timings = []
        span = (self._tokens[first][0], self._tokens[self._next - 1][1])
        return span, timings


def word_at(timings: Sequence[WordTiming], sample: int) -> WordTiming | None:
    """Det ord, der siges ved denne lydprøve (eller det seneste, der er begyndt)."""
    current = None
    for timing in timings:
        if timing.first_sample > sample:
            break
        current = timing
    return current


def utf16_offset(text: str, index: int) -> int:
    """Pythons tegnindeks omsat til Qt's (UTF-16), så emoji ikke forskyder fremhævningen."""
    return len(text[:index].encode("utf-16-le")) // 2
