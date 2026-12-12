"""Ordstilling: "ikke" og udsagnsordets plads."""

from __future__ import annotations

from collections.abc import Iterator

from laesmed.ordmotor.grammatik import Correction, Text
from laesmed.ordmotor.grammatik.dansk.helpers import danish_verbs, sentences
from laesmed.ordmotor.grammatik.dansk.words import (
    FINITE_SMALL,
    MODALS,
    SENTENCE_END,
    SUBJECTS,
    TIME_ADVERBIALS,
    TIME_OF_DAY,
)


def ikke_stilling(doc: Text) -> Iterator[Correction]:
    """ "Jeg ikke kan svømme" -> "Jeg kan ikke svømme". "Ikke" efter verbet."""
    verbs = danish_verbs()
    tokens = doc.tokens
    for i, tok in enumerate(tokens[:-1]):
        if tok.lower != "ikke" or i == 0:
            continue
        prev, nxt = tokens[i - 1], tokens[i + 1]
        # Kun når grundledet står først i sætningen. I en ledsætning står "ikke" foran
        # udsagnsordet: "Hvis jeg ikke kommer", "Jeg tror han ikke kommer".
        if i >= 2 and tokens[i - 2].text not in SENTENCE_END:
            continue
        if (
            not prev.is_word
            or prev.lower not in SUBJECTS
            or prev.lower == "der"  # "der ikke kommer": rigtigt
            or not nxt.is_word
            or nxt.text != nxt.lower
        ):
            continue
        if not (nxt.lower in MODALS or nxt.lower in FINITE_SMALL or verbs.is_finite(nxt.lower)):
            continue
        yield doc.correction(
            tok.start,
            nxt.end,
            f"{nxt.text} ikke",
            "ikke-stilling",
            "Ordstilling",
            'Ordene skal byttes om: udsagnsordet først og så "ikke".',
            False,
        )


def verb_second(doc: Text) -> Iterator[Correction]:
    """ "I morgen jeg skal handle" -> "I morgen skal jeg handle". Verbet er det andet led."""
    verbs = danish_verbs()
    for sentence in sentences(doc.tokens):
        if len(sentence) < 3:
            continue
        first = sentence[0]
        if first.lower == "i" and len(sentence) > 2 and sentence[1].lower in TIME_OF_DAY:
            i = 2
        elif first.lower in TIME_ADVERBIALS:
            i = 1
        else:
            continue
        # "Nu jeg er her, kan vi spise": "nu" indleder en ledsætning (= nu hvor)
        if first.lower == "nu" and any(t.text == "," for t in sentence):
            continue
        if i >= len(sentence) - 1:
            continue
        subj, verb = sentence[i], sentence[i + 1]
        # "I morgen er det fredag": verbet er allerede det andet led
        if (
            not subj.is_word
            or subj.lower not in SUBJECTS
            or subj.lower == "der"  # "Der kommer en mand": rigtigt
            or not (verb.is_word and verb.text == verb.lower)
        ):
            continue
        if not (verb.lower in MODALS or verb.lower in FINITE_SMALL or verbs.is_finite(verb.lower)):
            continue
        yield doc.correction(
            subj.start,
            verb.end,
            f"{verb.text} {subj.text}",
            "verb-anden",
            "Ordstilling",
            "Verbet skal være det andet led: udsagnsordet først og så grundledet.",
            False,
        )
