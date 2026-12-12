"""Vinduet "Ret teksten": find fejl som nutids-r og komma, og ret dem.

Man kan arbejde på to måder:
- Én ad gangen: hver fejl vises (og kan læses op) med en kort forklaring. Ret eller
  Lad være.
- Alle på én gang: en liste med flueben. Ret de valgte.

Teksten kommer fra den markerede tekst (knappen med den røde pen) eller skrives og
indsættes i vinduet (menupunktet "Ret en tekst …"). Bagefter kan den kopieres, eller
den markerede tekst kan erstattes med den rettede.

Første gang spørger vinduet, hvilket komma man skriver med. Valget gemmes.
Reglerne ligger i laesmed.ordmotor.grammatik og findes kun på dansk indtil videre.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor, QGuiApplication, QTextCharFormat, QTextCursor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QStackedWidget,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from laesmed.config import (
    COMMA_UNSET,
    COMMA_WITH,
    COMMA_WITHOUT,
    GRAMMAR_ALL,
    GRAMMAR_ONE,
    Config,
)
from laesmed.i18n import tr
from laesmed.ordmotor import grammatik
from laesmed.ordmotor.grammatik import Correction, Options
from laesmed.tts.word_timing import utf16_offset as _utf16
from laesmed.ui.cards import Card, CardRow, big_label
from laesmed.ui.colors import hint_style
from laesmed.ui.reading_window import HIGHLIGHT_TEXT_COLOR, SENTENCE_COLOR

ERROR_COLOR = QColor("#dc2626")  # rød: fejl, der er sikre
SUGGESTION_COLOR = QColor("#d97706")  # orange: forslag
TEXT_POINT_SIZE = 16
ONLY_DANISH = tr("Ret teksten virker kun på dansk indtil videre.")
EDITED = tr("Du har ændret teksten.\nKlik på Tjek igen.")
NO_ERRORS = tr("Jeg fandt ingen fejl.")
ALL_DONE = tr("Færdig! Der er ikke flere fejl.")
PLACEHOLDER = tr("Skriv eller indsæt teksten her, og klik på Tjek teksten.")
LIVE_ERRORS = tr("Der er måske en fejl i sætningen.")
LIVE_OK = tr("Jeg fandt ingen fejl i sætningen.")
SENTENCE_ENDS = ".!?"
INSERT_DELAY_MS = 400
NOT_CHECKED = -2  # teksten er ikke tjekket endnu
EDITED_SINCE = (
    -1
)  # teksten er ændret siden sidste tjek  # så programmet, teksten kom fra, har fået fokus igen


@dataclass
class GrammarHooks:
    """Det, vinduet må bruge i det kørende program."""

    config: Config
    save_config: Callable[[Config], None]
    say: Callable[[str], object] | None = None  # læs forklaringen op (None: ingen stemme)
    insert: Callable[[str], None] | None = None  # skriv tekst i det aktive program
    selected_text: Callable[[], str | None] | None = None  # den markerede tekst


def preview(text: str, c: Correction) -> tuple[str, str]:
    """Rettelsen med de hele ord omkring: ("hjem", "hjem,") eller ("det det", "det")."""
    left = c.start
    while left > 0 and not text[left - 1].isspace():
        left -= 1
    if left == c.start and c.original[:1].isspace():  # " det" (dobbelt ord): tag ordet før
        while left > 0 and text[left - 1].isspace():
            left -= 1
        while left > 0 and not text[left - 1].isspace():
            left -= 1
    right = c.end
    while right < len(text) and not text[right].isspace():
        right += 1
    before = text[left:right]
    after = text[left : c.start] + c.replacement + text[c.end : right]
    return before.strip(), after.strip()


def spoken(text: str, c: Correction) -> str:
    """Det, der læses op om en rettelse."""
    before, after = preview(text, c)
    if c.rule.startswith("komma") or c.rule == "startkomma":
        word = re.sub(r"[,.]", "", before)
        return tr("{explanation} Efter {word}.").format(explanation=c.explanation, word=word)
    return tr("{explanation} {before} bliver til {after}.").format(
        explanation=c.explanation, before=before, after=after
    )


class GrammarWindow(QWidget):
    def __init__(self, hooks: GrammarHooks) -> None:
        super().__init__()
        self._hooks = hooks
        self._pending: list[Correction] = []
        self._index = 0
        self._found = NOT_CHECKED  # fejl fundet ved sidste tjek (EDITED_SINCE: ændret siden)
        self._updating = False  # teksten ændres af vinduet selv (ikke af eleven)
        self._from_selection = False
        self._live_message = ""  # svaret på den sidste sætning, der fik punktum
        self.setWindowTitle(tr("LæsMed – ret teksten"))
        font = self.font()
        font.setPointSizeF(font.pointSizeF() * 1.1)
        self.setFont(font)

        self._pages = QStackedWidget()
        self._pages.addWidget(self._comma_page())
        self._pages.addWidget(self._main_page())
        layout = QVBoxLayout(self)
        layout.addWidget(self._pages)
        self.resize(760, 600)

    # -- sider ------------------------------------------------------------------
    def _comma_page(self) -> QWidget:
        page = QWidget()
        col = QVBoxLayout(page)
        col.addStretch(1)
        col.addWidget(big_label(tr("Hvilket komma skriver du med?"), 1.5, bold=True))
        col.addWidget(
            big_label(tr("Begge dele er rigtigt dansk.\nSpørg din lærer, hvis du er i tvivl."))
        )
        col.addSpacing(8)
        self.comma_without = Card(tr("Uden startkomma"), tr("Jeg tror at du har ret."))
        self.comma_with = Card(tr("Med startkomma"), tr("Jeg tror, at du har ret."))
        row = CardRow([self.comma_without, self.comma_with])
        col.addWidget(row, 0, Qt.AlignmentFlag.AlignHCenter)
        self.comma_without.clicked.connect(lambda: self.choose_comma(COMMA_WITHOUT))
        self.comma_with.clicked.connect(lambda: self.choose_comma(COMMA_WITH))
        col.addSpacing(4)
        col.addWidget(
            big_label(
                tr("LæsMed husker dit valg.\nDu kan ændre det i indstillingerne."), 0.9, gray=True
            )
        )
        col.addStretch(2)
        return page

    def _main_page(self) -> QWidget:
        page = QWidget()
        col = QVBoxLayout(page)

        # Én ad gangen eller alle på én gang
        top = QHBoxLayout()
        self.mode_one = Card(tr("Én ad gangen"), title_scale=1.0)
        self.mode_all = Card(tr("Alle på én gang"), title_scale=1.0)
        top.addWidget(CardRow([self.mode_one, self.mode_all], spacing=8))
        (
            self.mode_all if self._hooks.config.grammar_mode == GRAMMAR_ALL else self.mode_one
        ).setChecked(True)
        self.mode_one.toggled.connect(self._mode_changed)
        top.addStretch(1)
        self.counter = QLabel()
        top.addWidget(self.counter)
        col.addLayout(top)

        # Hvad der kigges efter, og hvilket komma man skriver med (gemmes)
        checks = QWidget()
        grid = QGridLayout(checks)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.addWidget(QLabel(tr("Kig efter:")), 0, 0)
        self.kind_boxes: dict[str, QCheckBox] = {}
        skip = self._skipped()
        for i, (key, name) in enumerate(grammatik.categories("da")):
            box = QCheckBox(name)
            box.setChecked(key not in skip)
            box.toggled.connect(self._kinds_changed)
            self.kind_boxes[key] = box
            grid.addWidget(box, i // 3, 1 + i % 3)
        rows = (len(self.kind_boxes) + 2) // 3
        grid.addWidget(QLabel(tr("Komma:")), rows, 0)
        self.comma_choice = QComboBox()
        self.comma_choice.addItem(tr("Uden startkomma  (Jeg tror at du har ret.)"), COMMA_WITHOUT)
        self.comma_choice.addItem(tr("Med startkomma  (Jeg tror, at du har ret.)"), COMMA_WITH)
        self.comma_choice.setAccessibleName(tr("Komma"))
        self._show_comma(self._hooks.config.grammar_comma)
        self.comma_choice.currentIndexChanged.connect(self._comma_changed)
        grid.addWidget(self.comma_choice, rows, 1, 1, 3, Qt.AlignmentFlag.AlignLeft)
        grid.setColumnStretch(4, 1)
        col.addWidget(checks)

        self.editor = QTextEdit()
        self.editor.setAcceptRichText(False)
        self.editor.setPlaceholderText(PLACEHOLDER)
        font = self.editor.font()
        font.setPointSize(TEXT_POINT_SIZE)
        self.editor.setFont(font)
        self.editor.textChanged.connect(self._text_edited)
        col.addWidget(self.editor, 1)

        # Én ad gangen: kortet med fejlen
        self.one_panel = QFrame()
        self.one_panel.setFrameShape(QFrame.Shape.StyledPanel)
        pcol = QVBoxLayout(self.one_panel)
        head = QHBoxLayout()
        self.rule_title = big_label("", 1.2, bold=True, center=False)
        head.addWidget(self.rule_title, 1)
        self.speak_button = QPushButton(tr("▶  Læs op"))
        self.speak_button.clicked.connect(self.speak_current)
        self.speak_button.setVisible(self._hooks.say is not None)
        head.addWidget(self.speak_button)
        pcol.addLayout(head)
        self.change = big_label("", 1.4, center=False)
        pcol.addWidget(self.change)
        self.explanation = QLabel()
        pcol.addWidget(self.explanation)
        actions = QHBoxLayout()
        self.fix_button = QPushButton(tr("Ret"))
        self.fix_button.setDefault(True)
        self.fix_button.clicked.connect(self.fix_current)
        self.skip_button = QPushButton(tr("Lad være"))
        self.skip_button.clicked.connect(self.skip_current)
        self.fix_all_button = QPushButton()
        self.fix_all_button.clicked.connect(self.fix_all)
        for button in (self.fix_button, self.skip_button):
            button.setMinimumSize(110, 36)
            actions.addWidget(button)
        actions.addStretch(1)
        actions.addWidget(self.fix_all_button)
        pcol.addLayout(actions)
        col.addWidget(self.one_panel)

        # Alle på én gang: listen med flueben
        self.all_panel = QWidget()
        acol = QVBoxLayout(self.all_panel)
        acol.setContentsMargins(0, 0, 0, 0)
        self.list = QListWidget()
        self.list.setMaximumHeight(180)
        self.list.itemChanged.connect(self._update_fix_selected)
        acol.addWidget(self.list)
        self.fix_selected_button = QPushButton()
        self.fix_selected_button.clicked.connect(self.fix_selected)
        self.fix_selected_button.setMinimumHeight(36)
        acol.addWidget(self.fix_selected_button, 0, Qt.AlignmentFlag.AlignRight)
        col.addWidget(self.all_panel)

        # Beskeder: ingen fejl, færdig, ændret tekst, kun dansk
        self.status = big_label("", 1.2, center=False)
        col.addWidget(self.status)
        self.suggestion_note = QLabel(tr("Rød: fejl.  Orange: forslag – du bestemmer selv."))
        self.suggestion_note.setStyleSheet(hint_style())
        col.addWidget(self.suggestion_note)

        bottom = QHBoxLayout()
        self.check_button = QPushButton(tr("Tjek teksten"))
        self.check_button.clicked.connect(self.check)
        bottom.addWidget(self.check_button)
        bottom.addStretch(1)
        self.copy_button = QPushButton(tr("Kopiér"))
        self.copy_button.setToolTip(tr("Kopiér teksten, så du kan sætte den ind (Ctrl+V)"))
        self.copy_button.clicked.connect(self.copy)
        bottom.addWidget(self.copy_button)
        self.insert_button = QPushButton(tr("Sæt ind i stedet for det markerede"))
        self.insert_button.setToolTip(tr("Den markerede tekst i dit program bliver erstattet"))
        self.insert_button.clicked.connect(self.insert_back)
        bottom.addWidget(self.insert_button)
        close = QPushButton(tr("Luk"))
        close.clicked.connect(self.close)
        bottom.addWidget(close)
        for button in (self.check_button, self.copy_button, self.insert_button, close):
            button.setMinimumHeight(36)
        col.addLayout(bottom)
        return page

    # -- udefra -----------------------------------------------------------------
    def open_text(self, text: str, from_selection: bool) -> None:
        """Vis vinduet med en tekst (tom: eleven skriver eller indsætter selv)."""
        self._from_selection = from_selection and bool(text)
        self._found = NOT_CHECKED
        self._live_message = ""
        self._set_text(text)
        self._pending = []
        self.insert_button.setVisible(self._from_selection and self._hooks.insert is not None)
        if self._hooks.config.grammar_comma == COMMA_UNSET:
            self._pages.setCurrentIndex(0)
        else:
            self._pages.setCurrentIndex(1)
            if text:
                self.check()
            else:
                self._show_state()
        self.show()
        self.raise_()
        self.activateWindow()

    def choose_comma(self, comma: str) -> None:
        self._hooks.config.grammar_comma = comma
        self._hooks.save_config(self._hooks.config)
        self._show_comma(comma)
        self._pages.setCurrentIndex(1)
        if self.text:
            self.check()
        else:
            self._show_state()

    @property
    def text(self) -> str:
        return self.editor.toPlainText()

    @property
    def mode(self) -> str:
        return GRAMMAR_ONE if self.mode_one.isChecked() else GRAMMAR_ALL

    @property
    def pending(self) -> list[Correction]:
        return list(self._pending)

    # -- tjek og ret ------------------------------------------------------------
    def check(self) -> None:
        self._pending = self._find(self.text)
        self._found = len(self._pending)
        self._live_message = ""
        self._index = 0
        self._show_state()

    def fix_current(self) -> None:
        if self._pending:
            self._apply(self._pending.pop(self._index))
            self._after_step()

    def skip_current(self) -> None:
        if self._pending:
            self._pending.pop(self._index)
            self._after_step()

    def fix_all(self) -> None:
        for c in sorted(self._pending, key=lambda c: c.start, reverse=True):
            self._apply(c, shift=False)
        self._pending = []
        self._show_state()

    def fix_selected(self) -> None:
        chosen = [
            c
            for i, c in enumerate(self._pending)
            if self.list.item(i).checkState() == Qt.CheckState.Checked
        ]
        for c in sorted(chosen, key=lambda c: c.start, reverse=True):
            self._apply(c, shift=False)
        self._pending = []
        self._show_state()

    def speak_current(self) -> None:
        if self._hooks.say is not None and self._pending:
            self._hooks.say(spoken(self.text, self._pending[self._index]))

    def copy(self) -> None:
        QGuiApplication.clipboard().setText(self.text)
        self.status.setText(tr("Teksten er kopieret. Sæt den ind med Ctrl+V."))
        self.status.setVisible(True)

    def insert_back(self) -> None:
        """Skjul vinduet, og skriv den rettede tekst i stedet for den markerede."""
        insert = self._hooks.insert
        if insert is None:
            return
        text = self.text
        self.hide()
        QTimer.singleShot(INSERT_DELAY_MS, lambda: insert(text))

    # -- intern -----------------------------------------------------------------
    def _set_text(self, text: str) -> None:
        self._updating = True
        self.editor.setPlainText(text)
        self._updating = False

    def _apply(self, c: Correction, shift: bool = True) -> None:
        """Ret i teksten (kan fortrydes med Ctrl+Z), og flyt de andre rettelser."""
        self._updating = True
        cursor = QTextCursor(self.editor.document())
        cursor.setPosition(_utf16(self.text, c.start))
        cursor.setPosition(_utf16(self.text, c.end), QTextCursor.MoveMode.KeepAnchor)
        cursor.insertText(c.replacement)
        self._updating = False
        if shift:
            delta = len(c.replacement) - (c.end - c.start)
            self._pending = [_moved(p, delta) if p.start >= c.end else p for p in self._pending]

    def _after_step(self) -> None:
        self._index = min(self._index, max(0, len(self._pending) - 1))
        self._show_state()

    def _text_edited(self) -> None:
        if self._updating:
            return
        if self._pending:  # placeringerne passer ikke længere
            self._pending = []
            self._found = EDITED_SINCE
        if self._hooks.config.grammar_live:
            self._check_finished_sentence()
        self._show_state()

    def _find(self, text: str) -> list[Correction]:
        cfg = self._hooks.config
        options = Options(startkomma=cfg.grammar_comma == COMMA_WITH, skip=self._skipped())
        return grammatik.check(text, cfg.language, options)

    def _check_finished_sentence(self) -> None:
        """Har eleven lige sat punktum (eller ! eller ?)? Så tjekkes sætningen, og vinduet
        siger, om der måske er fejl i den. Ikke hvilke: eleven tjekker selv bagefter."""
        if not grammatik.is_supported(self._hooks.config.language):
            return
        cursor = QTextCursor(self.editor.document())
        cursor.setPosition(self.editor.textCursor().position(), QTextCursor.MoveMode.KeepAnchor)
        before = cursor.selectedText().replace("\u2029", "\n")  # Qt skriver afsnit som U+2029
        end = len(before)
        # Kun det tegn, der lige er skrevet, og ikke "..." eller "?!" (et tegn til)
        if not before or before[-1] not in SENTENCE_ENDS or before[-2:-1] in tuple(SENTENCE_ENDS):
            return
        start = max(before.rfind(mark, 0, end - 1) for mark in SENTENCE_ENDS + "\n") + 1
        if not before[start:end].strip(SENTENCE_ENDS + " \n"):
            return
        found = [c for c in self._find(self.text) if start <= c.start < end]
        self._live_message = LIVE_ERRORS if found else LIVE_OK
        if found and self._hooks.say is not None:
            self._hooks.say(LIVE_ERRORS)

    def _skipped(self) -> frozenset[str]:
        cfg = self._hooks.config
        return grammatik.skipped(cfg.language, cfg.grammar_skip, cfg.grammar_chosen)

    def _kinds_changed(self) -> None:
        # Slået fra som standard: gem det, der er valgt. Ellers: gem det, der er fravalgt
        off = grammatik.off_by_default("da")
        boxes = self.kind_boxes.items()
        self._hooks.config.grammar_skip = [
            k for k, b in boxes if k not in off and not b.isChecked()
        ]
        self._hooks.config.grammar_chosen = [k for k, b in boxes if k in off and b.isChecked()]
        self._hooks.save_config(self._hooks.config)
        self._recheck()

    def _show_comma(self, comma: str) -> None:
        """Vis kommaet i listen (uden at gemme). Ikke valgt endnu: uden startkomma."""
        self.comma_choice.blockSignals(True)
        self.comma_choice.setCurrentIndex(1 if comma == COMMA_WITH else 0)
        self.comma_choice.blockSignals(False)

    def _comma_changed(self) -> None:
        self._hooks.config.grammar_comma = str(self.comma_choice.currentData())
        self._hooks.save_config(self._hooks.config)
        self._recheck()

    def _recheck(self) -> None:
        """Nye valg: tjek teksten igen, hvis den er tjekket (og ikke ændret siden)."""
        if self._found > 0 or (self._found == 0 and self.text.strip()):
            self.check()

    def _mode_changed(self) -> None:
        self._hooks.config.grammar_mode = self.mode
        self._hooks.save_config(self._hooks.config)
        self._show_state()

    def _show_state(self) -> None:
        supported = grammatik.is_supported(self._hooks.config.language)
        pending = bool(self._pending)
        one = self.mode == GRAMMAR_ONE
        self.one_panel.setVisible(supported and pending and one)
        self.all_panel.setVisible(supported and pending and not one)
        self.suggestion_note.setVisible(supported and pending)
        self.check_button.setEnabled(supported)
        checked = self._found not in (0, NOT_CHECKED)
        self.check_button.setText(tr("Tjek igen") if checked else tr("Tjek teksten"))
        message = ""
        if not supported:
            message = ONLY_DANISH
        elif self._live_message and not pending:
            message = self._live_message
        elif self._found == EDITED_SINCE:
            message = EDITED
        elif not pending and self._found > 0:
            message = ALL_DONE
        elif not pending and self.text.strip() and self._found == 0:
            message = NO_ERRORS
        self.status.setText(message)
        self.status.setVisible(bool(message))
        self.counter.setText(
            tr("{number} af {count}").format(number=self._index + 1, count=len(self._pending))
            if pending and one
            else ""
        )
        if pending and one:
            self._show_current()
        elif pending:
            self._fill_list()
        self._underline()

    def _show_current(self) -> None:
        c = self._pending[self._index]
        before, after = preview(self.text, c)
        self.rule_title.setText(
            c.title if c.safe else tr("{title} (forslag)").format(title=c.title)
        )
        self.change.setText(f"{before}  →  {after}" if after else f"{before}  →  {tr('(fjern)')}")
        self.explanation.setText(c.explanation)
        n = len(self._pending)
        self.fix_all_button.setText(tr("Ret alle {n}").format(n=n) if n > 1 else tr("Ret alle"))
        self.fix_all_button.setVisible(n > 1)
        cursor = QTextCursor(self.editor.document())
        cursor.setPosition(_utf16(self.text, c.start))
        self.editor.setTextCursor(cursor)
        self.editor.ensureCursorVisible()

    def _fill_list(self) -> None:
        self.list.blockSignals(True)
        self.list.clear()
        for c in self._pending:
            before, after = preview(self.text, c)
            kind = "" if c.safe else tr("  (forslag)")
            item = QListWidgetItem(
                f"{before}  →  {after or tr('(fjern)')}     {c.explanation}{kind}"
            )
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Checked)
            item.setToolTip(c.explanation)
            self.list.addItem(item)
        self.list.blockSignals(False)
        self._update_fix_selected()

    def _update_fix_selected(self) -> None:
        n = sum(
            self.list.item(i).checkState() == Qt.CheckState.Checked
            for i in range(self.list.count())
        )
        self.fix_selected_button.setText(tr("Ret de valgte ({n})").format(n=n))
        self.fix_selected_button.setEnabled(n > 0)

    def _underline(self) -> None:
        """Understreg fejlene (rød) og forslagene (orange). Den aktuelle lyser gult."""
        selections = []
        text = self.text
        for i, c in enumerate(self._pending):
            selection = QTextEdit.ExtraSelection()
            cursor = QTextCursor(self.editor.document())
            start, end = c.start, max(c.end, c.start + 1)
            if c.end == c.start or not text[c.start : c.end].strip():  # komma, mellemrum
                start, end = max(0, c.start - 1), min(len(text), c.end + 1)
            cursor.setPosition(_utf16(text, start))
            cursor.setPosition(_utf16(text, end), QTextCursor.MoveMode.KeepAnchor)
            selection.cursor = cursor
            fmt = QTextCharFormat()
            fmt.setUnderlineStyle(QTextCharFormat.UnderlineStyle.WaveUnderline)
            fmt.setUnderlineColor(ERROR_COLOR if c.safe else SUGGESTION_COLOR)
            if i == self._index and self.mode == GRAMMAR_ONE:
                fmt.setBackground(SENTENCE_COLOR)
                fmt.setForeground(HIGHLIGHT_TEXT_COLOR)
            selection.format = fmt
            selections.append(selection)
        self.editor.setExtraSelections(selections)


def _moved(c: Correction, delta: int) -> Correction:
    from dataclasses import replace

    return replace(c, start=c.start + delta, end=c.end + delta)
