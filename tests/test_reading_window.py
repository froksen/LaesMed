"""Vinduet, der viser teksten, mens den læses op."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication  # noqa: E402

from laesmed.services.read_aloud import ReadingProgress  # noqa: E402
from laesmed.ui.reading_window import SENTENCE_COLOR, WORD_COLOR, ReadingWindow  # noqa: E402

TEXT = "😀 Hunden løb hjem. Den var træt!"


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def highlighted(window: ReadingWindow) -> list[tuple[str, str]]:
    """(fremhævet tekst, farve) for hver fremhævning."""
    return [
        (s.cursor.selectedText(), s.format.background().color().name().upper())
        for s in window.view.extraSelections()
    ]


def test_window_appears_and_highlights_sentence_and_word(app) -> None:
    stops = []
    w = ReadingWindow(stop=lambda: stops.append(1))
    assert not w.isVisible()
    sentence = (TEXT.index("Hunden"), TEXT.index("Den") - 1)
    word = (TEXT.index("løb"), TEXT.index("løb") + 3)
    w.update_progress(ReadingProgress(TEXT))
    assert w.isVisible()
    assert w.view.toPlainText() == TEXT
    w.update_progress(ReadingProgress(TEXT, sentence, word))
    # Emoji fylder to tegn i Qt: fremhævningen må ikke rykke
    assert highlighted(w) == [
        ("Hunden løb hjem.", SENTENCE_COLOR.name().upper()),
        ("løb", WORD_COLOR.name().upper()),
    ]
    w.close_button.click()  # én knap: stop og luk
    assert stops == [1]
    assert not w.isVisible()


def test_end_of_reading_keeps_the_text_and_removes_highlight(app) -> None:
    w = ReadingWindow(stop=lambda: None)
    w.update_progress(ReadingProgress(TEXT, (0, 5), (0, 1)))
    w.update_progress(ReadingProgress(None))
    assert w.view.toPlainText() == TEXT
    assert highlighted(w) == []


def test_only_one_button_and_closing_stops_reading(app) -> None:
    from PySide6.QtWidgets import QPushButton

    stops = []
    w = ReadingWindow(stop=lambda: stops.append(1))
    assert [b.text() for b in w.findChildren(QPushButton)] == ["■  Stop og luk"]
    w.update_progress(ReadingProgress(TEXT))
    w.close()  # som krydset i hjørnet
    assert stops == [1]


def test_closed_window_comes_back_with_the_next_text(app) -> None:
    w = ReadingWindow(stop=lambda: None)
    w.update_progress(ReadingProgress("Første tekst."))
    w.hide()
    w.update_progress(ReadingProgress("Anden tekst."))
    assert w.isVisible()
    assert w.text == "Anden tekst."
