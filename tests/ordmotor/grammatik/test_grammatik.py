"""Grammatikrettelsen: reglerne, samlingen af testsætninger og sprogene."""

from pathlib import Path

import pytest

from laesmed.ordmotor import grammatik
from laesmed.ordmotor.grammatik import Options, apply, check, is_supported
from laesmed.ordmotor.grammatik.measure import measure, read_corpus

CORPUS = Path(__file__).with_name("korpus_da.tsv")
SAFE_RULES = {"nutids-r", "komma-men", "stort-bogstav", "mellemrum"}


@pytest.fixture(scope="module")
def score():
    return measure(read_corpus(CORPUS))


def test_safe_rules_never_make_a_mistake_in_the_corpus(score) -> None:
    """Kun regler, der aldrig tager fejl, må rette automatisk."""
    for name, rule in score.rules.items():
        if name in SAFE_RULES:
            assert rule.wrong == [], f"{name} tog fejl i: {rule.wrong}"


def test_only_safe_rules_mark_corrections_as_safe() -> None:
    for source, _ in read_corpus(CORPUS):
        for c in check(source):
            if c.safe:
                assert c.rule in SAFE_RULES, c


def test_every_rule_finds_errors(score) -> None:
    rules = {
        "nutids-r",
        "manglende-nutids-r",
        "nutid-efter-og",
        "at-og",
        "de-dem",
        "indbyrdes-hinanden",
        "ikke-stilling",
        "verb-anden",
        "komma-men",
        "komma-ledsætning",
        "komma-spørgsmål",
        "komma-helsætning",
        "komma-udråb",
        "komma-opremsning",
        "komma-ny-sætning",
        "komma-ledsætning-midt",
        "stort-bogstav",
        "dobbelt-ord",
        "mellemrum",
    }
    assert rules <= {name for name, r in score.rules.items() if r.right > 0}


def test_most_sentences_with_errors_are_fixed(score) -> None:
    assert score.fixed >= 0.9 * score.with_errors, score.missed


def test_the_example_from_the_draft() -> None:
    text = (
        "Jeg vil gerne lærer at spille guitar. "
        "Når jeg kommer hjem øver jeg men min lillebror larmer altid."
    )
    found = check(text)
    assert [(c.original, c.replacement) for c in found] == [
        ("lærer", "lære"),
        ("hjem", "hjem,"),
        ("jeg", "jeg,"),
    ]
    assert [c.safe for c in found] == [True, False, True]
    assert found[0].explanation == 'Efter "vil" skal udsagnsordet stå i navneform (uden r).'


def test_startkomma_only_when_chosen() -> None:
    text = "Jeg tror at han kommer, fordi han lovede det. Han siger at det er sjovt at spille."
    assert check(text) == []
    with_comma = apply(text, check(text, options=Options(startkomma=True)))
    assert (
        with_comma
        == "Jeg tror, at han kommer, fordi han lovede det. Han siger, at det er sjovt at spille."
    )


def test_capitalized_words_are_kept_capitalized() -> None:
    assert apply("Kan du Hjælper?", check("Kan du Hjælper?")) == "Kan du Hjælper?"  # et navn?
    assert apply("Skal Spiser", check("Skal Spiser")) == "Skal Spiser"


def test_a_selected_part_of_a_sentence_is_not_capitalized() -> None:
    """Den markerede tekst kan begynde midt i en sætning."""
    assert check("og så gik vi hjem") == []


def test_corrections_do_not_overlap() -> None:
    found = check("Jeg vil vil lærer. jeg kan kan spiser.")
    for a, b in zip(found, found[1:], strict=False):
        assert a.end <= b.start


def test_only_danish_for_now() -> None:
    """Andre sprog kan få deres egne regler senere. Indtil da rettes intet."""
    assert is_supported("da")
    assert not is_supported("en")
    assert check("I wants to goes home.", "en") == []


def test_positions_point_at_the_original_text() -> None:
    text = "Søren vil gerne løber. æble"
    for c in check(text):
        assert text[c.start : c.end] == c.original


