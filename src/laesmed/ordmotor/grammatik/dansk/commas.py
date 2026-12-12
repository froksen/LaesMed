"""Komma: mellem sætninger, efter ledsætninger, i opremsninger og startkomma."""

from __future__ import annotations

from collections.abc import Iterator

from laesmed.ordmotor.grammatik import Correction, Text
from laesmed.ordmotor.grammatik import wordclasses as wc
from laesmed.ordmotor.grammatik.dansk.helpers import danish_verbs, is_finite, sentences
from laesmed.ordmotor.grammatik.dansk.words import (
    AT_PREPOSITIONS,
    MODALS,
    RELATIVE,
    SUBJECTS,
    TIME_ADVERBIALS,
    TIME_OF_DAY,
)
from laesmed.ordmotor.grammatik.tokens import Token

POSSESSIVES = frozenset(
    [
        "min",
        "mit",
        "mine",
        "din",
        "dit",
        "dine",
        "hans",
        "hendes",
        "vores",
        "jeres",
        "deres",
        "sin",
        "sit",
        "sine",
    ]
)


# Ord, der altid indleder en ledsætning (ikke også forholdsord som "efter")
CLEAR_SUBORDINATORS = frozenset(["når", "hvis", "fordi", "selvom", "mens", "da"])


SUBORDINATORS = frozenset(
    ["når", "hvis", "fordi", "selvom", "mens", "da", "før", "efter", "inden", "siden"]
)


# Ledsætninger, der får komma foran med startkomma ("Jeg tror, at …")
STARTKOMMA_WORDS = frozenset(["at", "fordi", "hvis", "når", "selvom", "mens"])


def _insert_comma_before(
    doc: Text, tokens: list[Token], j: int, rule: str, explanation: str, safe: bool
) -> Correction:
    prev = tokens[j - 1]
    return doc.correction(prev.start, prev.end, prev.text + ",", rule, "Komma", explanation, safe)


def comma_before_men(doc: Text) -> Iterator[Correction]:
    """ "hjem men jeg" -> hjem, men jeg. Altid komma før "men" mellem to sætninger."""
    tokens = doc.tokens
    for j, tok in enumerate(tokens):
        if tok.text != "men" or j == 0 or j + 1 >= len(tokens):
            continue
        prev, nxt = tokens[j - 1], tokens[j + 1]
        if not (prev.is_word or prev.is_number):
            continue
        if nxt.lower in SUBJECTS or nxt.lower in POSSESSIVES:
            yield _insert_comma_before(
                doc, tokens, j, "komma-men", 'Der skal komma før "men".', True
            )


def comma_after_subordinate(doc: Text) -> Iterator[Correction]:
    """ "Når jeg kommer hjem øver jeg" -> hjem, øver. Komma efter en ledsætning først."""
    verbs = danish_verbs()
    finite = MODALS | {"er", "har", "var", "havde", "blev", "bliver", "får", "fik"}
    for sentence in sentences(doc.tokens):
        if len(sentence) < 5 or sentence[0].lower not in SUBORDINATORS:
            continue
        second = sentence[1]
        # "Når min mor kommer …", "Hvis Peter …": også et navneord eller et navn. Men ikke
        # efter før/efter/inden/siden, der også er forholdsord ("Efter min skole går jeg")
        noun_subject = (
            second.lower in POSSESSIVES
            or second.lower in ("en", "et")
            or (second.is_word and second.text[0].isupper())
        )
        if second.lower not in SUBJECTS and not (
            noun_subject and sentence[0].lower in CLEAR_SUBORDINATORS
        ):
            continue
        for k in range(3, len(sentence) - 1):
            tok = sentence[k]
            if tok.text == ",":
                break
            if not tok.is_word or tok.text != tok.lower:
                continue
            is_verb = verbs.is_finite(tok.lower) or tok.lower in finite
            if is_verb and sentence[k + 1].lower in SUBJECTS:  # "… hjem øver jeg"
                # "Når jeg kommer hjem så spiser jeg": kommaet står før "så"
                at = k - 1 if sentence[k - 1].lower == "så" and k > 3 else k
                if sentence[at - 1].is_word or sentence[at - 1].is_number:
                    first = sentence[0].lower
                    explanation = (
                        f'Der skal nok komma efter ledsætningen, der begynder med "{first}".'
                    )
                    yield _insert_comma_before(
                        doc, sentence, at, "komma-ledsætning", explanation, False
                    )
                break


# Ord, der hører til ledsætningen foran ledsætningsordet: "også når", "kun hvis"
FOCUS_WORDS = frozenset(
    ["også", "kun", "især", "bare", "netop", "selv", "lige", "endda", "specielt", "navnlig"]
)


