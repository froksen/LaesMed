"""Tekstindsætteren på Linux (portalen): Backspace til "slet det sidste"."""

import sys

import pytest

if sys.platform != "linux":
    pytest.skip("kun Linux", allow_module_level=True)

from laesmed.platform.linux import inject  # noqa: E402


def test_backspace_keys_press_and_release() -> None:
    assert inject.backspace_keys(2) == [
        (inject.KEYSYM_BACKSPACE, 1),
        (inject.KEYSYM_BACKSPACE, 0),
        (inject.KEYSYM_BACKSPACE, 1),
        (inject.KEYSYM_BACKSPACE, 0),
    ]
    assert inject.backspace_keys(0) == []


def test_delete_back_sends_backspace_through_the_portal(monkeypatch) -> None:
    keyboard = inject.PortalKeyboard.__new__(inject.PortalKeyboard)  # uden portal
    keyboard._lock = __import__("threading").Lock()
    sent = []
    keyboard._send_keys = sent.append
    keyboard.delete_back(1)
    keyboard.delete_back(0)
    assert sent == [[(inject.KEYSYM_BACKSPACE, 1), (inject.KEYSYM_BACKSPACE, 0)]]
