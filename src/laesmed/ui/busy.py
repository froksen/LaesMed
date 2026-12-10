"""Tre prikker, der lyser op efter tur: LæsMed arbejder.

Vises på knappen, mens LæsMed gør klar til at læse op, skriver det dikterede eller
læser teksten på skærmen. Uden bevægelse kan det ligne, at intet sker. Ikonet har
samme størrelse som knappens andre ikoner, så knaplinjen ikke ændrer form.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QByteArray, QObject, QRect, QSize, Qt, QTimer
from PySide6.QtGui import QIcon, QIconEngine, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

FRAME_MS = 300  # så længe hver prik lyser
DIM = 0.4  # de andre prikkers gennemsigtighed
READ_COLOR = "#2563eb"  # som læs op-knappen (laesmed.svg)
WAIT_COLOR = "#d97706"  # som de andre ventesymboler (laesmed-mic-wait.svg)

_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">
  <rect x="2" y="2" width="60" height="60" rx="14" fill="{color}"/>
  {dots}
</svg>"""


def frame_svg(color: str, lit: int) -> str:
    """Ikonet med prik nummer `lit` (0-2) tændt og de andre dæmpet."""
    dots = "".join(
        f'<circle cx="{x}" cy="32" r="5.5" fill="#fff" fill-opacity="{1 if i == lit else DIM}"/>'
        for i, x in enumerate((18, 32, 46))
    )
    return _SVG.format(color=color, dots=dots)


class _SvgEngine(QIconEngine):
    """Tegner SVG'en skarpt i alle størrelser (også fx 26 punkter ved 200 %)."""

    def __init__(self, svg: str) -> None:
        super().__init__()
        self._svg = svg
        self._renderer = QSvgRenderer(QByteArray(svg.encode()))

    def paint(self, painter: QPainter, rect: QRect, _mode, _state) -> None:  # noqa: ANN001
        self._renderer.render(painter, rect)

    def pixmap(self, size: QSize, mode, state) -> QPixmap:  # noqa: ANN001
        pixmap = QPixmap(size)
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        self.paint(painter, QRect(0, 0, size.width(), size.height()), mode, state)
        painter.end()
        return pixmap

    def availableSizes(self, _mode=None, _state=None) -> list[QSize]:  # noqa: ANN001, N802
        # Ikonet ved uret sendes som billeder i faste størrelser (fx over D-Bus på KDE)
        return [QSize(n, n) for n in (16, 22, 24, 32, 48, 64, 128)]

    def clone(self) -> QIconEngine:
        return _SvgEngine(self._svg)


def _icon(svg: str) -> QIcon:
    return QIcon(_SvgEngine(svg))


def busy_frames(color: str) -> list[QIcon]:
    return [_icon(frame_svg(color, lit)) for lit in range(3)]


class BusyIcon(QObject):
    """Skifter `show(ikon)` mellem de tre billeder, så længe der arbejdes."""

    def __init__(self, color: str, show: Callable[[QIcon], None]) -> None:
        super().__init__()
        self.frames = busy_frames(color)
        self._show = show
        self._frame = 0
        self._timer = QTimer(self)
        self._timer.setInterval(FRAME_MS)
        self._timer.timeout.connect(self._next)

    @property
    def active(self) -> bool:
        return self._timer.isActive()

    def start(self) -> None:
        if self.active:
            return
        self._frame = 0
        self._show(self.frames[0])
        self._timer.start()

    def stop(self) -> None:
        self._timer.stop()

    def _next(self) -> None:
        self._frame = (self._frame + 1) % len(self.frames)
        self._show(self.frames[self._frame])