def startkomma(doc: Text) -> Iterator[Correction]:
    """Kun med startkomma: "Jeg tror at han kommer" -> tror, at han."""
    if not doc.options.startkomma:
        return
    tokens = doc.tokens
    for j, tok in enumerate(tokens):
        if j < 2 or tok.text != tok.lower or tok.lower not in STARTKOMMA_WORDS:
            continue
        prev = tokens[j - 1]
        if not prev.is_word or prev.lower in AT_PREPOSITIONS or prev.lower in SUBORDINATORS:
            continue
        # "første gang eller når …": to ledsætninger bundet sammen, intet komma imellem
        if prev.lower in ("og", "eller", "men"):
            continue
        nxt = tokens[j + 1].lower if j + 1 < len(tokens) else ""
        # kun "at" foran et grundled ("at han kommer"), ikke "at spise"
        if tok.lower == "at" and nxt not in SUBJECTS and nxt not in POSSESSIVES:
            continue
        at = j
        # "…, også når det regner": kommaet står før "også", ikke efter
        if prev.lower in FOCUS_WORDS:
            before = tokens[j - 2]
            # allerede komma, eller "og kun mens …"
            if not before.is_word or before.lower in ("og", "eller", "men"):
                continue
            at = j - 1
        yield _insert_comma_before(
            doc,
            tokens,
            at,
            "startkomma",
            f'Med startkomma skal der komma før "{tok.lower}".',
            False,
        )


QUESTION_WORDS = frozenset(
    ["hvordan", "hvad", "hvor", "hvorfor", "hvem", "hvornår", "hvilken", "hvilket", "hvilke"]
)


def comma_before_question(doc: Text) -> Iterator[Correction]:
    """ "Hej med dig hvordan går det" -> dig, hvordan. Et spørgsmål begynder midt i teksten."""
    tokens = doc.tokens
    for j in range(1, len(tokens) - 1):
        tok, prev, nxt = tokens[j], tokens[j - 1], tokens[j + 1]
        if tok.text != tok.lower or tok.lower not in QUESTION_WORDS:
            continue
        if not (prev.is_word or prev.is_number) or not nxt.is_word:
            continue
        # Kun et direkte spørgsmål: spørgeordet og så udsagnsordet ("hvordan går det").
        # "Jeg ved ikke, hvordan det går" (spørgeord og så grundled) er ikke en ny sætning
        if is_finite(nxt.lower):
            yield _insert_comma_before(
                doc,
                tokens,
                j,
                "komma-spørgsmål",
                f'Her begynder et nyt spørgsmål. Der skal nok komma før "{tok.lower}".',
                False,
            )


# Ord, der binder to helsætninger sammen: "Jeg gik hjem, og han blev"
MAIN_CLAUSE_CONJUNCTIONS = frozenset(["og", "eller", "for", "så"])


INTERJECTIONS = frozenset(["ja", "nej", "jo", "okay", "ok", "hej", "tak", "nå"])


# Ord, der kan stå først i en helsætning efter "og", med udsagnsordet lige efter:
# "og så gik vi", "og derfor kom han"
CLAUSE_OPENERS = TIME_ADVERBIALS | frozenset(["så", "derfor", "derefter", "bagefter"])


def _starts_main_clause(sentence: list[Token], k: int) -> bool:
    """Begynder en helsætning ved sentence[k]? Grundled + udsagnsord ("han blev") eller
    tidsord + udsagnsord + grundled ("i morgen skal vi", "så gik vi")."""

    def finite(i: int) -> bool:
        if i >= len(sentence):
            return False
        t = sentence[i]
        return t.is_word and t.text == t.lower and is_finite(t.lower)

    def subject(i: int) -> bool:
        # "i" er også et forholdsord ("skal i skole", "og i morgen")
        return i < len(sentence) and sentence[i].lower in SUBJECTS and sentence[i].text != "i"

    if subject(k) and finite(k + 1):
        return True
    if k + 1 < len(sentence) and sentence[k].lower == "i" and sentence[k + 1].lower in TIME_OF_DAY:
        k += 2
    elif k < len(sentence) and sentence[k].lower in CLAUSE_OPENERS:
        k += 1
    else:
        return False
    return finite(k) and subject(k + 1)


