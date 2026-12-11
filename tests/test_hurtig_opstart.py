"""Ting, der gjorde opstarten langsom, og som ikke må komme igen."""

import subprocess
import sys

from PySide6.QtWidgets import QApplication, QMenu

from laesmed.ui.toolbar import Toolbar


def test_starting_laesmed_does_not_start_portaudio() -> None:
    """sounddevice startes i baggrunden (audio/__init__.py), ikke når modulerne indlæses."""
    code = "import sys, laesmed.daemon; print('sounddevice' in sys.modules)"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "False"


def test_start_in_background_loads_sounddevice() -> None:
    from laesmed.audio import start_in_background

    start_in_background().join(timeout=30)
    assert "sounddevice" in sys.modules


def test_more_button_is_drawn_not_written() -> None:
    """Tegnet ⋯ findes ikke i Windows' standardskrift. At lede efter det kostede 1,3 s."""
    QApplication.instance() or QApplication([])
    bar = Toolbar(
        QApplication.style().standardIcon(QApplication.style().StandardPixmap.SP_MediaPlay), QMenu()
    )
    texts = [b.text() for b in bar.findChildren(type(bar._more))]
    assert "⋯" not in texts
    assert bar._more.text() == "" and not bar._more.icon().isNull()
