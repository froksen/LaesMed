"""Knaplinjens ikoner (SVG) kan tegnes."""

import os
import subprocess
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication  # noqa: E402

from laesmed.ui import tray  # noqa: E402


def test_qtsvg_is_loaded_before_icons():
    # I MSIX-pakken finder Qt's SVG-modul kun Qt6Svg.dll, hvis den allerede er indlæst
    assert "PySide6.QtSvg" in sys.modules


@pytest.mark.parametrize("module", ["laesmed.ui.welcome", "laesmed.ui.settings"])
def test_qtsvg_is_loaded_before_first_run_icons(module):
    # Ved første start tegner velkomstguiden ikoner, før tray.py er importeret. Er
    # Qt6Svg.dll ikke indlæst da, er alle ikoner tomme, indtil LæsMed genstartes.
    # Kør i en ny Python, så andre tests ikke allerede har importeret QtSvg.
    code = f"import sys, {module}; sys.exit('PySide6.QtSvg' not in sys.modules)"
    result = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_icons_are_not_empty():
    _app = QApplication.instance() or QApplication([])
    for name in ("laesmed", "laesmed-stop", "laesmed-pdf", *tray.MIC_ICONS.values()):
        assert not tray._load_icon(name).pixmap(32, 32).isNull(), name
