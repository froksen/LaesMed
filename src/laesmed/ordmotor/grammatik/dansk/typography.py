"""Stort bogstav, ord to gange og mellemrum."""

from __future__ import annotations

from collections.abc import Iterator

from laesmed.ordmotor.grammatik import Correction, Text
from laesmed.ordmotor.grammatik.dansk.helpers import danish_verbs
from laesmed.ordmotor.grammatik.dansk.words import FINITE_SMALL, MODALS, SENTENCE_END, SUBJECTS

ABBREVIATIONS = frozenset(
    [
        "fx",
        "f",
        "eks",
        "bl",
        "a",
        "osv",
        "ca",
        "kl",
        "dvs",
        "mht",
        "jf",
        "evt",
        "inkl",
        "ekskl",
        "nr",
        "hhv",
        "mfl",
        "etc",
        "mv",
        "pga",
        "ift",
        "vha",
        "tlf",
        "st",
        "m",
        "mm",
        "ex",
        "vs",
        "dr",
        "hr",
        "fr",
        "prof",
        "stk",
        "pr",
    ]
)


def capital_after_full_stop(doc: Text) -> Iterator[Correction]:
    """ ". jeg kom" -> Jeg. Stort bogstav efter punktum, spørgsmålstegn og udråbstegn."""
    tokens = doc.tokens
    text = doc.text
    for i in range(1, len(tokens) - 1):
        mark, word = tokens[i], tokens[i + 1]
        if mark.text not in SENTENCE_END or not word.is_word or not word.text[0].islower():
            continue
        if word.start == mark.end:  # "www.dr.dk"
            continue
        if not text[mark.end : word.start].isspace():
            continue
        prev = tokens[i - 1]
        if mark.text == "." and (prev.lower in ABBREVIATIONS or prev.is_number or prev.text == "."):
            continue  # "fx. hvis", "3. klasse", "…"
        if prev.text in SENTENCE_END:
            continue
        yield doc.correction(
            word.start,
            word.end,
            word.text[0].upper() + word.text[1:],
            "stort-bogstav",
            "Stort bogstav",
            f'Efter "{mark.text}" begynder en ny sætning med stort bogstav.',
            True,
        )


def repeated_word(doc: Text) -> Iterator[Correction]:
    """ "det det" -> det. To ens ord efter hinanden (nogle gange er det rigtigt)."""
    verbs = danish_verbs()
    tokens = doc.tokens
    text = doc.text
    for i in range(1, len(tokens)):
        a, b = tokens[i - 1], tokens[i]
        if not (a.is_word and b.is_word) or a.lower != b.lower:
            continue
        if not text[a.end : b.start].isspace():
            continue
        # "Det det handler om, er tid": det andet "det" er et henførende stedord
        nxt = tokens[i + 1] if i + 1 < len(tokens) else None
        if (
            b.lower == "det"
            and nxt is not None
            and nxt.is_word
            and (
                nxt.lower in SUBJECTS
                or verbs.is_finite(nxt.lower)
                or nxt.lower in MODALS
                or nxt.lower in FINITE_SMALL
            )
        ):
            continue
        yield doc.correction(
            a.end, b.end, "", "dobbelt-ord", "Dobbelt ord", f'"{b.text}" står to gange.', False
        )


def space_before_mark(doc: Text) -> Iterator[Correction]:
    """ "en god dag ." -> dag. Intet mellemrum før punktum, komma og spørgsmålstegn."""
    text = doc.text
    tokens = doc.tokens
    for i in range(1, len(tokens)):
        mark, prev = tokens[i], tokens[i - 1]
        if mark.text not in ".,!?;:" or not (prev.is_word or prev.is_number):
            continue
        gap = text[prev.end : mark.start]
        if not gap or not gap.isspace() or "\n" in gap:
            continue
        if mark.text == "." and text[mark.end : mark.end + 2] == "..":  # " ..." (tre prikker)
            continue
        yield doc.correction(
            prev.end,
            mark.start,
            "",
            "mellemrum",
            "Mellemrum",
            f'Der skal ikke være mellemrum før "{mark.text}".',
            True,
        )
