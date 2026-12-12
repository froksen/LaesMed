"""Oversættelse af brugerfladen.

Al tekst i brugerfladen skrives på dansk og pakkes ind i `tr()`:

    button = QPushButton(tr("Luk"))
    label.setText(tr("Side {done} af {total}").format(done=done, total=total))

Teksten i `tr()` skal være en fast tekst (ikke en f-streng), så den kan findes i koden.
Brug `.format()` til tal og navne. `scripts/oversaettelser.py opdater` finder alle
teksterne og skriver dem i `oversaettelser/laesmed_<sprog>.ts`. Filerne oversættes i Qt
Linguist (eller en teksteditor), og `scripts/oversaettelser.py byg` laver dem om til
`.qm`-filer, som LæsMed læser.

Sproget følger computerens sprog. `LAESMED_UI_SPROG=en` vælger et andet. Findes der
ingen oversættelse til sproget, er brugerfladen på dansk.
"""

from __future__ import annotations

import functools
import os
from pathlib import Path

CONTEXT = "laesmed"  # Qt's "context" for alle teksterne (én fælles)
TRANSLATIONS = Path(__file__).resolve().parent / "oversaettelser"
SOURCE_LANGUAGE = "da"


def ui_language() -> str:
    """Brugerfladens sprog, fx "da" eller "en"."""
    chosen = os.environ.get("LAESMED_UI_SPROG", "").strip()
    if chosen:
        return chosen
    from PySide6.QtCore import QLocale

    return QLocale.system().name().split("_")[0] or SOURCE_LANGUAGE


def translation_file(language: str) -> Path:
    return TRANSLATIONS / f"laesmed_{language}.qm"


@functools.cache
def _translator():  # noqa: ANN202 - QTranslator eller None
    # Uden oversættelser hentes Qt slet ikke: kommandolinjen starter hurtigt, og
    # ordforslag på Linux (IBus) kører i systemets Python, som ikke har PySide6
    if not any(TRANSLATIONS.glob("*.qm")):
        return None
    try:
        from PySide6.QtCore import QTranslator

        language = ui_language()
    except ImportError:
        return None
    path = translation_file(language)
    if language == SOURCE_LANGUAGE or not path.is_file():
        return None
    translator = QTranslator()
    return translator if translator.load(str(path)) else None


def tr(text: str) -> str:
    """Teksten på brugerfladens sprog (den danske tekst, hvis den ikke er oversat)."""
    translator = _translator()
    if translator is None:
        return text
    return translator.translate(CONTEXT, text) or text


def reset() -> None:
    """Læs sproget og oversættelsen igen (bruges af testene)."""
    _translator.cache_clear()
