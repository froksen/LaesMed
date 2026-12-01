"""Små animationer, der med billeder viser, hvad et valg gør.

Bruges i velkomstguiden og kan bruges i indstillingerne.

Hver animation er en løkke på nogle sekunder og kører kun, mens den kan ses. Alt
tegnes med QPainter i farverne fra Qt-paletten, så det passer til lyst og mørkt tema.
"""

from __future__ import annotations

import math
from functools import cache
from importlib.resources import as_file, files

from PySide6.QtCore import QElapsedTimer, QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QIcon,
    QPainter,
    QPalette,
    QPen,
    QPolygonF,
)
from PySide6.QtWidgets import QWidget

FRAME_MS = 40  # 25 billeder i sekundet er rigeligt


@cache
def _app_icon() -> QIcon:
    with as_file(files("laesmed.ui").joinpath("icons", "laesmed.svg")) as path:
        icon = QIcon(str(path))
        icon.addPixmap(icon.pixmap(128, 128))  # mens filen findes
    return icon


def _between(f: float, start: float, end: float) -> float:
    """Hvor langt (0-1) f er nået fra start til slut."""
    return max(0.0, min(1.0, (f - start) / (end - start)))


class Scene(QWidget):
    """En lille animation. Underklasser tegner i draw(p, f), hvor f går fra 0 til 1."""

    PERIOD = 4000  # ms for én gennemgang
    SIZE = (200, 110)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(*self.SIZE)
        # Klik går videre til kortet, animationen sidder i
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._clock = QElapsedTimer()
        self._timer = QTimer(self)
        self._timer.setInterval(FRAME_MS)
        self._timer.timeout.connect(self.update)
        self.frozen_at: int | None = None  # fast tidspunkt (ms), fx til skærmbilleder

    @property
    def running(self) -> bool:
        return self._timer.isActive()

    def showEvent(self, event) -> None:  # noqa: ANN001, D102
        self._clock.start()
        self._timer.start()
        super().showEvent(event)

    def hideEvent(self, event) -> None:  # noqa: ANN001, D102
        self._timer.stop()  # bruger ingen strøm, når den ikke ses
        super().hideEvent(event)

    def freeze(self, ms: int) -> None:
        self.frozen_at = ms
        self.update()

    def elapsed(self) -> int:
        if self.frozen_at is not None:
            return self.frozen_at
        return self._clock.elapsed() if self._clock.isValid() else 0

    def paintEvent(self, _event) -> None:  # noqa: ANN001, D102
        pal = self.palette()
        self.ink = pal.color(QPalette.ColorRole.Text)
        self.accent = pal.color(QPalette.ColorRole.Highlight)
        self.paper = pal.color(QPalette.ColorRole.Base)
        self.edge = pal.color(QPalette.ColorRole.Mid)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.draw(p, (self.elapsed() % self.PERIOD) / self.PERIOD)
        p.end()

    def draw(self, p: QPainter, f: float) -> None:
        raise NotImplementedError

    # -- byggeklodser ------------------------------------------------------------
    def soft(self, alpha: float) -> QColor:
        color = QColor(self.accent)
        color.setAlphaF(alpha)
        return color

    def text_font(self, scale: float = 1.0) -> QFont:
        font = QFont(self.font())
        font.setPointSizeF(font.pointSizeF() * scale)
        return font

    def sheet(self, p: QPainter, rect: QRectF) -> None:
        """Et stykke papir, som teksten står på."""
        p.setPen(QPen(self.edge, 1))
        p.setBrush(self.paper)
        p.drawRoundedRect(rect, 8, 8)

    def text(
        self,
        p: QPainter,
        area: QRectF,
        text: str,
        marked: set[int] | None = None,
        caret: bool = False,
        scale: float = 1.0,
        draw: bool = True,
    ) -> list[QRectF]:
        """Tekst med ombrydning. Ordene i marked får en farvet baggrund.

        draw=False: tegn ikke, men giv ordenes placering.
        """
        font = self.text_font(scale)
        fm = QFontMetricsF(font)
        space = fm.horizontalAdvance(" ")
        line_height = fm.height() * 1.35
        x, y = area.left(), area.top() + fm.ascent()
        rects = []
        for word in text.split():
            width = fm.horizontalAdvance(word)
            if x > area.left() and x + width > area.right():
                x, y = area.left(), y + line_height
            rects.append(QRectF(x, y - fm.ascent(), width, fm.height()))
            x += width + space
        if not draw:
            return rects
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self.soft(0.35))
        for i in marked or ():
            if i < len(rects):
                p.drawRoundedRect(rects[i].adjusted(-3, -1, 3, 1), 4, 4)
        p.setFont(font)
        p.setPen(self.ink)
        for word, rect in zip(text.split(), rects, strict=True):
            p.drawText(QPointF(rect.left(), rect.top() + fm.ascent()), word)
        if caret:
            end = rects[-1].right() + (space if text.endswith(" ") else 1) if rects else area.left()
            top = rects[-1].top() if rects else area.top()
            p.setPen(QPen(self.accent, 2))
            p.drawLine(QPointF(end + 1, top), QPointF(end + 1, top + fm.height()))
        return rects

    def speaker(self, p: QPainter, cx: float, cy: float, s: float, active: float, f: float) -> None:
        """En højttaler. Med active > 0 kommer der lydbølger ud af den."""
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self.ink)
        p.drawPolygon(
            QPolygonF(
                [
                    QPointF(cx - s * 0.5, cy - s * 0.17),
                    QPointF(cx - s * 0.25, cy - s * 0.17),
                    QPointF(cx, cy - s * 0.42),
                    QPointF(cx, cy + s * 0.42),
                    QPointF(cx - s * 0.25, cy + s * 0.17),
                    QPointF(cx - s * 0.5, cy + s * 0.17),
                ]
            )
        )
        self._waves(p, cx + s * 0.05, cy, s, active, f, (-45, 90), first=0.25)

    def mic(self, p: QPainter, cx: float, cy: float, s: float, active: float, f: float) -> None:
        """En mikrofon. Med active > 0 lytter den (bølger på begge sider)."""
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self.accent if active > 0 else self.ink)
        p.drawRoundedRect(
            QRectF(cx - s * 0.17, cy - s * 0.5, s * 0.34, s * 0.6), s * 0.17, s * 0.17
        )
        pen = QPen(self.ink)
        pen.setWidthF(max(2.0, s * 0.07))
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(cx - s * 0.3, cy - s * 0.35, s * 0.6, s * 0.6), 180 * 16, 180 * 16)
        p.drawLine(QPointF(cx, cy + s * 0.25), QPointF(cx, cy + s * 0.42))
        p.drawLine(QPointF(cx - s * 0.15, cy + s * 0.42), QPointF(cx + s * 0.15, cy + s * 0.42))
        self._waves(p, cx, cy - s * 0.2, s, active, f, (-35, 70), first=0.42)
        self._waves(p, cx, cy - s * 0.2, s, active, f, (145, 70), first=0.42)

    def _waves(self, p, cx, cy, s, active, f, span, first) -> None:  # noqa: ANN001
        if active <= 0:
            return
        for i in range(3):
            pulse = 0.5 + 0.5 * math.sin(2 * math.pi * f * 6 - i * 1.2)
            color = QColor(self.accent)
            color.setAlphaF(max(0.0, min(1.0, active * (0.3 + 0.7 * pulse))))
            pen = QPen(color)
            pen.setWidthF(max(2.0, s * 0.07))
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            r = s * (first + 0.17 * i)
            p.drawArc(QRectF(cx - r, cy - r, 2 * r, 2 * r), span[0] * 16, span[1] * 16)

    def pointer(self, p: QPainter, x: float, y: float) -> None:
        """En musepil med spidsen i (x, y)."""
        shape = [(0, 0), (0, 22), (6, 17), (10, 26), (14, 24), (10, 15), (17, 15)]
        p.setPen(QPen(QColor("black"), 1.2))
        p.setBrush(QColor("white"))
        p.drawPolygon(QPolygonF([QPointF(x + dx * 0.9, y + dy * 0.9) for dx, dy in shape]))

    def key(self, p: QPainter, rect: QRectF, label: str, pressed: bool) -> None:
        """En tast på tastaturet. Trykket ned er den farvet og lidt lavere."""
        if not pressed:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(self.edge)
            p.drawRoundedRect(rect.translated(0, 3), 6, 6)
        r = rect.translated(0, 3 if pressed else 0)
        p.setPen(QPen(self.edge, 1.5))
        p.setBrush(self.soft(0.5) if pressed else self.paper)
        p.drawRoundedRect(r, 6, 6)
        p.setPen(self.ink)
        p.setFont(self.text_font(1.1 if len(label) == 1 else 0.85))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, label)


