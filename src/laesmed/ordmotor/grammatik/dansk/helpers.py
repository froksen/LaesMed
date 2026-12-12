"""Hjælpefunktioner, som flere af reglerne bruger."""

from __future__ import annotations

from collections.abc import Iterator

from laesmed.ordmotor.grammatik import wordclasses as wc
from laesmed.ordmotor.grammatik.dansk.words import FINITE_SMALL, MODALS, SENTENCE_END
from laesmed.ordmotor.grammatik.tokens import Token
from laesmed.ordmotor.grammatik.verbs import Verbs, load


def danish_verbs() -> Verbs:
    return load("da")


def same_case(original: str, new: str) -> str:
    return new[:1].upper() + new[1:] if original[:1].isupper() else new


def sentences(tokens: list[Token]) -> Iterator[list[Token]]:
    start = 0
    for i, tok in enumerate(tokens):
        if tok.text in SENTENCE_END:
            yield tokens[start:i]
            start = i + 1
    yield tokens[start:]


def is_finite(word: str) -> bool:
    """Et udsagnsord i nutid eller datid ("går", "kom", "badede")."""
    if word in MODALS or word in FINITE_SMALL:
        return True
    found = wc.classes(word, "da")
    if danish_verbs().is_finite(word):
        # "bussen", "klokken" står i listen som datid af sjældne udsagnsord, men
        # ordklasselisten ved, at de kun er navneord
        return not found or wc.VERB in found
    # Ikke i listen over udsagnsordsformer, men ordet kan kun være et udsagnsord og har
    # endelsen for nutid eller datid ("badede", "cyklede")
    return found == {wc.VERB} and word.endswith(("ede", "te", "de", "er"))
