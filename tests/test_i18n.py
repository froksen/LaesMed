"""Oversættelse af brugerfladen (laesmed.i18n og scripts/oversaettelser.py)."""

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

from laesmed import i18n

ROOT = Path(__file__).parent.parent
spec = importlib.util.spec_from_file_location("oversaettelser", ROOT / "scripts/oversaettelser.py")
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)


@pytest.fixture
def translations(tmp_path, monkeypatch):
    monkeypatch.setattr(i18n, "TRANSLATIONS", tmp_path)
    i18n.reset()
    yield tmp_path
    i18n.reset()


def test_danish_without_a_translation(translations, monkeypatch) -> None:
    monkeypatch.setenv("LAESMED_UI_SPROG", "en")
    assert i18n.tr("Luk") == "Luk"


def test_translated_text_is_used(translations, monkeypatch) -> None:
    texts = {"Luk": ["a.py"], "Side {done}\naf {total}": ["a.py"], "Gem": ["b.py"]}
    done = {"Luk": "Close", "Side {done}\naf {total}": "Page {done}\nof {total}"}
    path = translations / "laesmed_en.ts"
    tool.write_ts(path, "en", texts, done)
    assert tool.read_translations(path) == done  # bevares, når filen opdateres
    tool.build(path)
    monkeypatch.setenv("LAESMED_UI_SPROG", "en")
    i18n.reset()
    assert i18n.tr("Luk") == "Close"
    assert i18n.tr("Side {done}\naf {total}").format(done=1, total=2) == "Page 1\nof 2"
    assert i18n.tr("Gem") == "Gem"  # ikke oversat endnu: dansk
    monkeypatch.setenv("LAESMED_UI_SPROG", "da")
    i18n.reset()
    assert i18n.tr("Luk") == "Luk"


def test_names_in_braces_must_match() -> None:
    assert tool.wrong_fields({"Side {a}": "Page {b}", "{a} af {b}": "{b}: {a}"}) == ["Side {a}"]


def test_files_are_up_to_date() -> None:
    """Fejler den: kør `uv run python scripts/oversaettelser.py opdater`."""
    texts = tool.find_texts()  # fejler, hvis tr() får andet end en fast tekst
    files = list(i18n.TRANSLATIONS.glob("laesmed_*.ts"))
    assert files
    for path in files:
        sources = {m.findtext("source") for m in tool.ET.parse(path).getroot().iter("message")}
        assert sources == set(texts), path.name
        assert tool.wrong_fields(tool.read_translations(path)) == []


def test_tr_works_without_qt() -> None:
    """Ordforslag på Linux kører i systemets Python, som ikke har PySide6."""
    code = (
        "import sys; sys.modules['PySide6'] = None\n"
        "from laesmed.languages import DANISH\nassert DANISH.name == 'Dansk'"
    )
    subprocess.run([sys.executable, "-c", code], check=True)
