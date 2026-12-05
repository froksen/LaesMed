"""Talte kommandoer i diktering: "ny linje", "nyt afsnit" og "slet det sidste".

På engelsk: "new line", "new paragraph" og "delete that". Man siger kommandoerne på
det sprog, man dikterer på.

Whisper skriver kommandoerne som almindelig tekst, ofte med stort bogstav og
tegnsætning ("Hej. Ny linje. Hvordan går det?"). Her deles teksten op i stykker
tekst og kommandoer, så kommandoen udføres og ikke bliver skrevet ind.

En kommando genkendes kun som hele ord: "ny linje" i "en ny linjedommer" er ikke en
kommando, men "ny linje" midt i en sætning er.
"""

from __future__ import annotations

import enum
import re
from dataclasses import dataclass


class Command(enum.Enum):
    NEW_LINE = "ny linje"
    NEW_PARAGRAPH = "nyt afsnit"
    DELETE_LAST = "slet det sidste"


# Hvad der skal siges (som ord). Flere udgaver, fordi Whisper staver forskelligt.
# Whisper hører ofte "ny linje" som "nye linje". Den form findes ikke i almindelig
# dansk ("en ny linje", "nye linjer"), så den kan trygt regnes for kommandoen.
PHRASES: dict[Command, tuple[tuple[str, ...], ...]] = {
    Command.NEW_LINE: (("ny", "linje"), ("ny", "linie"), ("nye", "linje"), ("nye", "linie")),
    Command.NEW_PARAGRAPH: (("nyt", "afsnit"),),
    Command.DELETE_LAST: (("slet", "det", "sidste"),),
}
# Whisper skriver "new line" som to ord, men også som "newline"
PHRASES_EN: dict[Command, tuple[tuple[str, ...], ...]] = {
    Command.NEW_LINE: (("new", "line"), ("newline",)),
    Command.NEW_PARAGRAPH: (("new", "paragraph"),),
    Command.DELETE_LAST: (("delete", "that"), ("scratch", "that")),
}
PHRASES_BY_LANGUAGE = {"da": PHRASES, "en": PHRASES_EN}

# Det, der står ved siden af en kommando, og som hører til den, ikke til teksten:
# "Hej med dig, ny linje." -> "Hej med dig" + ny linje. Punktum før kommandoen bliver
# stående ("Hej. Ny linje." -> "Hej."), for det afslutter sætningen før.
_BEFORE = " \t,;:-–"
_AFTER = " \t,;:-–.!?"

_WORD = re.compile(r"\w+")


@dataclass(frozen=True)
class Piece:
    """Et stykke af det dikterede: enten tekst eller en kommando."""

    text: str = ""
    command: Command | None = None


def split_commands(text: str, language: str = "da") -> list[Piece]:
    """Del det dikterede op i tekst og kommandoer, i den rækkefølge de blev sagt.

    :param language: sproget, der dikteres på. Et sprog uden kommandoer giver kun tekst.
    """
    phrases = PHRASES_BY_LANGUAGE.get(language, {})
    words = [(m.group().lower(), m.start(), m.end()) for m in _WORD.finditer(text)]
    pieces: list[Piece] = []
    start = 0  # hvor den tekst, der endnu ikke er brugt, begynder
    i = 0
    while i < len(words):
        found = _command_at(words, i, phrases)
        if found is None:
            i += 1
            continue
        command, length = found
        _add_text(pieces, text[start : words[i][1]].rstrip(_BEFORE))
        pieces.append(Piece(command=command))
        start = words[i + length - 1][2]
        rest = text[start:]
        start += len(rest) - len(rest.lstrip(_AFTER))
        i += length
    _add_text(pieces, text[start:].strip())
    return pieces


def _command_at(
    words: list[tuple[str, int, int]],
    i: int,
    all_phrases: dict[Command, tuple[tuple[str, ...], ...]],
) -> tuple[Command, int] | None:
    for command, phrases in all_phrases.items():
        for phrase in phrases:
            if tuple(w for w, _, _ in words[i : i + len(phrase)]) == phrase:
                return command, len(phrase)
    return None


def _add_text(pieces: list[Piece], text: str) -> None:
    text = text.strip()
    if text:
        pieces.append(Piece(text=text))
