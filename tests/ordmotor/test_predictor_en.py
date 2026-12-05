"""Engelske ordforslag: lydret stavning som på dansk, britisk stavning og ingen danske ord."""

from pathlib import Path

import pytest

from laesmed.ordmotor.languages import ENGLISH, word_language
from laesmed.ordmotor.lexicon import bundled_path, load_entries
from laesmed.ordmotor.phonetic import english_key
from laesmed.ordmotor.predictor import Predictor, load_spellings

CORPUS = Path(__file__).with_name("fejlkorpus_en.tsv")


def corpus() -> list[tuple[str, str]]:
    rows = []
    for line in CORPUS.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            typed, expected = line.split("\t")
            rows.append((typed, expected))
    return rows


@pytest.fixture(scope="module")
def predictor(tmp_path_factory) -> Predictor:
    cache = tmp_path_factory.mktemp("ord") / "ordliste_en.json"
    return Predictor(load_entries(cache, ENGLISH), language=ENGLISH)


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("becos", "because"),
        ("frend", "friend"),
        ("nite", "night"),
        ("fone", "phone"),
        ("skool", "school"),
        ("wen", "when"),
        ("rite", "write"),
        ("no", "know"),
        ("tuff", "tough"),
        ("laff", "laugh"),
        ("hapy", "happy"),
        ("ofen", "often"),
    ],
)
def test_sounds_alike(a: str, b: str) -> None:
    assert english_key(a) == english_key(b)


def test_short_words_keep_their_sound() -> None:
    assert english_key("mum") != english_key("my")


def test_error_corpus_hit_rate(predictor: Predictor) -> None:
    rows = corpus()
    misses = []
    top1 = 0
    for typed, expected in rows:
        words = [s.word.lower() for s in predictor.suggest(typed, n=5)]
        if words[:1] == [expected]:
            top1 += 1
        if expected not in words:
            misses.append(f"{typed} → {expected}: {words}")
    print(f"\nTop-1: {top1}/{len(rows)}  Top-5: {len(rows) - len(misses)}/{len(rows)}")
    print("\n".join(misses))
    assert 1 - len(misses) / len(rows) >= 0.9, "\n".join(misses)
    # December 2026: 88 af 104 som første forslag, 103 af 104 blandt de fem
    assert top1 / len(rows) >= 0.8, f"Kun {top1} af {len(rows)} rigtige som første forslag"


def test_bundled_english_list_follows() -> None:
    assert bundled_path(ENGLISH).name == "ordliste_en.json"
    assert bundled_path(ENGLISH).is_file()


def test_british_spelling(predictor: Predictor) -> None:
    assert predictor.knows("colour") and not predictor.knows("color")
    assert predictor.knows("favourite") and not predictor.knows("favorite")


def test_i_is_capital(predictor: Predictor) -> None:
    words = [s.word for s in predictor.suggest("i", n=5)]
    assert "I" in words and "i" not in words


def test_no_danish_words(predictor: Predictor) -> None:
    for word in ("skole", "hvordan", "også", "jeg"):
        assert not predictor.knows(word)


def test_known_spellings_are_in_the_word_list(predictor: Predictor) -> None:
    missing = [w for w in load_spellings(ENGLISH.spellings) if not predictor.knows(w)]
    assert missing == []


def test_unknown_language_gives_danish() -> None:
    assert word_language("xx").code == "da"
