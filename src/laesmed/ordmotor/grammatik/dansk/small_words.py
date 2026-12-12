"""Små ord, der tit bliver byttet om: at/og, de/dem og indbyrdes/hinanden."""

from __future__ import annotations

from collections.abc import Iterator

from laesmed.ordmotor.grammatik import Correction, Text
from laesmed.ordmotor.grammatik import wordclasses as wc
from laesmed.ordmotor.grammatik.dansk.helpers import danish_verbs, is_finite, same_case
from laesmed.ordmotor.grammatik.dansk.words import (
    AT_VERBS,
    FINITE_SMALL,
    MODALS,
    NOT_VERBS,
    RELATIVE,
)

# Forholdsord, efter hvilke "de" er genstandsform ("Jeg taler med de" -> "dem")
DE_PREPOSITIONS = frozenset(
    [
        "med",
        "til",
        "fra",
        "hos",
        "om",
        "uden",
        "imod",
        "efter",
        "over",
        "under",
        "for",
        "gennem",
        "langs",
        "ved",
        "på",
        "i",
        "af",
        "bag",
        "foran",
        "bagved",
        "hos",
    ]
)


def at_after_verb(doc: Text) -> Iterator[Correction]:
    """ "Vi prøver og hjælpe" -> prøver at hjælpe. "og" brugt som navneformens "at"."""
    verbs = danish_verbs()
    tokens = doc.tokens
    for j, tok in enumerate(tokens):
        if tok.lower != "og" or j == 0 or j + 1 >= len(tokens):
            continue
        prev, nxt = tokens[j - 1], tokens[j + 1]
        if not prev.is_word or prev.text != prev.lower or prev.lower not in AT_VERBS:
            continue
        # Ordet efter skal kun kunne være en navneform ("hjælpe"), ikke nutid ("hjælper"):
        # ellers er "og" et rigtigt bindeord ("Jeg køber og sælger biler")
        if (
            not nxt.is_word
            or nxt.text != nxt.lower
            or nxt.lower not in verbs.infinitive
            or nxt.lower in verbs.present
            or nxt.lower in verbs.past
        ):
            continue
        yield doc.correction(
            tok.start,
            tok.end,
            "at",
            "at-og",
            "at eller og",
            f'Efter "{prev.lower}" skal der stå "at" + navneform, ikke "og".',
            False,
        )


def de_og_dem(doc: Text) -> Iterator[Correction]:
    """ "Jeg taler med de" -> dem, og "Dem kommer" -> "De kommer"."""
    verbs = danish_verbs()
    tokens = doc.tokens
    for i, tok in enumerate(tokens):
        prev = tokens[i - 1] if i > 0 else None
        nxt = tokens[i + 1] if i + 1 < len(tokens) else None
        if tok.lower == "de" and prev is not None and prev.is_word:
            if prev.lower not in DE_PREPOSITIONS:
                continue
            # "til de kommer": ledsætning. "med de to", "med de store hunde": kendeord
            if (
                nxt is not None
                and nxt.is_word
                and (
                    verbs.is_finite(nxt.lower)
                    or nxt.lower in MODALS
                    or nxt.lower in FINITE_SMALL
                    or nxt.lower in ("der", "at")
                    or wc.NUMERAL in wc.classes(nxt.lower)
                    or wc.NOUN in wc.classes(nxt.lower)
                    or wc.ADJECTIVE in wc.classes(nxt.lower)
                )
            ):
                continue
            yield doc.correction(
                tok.start,
                tok.end,
                "dem",
                "de-dem",
                "de eller dem",
                'Efter et forholdsord skal der stå "dem", ikke "de".',
                False,
            )
        if tok.lower == "dem":
            # "Ingen af dem kræver": efter et forholdsord er "dem" rigtigt
            if prev is not None and prev.lower in DE_PREPOSITIONS:
                continue
            nxt = tokens[i + 1] if i + 1 < len(tokens) else None
            # "Dem der kommer for sent, får ingen kage": både "de" og "dem" er rigtigt
            # foran en henførende ledsætning (Dansk Sprognævn)
            if nxt is not None and nxt.lower in RELATIVE:
                continue
            if (
                nxt is not None
                and nxt.is_word
                and nxt.text == nxt.lower
                and nxt.lower not in NOT_VERBS
                and (nxt.lower in MODALS or nxt.lower in FINITE_SMALL or nxt.lower in verbs.present)
            ):
                yield doc.correction(
                    tok.start,
                    tok.end,
                    same_case(tok.text, "de"),
                    "de-dem",
                    "de eller dem",
                    '"Dem" foran et udsagnsord skal være "de".',
                    False,
                )


def indbyrdes_hinanden(doc: Text) -> Iterator[Correction]:
    """ "De elsker indbyrdes" -> hinanden. "Indbyrdes" er et tillægsord, ikke et stedord."""
    tokens = doc.tokens
    for i, tok in enumerate(tokens):
        if tok.lower != "indbyrdes":
            continue
        prev = tokens[i - 1] if i > 0 else None
        if (
            prev is None
            or not prev.is_word
            or prev.lower in ("med", "mellem", "imellem")
            or not is_finite(prev.lower)
        ):
            continue
        yield doc.correction(
            tok.start,
            tok.end,
            "hinanden",
            "indbyrdes-hinanden",
            "hinanden",
            'Her skal der nok stå "hinanden" i stedet for "indbyrdes".',
            False,
        )