def comma_between_main_clauses(doc: Text) -> Iterator[Correction]:
    """ "Jeg gik hjem og han blev" -> hjem, og. Komma mellem to helsætninger."""
    for sentence in sentences(doc.tokens):
        clause_start = 0
        for j, tok in enumerate(sentence):
            if tok.text == ",":
                clause_start = j + 1
                continue
            if tok.text != tok.lower or tok.lower not in MAIN_CLAUSE_CONJUNCTIONS:
                continue
            if j == 0 or j + 2 >= len(sentence):
                continue
            prev = sentence[j - 1]
            # "Peter og jeg går", "Det så vi": ordet før er selv et grundled
            if not prev.is_word or prev.lower in SUBJECTS or prev.text[0].isupper():
                continue
            if not _starts_main_clause(sentence, j + 1):
                continue
            clause = sentence[clause_start:j]
            if clause and clause[0].lower in SUBORDINATORS:  # "Når jeg kommer og …"
                continue
            # Der skal være et udsagnsord før: så er det første også en hel sætning
            if not any(t.is_word and t.text == t.lower and is_finite(t.lower) for t in clause[1:]):
                continue
            yield _insert_comma_before(
                doc,
                sentence,
                j,
                "komma-helsætning",
                f'To sætninger bundet sammen med "{tok.lower}". Der skal nok komma før.',
                False,
            )


def comma_after_interjection(doc: Text) -> Iterator[Correction]:
    """ "Ja jeg kommer" -> Ja, jeg. Komma efter ja, nej, hej og tak først i sætningen."""
    for sentence in sentences(doc.tokens):
        if len(sentence) < 3:
            continue
        first, nxt = sentence[0], sentence[1]
        if first.lower not in INTERJECTIONS or not nxt.is_word:
            continue
        if nxt.lower in SUBJECTS or (nxt.text == nxt.lower and is_finite(nxt.lower)):
            yield doc.correction(
                first.start,
                first.end,
                first.text + ",",
                "komma-udråb",
                "Komma",
                f'Der skal nok komma efter "{first.text}".',
                False,
            )


DETERMINERS = (
    frozenset(["den", "det", "de", "en", "et", "denne", "dette", "disse", "hver", "alle"])
    | POSSESSIVES
)


def _classes(tok: Token) -> frozenset[str]:
    return wc.classes(tok.lower, "da")


def _content_word(tok: Token, kind: str) -> bool:
    """Et ord, der kun kan være et indholdsord af denne klasse (fx et navneord), ikke et
    lille ord som "på" eller "og", og ikke et udsagnsord i nutid eller datid."""
    if not tok.is_word or tok.text != tok.lower:
        return False
    found = _classes(tok)
    return kind in found and not (found & wc.FUNCTION_WORDS) and not is_finite(tok.lower)


LIST_ARTICLES = frozenset(["en", "et", "to", "tre", "fire", "fem", "nogle", "mange"])


def _list_item_end(tokens: list[Token], k: int, kind: str) -> int | None:
    """Starten af tingen, der slutter i tokens[k] ("æbler" eller "en kat"), eller None."""
    if not _content_word(tokens[k], kind):
        return None
    if k - 1 >= 0 and tokens[k - 1].lower in LIST_ARTICLES:
        return k - 1
    return k


def comma_in_list(doc: Text) -> Iterator[Correction]:
    """ "æbler pærer og bananer" -> æbler, pærer og bananer. Komma i en opremsning."""
    tokens = doc.tokens
    for j, tok in enumerate(tokens):
        if tok.lower not in ("og", "eller") or j < 2 or j + 1 >= len(tokens):
            continue
        after = j + 1
        if tokens[after].lower in LIST_ARTICLES and after + 1 < len(tokens):
            after += 1
        last = tokens[after]
        for kind in (wc.NOUN, wc.ADJECTIVE):
            # Det sidste må godt også kunne være et udsagnsord ("heste, køer og får")
            if not (last.is_word and last.text == last.lower and kind in _classes(last)):
                continue
            if _classes(last) & wc.FUNCTION_WORDS:
                continue
            # Baglæns fra "og": ting af samme slags, adskilt af mellemrum eller komma
            gaps: list[Token] = []  # sidste ord i en ting, der mangler komma efter
            items = 0
            k = j - 1
            while k >= 0:
                begin = _list_item_end(tokens, k, kind)
                if begin is None:
                    break
                items += 1
                before = begin - 1
                if before >= 0 and tokens[before].text == ",":
                    k = before - 1
                    continue
                if before >= 0 and _list_item_end(tokens, before, kind) is not None:
                    gaps.append(tokens[before])
                    k = before
                    continue
                break
            if items < 2 or not gaps:
                continue
            for word in reversed(gaps):
                yield doc.correction(
                    word.start,
                    word.end,
                    word.text + ",",
                    "komma-opremsning",
                    "Komma",
                    "I en opremsning skal der komma mellem tingene.",
                    False,
                )
            break


