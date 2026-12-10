"""Ret teksten på Windows: den rettede tekst indsættes med Ctrl+V (testes på alle systemer)."""

import contextlib

from laesmed.platform.windows.inject import paste_via_clipboard


class FakeClipboard:
    def __init__(self, text):
        self.text = text
        self.history = []

    def get_text(self):
        return self.text

    def set_text(self, text):
        self.text = text
        self.history.append(text)

    def clear(self):
        self.text = None


def test_paste_puts_old_clipboard_back():
    cb = FakeClipboard("det gamle")
    pasted = []
    paste_via_clipboard("Jeg vil lære.", cb, lambda: pasted.append(cb.text), sleep=lambda s: None)
    assert pasted == ["Jeg vil lære."]
    assert cb.text == "det gamle"


def test_paste_clears_empty_clipboard_again():
    cb = FakeClipboard(None)
    paste_via_clipboard("Hej.", cb, lambda: None, sleep=lambda s: None)
    assert cb.text is None


def test_clipboard_is_restored_when_paste_fails():
    cb = FakeClipboard("det gamle")

    def fail():
        raise OSError("SendInput blev afvist")

    with contextlib.suppress(OSError):
        paste_via_clipboard("Hej.", cb, fail, sleep=lambda s: None)
    assert cb.text == "det gamle"
