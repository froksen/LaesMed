"""Flag til sprogknappen, tegnet med Qt.

Ikke emoji: Windows viser ikke flag-emoji (kun bogstaverne "DK"). Ikke SVG: Qt's
SVG-motor kan ikke klippe figurer til, og det kræver Union Jack. Flaget står for
sproget, teksten læses og skrives på (engelsk: det britiske flag, som stemmen).

Et nyt sprog får en tegnefunktion her (FLAGS) med sprogets kode fra laesmed.languages.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap

RED_DK = QColor("#C8102E")
BLUE_UK = QColor("#012169")
RED_UK = QColor("#C8102E")
WHITE = QColor("#FFFFFF")
SIZES = (16, 22, 24, 26, 32, 48, 64)


def _denmark(p: QPainter, r: QRectF) -> None:
    """Dannebrog: rødt med et hvidt kors, der sidder tættest på stangen (12:4:21 og 12:4:12)."""
    p.fillRect(r, RED_DK)
    w, h = r.width() / 37, r.height() / 28
    p.fillRect(QRectF(r.left() + 12 * w, r.top(), 4 * w, r.height()), WHITE)
    p.fillRect(QRectF(r.left(), r.top() + 12 * h, r.width(), 4 * h), WHITE)


def _united_kingdom(p: QPainter, r: QRectF) -> None:
    """Union Jack (i forholdet 2:1): blå bund, diagonale kors og et rødt kors på hvidt."""
    p.fillRect(r, BLUE_UK)
    unit = r.height() / 30  # flaget er 60 x 30 enheder
    corners = (
        (r.topLeft(), r.bottomRight()),
        (r.topRight(), r.bottomLeft()),
    )
    p.setPen(QPen(WHITE, 6 * unit))
    for a, b in corners:
        p.drawLine(a, b)
    p.setPen(QPen(RED_UK, 2 * unit))
    for a, b in corners:
        p.drawLine(a, b)
    centre = r.center()
    p.fillRect(QRectF(centre.x() - 5 * unit, r.top(), 10 * unit, r.height()), WHITE)
    p.fillRect(QRectF(r.left(), centre.y() - 5 * unit, r.width(), 10 * unit), WHITE)
    p.fillRect(QRectF(centre.x() - 3 * unit, r.top(), 6 * unit, r.height()), RED_UK)
    p.fillRect(QRectF(r.left(), centre.y() - 3 * unit, r.width(), 6 * unit), RED_UK)


# Kode -> (tegning, bredde i forhold til højden)
FLAGS: dict[str, tuple[Callable[[QPainter, QRectF], None], float]] = {
    "da": (_denmark, 37 / 28),
    "en": (_united_kingdom, 2.0),
}


def flag_pixmap(code: str, size: int) -> QPixmap:
    """Et kvadratisk billede med flaget i midten (som knappernes andre ikoner)."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.GlobalColor.transparent)
    paint, ratio = FLAGS.get(code, FLAGS["da"])
    width = size * 0.94
    height = width / ratio
    rect = QRectF((size - width) / 2, (size - height) / 2, width, height)
    p = QPainter(pixmap)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    outline = QPainterPath()
    radius = size * 0.08
    outline.addRoundedRect(rect, radius, radius)
    p.setClipPath(outline)
    paint(p, rect)
    p.setClipping(False)
    # En tynd kant, så det hvide i flaget kan ses på en lys baggrund
    p.setPen(QPen(QColor(0, 0, 0, 70), max(1.0, size / 32)))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)
    p.end()
    return pixmap


def flag_icon(code: str) -> QIcon:
    icon = QIcon()
    for size in SIZES:
        icon.addPixmap(flag_pixmap(code, size))
    return icon
