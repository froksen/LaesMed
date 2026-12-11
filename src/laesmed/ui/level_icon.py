"""Mikrofonknappen med lydniveauet: en bjælke under mikrofonen, mens der optages.

Så kan man se, at mikrofonen hører én. Står bjælken stille, mens man taler, er det
den forkerte mikrofon, eller den er slukket. Så ved man det, før man har talt
færdig og får beskeden "Jeg hørte ikke noget".
"""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap

STEPS = 8  # bjælkens trin: ikonerne tegnes kun én gang pr. trin
LEVEL_COLOR = QColor("#2e9d4a")  # grøn: "jeg hører dig"
TRACK_COLOR = QColor(127, 127, 127, 90)
DECAY = 0.75  # bjælken falder langsomt, så den ikke flimrer


def step_of(level: float) -> int:
    """Lydniveauet (0-1) som et trin fra 0 til STEPS."""
    return round(min(max(level, 0.0), 1.0) * STEPS)


def level_icon(base: QIcon, step: int, size: int) -> QIcon:
    """`base` med en bjælke nederst, der er `step` / STEPS fyldt."""
    ratio = 2.0  # skarp på skærme med skalering
    pixmap = QPixmap(int(size * ratio), int(size * ratio))
    pixmap.setDevicePixelRatio(ratio)
    pixmap.fill(Qt.GlobalColor.transparent)
    p = QPainter(pixmap)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    bar_h = max(3.0, size / 8)
    icon_size = int(size - bar_h - 1)
    base.paint(p, (size - icon_size) // 2, 0, icon_size, icon_size)
    track = QRectF(2, size - bar_h, size - 4, bar_h)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(TRACK_COLOR)
    p.drawRoundedRect(track, bar_h / 2, bar_h / 2)
    if step > 0:
        filled = QRectF(track.x(), track.y(), track.width() * step / STEPS, bar_h)
        p.setBrush(LEVEL_COLOR)
        p.drawRoundedRect(filled, bar_h / 2, bar_h / 2)
    p.end()
    return QIcon(pixmap)


class LevelIcons:
    """Ikonerne til hvert trin, tegnet første gang de bruges."""

    def __init__(self, base: QIcon, size: int) -> None:
        self._base = base
        self._size = size
        self._icons: dict[int, QIcon] = {}
        self._shown = 0.0

    def reset(self) -> None:
        self._shown = 0.0

    def icon_for(self, level: float) -> QIcon:
        """Ikonet til lydniveauet. Bjælken stiger med det samme og falder langsomt."""
        self._shown = max(level, self._shown * DECAY)
        step = step_of(self._shown)
        if step not in self._icons:
            self._icons[step] = level_icon(self._base, step, self._size)
        return self._icons[step]
