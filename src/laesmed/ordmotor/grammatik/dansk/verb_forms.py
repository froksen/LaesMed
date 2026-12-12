"""Udsagnsordets form: nutids-r ("jeg spiser", "vil gerne lære")."""

from __future__ import annotations

from collections.abc import Iterator

from laesmed.ordmotor.grammatik import Correction, Text
from laesmed.ordmotor.grammatik import wordclasses as wc
from laesmed.ordmotor.grammatik.dansk.helpers import danish_verbs, same_case
from laesmed.ordmotor.grammatik.dansk.words import (
    AT_PREPOSITIONS,
    AT_VERBS,
    MODALS,
    NOT_VERBS,
    SUBJECTS,
)
from laesmed.ordmotor.grammatik.tokens import Token

# Små ord, der kan stå mellem "vil" og udsagnsordet: "vil gerne lære", "kan ikke se"
ADVERBS = frozenset(
    [
        "ikke",
        "gerne",
        "også",
        "altid",
        "aldrig",
        "bare",
        "lige",
        "godt",
        "nok",
        "jo",
        "kun",
        "snart",
        "heller",
        "sikkert",
        "faktisk",
        "egentlig",
        "hellere",
        "allerede",
        "stadig",
        "osse",
    ]
)


# Grundled, hvor et udsagnsord lige efter skal stå i nutid ("jeg spiser"). Ikke den/det/de:
# de er også kendeord ("det store hus", "de lange skibe").
PERSONAL = frozenset(["jeg", "du", "han", "hun", "vi", "man"])


def _words_after(tokens: list[Token], i: int, skip: frozenset[str]) -> int | None:
    """Første ord efter tokens[i], der ikke er et af `skip` (None ved tegn eller slut)."""
    j = i + 1
    while j < len(tokens) and tokens[j].is_word and tokens[j].lower in skip:
        j += 1
    if j < len(tokens) and tokens[j].is_word:
        return j
    return None


def _to_infinitive(doc: Text, tok: Token, explanation: str, safe: bool) -> Correction:
    infinitive = danish_verbs().present[tok.lower]
    return doc.correction(
        tok.start,
        tok.end,
        same_case(tok.text, infinitive),
        "nutids-r",
        "Nutids-r",
        explanation,
        safe,
    )


def present_after_modal(doc: Text) -> Iterator[Correction]:
    """ "Jeg vil gerne lærer" -> lære. Efter kan, vil, skal … står navneform (uden r)."""
    verbs = danish_verbs()
    tokens = doc.tokens
    for i, tok in enumerate(tokens):
        if not tok.is_word or tok.lower not in MODALS:
            continue
        j = _words_after(tokens, i, ADVERBS)
        inverted = False
        if j is not None and tokens[j].lower in SUBJECTS:  # "Kan du lærer mig det?"
            inverted = True
            j = _words_after(tokens, j, ADVERBS)
        if j is None:
            continue
        word = tokens[j]
        if word.text != word.lower or word.lower not in verbs.present or word.lower in NOT_VERBS:
            continue
        # "Kan den lærer …": den/det/de kan være kendeord foran et navneord
        safe = not (inverted and word.lower in verbs.also_other)
        yield _to_infinitive(
            doc, word, f'Efter "{tok.lower}" skal udsagnsordet stå i navneform (uden r).', safe
        )


def present_after_at(doc: Text) -> Iterator[Correction]:
    """ "for at spiser" -> spise. Efter navneformens "at" står navneform (uden r)."""
    verbs = danish_verbs()
    tokens = doc.tokens
    for i, tok in enumerate(tokens):
        if tok.lower != "at":
            continue
        j = _words_after(tokens, i, ADVERBS)
        if j is None:
            continue
        word = tokens[j]
        if word.text != word.lower or word.lower not in verbs.present or word.lower in NOT_VERBS:
            continue
        before = tokens[i - 1].lower if i > 0 and tokens[i - 1].is_word else ""
        # Sikker efter "for at", "om at" … medmindre ordet også er et navneord
        # ("glad for at lærer Jensen kommer")
        safe = before in AT_PREPOSITIONS and word.lower not in verbs.also_other
        yield _to_infinitive(
            doc, word, 'Efter "at" skal udsagnsordet stå i navneform (uden r).', safe
        )