def test_the_verb_forms_are_bundled() -> None:
    from laesmed.ordmotor.grammatik.verbs import load

    verbs = load("da")
    assert verbs.present["lærer"] == "lære"
    assert verbs.present["går"] == "gå"
    assert verbs.infinitive["spise"] == "spiser"
    assert "kom" in verbs.past and "lærer" in verbs.also_other
    assert "kan" not in verbs.present  # mådesudsagnsord rettes aldrig
    assert grammatik.verbs.verbs_path("da").is_file()


def test_kinds_of_errors_can_be_skipped() -> None:
    from laesmed.ordmotor.grammatik import categories

    keys = [key for key, _ in categories("da")]
    assert keys == [
        "nutids-r",
        "småord",
        "ordstilling",
        "komma",
        "stort-bogstav",
        "dobbelt-ord",
        "mellemrum",
        "forvekslinger",
    ]
    assert categories("en") == []
    text = "Jeg vil lærer det men jeg har har ikke tid . jeg går."
    assert {c.rule for c in check(text)} == {
        "nutids-r",
        "komma-men",
        "dobbelt-ord",
        "mellemrum",
        "stort-bogstav",
    }
    only_r = check(text, options=Options(skip=frozenset(keys) - {"nutids-r"}))
    assert [c.rule for c in only_r] == ["nutids-r"]
    no_comma = check(text, options=Options(skip=frozenset({"komma"})))
    assert "komma-men" not in {c.rule for c in no_comma}


def test_mix_ups_are_off_by_default() -> None:
    assert grammatik.off_by_default("da") == {"forvekslinger"}
    assert grammatik.skipped("da") == {"forvekslinger"}
    assert grammatik.skipped("da", ["komma"], ["forvekslinger"]) == {"komma"}
    assert grammatik.skipped("en") == frozenset()


def test_startkomma_after_also_and_or() -> None:
    options = Options(startkomma=True)
    text = "Det virker, også når det regner. Første gang eller når du vil."
    assert check(text, options=options) == []
    text = "Det virker også når det regner."
    assert apply(text, check(text, options=options)) == "Det virker, også når det regner."


def test_the_users_sentence_gets_a_comma() -> None:
    text = "Hej med dig hvordan går det er i dag en god lang ."
    assert apply(text, check(text)) == "Hej med dig, hvordan går det er i dag en god lang."


def test_word_classes_are_bundled() -> None:
    from laesmed.ordmotor.grammatik import wordclasses as wc

    assert wc.NOUN in wc.classes("æbler")
    assert wc.classes("røde") == {wc.ADJECTIVE}
    assert wc.PREPOSITION in wc.classes("i")  # mangler i Wiktionary: tilføjet i hånden
    assert wc.classes("Æbler") == wc.classes("æbler")
    assert wc.classes("xyzzy") == frozenset()
    assert wc.classes_path("da").is_file()


@pytest.mark.parametrize(
    ("text", "fixed"),
    [
        ("Vi prøver og hjælpe dem.", "Vi prøver at hjælpe dem."),
        ("Han prøvede og lave mad.", "Han prøvede at lave mad."),
        ("Jeg gav den til de.", "Jeg gav den til dem."),
        ("Han cyklede med de i parken.", "Han cyklede med dem i parken."),
        ("Dem kommer i dag.", "De kommer i dag."),
        ("De elsker indbyrdes.", "De elsker hinanden."),
        ("Jeg ikke kan svømme.", "Jeg kan ikke svømme."),
        ("I morgen jeg skal handle.", "I morgen skal jeg handle."),
        ("Måske jeg kommer i dag.", "Måske kommer jeg i dag."),
        ("Nu jeg skal hjem.", "Nu skal jeg hjem."),
        ("Jeg er ude og gå en tur.", "Jeg er ude at gå en tur."),
        ("Han sidder og læse en bog.", "Han sidder og læser en bog."),
        ("Vi ligger og se fjernsyn.", "Vi ligger og ser fjernsyn."),
        ("Vi var henne og handle.", "Vi var henne at handle."),
        (
            "Vi skal i biografen og i morgen skal vi svømme.",
            "Vi skal i biografen, og i morgen skal vi svømme.",
        ),
        ("Jeg spiste og så gik jeg i seng.", "Jeg spiste, og så gik jeg i seng."),
        ("Jeg ligger mig ned.", "Jeg lægger mig ned."),
        ("Lig dig ned.", "Læg dig ned."),
        ("Jeg ligger bogen på bordet.", "Jeg lægger bogen på bordet."),
        ("Hun lå sin taske i skabet.", "Hun lagde sin taske i skabet."),
        ("Han lægger og sover.", "Han ligger og sover."),
        ("Jeg er hjem.", "Jeg er hjemme."),
        ("Vi bliver hjem i dag.", "Vi bliver hjemme i dag."),
        ("Han kommer hjemme klokken fem.", "Han kommer hjem klokken fem."),
        ("Jeg er på vej hjemme.", "Jeg er på vej hjem."),
        ("Husende er store.", "Husene er store."),
    ],
)
def test_the_new_rules(text, fixed) -> None:
    assert apply(text, check(text)) == fixed


