"""Billeder til Store-siden: plakat (9:16) og boks (1:1) ud fra LæsMeds ikon.

Partner Center → Butiksside → Store logos. Kør på Windows (Segoe UI), når ikonet ændres:

    uv run python packaging/windows/store/make_butikslogoer.py
"""

from pathlib import Path

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

HERE = Path(__file__).resolve().parent
ICON = HERE.parents[2] / "src" / "laesmed" / "ui" / "icons" / "laesmed.svg"
OUT = HERE / "butikslogoer"
BG = QColor("#eef3fd")
TEXT = QColor("#1e3a8a")


def draw(renderer: QSvgRenderer, file: Path, w: int, h: int, title: bool) -> None:
    image = QImage(w, h, QImage.Format.Format_RGB32)
    image.fill(BG)
    p = QPainter(image)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
    icon = w * (0.55 if title else 0.6)
    top = (h * 0.30 - icon / 2) if title else (h - icon) / 2
    renderer.render(p, QRectF((w - icon) / 2, top, icon, icon))
    if title:
        p.setPen(TEXT)
        font = QFont("Segoe UI Semibold")
        font.setPixelSize(int(w * 0.15))
        p.setFont(font)
        name_top = top + icon + h * 0.06
        p.drawText(QRectF(0, name_top, w, w * 0.22), Qt.AlignmentFlag.AlignCenter, "LæsMed")
        font = QFont("Segoe UI")
        font.setPixelSize(int(w * 0.055))
        p.setFont(font)
        p.drawText(
            QRectF(w * 0.08, name_top + w * 0.24, w * 0.84, w * 0.3),
            Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop,
            "Læser op, skriver det, du siger,\nog giver ordforslag",
        )
    p.end()
    if not image.save(str(file), "PNG"):
        raise OSError(f"Kan ikke gemme {file}")
    print(file)


def main() -> None:
    _app = QGuiApplication.instance() or QGuiApplication([])
    renderer = QSvgRenderer(str(ICON))
    if not renderer.isValid():
        raise ValueError(f"Kan ikke læse {ICON}")
    OUT.mkdir(exist_ok=True)
    draw(renderer, OUT / "plakat-9x16-1440x2160.png", 1440, 2160, title=True)
    draw(renderer, OUT / "boks-1x1-2160x2160.png", 2160, 2160, title=False)


if __name__ == "__main__":
    main()