def comma_new_sentence(doc: Text) -> Iterator[Correction]:
    """ "Jeg kom hjem jeg var træt" -> hjem, jeg. En ny sætning begynder uden bindeord."""
    for sentence in sentences(doc.tokens):
        clause_start = 0
        for j in range(1, len(sentence) - 1):
            tok = sentence[j]
            if tok.text == ",":
                clause_start = j + 1
                continue
            subject, verb, prev = tok, sentence[j + 1], sentence[j - 1]
            if subject.lower not in SUBJECTS or subject.text == "i" or j - 1 < clause_start:
                continue
            if not (verb.is_word and verb.text == verb.lower and is_finite(verb.lower)):
                continue
            # Ordet før skal være et indholdsord, ikke et udsagnsord ("Jeg tror han
            # kommer": "at" er udeladt) og ikke et lille ord ("hvad", "som", "at" …)
            if not prev.is_word or prev.text != prev.lower or is_finite(prev.lower):
                continue
            found = _classes(prev)
            if not found or found & wc.FUNCTION_WORDS or wc.VERB in found:
                continue
            if prev.lower in SUBORDINATORS or prev.lower in QUESTION_WORDS or prev.lower in MODALS:
                continue
            # "Jeg købte den bog jeg læste": et navneord med kendeord foran, og så er
            # "som" udeladt. Det er ikke en ny sætning
            if j - 2 >= 0 and sentence[j - 2].lower in DETERMINERS:
                continue
            clause = sentence[clause_start : j - 1]
            if clause and clause[0].lower in SUBORDINATORS:
                continue
            if not any(t.is_word and t.text == t.lower and is_finite(t.lower) for t in clause[1:]):
                continue
            yield _insert_comma_before(
                doc,
                sentence,
                j,
                "komma-ny-sætning",
                "Her begynder en ny sætning. Sæt komma eller punktum.",
                False,
            )


def comma_after_relative(doc: Text) -> Iterator[Correction]:
    """ "Den bog jeg læste var god" -> læste, var. Komma efter en ledsætning midt i
    sætningen (i begge kommasystemer). Med startkomma også komma før "som"/"der"."""
    for sentence in sentences(doc.tokens):
        n = len(sentence)
        i = 0
        if n < 4:
            continue
        first = sentence[0]
        if first.lower in DETERMINERS:
            i = 1
            while i < n and _content_word(sentence[i], wc.ADJECTIVE):  # "Den store bog"
                i += 1
            head_ok = i < n and _content_word(sentence[i], wc.NOUN)
            if not head_ok and first.lower in ("den", "det", "de"):  # "Det jeg sagde"
                i, head_ok = 0, True
        else:  # "Bogen", "Manden" først i sætningen
            head_ok = first.is_word and wc.NOUN in _classes(first) and not is_finite(first.lower)
            head_ok = head_ok and not (_classes(first) & wc.FUNCTION_WORDS)
        if not head_ok or i + 1 >= n:
            continue
        marker = sentence[i + 1]
        if marker.lower not in RELATIVE and marker.lower not in SUBJECTS:
            continue
        # Første udsagnsord (i ledsætningen) og så det næste (i hovedsætningen)
        k = (
            i + 2
            if marker.lower in RELATIVE and i + 2 < n and sentence[i + 2].lower in SUBJECTS
            else i + 1
        )
        if marker.lower in SUBJECTS:
            k = i + 1
        k += 1
        if k >= n or not (sentence[k].is_word and is_finite(sentence[k].lower)):
            continue
        for m in range(k + 1, n):
            tok = sentence[m]
            if tok.text == "," or tok.lower in ("og", "men", "eller", "at", "som", "der"):
                break
            if tok.is_word and tok.text == tok.lower and is_finite(tok.lower):
                prev = sentence[m - 1]
                if wc.PREPOSITION in _classes(prev):  # "i går": ikke et udsagnsord
                    continue
                if prev.is_word or prev.is_number:
                    if doc.options.startkomma and marker.lower in RELATIVE:
                        yield _insert_comma_before(
                            doc,
                            sentence,
                            i + 1,
                            "startkomma",
                            f'Med startkomma skal der komma før "{marker.lower}".',
                            False,
                        )
                    yield _insert_comma_before(
                        doc,
                        sentence,
                        m,
                        "komma-ledsætning-midt",
                        "Der skal nok komma efter ledsætningen, før sætningen fortsætter.",
                        False,
                    )
                break
