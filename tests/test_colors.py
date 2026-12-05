"""Grå hjælpetekst skal kunne læses i både lyst og mørkt tema."""

import pytest
from PySide6.QtGui import QColor, QPalette

from laesmed.ui.colors import hint_color


def _lum(c: QColor) -> float:
    def ch(v: int) -> float:
        x = v / 255
        return x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4

    return 0.2126 * ch(c.red()) + 0.7152 * ch(c.green()) + 0.0722 * ch(c.blue())


def _contrast(a: QColor, b: QColor) -> float:
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


# (tekst, vinduets baggrund, felternes baggrund): Fusion, Breeze og Breeze Dark
THEMES = [
    ("#000000", "#efefef", "#ffffff"),
    ("#232629", "#eff0f1", "#fcfcfc"),
    ("#fcfcfc", "#202326", "#141618"),
]


@pytest.mark.parametrize(("text", "window", "base"), THEMES)
def test_hint_text_has_enough_contrast(text, window, base) -> None:
    """Mindst 4,5:1 (WCAG for almindelig tekst). Qt's "gray" gav ca. 3:1."""
    pal = QPalette()
    pal.setColor(QPalette.ColorRole.WindowText, QColor(text))
    pal.setColor(QPalette.ColorRole.Window, QColor(window))
    hint = QColor(hint_color(pal))
    for background in (window, base):  # kortene i indstillingerne bruger felternes farve
        assert _contrast(hint, QColor(background)) >= 4.5
    # Stadig tydeligt svagere end den almindelige tekst
    assert _contrast(hint, QColor(text)) > 1.5