# -- hvad skal LæsMed hjælpe med? -------------------------------------------------
class ReadAloudScene(Scene):
    """Ordene bliver farvet ét ad gangen, mens højttaleren taler."""

    WORDS = "Katten sover i solen."

    def draw(self, p: QPainter, f: float) -> None:
        self.sheet(p, QRectF(6, 14, 134, 82))
        count = len(self.WORDS.split())
        reading = f < 0.8
        current = int(f / 0.8 * count)
        self.text(p, QRectF(16, 26, 116, 66), self.WORDS, {current} if reading else set())
        self.speaker(p, 172, 55, 40, 1.0 if reading else 0.0, f)


class DictateScene(Scene):
    """Mikrofonen lytter, og ordene kommer frem på papiret."""

    WORDS = "Hej mor. Jeg kommer snart hjem."

    def draw(self, p: QPainter, f: float) -> None:
        listening = f < 0.75
        typed = self.WORDS[: int(_between(f, 0.05, 0.75) * len(self.WORDS))]
        self.mic(p, 30, 58, 46, 1.0 if listening else 0.0, f)
        self.sheet(p, QRectF(62, 14, 132, 82))
        self.text(p, QRectF(72, 26, 114, 66), typed, caret=int(f * 8) % 2 == 0)


class BothScene(Scene):
    """Først diktere (mikrofonen), så læse op (højttaleren)."""

    WORDS = "Jeg kan lide is."

    def draw(self, p: QPainter, f: float) -> None:
        listening = f < 0.45
        reading = 0.5 <= f < 0.9
        typed = self.WORDS[: int(_between(f, 0.05, 0.45) * len(self.WORDS))]
        count = len(self.WORDS.split())
        current = int(_between(f, 0.5, 0.9) * count)
        self.mic(p, 22, 58, 36, 1.0 if listening else 0.0, f)
        self.sheet(p, QRectF(46, 14, 110, 82))
        self.text(p, QRectF(56, 26, 92, 66), typed, {current} if reading else set())
        self.speaker(p, 180, 55, 30, 1.0 if reading else 0.0, f)


