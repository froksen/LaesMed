"""Prikkerne, der viser, at LæsMed arbejder."""

import threading

import pytest

pytest.importorskip("PySide6.QtWidgets")

from PySide6.QtWidgets import QApplication  # noqa: E402

from laesmed.services.read_aloud import ReadAloudService  # noqa: E402
from laesmed.ui.busy import READ_COLOR, BusyIcon, frame_svg  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_one_dot_is_lit_at_a_time() -> None:
    svg = frame_svg(READ_COLOR, 1)
    assert svg.count('fill-opacity="1"') == 1 and svg.count('fill-opacity="0.4"') == 2
    assert 'cx="32" cy="32" r="5.5" fill="#fff" fill-opacity="1"' in svg


def test_frames_have_the_same_size_as_the_other_icons(app) -> None:
    from laesmed.ui.tray import _load_icon

    busy = BusyIcon(READ_COLOR, lambda _icon: None)
    assert len(busy.frames) == 3
    assert busy.frames[0].availableSizes()  # ikonet ved uret har brug for faste størrelser
    for size in (16, 24, 48):
        normal = _load_icon("laesmed").pixmap(size, size)
        frame = busy.frames[0].pixmap(size, size)
        assert frame.size() == normal.size()
        # Samme blå firkant i hjørnet som læs op-knappen
        corner = size // 4
        assert frame.toImage().pixelColor(corner, corner) == normal.toImage().pixelColor(
            corner, corner
        )


def test_animation_moves_and_stops(app) -> None:
    shown = []
    busy = BusyIcon(READ_COLOR, shown.append)
    busy.start()
    busy.start()  # to gange: starter ikke forfra
    assert shown == [busy.frames[0]] and busy.active
    busy._next()
    busy._next()
    busy._next()
    assert shown[1:] == [busy.frames[1], busy.frames[2], busy.frames[0]]
    busy.stop()
    assert not busy.active


class _Player:
    def play(self, chunks, stop, on_position=None):
        for _ in chunks:
            pass


class _TTS:
    speed = 1.0

    def synthesize(self, text):
        yield "første"
        yield "anden"


def test_service_says_when_the_sound_begins() -> None:
    service = ReadAloudService(tts=_TTS(), player=_Player(), selection=None)
    events: list[str] = []
    done = threading.Event()
    service.add_listener(lambda speaking: events.append(f"taler={speaking}"))
    service.add_sound_listener(lambda: events.append("lyd"))
    service.say("hej", on_done=done.set)
    service.wait(5)
    assert events == ["taler=True", "lyd", "taler=False"]
