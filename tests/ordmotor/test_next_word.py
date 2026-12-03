"""Ord, der ofte kommer efter hinanden: modellen og dens virkning på forslagene."""

import gzip
import json

import pytest

from laesmed.ordmotor.lexicon import load_entries
from laesmed.ordmotor.next_word import BUNDLED, MODEL_VERSION, load_model, write_model
from laesmed.ordmotor.predictor import Predictor


@pytest.fixture(scope="module")
def entries(tmp_path_factory):
    return load_entries(tmp_path_factory.mktemp("ord") / "ordliste.json")


@pytest.fixture(scope="module")
def predictor(entries) -> Predictor:
    return Predictor(entries)


def words(predictor: Predictor, typed: str, previous: str = "") -> list[str]:
    return [s.word for s in predictor.suggest(typed, previous=previous)]


def test_bundled_model_is_there_and_sensible() -> None:
    model = load_model()
    assert BUNDLED.exists()
    assert len(model) > 5000
    assert "har" in model["jeg"] and "er" in model["jeg"]
    assert all(0 < s <= 2.0 for followers in model.values() for s in followers.values())


def test_previous_word_lifts_the_likely_next_word(predictor) -> None:
    assert words(predictor, "h", "jeg")[0] in ("har", "havde")
    assert words(predictor, "sk", "jeg")[0] in ("skal", "skulle")
    # Det skrevne og det lydrette vinder stadig over det, der plejer at komme bagefter
    assert words(predictor, "sgole", "i")[0] == "skole"


def test_without_previous_word_nothing_changes(entries) -> None:
    plain = Predictor(entries, next_words={})
    with_model = Predictor(entries)
    for typed in ("h", "sk", "sgole", "vordan", "ka"):
        assert words(with_model, typed) == words(plain, typed)


def test_unknown_previous_word_changes_nothing(entries, predictor) -> None:
    plain = Predictor(entries, next_words={})
    assert words(predictor, "h", "xyzzy") == words(plain, "h")


def test_model_round_trip_and_bad_files(tmp_path) -> None:
    path = tmp_path / "model.json.gz"
    write_model(path, {"jeg": [("har", 1.2), ("er", 0.9)]}, "test")
    assert load_model(path) == {"jeg": {"har": 1.2, "er": 0.9}}
    # samme model giver samme fil (så git ikke ser en ændring uden grund)
    first = path.read_bytes()
    write_model(path, {"jeg": [("har", 1.2), ("er", 0.9)]}, "test")
    assert path.read_bytes() == first

    assert load_model(tmp_path / "mangler.json.gz") == {}
    (tmp_path / "skidt.json.gz").write_bytes(b"ikke gzip")
    assert load_model(tmp_path / "skidt.json.gz") == {}
    old = {"version": MODEL_VERSION + 1, "naeste": {"jeg": [["har", 1.0]]}}
    (tmp_path / "gammel.json.gz").write_bytes(gzip.compress(json.dumps(old).encode()))
    assert load_model(tmp_path / "gammel.json.gz") == {}