def missing_present_r(doc: Text) -> Iterator[Correction]:
    """ "jeg spise nu" -> spiser. Et udsagnsord lige efter jeg, du, han … står i nutid."""
    verbs = danish_verbs()
    tokens = doc.tokens
    for i, tok in enumerate(tokens[:-1]):
        if tok.lower not in PERSONAL:
            continue
        before = tokens[i - 1].lower if i > 0 else ""
        if before in MODALS or before in ("at", "lad"):  # "Kan jeg spise", "at jeg skal"
            continue
        word = tokens[i + 1]
        if not word.is_word or word.text != word.lower:
            continue
        present = verbs.infinitive.get(word.lower)
        # "Jeg så ham": "så" er også datid af "se"
        if present is None or present == word.lower or word.lower in verbs.past:
            continue
        yield doc.correction(
            word.start,
            word.end,
            present,
            "manglende-nutids-r",
            "Nutids-r",
            f'Efter "{tok.lower}" skal udsagnsordet nok stå i nutid (med r).',
            False,
        )


# "være" + stedsord + "at" + navneform: "Jeg er ude at gå en tur", "Vi var henne at handle"
VAERE_FORMS = frozenset({"er", "var", "være", "været"})


AT_PLACES = frozenset({"ude", "henne", "oppe", "nede", "ovre"})


def nutid_after_og(doc: Text) -> Iterator[Correction]:
    """ "Han sidder og læse" -> "læser". Udsagnsordet efter "og" står i nutid, når det
    hører sammen med udsagnsordet foran ("sidder og læser", "ligger og ser").
    Efter "være" + stedsord er det i stedet "at": "Jeg er ude og gå" -> "ude at gå"."""
    verbs = danish_verbs()
    tokens = doc.tokens
    for j, tok in enumerate(tokens):
        if tok.lower != "og" or j == 0 or j + 1 >= len(tokens):
            continue
        # Udsagnsordet foran "og", med små stedsord imellem ("er ude og", "sidder der og")
        k = j - 1
        while k > 0 and tokens[k].is_word and wc.classes(tokens[k].lower, "da") == {wc.ADVERB}:
            k -= 1
        prev = tokens[k]
        nxt = tokens[j + 1]
        if (
            prev.is_word
            and prev.lower in VAERE_FORMS
            and k < j - 1
            and tokens[j - 1].lower in AT_PLACES
        ):
            # "Jeg er ude og gå en tur" -> "ude at gå"
            if (
                nxt.is_word
                and nxt.text == nxt.lower
                and nxt.lower in verbs.infinitive
                and nxt.lower not in verbs.present
                and nxt.lower not in verbs.past
            ):
                yield doc.correction(
                    tok.start,
                    tok.end,
                    "at",
                    "at-og",
                    "at eller og",
                    f'Efter "{prev.lower} {tokens[j - 1].lower}" skal der stå "at" + '
                    'navneform, ikke "og".',
                    False,
                )
            continue
        if (
            not prev.is_word
            or prev.text != prev.lower
            or prev.lower in MODALS  # "skal ude og gå en tur": navneform er rigtigt
            or prev.lower in AT_VERBS  # "prøver og hjælpe": det er "at", se at_after_verb
            or prev.lower not in verbs.present
        ):
            continue
        # Ordet efter skal kun kunne være en navneform ("gå"), ikke nutid ("går")
        if (
            not nxt.is_word
            or nxt.text != nxt.lower
            or nxt.lower not in verbs.infinitive
            or nxt.lower in verbs.present
            or nxt.lower in verbs.past
        ):
            continue
        present = verbs.infinitive[nxt.lower]
        if present == nxt.lower:
            continue
        yield doc.correction(
            nxt.start,
            nxt.end,
            present,
            "nutid-efter-og",
            "Nutids-r",
            'Udsagnsordet efter "og" hører sammen med udsagnsordet foran '
            "og skal stå i nutid (med r).",
            False,
        )
