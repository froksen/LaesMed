"""Integrationstest af læs under musen på Wayland mod en rigtig AT-SPI-bus.

Starter en hovedløs KWin (kwin_wayland --virtual) som skærm, en privat D-Bus med
AT-SPI og et GTK-vindue med kendt tekst på Wayland. Musens position kommer fra en
falsk KWin på testens D-Bus, der svarer som den rigtige på KWin-scriptet. Den
hovedløse KWin har sin egen D-Bus, så de to ikke støder sammen.

Kræver kwin_wayland, dbus-daemon, at-spi2-core og systemets python3-gobject med GTK 3.
Køres med:
    LAESMED_ATSPI_TEST=1 pytest tests/integration/test_atspi.py
"""

import asyncio
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import pytest
from atspi_miljoe import (
    BUS_LAUNCHER,
    REGISTRYD,
    Window,
    atspi_with_window,
    private_bus,
    stop_bus,
)

TOOLS = ("kwin_wayland", "dbus-daemon")

pytestmark = pytest.mark.skipif(
    not os.environ.get("LAESMED_ATSPI_TEST")
    or not all(shutil.which(t) for t in TOOLS)
    or not Path(BUS_LAUNCHER).exists()
    or not Path(REGISTRYD).exists(),
    reason="sæt LAESMED_ATSPI_TEST=1 (kræver kwin_wayland, dbus-daemon og at-spi2-core)",
)


@pytest.fixture(scope="module")
def desktop():
    # En privat runtime-mappe. AT-SPI-bussen lægger sin sokkel i
    # $XDG_RUNTIME_DIR/at-spi/bus_0 og ville ellers overskrive brugerens rigtige,
    # så læs under musen holder op med at virke i brugerens session.
    runtime = tempfile.mkdtemp(prefix="laesmed-xdg-")
    real_atspi = _atspi_sockets(os.environ.get("XDG_RUNTIME_DIR"))
    socket = f"laesmed-test-{os.getpid()}"
    config = tempfile.TemporaryDirectory(prefix="laesmed-kwin-")
    # KWin får sin egen bus og en tom opsætning, så brugerens rigtige session og
    # indstillinger (fx inputmetode) ikke blandes ind.
    base = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY")}
    base["XDG_RUNTIME_DIR"] = runtime
    base.pop("DBUS_SESSION_BUS_ADDRESS", None)
    kwin_bus = private_bus(base)
    kwin_env = {
        **base,
        "DBUS_SESSION_BUS_ADDRESS": kwin_bus["DBUS_SESSION_BUS_ADDRESS"],
        "XDG_CONFIG_HOME": config.name,
    }
    kwin = subprocess.Popen(
        ["kwin_wayland", "--virtual", "--no-lockscreen", "--socket", socket]
        + ["--width", "1024", "--height", "768"],
        env=kwin_env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    test_bus = private_bus(base)
    try:
        deadline = time.monotonic() + 15
        while not (Path(runtime) / socket).exists():
            if kwin.poll() is not None or time.monotonic() > deadline:
                pytest.fail("den hovedløse KWin startede ikke")
            time.sleep(0.2)
        env = {
            "DBUS_SESSION_BUS_ADDRESS": test_bus["DBUS_SESSION_BUS_ADDRESS"],
            "XDG_RUNTIME_DIR": runtime,
            "XDG_SESSION_TYPE": "wayland",
            "WAYLAND_DISPLAY": socket,
        }
        with atspi_with_window(env, {"GDK_BACKEND": "wayland", "DISPLAY": ""}) as window:
            yield window
    finally:
        kwin.terminate()
        kwin.wait(10)
        stop_bus(test_bus)
        stop_bus(kwin_bus)
        config.cleanup()
        # Portaltjenester, som GTK har startet, kan have mapper monteret et øjeblik endnu
        for _ in range(20):
            shutil.rmtree(runtime, ignore_errors=True)
            if not Path(runtime).exists():
                break
            time.sleep(0.25)
    assert _atspi_sockets(os.environ.get("XDG_RUNTIME_DIR")) == real_atspi, (
        "testen har rørt brugerens rigtige AT-SPI-bus"
    )


def _atspi_sockets(runtime: str | None) -> dict[str, int]:
    """Soklerne i en runtime-mappes at-spi/ (navn og inode), så vi kan se, om de er rørt."""
    folder = Path(runtime or "/nonexistent") / "at-spi"
    if not folder.is_dir():
        return {}
    return {f.name: f.stat().st_ino for f in folder.iterdir()}


class _FakeKWin:
    """Svarer på loadScript/run som KWin: kalder scriptets callDBus med en position."""

    def __init__(self) -> None:
        self.report: dict = {}
        self.unloaded: list[str] = []
        self._loop = asyncio.new_event_loop()
        threading.Thread(target=self._loop.run_forever, daemon=True).start()
        asyncio.run_coroutine_threadsafe(self._start(), self._loop).result(5)

    async def _start(self) -> None:
        import fake_kwin  # ligger ved siden af denne fil
        from dbus_fast import BusType, Message
        from dbus_fast.aio import MessageBus

        self._bus = await MessageBus(bus_type=BusType.SESSION).connect()
        self._bus.export("/Scripting", fake_kwin.Scripting(self))
        await self._bus.request_name("org.kde.KWin")
        self._Message = Message

    def point_at(self, window: Window, name: str) -> None:
        x, y = window.window_point(name)
        self.report = {
            "x": x + 0.4,  # KWin giver brøkdele af punkter
            "y": y,
            "pid": window.pid,
            "caption": "LæsMed testvindue",
            "clientX": 0,
            "clientY": 0,
        }

    def script_run(self, script: str) -> None:
        service, path, iface = re.search(
            r'callDBus\("([^"]+)", "([^"]+)", "([^"]+)"', script
        ).groups()
        msg = self._Message(
            destination=service,
            path=path,
            interface=iface,
            member="Report",
            signature="s",
            body=[json.dumps(self.report)],
        )
        self._loop.create_task(self._bus.call(msg))

    def close(self) -> None:
        self._loop.call_soon_threadsafe(self._bus.disconnect)


@pytest.fixture(scope="module")
def kwin(desktop):
    fake = _FakeKWin()
    yield fake
    fake.close()


def test_word_sentence_and_from_here(desktop, kwin) -> None:
    from laesmed.platform.linux.pointer import LinuxPointerText

    pointer = LinuxPointerText()
    kwin.point_at(desktop, "var")
    assert pointer.text_at_pointer("ord") == "var"
    assert pointer.text_at_pointer("saetning") == "Den var træt!"
    assert pointer.text_at_pointer("herfra") == (
        "var træt! Så sov den. Næste afsnit kommer her. Og det sidste afsnit."
    )
    kwin.point_at(desktop, "naeste")
    assert pointer.text_at_pointer("ord") == "Næste"
    assert kwin.unloaded and kwin.unloaded[0].startswith("laesmed-mus-")


def test_nothing_under_pointer(desktop, kwin) -> None:
    from laesmed.platform.linux.pointer import LinuxPointerText

    kwin.point_at(desktop, "tom")
    assert LinuxPointerText().text_at_pointer("ord") is None
