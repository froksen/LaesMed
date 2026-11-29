import sys

import pytest

if sys.platform != "linux":  # Linux-kode (AT-SPI og KWin over D-Bus)
    pytest.skip("kun Linux", allow_module_level=True)

import logging  # noqa: E402

from laesmed.platform.linux import pointer  # noqa: E402


def test_x11_gives_nothing_and_does_not_touch_the_buses(monkeypatch, caplog) -> None:
    """Læs under musen virker kun på KDE Plasma (Wayland). X11 bruger ikke xdotool."""

    async def must_not_be_called():
        raise AssertionError("må ikke forbinde på X11")

    monkeypatch.setattr(pointer, "_session_type", lambda: "x11")
    monkeypatch.setattr(pointer.atspi, "connect", must_not_be_called)
    monkeypatch.setattr(pointer.kwin_pointer, "available", must_not_be_called)
    with caplog.at_level(logging.WARNING):
        assert pointer.LinuxPointerText().text_at_pointer("ord") is None
    assert "Wayland" in caplog.text
