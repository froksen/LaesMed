"""Skriv dikteret tekst ind i det aktive program på Windows.

SendInput med KEYEVENTF_UNICODE skriver hvert tegn direkte, uafhængigt af
tastaturlayoutet. Så virker æ, ø, å, ?, ! og € ens på alle computere, og
udklipsholderen bliver ikke rørt.
"""

from __future__ import annotations

import contextlib
import time
from collections.abc import Callable
from typing import Protocol

from laesmed.platform.windows import win32

PASTE_DELAY = 0.3  # så programmet har læst udklipsholderen, før den lægges tilbage


class _Clipboard(Protocol):
    def get_text(self) -> str | None: ...
    def set_text(self, text: str) -> None: ...
    def clear(self) -> None: ...


def _ctrl_v() -> list:
    win32.wait_for_modifiers_released()
    return win32.ctrl_inputs(win32.VK_V)


def paste_via_clipboard(
    text: str,
    clipboard: _Clipboard,
    press_paste: Callable[[], None],
    sleep: Callable[[float], None] = time.sleep,
) -> None:
    """Læg teksten i udklipsholderen, tryk Ctrl+V, og læg det gamle indhold tilbage."""
    try:
        previous = clipboard.get_text()
    except OSError:
        previous = None
    clipboard.set_text(text)
    try:
        press_paste()
        sleep(PASTE_DELAY)
    finally:
        with contextlib.suppress(OSError):
            if previous is None:
                clipboard.clear()
            else:
                clipboard.set_text(previous)


class WindowsKeyboard:
    def insert(self, text: str) -> None:
        if not text:
            return
        win32.wait_for_modifiers_released()
        win32.send_inputs(win32.unicode_inputs(text))

    def paste(self, text: str) -> None:
        """Indsæt teksten med Ctrl+V og læg udklipsholderen tilbage, som den var.

        Til lange tekster, der skal erstatte det markerede (Ret teksten). Windows 11's
        nye Notesblok ødelægger tekst, der tastes hurtigt ind med SendInput ("jeg ....").
        """
        if not text:
            return
        from laesmed.platform.windows import clipboard

        paste_via_clipboard(text, clipboard, lambda: win32.send_inputs(_ctrl_v()))

    def delete_back(self, count: int) -> None:
        if count <= 0:
            return
        win32.wait_for_modifiers_released()
        win32.send_inputs(win32.backspace_inputs(count))
