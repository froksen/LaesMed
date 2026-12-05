"""Ordlisten, der følger med LæsMed (bygget på forhånd med Hunspell)."""

import json

import pytest

from laesmed.ordmotor import lexicon
from laesmed.ordmotor.lexicon import Entry


def test_bundled_list_matches_the_code() -> None:
    # Fejler den, er LEXICON_VERSION ændret: byg listen igen (workflowen "Ordliste")
    raw = json.loads(lexicon.BUNDLED.read_text(encoding="utf-8"))
    assert raw["version"] == lexicon.LEXICON_VERSION
    assert raw["hunspell"] is True
    assert "wordfreq" in raw["kilder"] and "Stavekontrolden" in raw["kilder"]


def test_bundled_list_is_filtered_and_keeps_names() -> None:
    words = {w for w, _ in json.loads(lexicon.BUNDLED.read_text(encoding="utf-8"))["words"]}
    assert {"København", "Aarhus", "Danmark", "skole", "hvordan"} <= words
    assert not {"københavn", "danmark", "the", "lol"} & words
    assert len(words) > 20_000


def test_bundled_list_is_used_without_building(tmp_path, monkeypatch) -> None:
    def must_not_build(*_):
        raise AssertionError("ordlisten følger med og skal ikke bygges hos eleven")

    monkeypatch.setattr(lexicon, "build_entries", must_not_build)
    monkeypatch.setattr(lexicon, "hunspell_command", lambda *_: None)  # som på elevens pc
    cache = tmp_path / "ordliste.json"
    entries = lexicon.load_entries(cache)
    assert "København" in {e.word for e in entries}
    assert not cache.exists()


@pytest.mark.parametrize("bundled", ["forkert version", "ufiltreret", "ødelagt"])
def test_unusable_bundled_list_falls_back_to_building(tmp_path, monkeypatch, bundled) -> None:
    file = tmp_path / "medfølger.json"
    if bundled == "ødelagt":
        file.write_text("{", encoding="utf-8")
    else:
        lexicon.write_entries(file, [Entry("gammel", 1.0)], filtered=bundled != "ufiltreret")
        if bundled == "forkert version":
            raw = json.loads(file.read_text(encoding="utf-8"))
            file.write_text(json.dumps(raw | {"version": -1}), encoding="utf-8")
    monkeypatch.setattr(lexicon, "BUNDLED", file)
    monkeypatch.setattr(lexicon, "build_entries", lambda *_: [Entry("ny", 5.0)])
    assert lexicon.load_entries(tmp_path / "cache.json") == [Entry("ny", 5.0)]


def test_written_list_can_be_read_back(tmp_path) -> None:
    entries = [Entry("København", 4.1), Entry("hus", 5.123)]
    file = tmp_path / "ordliste.json"
    lexicon.write_entries(file, entries, filtered=True)
    assert lexicon._read(file) == ([Entry("København", 4.1), Entry("hus", 5.12)], True)
    assert file.read_text(encoding="utf-8").count("\n") > len(entries)  # ét ord pr. linje
