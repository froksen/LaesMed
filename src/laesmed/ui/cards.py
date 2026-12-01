"""Store, enkle valg med billeder: let at læse og let at forstå.

Byggeklodserne bruges i velkomstguiden og er lavet, så indstillingsvinduet kan bruge de
samme: et kort, der kan klikkes på (Card), Ja/Nej med flueben og kryds (YesNo), prikker
for trin (StepDots) og en side med én ting ad gangen (choice_page).

Regler for udtrykket:
- Få ord, korte sætninger og faste linjeskift (\\n), aldrig setWordWrap.
- Stor, centreret tekst. Et billede eller en animation viser, hvad valget gør.
- Det valgte kort har en tyk kant i fremhævningsfarven. Med tastaturet vises en stiplet
  ramme. Farverne kommer fra Qt-paletten, så lyst og mørkt tema virker.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPalette, QPen, QPolygonF
from PySide6.QtWidgets import (
    QAbstractButton,
    QButtonGroup,
    QHBoxLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)

YES_COLOR = "#2f855a"  # grøn
NO_COLOR = "#6b7280"  # neutral grå: nej er ikke en fejl


def big_label(text: str, scale: float = 1.0, bold: bool = False, gray: bool = False) -> QLabel:
    """Centreret tekst i en given størrelse. Faste linjeskift (\\n), aldrig setWordWrap."""
    label = QLabel(text)
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    font = label.font()
    font.setPointSizeF(font.pointSizeF() * scale)
    font.setBold(bold)
    label.setFont(font)
    if gray:
        label.setStyleSheet("color: gray")
    return label


class Mark(QWidget):
    """Et stort flueben (ja) eller kryds (nej)."""

    def __init__(self, yes: bool) -> None:
        super().__init__()
        self.yes = yes
        self.setFixedSize(48, 48)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, _event) -> None:  # noqa: ANN001, D102
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(YES_COLOR if self.yes else NO_COLOR))
        p.drawEllipse(QRectF(2, 2, 44, 44))
        pen = QPen(QColor("white"), 5)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        if self.yes:
            p.drawPolyline(QPolygonF([QPointF(14, 24), QPointF(21, 31), QPointF(34, 17)]))
        else:
            p.drawLine(QPointF(16, 16), QPointF(32, 32))
            p.drawLine(QPointF(32, 16), QPointF(16, 32))
        p.end()


class Card(QAbstractButton):
    """Et stort valg, der kan klikkes på: billede øverst, overskrift og lidt tekst."""

    def __init__(self, title: str, text: str = "", top: QWidget | None = None) -> None:
        super().__init__()
        self.setCheckable(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(title)
        self.setAccessibleDescription(text.replace("\n", " "))
        col = QVBoxLayout(self)
        col.setContentsMargins(14, 12, 14, 12)
        col.setSpacing(6)
        if top is not None:
            col.addWidget(top, 0, Qt.AlignmentFlag.AlignHCenter)
        self.title = big_label(title, 1.35, bold=True)
        col.addWidget(self.title)
        if text:
            col.addWidget(big_label(text))
        for child in self.findChildren(QLabel):  # klik på teksten går til kortet
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def sizeHint(self) -> QSize:  # noqa: D102
        return self.layout().sizeHint()

    def minimumSizeHint(self) -> QSize:  # noqa: D102
        return self.layout().minimumSize()

    def paintEvent(self, _event) -> None:  # noqa: ANN001, D102
        pal = self.palette()
        accent = pal.color(QPalette.ColorRole.Highlight)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        chosen = self.isChecked()
        fill = QColor(accent)
        fill.setAlphaF(0.12)
        p.setBrush(fill if chosen else pal.color(QPalette.ColorRole.Base))
        p.setPen(
            QPen(accent if chosen else pal.color(QPalette.ColorRole.Mid), 4 if chosen else 1.5)
        )
        p.drawRoundedRect(QRectF(self.rect()).adjusted(2, 2, -2, -2), 12, 12)
        if self.hasFocus():  # med tastaturet: vis, hvor man er
            p.setPen(QPen(accent, 1.5, Qt.PenStyle.DashLine))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(QRectF(self.rect()).adjusted(7, 7, -7, -7), 9, 9)
        p.end()


class CardRow(QWidget):
    """Flere kort ved siden af hinanden, hvor kun ét kan være valgt."""

    def __init__(self, cards: list[Card], spacing: int = 12) -> None:
        super().__init__()
        self.cards = cards
        self.group = QButtonGroup(self)
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(spacing)
        for card in cards:
            self.group.addButton(card)
            row.addWidget(card)


class YesNo(CardRow):
    """To store valg: Ja (flueben) og Nej (kryds). Opfører sig som en QCheckBox."""

    def __init__(self, checked: bool, name: str) -> None:
        self.yes = Card("Ja", top=Mark(True))
        self.no = Card("Nej", top=Mark(False))
        super().__init__([self.yes, self.no], spacing=16)
        self.yes.setAccessibleName(f"Ja: {name}")
        self.no.setAccessibleName(f"Nej: {name}")
        for card in self.cards:
            card.setMinimumWidth(150)
        self.toggled = self.yes.toggled  # som QCheckBox.toggled
        self.setChecked(checked)

    def isChecked(self) -> bool:  # noqa: N802 (som Qt)
        return self.yes.isChecked()

    def setChecked(self, checked: bool) -> None:  # noqa: N802 (som Qt)
        (self.yes if checked else self.no).setChecked(True)


class StepDots(QWidget):
    """Prikker, der viser, hvor langt man er: én for hvert trin."""

    def __init__(self) -> None:
        super().__init__()
        self.count = 0
        self.current = 0
        self.setFixedHeight(16)

    def set_step(self, current: int, count: int) -> None:
        self.current, self.count = current, count
        self.setAccessibleName(f"Trin {current + 1} af {count}")
        self.update()

    def paintEvent(self, _event) -> None:  # noqa: ANN001, D102
        pal = self.palette()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        gap = 18
        x = (self.width() - (self.count - 1) * gap) / 2
        for i in range(self.count):
            role = QPalette.ColorRole.Highlight if i <= self.current else QPalette.ColorRole.Mid
            p.setBrush(pal.color(role))
            r = 6 if i == self.current else 4
            p.drawEllipse(QRectF(x + i * gap - r, 8 - r, 2 * r, 2 * r))
        p.end()


def choice_page(title: str, lead: str, *widgets: QWidget, note: str = "") -> QWidget:
    """Én ting ad gangen: overskrift, kort tekst, billede og valg, evt. en lille note."""
    page = QWidget()
    col = QVBoxLayout(page)
    col.setSpacing(10)
    col.addStretch(1)
    col.addWidget(big_label(title, 1.6, bold=True))
    if lead:
        col.addWidget(big_label(lead, 1.1))
    col.addSpacing(6)
    for widget in widgets:
        col.addWidget(widget, 0, Qt.AlignmentFlag.AlignHCenter)
    if note:
        col.addSpacing(4)
        col.addWidget(big_label(note, 0.9, gray=True))
    col.addStretch(2)
    return page