# -- de enkelte indstillinger ------------------------------------------------------
class SpeedScene(Scene):
    """Ordene farves i det valgte tempo, så man kan se, hvor hurtigt der læses."""

    SIZE = (380, 120)
    WORDS = "Der var engang en lille mus, som boede i et hus."
    WORD_MS = 520  # ét ord ved normalt tempo

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.speed = 1.0

    def set_speed(self, speed: float) -> None:
        self.speed = speed
        self.update()

    def draw(self, p: QPainter, f: float) -> None:
        count = len(self.WORDS.split())
        step = int(self.elapsed() / (self.WORD_MS / self.speed)) % (count + 3)  # pause til sidst
        reading = step < count
        self.sheet(p, QRectF(10, 10, 290, 100))
        self.text(p, QRectF(24, 26, 262, 80), self.WORDS, {step} if reading else set(), scale=1.2)
        self.speaker(p, 344, 60, 46, 1.0 if reading else 0.0, f)


class SelectScene(Scene):
    """Musen markerer teksten, og så læses den op."""

    SIZE = (380, 105)
    PERIOD = 5000
    WORDS = "Solen skinner over byen i dag."

    def draw(self, p: QPainter, f: float) -> None:
        self.sheet(p, QRectF(10, 10, 290, 80))
        area = QRectF(26, 34, 260, 40)
        rects = self.text(p, area, self.WORDS, scale=1.2, draw=False)
        left, right = rects[0].left() - 2, rects[-1].right() + 2
        top, bottom = rects[0].top() - 2, rects[0].bottom() + 2
        start = QPointF(170, 100)
        if f < 0.12:  # musen flytter hen til teksten
            k = _between(f, 0, 0.12)
            tip = QPointF(start.x() + (left - start.x()) * k, start.y() + (top + 8 - start.y()) * k)
            end_x = None
        elif f < 0.45:  # musen trækker hen over teksten
            end_x = left + (right - left) * _between(f, 0.15, 0.45)
            tip = QPointF(end_x, top + 8)
        elif f < 0.92:  # markeret: nu læses op
            end_x = right
            tip = QPointF(right, top + 8)
        else:
            end_x, tip = None, QPointF(right, top + 8)
        reading = 0.48 <= f < 0.9
        if end_x is not None:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(self.soft(0.3))
            p.drawRect(QRectF(left, top, end_x - left, bottom - top))
            count = len(rects)
            if reading:  # ordet, der læses lige nu, står stærkere
                current = min(count - 1, int(_between(f, 0.48, 0.9) * count))
                p.setBrush(self.soft(0.45))
                p.drawRoundedRect(rects[current].adjusted(-3, -1, 3, 1), 4, 4)
        self.text(p, area, self.WORDS, scale=1.2)
        self.speaker(p, 344, 50, 46, 1.0 if reading else 0.0, f)
        self.pointer(p, tip.x(), tip.y())


