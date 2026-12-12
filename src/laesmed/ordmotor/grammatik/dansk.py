"""Danske grammatikregler.

Hver regel er en funktion, der får teksten og giver rettelser. Reglerne retter kun,
hvor sætningen afgør det (fx efter "vil" eller "for at"), for mange ord er både
udsagnsord og navneord ("min lærer", "jeg lærer").
"""

from __future__ import annotations

from collections.abc import Iterator

from laesmed.i18n import tr
from laesmed.ordmotor.grammatik import Correction, Rule, Text
from laesmed.ordmotor.grammatik import wordclasses as wc
from laesmed.ordmotor.grammatik.tokens import Token
from laesmed.ordmotor.grammatik.verbs import Verbs, load

MODALS = frozenset(
    [
        "kan",
        "vil",
        "skal",
        "må",
        "bør",
        "tør",
        "gider",
        "kunne",
        "ville",
        "skulle",
        "måtte",
        "burde",
        "turde",
        "gad",
    ]
)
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
SUBJECTS = frozenset(["jeg", "du", "han", "hun", "vi", "i", "de", "man", "den", "det", "der"])
# Grundled, hvor et udsagnsord lige efter skal stå i nutid ("jeg spiser"). Ikke den/det/de:
# de er også kendeord ("det store hus", "de lange skibe").
PERSONAL = frozenset(["jeg", "du", "han", "hun", "vi", "man"])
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
# Ord, der kan se ud som nutid, men næsten altid er noget andet her ("du kan, når du vil")
NOT_VERBS = frozenset(["når", "under", "over", "efter", "før"])
# Ord før "at", der gør "at" til navneformens "at" ("for at spise")
AT_PREPOSITIONS = frozenset(
    ["for", "om", "uden", "ved", "efter", "til", "med", "af", "på", "i", "end"]
)
# Ord, der altid indleder en ledsætning (ikke også forholdsord som "efter")
CLEAR_SUBORDINATORS = frozenset(["når", "hvis", "fordi", "selvom", "mens", "da"])
SUBORDINATORS = frozenset(
    ["når", "hvis", "fordi", "selvom", "mens", "da", "før", "efter", "inden", "siden"]
)
# Ledsætninger, der får komma foran med startkomma ("Jeg tror, at …")
STARTKOMMA_WORDS = frozenset(["at", "fordi", "hvis", "når", "selvom", "mens"])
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
# Udsagnsord, der typisk følges af "at" + navneform ("prøve at lave", "glemme at sige").
# Kun med dem må "og" tydes som en forkert skrevet "at" ("Vi prøver og hjælpe")
AT_VERBS = frozenset(
    [
        "prøver",
        "prøvede",
        "prøv",
        "forsøger",
        "forsøgte",
        "forsøg",
        "glemmer",
        "glemte",
        "glem",
        "husker",
        "huskede",
        "husk",
        "håber",
        "håbede",
        "håb",
        "elsker",
        "elskede",
        "hader",
        "hadede",
        "begynder",
        "begyndte",
        "fortsætter",
        "fortsatte",
        "vælger",
        "valgte",
        "vælg",
        "tør",
        "turde",
        "gider",
    ]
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
# Tidsord, der kan stå først i en sætning ("I morgen skal jeg …"). Med et grundled lige
# efter er verbet ikke det andet led ("I morgen jeg skal …" -> "I morgen skal jeg …")
TIME_ADVERBIALS = frozenset(
    [
        "nu",
        "snart",
        "bagefter",
        "tit",
        "ofte",
        "altid",
        "aldrig",
        "måske",
        "heldigvis",
        "pludselig",
        "sikkert",
        "egentlig",
        "normalt",
        "desværre",
        "tidligere",
        "samtidig",
        "straks",
    ]
)
TIME_OF_DAY = frozenset(
    ["morgen", "dag", "går", "aften", "weekenden", "vinter", "sommer", "natten", "året"]
)
SENTENCE_END = frozenset(".!?")


def _verbs() -> Verbs:
    return load("da")


def _words_after(tokens: list[Token], i: int, skip: frozenset[str]) -> int | None:
    """Første ord efter tokens[i], der ikke er et af `skip` (None ved tegn eller slut)."""
    j = i + 1
    while j < len(tokens) and tokens[j].is_word and tokens[j].lower in skip:
        j += 1
    if j < len(tokens) and tokens[j].is_word:
        return j
    return None


def _same_case(original: str, new: str) -> str:
    return new[:1].upper() + new[1:] if original[:1].isupper() else new


def _to_infinitive(doc: Text, tok: Token, explanation: str, safe: bool) -> Correction:
    infinitive = _verbs().present[tok.lower]
    return doc.correction(
        tok.start,
        tok.end,
        _same_case(tok.text, infinitive),
        "nutids-r",
        "Nutids-r",
        explanation,
        safe,
    )


def present_after_modal(doc: Text) -> Iterator[Correction]:
    """ "Jeg vil gerne lærer" -> lære. Efter kan, vil, skal … står navneform (uden r)."""
    verbs = _verbs()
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
    verbs = _verbs()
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
    verbs = _verbs()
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


def _sentences(tokens: list[Token]) -> Iterator[list[Token]]:
    start = 0
    for i, tok in enumerate(tokens):
        if tok.text in SENTENCE_END:
            yield tokens[start:i]
            start = i + 1
    yield tokens[start:]


def comma_after_subordinate(doc: Text) -> Iterator[Correction]:
    """ "Når jeg kommer hjem øver jeg" -> hjem, øver. Komma efter en ledsætning først."""
    verbs = _verbs()
    finite = MODALS | {"er", "har", "var", "havde", "blev", "bliver", "får", "fik"}
    for sentence in _sentences(doc.tokens):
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
    verbs = _verbs()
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


QUESTION_WORDS = frozenset(
    ["hvordan", "hvad", "hvor", "hvorfor", "hvem", "hvornår", "hvilken", "hvilket", "hvilke"]
)
FINITE_SMALL = frozenset(["er", "har", "var", "havde", "blev", "bliver", "får", "fik"])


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
        if _is_finite(nxt.lower):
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


def _is_finite(word: str) -> bool:
    """Et udsagnsord i nutid eller datid ("går", "kom", "badede")."""
    if word in MODALS or word in FINITE_SMALL:
        return True
    found = wc.classes(word, "da")
    if _verbs().is_finite(word):
        # "bussen", "klokken" står i listen som datid af sjældne udsagnsord, men
        # ordklasselisten ved, at de kun er navneord
        return not found or wc.VERB in found
    # Ikke i listen over udsagnsordsformer, men ordet kan kun være et udsagnsord og har
    # endelsen for nutid eller datid ("badede", "cyklede")
    return found == {wc.VERB} and word.endswith(("ede", "te", "de", "er"))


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
        return t.is_word and t.text == t.lower and _is_finite(t.lower)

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
    for sentence in _sentences(doc.tokens):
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
            if not any(t.is_word and t.text == t.lower and _is_finite(t.lower) for t in clause[1:]):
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
    for sentence in _sentences(doc.tokens):
        if len(sentence) < 3:
            continue
        first, nxt = sentence[0], sentence[1]
        if first.lower not in INTERJECTIONS or not nxt.is_word:
            continue
        if nxt.lower in SUBJECTS or (nxt.text == nxt.lower and _is_finite(nxt.lower)):
            yield doc.correction(
                first.start,
                first.end,
                first.text + ",",
                "komma-udråb",
                "Komma",
                f'Der skal nok komma efter "{first.text}".',
                False,
            )


# -- regler, der bruger ordklasserne (navneord, tillægsord …) -----------------------
DETERMINERS = (
    frozenset(["den", "det", "de", "en", "et", "denne", "dette", "disse", "hver", "alle"])
    | POSSESSIVES
)
RELATIVE = frozenset(["som", "der"])


def _classes(tok: Token) -> frozenset[str]:
    return wc.classes(tok.lower, "da")


def _content_word(tok: Token, kind: str) -> bool:
    """Et ord, der kun kan være et indholdsord af denne klasse (fx et navneord), ikke et
    lille ord som "på" eller "og", og ikke et udsagnsord i nutid eller datid."""
    if not tok.is_word or tok.text != tok.lower:
        return False
    found = _classes(tok)
    return kind in found and not (found & wc.FUNCTION_WORDS) and not _is_finite(tok.lower)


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
    for sentence in _sentences(doc.tokens):
        clause_start = 0
        for j in range(1, len(sentence) - 1):
            tok = sentence[j]
            if tok.text == ",":
                clause_start = j + 1
                continue
            subject, verb, prev = tok, sentence[j + 1], sentence[j - 1]
            if subject.lower not in SUBJECTS or subject.text == "i" or j - 1 < clause_start:
                continue
            if not (verb.is_word and verb.text == verb.lower and _is_finite(verb.lower)):
                continue
            # Ordet før skal være et indholdsord, ikke et udsagnsord ("Jeg tror han
            # kommer": "at" er udeladt) og ikke et lille ord ("hvad", "som", "at" …)
            if not prev.is_word or prev.text != prev.lower or _is_finite(prev.lower):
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
            if not any(t.is_word and t.text == t.lower and _is_finite(t.lower) for t in clause[1:]):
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
    for sentence in _sentences(doc.tokens):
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
            head_ok = first.is_word and wc.NOUN in _classes(first) and not _is_finite(first.lower)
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
        if k >= n or not (sentence[k].is_word and _is_finite(sentence[k].lower)):
            continue
        for m in range(k + 1, n):
            tok = sentence[m]
            if tok.text == "," or tok.lower in ("og", "men", "eller", "at", "som", "der"):
                break
            if tok.is_word and tok.text == tok.lower and _is_finite(tok.lower):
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


def at_after_verb(doc: Text) -> Iterator[Correction]:
    """ "Vi prøver og hjælpe" -> prøver at hjælpe. "og" brugt som navneformens "at"."""
    verbs = _verbs()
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


# "være" + stedsord + "at" + navneform: "Jeg er ude at gå en tur", "Vi var henne at handle"
VAERE_FORMS = frozenset({"er", "var", "være", "været"})
AT_PLACES = frozenset({"ude", "henne", "oppe", "nede", "ovre"})


def nutid_after_og(doc: Text) -> Iterator[Correction]:
    """ "Han sidder og læse" -> "læser". Udsagnsordet efter "og" står i nutid, når det
    hører sammen med udsagnsordet foran ("sidder og læser", "ligger og ser").
    Efter "være" + stedsord er det i stedet "at": "Jeg er ude og gå" -> "ude at gå"."""
    verbs = _verbs()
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


def de_og_dem(doc: Text) -> Iterator[Correction]:
    """ "Jeg taler med de" -> dem, og "Dem kommer" -> "De kommer"."""
    verbs = _verbs()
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
                    _same_case(tok.text, "de"),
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
            or not _is_finite(prev.lower)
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


def ikke_stilling(doc: Text) -> Iterator[Correction]:
    """ "Jeg ikke kan svømme" -> "Jeg kan ikke svømme". "Ikke" efter verbet."""
    verbs = _verbs()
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
    verbs = _verbs()
    for sentence in _sentences(doc.tokens):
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


# -- Forvekslinger: ligge/lægge, hjem/hjemme, -ene/-ende ----------------------------------
# Kun forslag (aldrig automatisk). Kategorien er slået fra, til eleven vælger den.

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
        tok.start, tok.end, _same_case(tok.text, new), rule, title, explanation, False
    )