@pytest.mark.parametrize(
    "text",
    [
        "Jeg køber og sælger biler.",  # "og" er et rigtigt bindeord
        "Jeg skal ude og gå en tur.",  # efter mådesudsagnsord står navneform
        "Jeg er glad og går en tur.",  # tillægsord mellem "er" og "og"
        "Jeg er ude at gå en tur.",  # "være ude at" + navneform er rigtigt
        "Dem der kommer for sent, får ingen kage.",  # "dem" er tilladt før "der"
        "Hvis jeg ikke kommer, så ring.",  # ledsætning: "ikke" før udsagnsordet
        "Jeg tror han ikke kommer.",  # ledsætning uden "at"
        "Det er godt du ikke kom.",
        "Nu jeg er her, kan vi spise.",  # "nu" = "nu hvor"
        "Jeg spurgte hvad klokken var.",
        "Ingen af dem kræver noget.",  # "dem" efter et forholdsord
        "Han kom og så tv.",
        "Det ligger mig på sinde.",  # fast udtryk
        "Jeg ligger ned.",
        "Jeg ligger vågen i sengen.",
        "Han ligger tit på sofaen.",
        "Nu ligger den på bordet.",
        "Han lægger bogen og går.",
        "Det er hjem for fem familier.",  # navneordet "hjem"
        "Han kommer hjemme hos os.",
        "Løbene var hårde.",  # findes som navneord
        "Jeg ligger min",  # indirekte spørgsmål: komma kun med startkomma
        "Jeg ved ikke hvor bussen holder.",
        "Jeg elsker at synge og gå.",  # to navneformer efter "at"
        "Vi ses og taler sammen.",  # "ses" tager ikke "at"
        "Jeg taler med de to drenge.",  # "de" er et kendeord foran et talord
        "Han spurgte om de kommer.",  # ledsætning: "de" er grundled
        "Jeg glæder mig til de kommer.",
        "Vi snakker med hinanden hver dag.",  # "hinanden" er rigtigt
        "I morgen er det fredag.",  # verbet er allerede det andet led
        "Jeg kan ikke svømme.",  # "ikke" står rigtigt
        "Der kommer en mand.",  # "der" er ikke et grundled her
        "Det det handler om, er tid.",  # det andet "det" er henførende
    ],
)
def test_correct_sentences_are_not_touched(text) -> None:
    assert apply(text, check(text)) == text


def test_the_new_rules_are_suggestions() -> None:
    text = "Vi prøver og hjælpe dem. Dem kommer i dag. Jeg ikke kan svømme."
    assert all(not c.safe for c in check(text))


@pytest.mark.parametrize(
    ("text", "fixed"),
    [
        ("Jeg købte æbler pærer og bananer.", "Jeg købte æbler, pærer og bananer."),
        ("Jeg har en hund en kat og en fisk.", "Jeg har en hund, en kat og en fisk."),
        ("Jeg kom hjem jeg var træt.", "Jeg kom hjem, jeg var træt."),
        ("Den bog jeg læste var god.", "Den bog jeg læste, var god."),
        ("Den film vi så i går var sjov.", "Den film vi så i går, var sjov."),
    ],
)
def test_commas_that_need_word_classes(text, fixed) -> None:
    assert apply(text, check(text)) == fixed


def test_relative_clause_with_startkomma() -> None:
    text = "Det hus der ligger ved søen er stort."
    with_comma = apply(text, check(text, options=Options(startkomma=True)))
    assert with_comma == "Det hus, der ligger ved søen, er stort."
