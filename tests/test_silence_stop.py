"""Diktering, der stopper af sig selv ved stilhed (services/silence_stop.py)."""

import threading

import numpy as np

from laesmed.services import silence_stop
from laesmed.services.dictation import DictationService, DictationState
from laesmed.services.silence_stop import SilenceWatch

SR = 16000


def s(seconds: float) -> int:
    return int(seconds * SR)


class Recording:
    """Optagelsen, der vokser. Tale markeres med 1, stilhed med 0."""

    def __init__(self) -> None:
        self.audio = np.zeros(0, dtype=np.float32)

    def add(self, seconds: float, speech: bool) -> None:
        part = np.full(s(seconds), 1.0 if speech else 0.0, dtype=np.float32)
        self.audio = np.concatenate([self.audio, part])

    def audio_since(self, start: int) -> np.ndarray:
        return self.audio[start:]


def fake_find(window: np.ndarray) -> list[tuple[int, int]]:
    """Tale er der, hvor lyden er 1 (som Silero-VAD's [(start, slut)])."""
    idx = np.flatnonzero(window > 0.5)
    return [(int(idx[0]), int(idx[-1]) + 1)] if len(idx) else []


def watch(rec: Recording) -> SilenceWatch:
    return SilenceWatch(rec.audio_since, on_silence=lambda: None, find=fake_find)


def test_keeps_listening_while_talking_and_in_short_pauses() -> None:
    rec, w = Recording(), None
    rec.add(1.0, speech=False)
    w = watch(rec)
    assert not w.check()  # ikke talt endnu
    rec.add(3.0, speech=True)
    assert not w.check()
    rec.add(1.5, speech=False)  # kort pause midt i en sætning
    assert not w.check()
    rec.add(2.0, speech=True)
    assert not w.check()


def test_stops_after_two_seconds_of_silence_after_speech() -> None:
    rec = Recording()
    w = watch(rec)
    rec.add(3.0, speech=True)
    assert not w.check()
    rec.add(silence_stop.SILENCE - 0.3, speech=False)
    assert not w.check()
    rec.add(0.5, speech=False)
    assert w.check()


def test_stops_when_nothing_is_said_at_all() -> None:
    rec = Recording()
    w = watch(rec)
    rec.add(silence_stop.NO_SPEECH - 1, speech=False)
    assert not w.check()  # tænker stadig
    rec.add(1.5, speech=False)
    assert w.check()


def test_only_looks_at_the_newest_audio() -> None:
    """Lange dikteringer: der ses kun på de sidste sekunder hver gang."""
    rec, seen = Recording(), []
    w = SilenceWatch(rec.audio_since, lambda: None, find=lambda a: seen.append(len(a)) or [(0, 1)])
    for _ in range(20):
        rec.add(1.0, speech=True)
        w.check()
    assert max(seen) <= s(silence_stop.WINDOW)


class LiveRecorder:
    def __init__(self, rec: Recording) -> None:
        self.rec = rec
        self.on_limit_reached = None

    def start(self) -> None:
        pass

    def stop(self) -> np.ndarray:
        return self.rec.audio

    def audio_since(self, start: int) -> np.ndarray:
        return self.rec.audio_since(start)


class Transcriber:
    def transcribe(self, audio: np.ndarray) -> str:
        return "Hej med dig."


class Injector:
    def __init__(self) -> None:
        self.text = ""

    def insert(self, text: str) -> None:
        self.text += text


def test_dictation_stops_by_itself_and_writes_the_text(monkeypatch) -> None:
    monkeypatch.setattr(silence_stop, "find_speech", fake_find)
    monkeypatch.setattr(silence_stop, "POLL", 0.02)
    rec, injector = Recording(), Injector()
    states: list[DictationState] = []
    svc = DictationService(LiveRecorder(rec), Transcriber(), injector, stop_on_silence=lambda: True)
    idle = threading.Event()
    svc.add_listener(lambda st: (states.append(st), st is DictationState.IDLE and idle.set()))
    assert svc.toggle() is DictationState.RECORDING
    rec.add(2.0, speech=True)
    rec.add(2.5, speech=False)
    assert idle.wait(5)
    assert states == [DictationState.RECORDING, DictationState.TRANSCRIBING, DictationState.IDLE]
    assert injector.text == "Hej med dig. "


def test_off_by_default_no_watch() -> None:
    rec = Recording()
    svc = DictationService(LiveRecorder(rec), Transcriber(), Injector())
    svc.toggle()
    assert svc._silence is None
    svc.toggle()
    svc.wait(2)


def test_setting_is_off_by_default_and_saved(tmp_path, monkeypatch) -> None:
    from laesmed import config

    monkeypatch.setattr(config, "config_path", lambda: tmp_path / "config.toml")
    cfg = config.Config()
    assert not cfg.stop_on_silence and not cfg.stop_on_silence_active
    cfg.stop_on_silence = True
    config.save_config(cfg)
    loaded = config.load_config()
    assert loaded.stop_on_silence and loaded.stop_on_silence_active
    loaded.dictation_enabled = False
    assert not loaded.stop_on_silence_active
