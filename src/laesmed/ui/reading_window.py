"""Vinduet, der viser teksten, mens den læses op. Ordet, der læses, lyser gult.

Vinduet tager ikke fokus fra elevens program, når det dukker op. Så skriver
diktering stadig det rigtige sted, og markeringen i dokumentet bliver stående.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import (
    QCloseEvent,
    QColor,
    QFont,
    QKeySequence,
    QShortcut,
    QTextBlockFormat,
    QTextCharFormat,
    QTextCursor,
)
from PySide6.QtWidgets import QCheckBox, QHBoxLayout, QPushButton, QTextEdit, QVBoxLayout, QWidget

from laesmed.i18n import tr
from laesmed.services.read_aloud import ReadingProgress
from laesmed.tts.word_timing import utf16_offset

SENTENCE_COLOR = QColor("#FFF4C2")  # lys gul: sætningen
WORD_COLOR = QColor("#FFD54A")  # gul: ordet
# Tekst på det gule er altid mørk. I et mørkt tema er teksten ellers hvid og kan ikke
# læses på den lyse baggrund.
HIGHLIGHT_TEXT_COLOR = QColor("#1A1A1A")
TEXT_POINT_SIZE = 20
LINE_HEIGHT = 150  # procent: luft mellem linjerne gør teksten lettere at følge
CLOSE_TEXT_LABEL = tr("Luk vinduet, når oplæsningen er færdig")
# Kun tekst på knappen: tegn som ⏸ og ▶ findes ikke i alle skrifttyper (på Windows
# leder Qt så alle skrifttyper igennem, og det tager et sekund første gang)
PAUSE_LABEL = tr("Pause")
RESUME_LABEL = tr("Fortsæt")
PAUSE_TIP = tr("Hold pause i oplæsningen (mellemrum)")
RESUME_TIP = tr("Fortsæt, hvor oplæsningen var (mellemrum)")


class ReadingWindow(QWidget):
    def __init__(
        self,
        stop: Callable[[], None],
        close_when_done: bool = False,
        on_close_when_done_changed: Callable[[bool], None] | None = None,
        toggle_pause: Callable[[], bool] | None = None,
    ) -> None:
        """`on_close_when_done_changed` gemmer valget, når eleven ændrer fluebenet.
        `toggle_pause` holder pause eller fortsætter og giver, om der holdes pause nu.
        """
        super().__init__()
        self.setWindowTitle(tr("LæsMed – teksten"))
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self._text = ""

        self.view = QTextEdit()
        self.view.setReadOnly(True)
        font = QFont(self.view.font())
        font.setPointSize(TEXT_POINT_SIZE)
        self.view.setFont(font)
        self.view.document().setDocumentMargin(16)

        self._stop = stop
        # Én knap: stop oplæsningen og luk vinduet (krydset i hjørnet gør det samme)
        self.close_button = QPushButton(tr("■  Stop og luk"))
        self.close_button.clicked.connect(self.close)

        # Samme valg som i indstillingerne, her hvor eleven ser, hvad det gør
        self.close_when_done = QCheckBox(CLOSE_TEXT_LABEL)
        self.close_when_done.setChecked(close_when_done)
        if on_close_when_done_changed is not None:
            self.close_when_done.toggled.connect(on_close_when_done_changed)

        # Pause og fortsæt, hvor oplæsningen var (også med mellemrum)
        self._toggle_pause = toggle_pause
        self.pause_button = QPushButton(PAUSE_LABEL)
        self.pause_button.setToolTip(PAUSE_TIP)
        self.pause_button.clicked.connect(self.toggle_pause)
        self.pause_button.setVisible(toggle_pause is not None)
        space = QShortcut(QKeySequence(Qt.Key.Key_Space), self)
        space.activated.connect(self.toggle_pause)

        buttons = QHBoxLayout()
        buttons.addWidget(self.close_when_done)
        buttons.addStretch()
        buttons.addWidget(self.pause_button)
        buttons.addWidget(self.close_button)
        layout = QVBoxLayout(self)
        layout.addWidget(self.view, 1)
        layout.addLayout(buttons)
        self.resize(640, 360)

    @property
    def text(self) -> str:
        return self._text

    def update_progress(self, progress: ReadingProgress) -> None:
        """Kaldes i Qt's hovedtråd for hver ændring i oplæsningen."""
        if progress.text is None:  # oplæsningen er slut
            self._show_paused(False)
            self.view.setExtraSelections([])
            if self.close_when_done.isChecked():
                self.hide()  # ikke close(): oplæsningen er allerede slut
            return
        if progress.text != self._text:
            self._show_paused(False)  # en ny oplæsning holder ikke pause
            self._set_text(progress.text)
        if not self.isVisible():
            self.show()
        self._highlight(progress.sentence, progress.word)

    def toggle_pause(self) -> None:
        if self._toggle_pause is not None:
            self._show_paused(self._toggle_pause())

    def _show_paused(self, paused: bool) -> None:
        self.pause_button.setText(RESUME_LABEL if paused else PAUSE_LABEL)
        self.pause_button.setToolTip(RESUME_TIP if paused else PAUSE_TIP)

    def set_close_when_done(self, enabled: bool) -> None:
        """Fra indstillingerne: vis det samme valg i vinduet (uden at gemme igen)."""
        self.close_when_done.blockSignals(True)
        self.close_when_done.setChecked(enabled)
        self.close_when_done.blockSignals(False)

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802 - Qt's navn
        """Lukkes vinduet (knappen eller krydset), stopper oplæsningen også."""
        self._stop()
        event.accept()

    def _set_text(self, text: str) -> None:
        self._text = text
        self.view.setPlainText(text)
        cursor = QTextCursor(self.view.document())
        cursor.select(QTextCursor.SelectionType.Document)
        block = QTextBlockFormat()
        block.setLineHeight(LINE_HEIGHT, QTextBlockFormat.LineHeightTypes.ProportionalHeight.value)
        cursor.mergeBlockFormat(block)
        self.view.moveCursor(QTextCursor.MoveOperation.Start)

    def _highlight(self, sentence: tuple[int, int] | None, word: tuple[int, int] | None) -> None:
        selections = []
        for span, color in ((sentence, SENTENCE_COLOR), (word, WORD_COLOR)):
            if span is None:
                continue
            selection = QTextEdit.ExtraSelection()
            selection.cursor = self._cursor(*span)
            fmt = QTextCharFormat()
            fmt.setBackground(color)
            fmt.setForeground(HIGHLIGHT_TEXT_COLOR)
            selection.format = fmt
            selections.append(selection)
        self.view.setExtraSelections(selections)
        current = word or sentence
        if current is not None:  # rul, så det, der læses, kan ses
            self.view.setTextCursor(self._cursor(current[1], current[1]))
            self.view.ensureCursorVisible()

    def _cursor(self, start: int, end: int) -> QTextCursor:
        cursor = QTextCursor(self.view.document())
        cursor.setPosition(utf16_offset(self._text, start))
        cursor.setPosition(utf16_offset(self._text, end), QTextCursor.MoveMode.KeepAnchor)
        return cursor
