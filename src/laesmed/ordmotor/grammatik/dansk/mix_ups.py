"""Forvekslinger: ligge/lægge, hjem/hjemme og -ene/-ende.

Kun forslag (aldrig automatisk). Slået fra, til eleven vælger dem.
"""

from __future__ import annotations

from collections.abc import Iterator

from laesmed.ordmotor.grammatik import Correction, Text
from laesmed.ordmotor.grammatik import wordclasses as wc
from laesmed.ordmotor.grammatik.dansk.helpers import danish_verbs, same_case
from laesmed.ordmotor.grammatik.tokens import Token

LIGGE_TO_LAEGGE = {
    "ligge": "lægge",
    "ligger": "lægger",
    "lå": "lagde",
    "ligget": "lagt",
    "lig": "læg",
}


LAEGGE_TO_LIGGE = {"lægge": "ligge", "lægger": "ligger", "lagde": "lå", "lagt": "ligget"}


REFLEXIVES = frozenset(["sig", "mig", "dig", "os", "jer"])


OBJECTS = frozenset(["den", "det", "dem", "ham", "hende"])


OWNERS = frozenset(
    ["min", "mit", "mine", "din", "dit", "dine", "sin", "sit", "sine", "hans", "hendes"]
)


PLACE_WORDS = frozenset(
    ["på", "i", "under", "ved", "hen", "ned", "ind", "op", "ud", "foran", "bag", "ovenpå"]
)


# "Det ligger mig på sinde": fast udtryk med "ligge"
LIGGE_IDIOMS = frozenset(["sinde", "hjerte", "nært", "fjernt"])


STAY_VERBS = frozenset(
    ["er", "var", "være", "været", "bor", "boede", "bo", "boet", "bliver", "blev", "blive"]
    + ["blevet", "sidder", "sad", "sidde", "siddet", "sover", "sov", "sove"]
)


COME_VERBS = frozenset(["kom", "kommer", "komme", "kommet"])


PRONOUN_SUBJECTS = frozenset(["jeg", "du", "han", "hun", "vi", "i", "de", "man"])


def _word(tokens: list[Token], i: int) -> str:
    """Ordet på plads i med små bogstaver ("" uden for teksten eller ved et tegn)."""
    if 0 <= i < len(tokens) and tokens[i].is_word:
        return tokens[i].lower
    return ""


def _is_noun(tokens: list[Token], i: int) -> bool:
    """Kan ordet på plads i kun være et navneord ("bogen", "taske")?"""
    if not (0 <= i < len(tokens) and tokens[i].is_word and tokens[i].text == tokens[i].lower):
        return False
    return wc.classes(tokens[i].lower, "da") == {wc.NOUN}  # ikke "vågen", "tit"


def _swap(doc: Text, tok: Token, new: str, rule: str, title: str, explanation: str) -> Correction:
    return doc.correction(
        tok.start, tok.end, same_case(tok.text, new), rule, title, explanation, False
    )


def ligge_laegge(doc: Text) -> Iterator[Correction]:
    """ "Jeg ligger mig ned" -> lægger. "Han lægger og sover" -> ligger.
    "Jeg ligger bogen på bordet" -> lægger. Man ligger selv, men lægger noget."""
    verbs = danish_verbs()
    tokens = doc.tokens
    for i, tok in enumerate(tokens):
        word = tok.lower
        if word in LIGGE_TO_LAEGGE:
            nxt, after = _word(tokens, i + 1), _word(tokens, i + 2)
            # "ligger mig ned", "lå sig på sofaen", men ikke "ligger mig på sinde"
            reflexive = nxt in REFLEXIVES and not (
                after in LIGGE_IDIOMS or (after == "på" and _word(tokens, i + 3) in LIGGE_IDIOMS)
            )
            # "Jeg ligger den på bordet", "Hun lå sin taske i skabet" (grundled lige før)
            thing = _word(tokens, i - 1) in PRONOUN_SUBJECTS and (
                (nxt in OBJECTS and after in PLACE_WORDS)
                or (_is_noun(tokens, i + 1) and after in PLACE_WORDS)  # "ligger bogen på"
                or (
                    nxt in OWNERS
                    and _is_noun(tokens, i + 2)
                    and _word(tokens, i + 3) in PLACE_WORDS
                )
            )
            if word == "lig" and not reflexive:  # "lig" er også et navneord
                continue
            if reflexive or thing:
                yield _swap(
                    doc,
                    tok,
                    LIGGE_TO_LAEGGE[word],
                    "ligge-lægge",
                    "ligge eller lægge",
                    'Man "lægger" noget (eller sig selv) et sted, og så "ligger" det der.',
                )
        elif word in LAEGGE_TO_LIGGE:
            # "Han lægger og sover": man ligger og gør noget
            nxt = _word(tokens, i + 2)
            if (
                _word(tokens, i + 1) == "og"
                and (verbs.is_finite(nxt) or nxt in verbs.infinitive)
                and wc.VERB in wc.classes(nxt, "da")
            ):
                yield _swap(
                    doc,
                    tok,
                    LAEGGE_TO_LIGGE[word],
                    "ligge-lægge",
                    "ligge eller lægge",
                    'Man "ligger og" gør noget, fx "ligger og sover".',
                )


