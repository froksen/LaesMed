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
    shown = [b.text() for b in w.findChildren(QPushButton) if not b.isHidden()]
    assert shown == ["■  Stop og luk"]  # uden pause (fx i tests): kun stop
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


def test_window_stays_open_after_reading_by_default(app) -> None:
    w = ReadingWindow(stop=lambda: None)
    assert w.close_when_done.isChecked() is False
    w.update_progress(ReadingProgress(TEXT))
    w.update_progress(ReadingProgress(None))
    assert w.isVisible()


def test_window_closes_itself_after_reading_when_chosen(app) -> None:
    stops = []
    w = ReadingWindow(stop=lambda: stops.append(1), close_when_done=True)
    w.update_progress(ReadingProgress(TEXT))
    w.update_progress(ReadingProgress(None))
    assert not w.isVisible()
    assert stops == []  # oplæsningen var allerede slut


def test_checkbox_in_the_window_is_saved_and_settings_update_it(app) -> None:
    saved = []
    w = ReadingWindow(stop=lambda: None, on_close_when_done_changed=saved.append)
    w.close_when_done.click()  # eleven sætter fluebenet i vinduet
    assert saved == [True]
    w.set_close_when_done(False)  # ændret i indstillingerne
    assert w.close_when_done.isChecked() is False
    assert saved == [True]  # ikke gemt igen


def _contrast(a, b) -> float:
    def lum(c) -> float:
        def ch(v: float) -> float:
            return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

        return 0.2126 * ch(c.redF()) + 0.7152 * ch(c.greenF()) + 0.0722 * ch(c.blueF())

    light, dark = sorted((lum(a), lum(b)), reverse=True)
    return (light + 0.05) / (dark + 0.05)


def test_highlighted_text_is_dark_so_it_can_be_read_in_a_dark_theme(app) -> None:
    """Med et mørkt tema er teksten hvid. På det lyse gule kunne den ikke læses."""
    from laesmed.ui.reading_window import HIGHLIGHT_TEXT_COLOR

    w = ReadingWindow(stop=lambda: None)
    w.update_progress(ReadingProgress(TEXT, (2, 18), (2, 8)))
    for selection in w.view.extraSelections():
        text = selection.format.foreground().color()
        background = selection.format.background().color()
        assert text == HIGHLIGHT_TEXT_COLOR
        assert _contrast(text, background) >= 7  # WCAG AAA for almindelig tekst
    w.close()


def test_pause_button_and_space_pause_and_resume(app) -> None:
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    from laesmed.ui.reading_window import PAUSE_LABEL, RESUME_LABEL

    state = {"paused": False}

    def toggle() -> bool:
        state["paused"] = not state["paused"]
        return state["paused"]

    w = ReadingWindow(stop=lambda: None, toggle_pause=toggle)
    w.update_progress(ReadingProgress(TEXT))
    assert not w.pause_button.isHidden() and w.pause_button.text() == PAUSE_LABEL
    w.pause_button.click()
    assert state["paused"] and w.pause_button.text() == RESUME_LABEL
    w.activateWindow()  # eleven har klikket i vinduet
    assert QTest.qWaitForWindowActive(w, 1000)
    w.view.setFocus()
    QTest.keyClick(w.view, Qt.Key.Key_Space)  # mellemrum: fortsæt
    assert not state["paused"] and w.pause_button.text() == PAUSE_LABEL
    w.pause_button.click()
    w.update_progress(ReadingProgress(None))  # oplæsningen er slut: knappen nulstilles
    assert w.pause_button.text() == PAUSE_LABEL
    w.close()


def test_pause_label_has_no_rare_symbols() -> None:
    """Tegn som ⏸ findes ikke i Windows' standardskrift og gør vinduet langsomt."""
    from laesmed.ui.reading_window import PAUSE_LABEL, RESUME_LABEL

    assert all(ch.isalpha() for ch in PAUSE_LABEL + RESUME_LABEL)
