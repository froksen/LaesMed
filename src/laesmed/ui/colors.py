"""Farven på grå hjælpetekst.

Qt's "gray" (#808080) har kun en kontrast på ca. 3:1 mod en lys baggrund i KDE. Det er
for svagt til almindelig tekst (mindst 4,5:1), og især for den, der har svært ved at
læse. Hjælpeteksten blandes i stedet af tekstfarven og baggrunden fra temaet. Så er den
tydeligt lysere end den almindelige tekst, men kan læses i både lyst og mørkt tema.
"""

from __future__ import annotations

from PySide6.QtGui import QColor, QGuiApplication, QPalette

TEXT_SHARE = 0.7  # så meget af tekstfarven, resten er baggrund


def hint_color(palette: QPalette | None = None) -> str:
    """Hjælpetekstens farve som "#rrggbb" (til stylesheets og HTML)."""
    pal = palette if palette is not None else QGuiApplication.palette()
    text = pal.color(QPalette.ColorRole.WindowText)
    back = pal.color(QPalette.ColorRole.Window)

    def mix(a: int, b: int) -> int:
        return round(a * TEXT_SHARE + b * (1 - TEXT_SHARE))

    return QColor(
        mix(text.red(), back.red()), mix(text.green(), back.green()), mix(text.blue(), back.blue())
    ).name()


def hint_style() -> str:
    """Stylesheet til en grå hjælpetekst."""
    return f"color: {hint_color()}"