def ligge_laegge(doc: Text) -> Iterator[Correction]:
    """ "Jeg ligger mig ned" -> lægger. "Han lægger og sover" -> ligger.
    "Jeg ligger bogen på bordet" -> lægger. Man ligger selv, men lægger noget."""
    verbs = _verbs()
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


RULES: list[Rule] = [
    present_after_modal,
    present_after_at,
    missing_present_r,
    at_after_verb,
    nutid_after_og,
    de_og_dem,
    indbyrdes_hinanden,
    ikke_stilling,
    verb_second,
    comma_before_men,
    comma_after_subordinate,
    comma_before_question,
    comma_between_main_clauses,
    comma_after_interjection,
    comma_in_list,
    comma_new_sentence,
    comma_after_relative,
    startkomma,
    capital_after_full_stop,
    repeated_word,
    space_before_mark,
    ligge_laegge,
    hjem_hjemme,
    ene_ende,
]

# De slags fejl, eleven kan slå til og fra i vinduet: {nøgle: (navn, regler)}
CATEGORIES: dict[str, tuple[str, tuple[str, ...]]] = {
    "nutids-r": (tr("Nutids-r"), ("nutids-r", "manglende-nutids-r", "nutid-efter-og")),
    "småord": (tr("Små ord"), ("at-og", "de-dem", "indbyrdes-hinanden")),
    "ordstilling": (tr("Ordstilling"), ("ikke-stilling", "verb-anden")),
    "komma": (
        tr("Komma"),
        (
            "komma-men",
            "komma-ledsætning",
            "komma-spørgsmål",
            "komma-helsætning",
            "komma-udråb",
            "komma-opremsning",
            "komma-ny-sætning",
            "komma-ledsætning-midt",
            "startkomma",
        ),
    ),
    "stort-bogstav": (tr("Stort bogstav"), ("stort-bogstav",)),
    "dobbelt-ord": (tr("Ord to gange"), ("dobbelt-ord",)),
    "mellemrum": (tr("Mellemrum"), ("mellemrum",)),
    "forvekslinger": (tr("Forvekslinger"), ("ligge-lægge", "hjem-hjemme", "ene-ende")),
}
# Nye slags fejl er slået fra, til eleven vælger dem i vinduet
OFF_BY_DEFAULT = frozenset(["forvekslinger"])
