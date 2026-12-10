"""Hurtigere opstart: stemmen indlæses i baggrunden, og andet venter til knaplinjen vises."""

import threading

import pytest

from laesmed import daemon
from laesmed.tts.lazy import LazyVoice


class _Voice:
    def __init__(self) -> None:
        self.speed = 1.0

    def synthesize(self, text):
        return [text]


def test_reading_waits_for_the_voice() -> None:
    release = threading.Event()

    def load():
        release.wait(5)
        return _Voice()

    voice = LazyVoice(load, speed=1.3)
    assert not voice.ready
    voice.speed = 0.8  # ændret i indstillingerne, mens stemmen indlæses
    result: list = []
    reader = threading.Thread(target=lambda: result.extend(voice.synthesize("hej")))
    reader.start()
    reader.join(0.1)
    assert reader.is_alive()  # venter på stemmen
    release.set()
    reader.join(5)
    assert result == ["hej"]
    assert voice.ready and voice._voice.speed == 0.8


def test_speed_goes_to_the_loaded_voice() -> None:
    voice = LazyVoice(_Voice)
    assert voice.wait(5)
    voice.speed = 1.5
    assert voice._voice.speed == 1.5 and voice.speed == 1.5


def test_failed_voice_gives_an_error_when_reading() -> None:
    def load():
        raise OSError("filen mangler")

    voice = LazyVoice(load)
    assert voice.wait(5)
    with pytest.raises(RuntimeError):
        voice.synthesize("hej")


def test_later_runs_jobs_only_when_started() -> None:
    later = daemon.Later()
    done = threading.Event()
    later.add("job", done.set)
    assert not done.wait(0.1)
    later.start()
    assert done.wait(5)
    late = threading.Event()
    later.add("sent", late.set)  # efter start: med det samme
    assert late.wait(5)


def test_later_starts_once_and_survives_errors() -> None:
    later = daemon.Later()
    calls: list[int] = []
    later.add("fejl", lambda: 1 / 0)
    later.add("tæl", lambda: calls.append(1))
    later.start()
    later.start()
    for thread in threading.enumerate():
        if thread.name in ("fejl", "tæl"):
            thread.join(5)
    assert calls == [1]


def test_later_can_wait_a_moment() -> None:
    later = daemon.Later()
    done = threading.Event()
    later.add("job", done.set)
    later.start(delay=0.05)
    assert not done.is_set()
    assert done.wait(5)


def test_shutdown_waits_for_the_voice() -> None:
    from laesmed.tts.switchable import SwitchableVoice

    release = threading.Event()
    voice = LazyVoice(lambda: (release.wait(5), _Voice())[1])
    threading.Timer(0.1, release.set).start()
    daemon._wait_for_voice(SwitchableVoice(voice))
    assert voice.ready
    daemon._wait_for_voice(object())  # stum stemme: intet at vente på