def hjem_hjemme(doc: Text) -> Iterator[Correction]:
    """ "Jeg er hjem" -> hjemme. "Han kommer hjemme klokken fem" -> hjem.
    "Hjem" er retningen (gå hjem), "hjemme" er stedet (være hjemme)."""
    tokens = doc.tokens
    for i, tok in enumerate(tokens):
        if tok.text != tok.lower or tok.lower not in ("hjem", "hjemme"):
            continue
        # Udsagnsordet foran, med små ord imellem ("er ikke hjem", "er du hjem")
        k = i - 1
        while k > 0 and (
            _word(tokens, k) in PRONOUN_SUBJECTS
            or wc.classes(_word(tokens, k), "da") == {wc.ADVERB}
        ):
            k -= 1
        verb = _word(tokens, k)
        # Et grundled (jeg, du …) skal stå lige før eller lige efter udsagnsordet:
        # "Det er hjem for fem familier" handler om et hjem
        has_subject = (
            _word(tokens, k - 1) in PRONOUN_SUBJECTS or _word(tokens, k + 1) in PRONOUN_SUBJECTS
        )
        nxt = _word(tokens, i + 1)
        if tok.lower == "hjem" and verb in STAY_VERBS and has_subject and nxt != "til":
            yield _swap(
                doc,
                tok,
                "hjemme",
                "hjem-hjemme",
                "hjem eller hjemme",
                'Man "er hjemme" (stedet), men "går hjem" (retningen).',
            )
        elif (
            tok.lower == "hjemme"
            and nxt not in ("hos", "fra")
            and (
                (verb in COME_VERBS and has_subject)
                or (_word(tokens, i - 1) == "vej" and _word(tokens, i - 2) == "på")
            )
        ):
            yield _swap(
                doc,
                tok,
                "hjem",
                "hjem-hjemme",
                "hjem eller hjemme",
                'Man "kommer hjem" (retningen), men "er hjemme" (stedet).',
            )


def ene_ende(doc: Text) -> Iterator[Correction]:
    """ "husende" -> husene, "løbene" (findes) rettes ikke. Kun når ordet ikke findes,
    men den anden form gør: "-ene" (husene) og "-ende" (løbende) lyder ens."""
    for tok in doc.tokens:
        word = tok.lower
        if not tok.is_word or len(word) < 6 or wc.classes(word, "da"):
            continue
        if word.endswith("ende"):
            other = word[:-4] + "ene"
            if wc.NOUN not in wc.classes(other, "da"):
                continue
            explanation = 'Flere ting med "den/de": "-ene" (husene). "-ende" er fx "løbende".'
        elif word.endswith("ene"):
            other = word[:-3] + "ende"
            if not wc.classes(other, "da") & {wc.VERB, wc.ADJECTIVE}:
                continue
            explanation = '"-ende" som i "løbende" og "smilende". "-ene" er fx "husene".'
        else:
            continue
        yield _swap(doc, tok, other, "ene-ende", "-ene eller -ende", explanation)
