"""Integrationstest af læs under musen på X11 mod en rigtig AT-SPI-bus.

LæsMed er lavet til KDE Plasma på Wayland (se test_atspi.py). Denne test dækker kun
den gamle X11-vej i pointer.py og springes over, hvis Xvfb eller xdotool mangler.

Starter en privat skærm (Xvfb), en privat D-Bus med AT-SPI og et GTK-vindue med
kendt tekst. Musen flyttes med xdotool.
Køres med:
    LAESMED_ATSPI_TEST=1 pytest tests/integration/test_atspi_x11.py
"""

import os
import shutil
import subprocess
import time
from pathlib import Path

import pytest
from atspi_miljoe import (
    BUS_LAUNCHER,
    REGISTRYD,
    atspi_with_window,
    private_bus,
    stop_bus,
)

TOOLS = ("Xvfb", "xdotool", "dbus-daemon")

pytestmark = pytest.mark.skipif(
    not os.environ.get("LAESMED_ATSPI_TEST")
    or not all(shutil.which(t) for t in TOOLS)
    or not Path(BUS_LAUNCHER).exists()
    or not Path(REGISTRYD).exists(),
    reason="sæt LAESMED_ATSPI_TEST=1 (kræver Xvfb, xdotool, dbus-daemon og at-spi2-core)",
)


@pytest.fixture(scope="module")
def desktop():
    display = ":97"
    xvfb = subprocess.Popen(
        ["Xvfb", display, "-screen", "0", "1024x768x24"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    bus = private_bus()
    try:
        time.sleep(1)
        env = {
            "DISPLAY": display,
            "XDG_SESSION_TYPE": "x11",
            "DBUS_SESSION_BUS_ADDRESS": bus["DBUS_SESSION_BUS_ADDRESS"],
        }
        wayland = os.environ.pop("WAYLAND_DISPLAY", None)
        try:
            with atspi_with_window(env, {"GDK_BACKEND": "x11"}) as window:
                yield window
        finally:
            if wayland is not None:
                os.environ["WAYLAND_DISPLAY"] = wayland
    finally:
        xvfb.terminate()
        stop_bus(bus)


def _move(x: int, y: int) -> None:
    subprocess.run(["xdotool", "mousemove", str(x), str(y)], check=True)


def test_x11_word_sentence_and_from_here(desktop) -> None:
    from laesmed.platform.linux.pointer import LinuxPointerText

    pointer = LinuxPointerText()
    _move(*desktop.screen_point("var"))
    assert pointer.text_at_pointer("ord") == "var"
    assert pointer.text_at_pointer("saetning") == "Den var træt!"
    assert pointer.text_at_pointer("herfra") == (
        "var træt! Så sov den. Næste afsnit kommer her. Og det sidste afsnit."
    )
    _move(*desktop.screen_point("naeste"))
    assert pointer.text_at_pointer("ord") == "Næste"


def test_x11_nothing_under_pointer(desktop) -> None:
    from laesmed.platform.linux.pointer import LinuxPointerText

    _move(*desktop.screen_point("tom"))
    assert LinuxPointerText().text_at_pointer("ord") is None
