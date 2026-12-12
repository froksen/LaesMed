"""Store, enkle valg med billeder: let at læse og let at forstå.

Byggeklodserne bruges i velkomstguiden og i indstillingsvinduet:
- Card: et kort, der kan klikkes på, med billede, overskrift og lidt tekst.
- CardRow: flere kort, hvor kun ét kan være valgt.
- YesNo: Ja (flueben) og Nej (kryds). Opfører sig som en QCheckBox.
- SettingRow: én indstilling på en linje: billede, overskrift, kort tekst og valget.
- StepDots: prikker for trin. choice_page: en side med én ting ad gangen.

Regler for udtrykket:
- Få ord, korte sætninger og faste linjeskift (\\n), aldrig setWordWrap.
- Stor tekst. Et billede eller en animation viser, hvad valget gør.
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
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from laesmed.i18n import tr
from laesmed.ui.colors import hint_style

YES_COLOR = "#2f855a"  # grøn
NO_COLOR = "#6b7280"  # neutral grå: nej er ikke en fejl


def use_surface(window: QWidget) -> None:
    """Én baggrund i hele vinduet: samme farve som kortene og animationerne.

    Ellers står hvide animationer og kort på en grå vinduesflade og ser ud som klistret på.
    Farven er Base fra paletten, så det også passer til mørkt tema.
    """
    pal = window.palette()
    pal.setColor(QPalette.ColorRole.Window, pal.color(QPalette.ColorRole.Base))
    window.setPalette(pal)
    window.setAutoFillBackground(True)


def _rgba(color: QColor, alpha: float) -> str:
    return f"rgba({color.red()}, {color.green()}, {color.blue()}, {round(alpha * 255)})"


def style_tabs(tabs: QTabWidget) -> None:
    """Faner, der ligner kortene: runde, tydelig kant, den valgte i fremhævningsfarven."""
    pal = tabs.palette()
    accent = pal.color(QPalette.ColorRole.Highlight)
    edge = pal.color(QPalette.ColorRole.Mid).name()
    base = pal.color(QPalette.ColorRole.Base).name()
    text = pal.color(QPalette.ColorRole.Text).name()
    tabs.setDocumentMode(True)  # ingen ramme om indholdet
    tabs.tabBar().setDrawBase(False)
    tabs.setStyleSheet(
        f"""
        QTabWidget::pane {{ border: none; }}
        QTabBar::tab {{
            background: {base};
            color: {text};
            border: 2px solid {edge};
            border-radius: 10px;
            padding: 7px 16px;
            margin: 4px 8px 8px 0;
            font-weight: bold;
        }}
        QTabBar::tab:selected {{
            background: {_rgba(accent, 0.12)};
            border: 3px solid {accent.name()};
            padding: 6px 15px;
        }}
        QTabBar::tab:hover:!selected {{ border-color: {accent.name()}; }}
        """
    )


def big_label(
    text: str,
    scale: float = 1.0,
    bold: bool = False,
    gray: bool = False,
    center: bool = True,
) -> QLabel:
    """Tekst i en given størrelse. Faste linjeskift (\\n), aldrig setWordWrap."""
    label = QLabel(text)
    if center:
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    font = label.font()
    font.setPointSizeF(font.pointSizeF() * scale)
    font.setBold(bold)
    label.setFont(font)
    if gray:
        label.setStyleSheet(hint_style())
    return label


class Mark(QWidget):
    """Et stort flueben (ja) eller kryds (nej)."""

    def __init__(self, yes: bool, size: int = 48) -> None:
        super().__init__()
        self.yes = yes
        self.size_px = size
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, _event) -> None:  # noqa: ANN001, D102
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.scale(self.size_px / 48, self.size_px / 48)  # tegnet til 48x48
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


class Picture(QWidget):
    """Et af LæsMeds ikoner som billede (fx knappen til mikrofonen)."""

    def __init__(self, name: str, size: int = 56) -> None:
        super().__init__()
        self.name = name
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, _event) -> None:  # noqa: ANN001, D102
        from laesmed.ui.scenes import icon

        p = QPainter(self)
        icon(self.name).paint(p, self.rect())
        p.end()


class Card(QAbstractButton):
    """Et stort valg, der kan klikkes på: billede øverst, overskrift og lidt tekst."""

    def __init__(
        self,
        title: str,
        text: str = "",
        top: QWidget | None = None,
        title_scale: float = 1.35,
        compact: bool = False,
    ) -> None:
        super().__init__()
        self.setCheckable(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(title)
        self.setAccessibleDescription(text.replace("\n", " "))
        col = QVBoxLayout(self)
        col.setContentsMargins(*((10, 8, 10, 8) if compact else (14, 12, 14, 12)))
        col.setSpacing(4 if compact else 6)
        if top is not None:
            col.addWidget(top, 0, Qt.AlignmentFlag.AlignHCenter)
        self.title = big_label(title, title_scale, bold=True)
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
        if not self.isEnabled():  # kan ikke vælges lige nu: tonet ned
            p.setOpacity(0.45)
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
    """To valg: Ja (flueben) og Nej (kryds). Opfører sig som en QCheckBox.

    compact: mindre kort, som i indstillingsvinduet, hvor der er flere på én fane.
    """

    def __init__(self, checked: bool, name: str, compact: bool = False) -> None:
        mark = 30 if compact else 48
        scale = 1.1 if compact else 1.35
        self.yes = Card(tr("Ja"), top=Mark(True, mark), title_scale=scale, compact=compact)
        self.no = Card(tr("Nej"), top=Mark(False, mark), title_scale=scale, compact=compact)
        super().__init__([self.yes, self.no], spacing=10 if compact else 16)
        self.yes.setAccessibleName(tr("Ja: {name}").format(name=name))
        self.no.setAccessibleName(tr("Nej: {name}").format(name=name))
        for card in self.cards:
            card.setMinimumWidth(80 if compact else 150)
        self.toggled = self.yes.toggled  # som QCheckBox.toggled
        self.setChecked(checked)

    def isChecked(self) -> bool:  # noqa: N802 (som Qt)
        return self.yes.isChecked()

    def setChecked(self, checked: bool) -> None:  # noqa: N802 (som Qt)
        (self.yes if checked else self.no).setChecked(True)


class SettingRow(QWidget):
    """Én indstilling: billede til venstre, overskrift og kort tekst, valget til højre.

    extras: mere under teksten, fx en knap eller en liste at vælge i.
    """

    PICTURE_WIDTH = 220  # samme bredde i alle rækker, så teksterne står på linje

    def __init__(
        self,
        title: str,
        text: str = "",
        picture: QWidget | None = None,
        control: QWidget | None = None,
        extras: tuple[QWidget, ...] = (),
    ) -> None:
        super().__init__()
        self.control = control
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 10, 14, 10)
        row.setSpacing(12)
        if picture is not None:  # uden billede: valget har selv billeder (kort)
            holder = QWidget()
            holder.setFixedWidth(self.PICTURE_WIDTH)
            hcol = QVBoxLayout(holder)
            hcol.setContentsMargins(0, 0, 0, 0)
            hcol.addWidget(picture, 0, Qt.AlignmentFlag.AlignCenter)
            row.addWidget(holder)
        col = QVBoxLayout()
        col.setSpacing(4)
        col.addStretch(1)
        self.title = big_label(title, 1.2, bold=True, center=False)
        col.addWidget(self.title)
        if text:
            self.text = big_label(text, center=False)
            col.addWidget(self.text)
        for extra in extras:
            col.addWidget(extra, 0, Qt.AlignmentFlag.AlignLeft)
        col.addStretch(1)
        row.addLayout(col, 1)
        if control is not None:
            row.addWidget(control, 0, Qt.AlignmentFlag.AlignVCenter)

    def paintEvent(self, _event) -> None:  # noqa: ANN001, D102
        pal = self.palette()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(pal.color(QPalette.ColorRole.Mid), 1))
        p.setBrush(pal.color(QPalette.ColorRole.Base))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 10, 10)
        p.end()


class StepDots(QWidget):
    """Prikker, der viser, hvor langt man er: én for hvert trin."""

    def __init__(self) -> None:
        super().__init__()
        self.count = 0
        self.current = 0
        self.setFixedHeight(16)

    def set_step(self, current: int, count: int) -> None:
        self.current, self.count = current, count
        self.setAccessibleName(
            tr("Trin {number} af {count}").format(number=current + 1, count=count)
        )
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