class WordScene(Scene):
    """Et ord skrives, der trykkes mellemrum, og ordet læses op."""

    SIZE = (380, 140)
    PERIOD = 5000
    # (ord, skrives fra, skrives til, læses op til)
    STEPS = (("Min", 0.02, 0.2, 0.42), ("kat", 0.48, 0.66, 0.9))

    def draw(self, p: QPainter, f: float) -> None:
        typed = ""
        marked: set[int] = set()
        pressed = False
        for i, (word, start, typed_at, done) in enumerate(self.STEPS):
            if f < start:
                break
            typed += word[: int(_between(f, start, typed_at) * len(word))]
            if f >= typed_at:
                typed += " "
                pressed = pressed or f < typed_at + 0.05
                if f < done:
                    marked = {i}
        self.sheet(p, QRectF(10, 8, 290, 72))
        self.text(p, QRectF(26, 28, 260, 40), typed, marked, caret=True, scale=1.3)
        self.key(p, QRectF(80, 96, 150, 32), "mellemrum", pressed)
        self.speaker(p, 344, 44, 46, 1.0 if marked else 0.0, f)


class SentenceScene(Scene):
    """En sætning skrives, der sættes punktum, og hele sætningen læses op."""

    SIZE = (380, 140)
    PERIOD = 5000
    WORDS = "Jeg har en hund"

    def draw(self, p: QPainter, f: float) -> None:
        typed = self.WORDS[: int(_between(f, 0.02, 0.45) * len(self.WORDS))]
        reading = 0.5 <= f < 0.92
        if f >= 0.5:
            typed = self.WORDS + "."
        marked = set(range(len(typed.split()))) if reading else set()
        self.sheet(p, QRectF(10, 8, 290, 72))
        self.text(p, QRectF(26, 28, 260, 40), typed, marked, caret=True, scale=1.3)
        self.key(p, QRectF(135, 96, 40, 32), ".", 0.5 <= f < 0.56)
        self.speaker(p, 344, 44, 46, 1.0 if reading else 0.0, f)


class AutostartScene(Scene):
    """Computeren tændes, man logger ind, og LæsMed er der af sig selv."""

    SIZE = (380, 140)
    PERIOD = 5000

    def draw(self, p: QPainter, f: float) -> None:
        screen = QRectF(100, 6, 180, 108)
        # Skærmens fod
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self.edge)
        p.drawRect(QRectF(182, 114, 16, 12))
        p.drawRoundedRect(QRectF(160, 124, 60, 7), 3, 3)
        p.setPen(QPen(self.ink, 3))
        if f < 0.4:  # log ind
            p.setBrush(self.accent)
            p.drawRoundedRect(screen, 6, 6)
            white = QColor("white")
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(white)
            p.drawEllipse(QPointF(190, 38), 9, 9)  # hoved
            p.drawChord(QRectF(174, 48, 32, 28), 0, 180 * 16)  # krop
            field = QRectF(155, 76, 70, 18)
            p.drawRoundedRect(field, 5, 5)
            p.setBrush(self.accent)
            for i in range(int(_between(f, 0.08, 0.32) * 5)):
                p.drawEllipse(QPointF(field.left() + 12 + i * 11, field.center().y()), 3, 3)
            return
        p.setBrush(self.paper)
        p.drawRoundedRect(screen, 6, 6)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self.soft(0.25))
        bar = QRectF(screen.left() + 2, screen.bottom() - 18, screen.width() - 4, 16)
        p.drawRect(bar)
        # LæsMed dukker op ved uret og som knaplinje
        grow = _between(f, 0.45, 0.6)
        if grow > 0:
            size = 14 * grow
            _app_icon().paint(
                p,
                int(bar.right() - 12 - size / 2),
                int(bar.center().y() - size / 2),
                int(size),
                int(size),
            )
            box = QRectF(screen.right() - 66, screen.top() + 10, 56 * grow, 20)
            p.setPen(QPen(self.edge, 1))
            p.setBrush(self.paper)
            p.drawRoundedRect(box, 6, 6)
            if grow >= 1:
                _app_icon().paint(p, int(box.left() + 4), int(box.top() + 3), 14, 14)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(self.ink)
                for i in range(2):
                    p.drawEllipse(QPointF(box.left() + 30 + i * 12, box.center().y()), 4, 4)
        if f >= 0.65:  # flueben: det startede af sig selv
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#2f855a"))
            p.drawEllipse(QPointF(330, 60), 22, 22)
            pen = QPen(QColor("white"), 5)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            p.drawPolyline(QPolygonF([QPointF(319, 60), QPointF(327, 69), QPointF(342, 51)]))


class WelcomeScene(Scene):
    """LæsMeds ikon, der taler."""

    SIZE = (300, 140)
    PERIOD = 3000

    def draw(self, p: QPainter, f: float) -> None:
        halo = 0.5 + 0.5 * math.sin(2 * math.pi * f)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(self.soft(0.12 + 0.12 * halo))
        p.drawEllipse(QPointF(130, 70), 58 + 4 * halo, 58 + 4 * halo)
        _app_icon().paint(p, 82, 22, 96, 96)
        self._waves(p, 180, 70, 60, 1.0, f / 2, (-40, 80), first=0.55)
