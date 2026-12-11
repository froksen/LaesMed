"""Diktering undervejs: talen genkendes i bidder ved pauser, mens der optages."""

import threading

import numpy as np

from laesmed.services import live_dictation as live
from laesmed.services.dictation import DictationService
from laesmed.services.live_dictation import LiveTranscription, cut_point, join_pieces

# Testene bruger korte bidder (4 s): det er reglerne for at skære, der testes
MIN = 4.0

SR = 16000


def s(seconds: float) -> int:
    return int(seconds * SR)


def _audio(seconds: float) -> np.ndarray:
    return np.zeros(s(seconds), dtype=np.float32)


def test_waits_until_there_is_enough() -> None:
    assert cut_point(_audio(3), [(0, s(2))], MIN) is None


def test_cuts_in_the_pause_after_speech() -> None:
    # Tale 0-5 s, så stilhed til 6 s: skær midt i pausen
    assert cut_point(_audio(6), [(0, s(5))], MIN) == s(5.5)


def test_waits_while_speaking_without_a_pause() -> None:
    assert cut_point(_audio(6), [(0, s(5.9))], MIN) is None


def test_cuts_in_the_last_pause_between_words() -> None:
    speech = [(0, s(2)), (s(3), s(4.5)), (s(5.5), s(9.9))]
    assert cut_point(_audio(10), speech, MIN) == s(5)  # pausen 4,5-5,5 s


def test_pause_before_min_piece_is_not_used() -> None:
    speech = [(0, s(1)), (s(2), s(7.9))]  # eneste pause ved 1,5 s: for tidligt
    assert cut_point(_audio(8), speech, MIN) is None


def test_long_speech_is_cut_in_the_longest_pause() -> None:
    speech = [(0, s(1)), (s(1.6), s(2)), (s(2.1), s(25.9))]
    assert cut_point(_audio(26), speech, MIN) == s(1.3)


def test_long_speech_without_pauses_is_cut_anyway() -> None:
    assert cut_point(_audio(26), [(0, s(26))], MIN) == s(25.5)


def test_silence_is_dropped() -> None:
    assert cut_point(_audio(5), [], MIN) == s(4.5)


class _GrowingRecording:
    """Optagelse, der vokser, mens testen kører."""

    def __init__(self) -> None:
        self.audio = np.zeros(0, dtype=np.float32)
        self.lock = threading.Lock()

    def add(self, seconds: float, value: float) -> None:
        with self.lock:
            self.audio = np.concatenate([self.audio, np.full(s(seconds), value, np.float32)])

    def audio_since(self, start: int) -> np.ndarray:
        with self.lock:
            return self.audio[start:]


def _speech_where_loud(audio: np.ndarray) -> list[tuple[int, int]]:
    """Tale = lydprøver med værdien 1 (stilhed er 0)."""
    loud = np.flatnonzero(audio > 0.5)
    if len(loud) == 0:
        return []
    breaks = np.flatnonzero(np.diff(loud) > 1)
    starts = [loud[0], *loud[breaks + 1]]
    ends = [*loud[breaks], loud[-1]]
    return [(int(a), int(b) + 1) for a, b in zip(starts, ends, strict=True)]


def _transcriber(calls: list[float]):
    """Et ord pr. stykke tale ("ord5" = 5 s tale). Pauserne er kortet ned i lyden."""

    def transcribe(audio: np.ndarray) -> str:
        calls.append(len(audio) / SR)
        pieces = _speech_where_loud(audio)
        return " ".join(f"ord{round((b - a) / SR)}" for a, b in pieces)

    return transcribe


def _live(transcribe, recording) -> LiveTranscription:
    run = LiveTranscription(transcribe, recording.audio_since, _speech_where_loud, poll=0.01)
    run._min_piece = MIN
    return run


def _wait_for(condition, timeout: float = 5.0) -> None:
    done = threading.Event()
    for _ in range(int(timeout / 0.01)):
        if condition():
            return
        done.wait(0.01)
    raise AssertionError("skete ikke")


def test_pieces_are_recognised_while_recording() -> None:
    recording, calls = _GrowingRecording(), []
    run = _live(_transcriber(calls), recording)
    run.start()
    recording.add(5, 1.0)  # 5 s tale
    recording.add(1, 0.0)  # pause
    _wait_for(lambda: len(calls) == 1)  # genkendt, mens der stadig optages
    assert calls == [5.2]  # talen + lidt polstring, pausen er kortet ned
    recording.add(2, 1.0)  # 2 s mere tale, så stop
    text = run.finish(recording.audio_since(0))
    assert text == "ord5 ord2"
    assert calls == [5.2, 2.2]  # ved stop: kun det sidste stykke


def test_silent_piece_is_not_sent_to_whisper() -> None:
    recording, calls = _GrowingRecording(), []
    run = _live(_transcriber(calls), recording)
    run.start()
    recording.add(5, 0.0)
    _wait_for(lambda: run._done > 0)
    assert calls == []
    recording.add(3, 1.0)
    assert run.finish(recording.audio_since(0)) == "ord3"


def test_error_while_recording_leaves_the_rest_for_the_end() -> None:
    recording, calls = _GrowingRecording(), []
    good = _transcriber(calls)
    first = [True]

    def flaky(audio):
        if first[0]:
            first[0] = False
            raise RuntimeError("fejl")
        return good(audio)

    run = _live(flaky, recording)
    run.start()
    recording.add(5, 1.0)
    recording.add(1, 0.0)
    _wait_for(lambda: not run._thread.is_alive())
    recording.add(2, 1.0)
    assert run.finish(recording.audio_since(0)) == "ord5 ord2"  # alt på én gang til sidst


class _LiveRecorder(_GrowingRecording):
    on_limit_reached = None

    def start(self) -> None:
        self.add(5, 1.0)
        self.add(1, 0.0)
        self.add(2, 1.0)

    def stop(self) -> np.ndarray:
        return self.audio_since(0)


class _Engine:
    """Som WhisperEngine: segments uden vad_filter bruges undervejs, transcribe ellers."""

    def __init__(self) -> None:
        self.calls: list[float] = []
        self.transcribe = _transcriber(self.calls)
        self.vad_filter: list[bool] = []

    def segments(self, audio, vad_filter=True):
        self.vad_filter.append(vad_filter)
        return [(0.0, len(audio) / SR, self.transcribe(audio))]


class _Injector:
    def __init__(self) -> None:
        self.text = ""

    def insert(self, text: str) -> None:
        self.text += text


def _service(live_on: bool):
    engine, injector = _Engine(), _Injector()
    svc = DictationService(_LiveRecorder(), engine, injector, live=lambda: live_on)
    return svc, engine, injector


def test_dictation_uses_live_recognition_when_turned_on(monkeypatch) -> None:
    monkeypatch.setattr(live, "find_speech", _speech_where_loud)
    monkeypatch.setattr(live, "POLL", 0.01)
    monkeypatch.setattr(live, "MIN_PIECE", MIN)
    svc, engine, injector = _service(live_on=True)
    svc.toggle()
    _wait_for(lambda: len(engine.calls) == 1)
    svc.toggle()
    svc.wait(5)
    assert injector.text == "ord5 ord2 "
    assert engine.calls == [5.2, 2.2]


def test_dictation_without_live_recognises_everything_at_the_end() -> None:
    svc, engine, injector = _service(live_on=False)
    svc.toggle()
    svc.toggle()
    svc.wait(5)
    assert injector.text == "ord5 ord2 "
    assert engine.calls == [8.0]


def test_setting_is_off_by_default_and_saved(tmp_path, monkeypatch) -> None:
    from laesmed import config

    monkeypatch.setattr(config, "config_path", lambda: tmp_path / "config.toml")
    cfg = config.Config()
    assert not cfg.live_dictation and not cfg.live_dictation_active
    cfg.live_dictation = True
    config.save_config(cfg)
    loaded = config.load_config()
    assert loaded.live_dictation and loaded.live_dictation_active


def test_default_pieces_are_long_so_short_dictation_is_unchanged() -> None:
    """Whisper regner altid på 30 s: korte bidder ville gøre det langsommere."""
    assert live.MIN_PIECE >= 10
    speech = [(0, s(5)), (s(6), s(9))]
    assert cut_point(_audio(10), speech) is None


def test_slow_computer_gets_longer_pieces(monkeypatch) -> None:
    monkeypatch.setattr(live, "MIN_PIECE", MIN)
    recording, clock = _GrowingRecording(), [0.0]

    def slow(audio):
        clock[0] += 3.0  # 3 s at genkende en bid
        return "x"

    run = _live(slow, recording)
    run._clock = lambda: clock[0]
    run.start()
    recording.add(5, 1.0)
    recording.add(1, 0.0)
    _wait_for(lambda: run._done > 0)
    assert run._min_piece == 9.0  # 3 x 3 s
    run.finish(recording.audio_since(0))


def test_pieces_are_joined_like_sentences() -> None:
    assert join_pieces(["Jeg gik hjem.", "heldigvis regnede det ikke.", ""]) == (
        "Jeg gik hjem. Heldigvis regnede det ikke."
    )
    assert join_pieces(["og så", "gik jeg"]) == "og så gik jeg"  # midt i en sætning
    assert join_pieces([]) == ""


def test_long_pauses_are_squeezed_before_whisper() -> None:
    audio = np.concatenate([np.ones(s(2)), np.zeros(s(5)), np.ones(s(1))]).astype(np.float32)
    squeezed = live.squeeze_pauses(audio, [(0, s(2)), (s(7), s(8))])
    pad, keep = live.SPEECH_PAD, live.KEEP_PAUSE
    assert len(squeezed) == s(2 + pad) + s(keep) + s(1 + pad)  # 5 s pause -> 0,6 s
    assert squeezed.sum() == s(3)  # al talen er med, én gang


def test_close_speech_is_not_doubled() -> None:
    audio = np.ones(s(3), dtype=np.float32)
    squeezed = live.squeeze_pauses(audio, [(0, s(1)), (s(1.1), s(2))])
    assert len(squeezed) == s(2 + live.SPEECH_PAD)


def test_live_dictation_asks_whisper_not_to_remove_silence(monkeypatch) -> None:
    monkeypatch.setattr(live, "find_speech", _speech_where_loud)
    monkeypatch.setattr(live, "POLL", 0.01)
    monkeypatch.setattr(live, "MIN_PIECE", MIN)
    svc, engine, _ = _service(live_on=True)
    svc.toggle()
    svc.toggle()
    svc.wait(5)
    assert engine.vad_filter and not any(engine.vad_filter)


def test_engine_without_segments_still_works() -> None:
    """En talegenkendelse med kun transcribe bruges, som den er."""
    svc = DictationService(_LiveRecorder(), _TextOnly(), _Injector(), live=lambda: True)
    assert svc._transcribe_squeezed(_audio(2)) == "hej"


class _TextOnly:
    def transcribe(self, audio):
        return "hej"


# -- bidderne skrives ind, mens der tales -------------------------------------------
def test_piece_is_written_while_still_recording(monkeypatch) -> None:
    """Teksten kommer undervejs, ikke først ved stop."""
    monkeypatch.setattr(live, "find_speech", _speech_where_loud)
    monkeypatch.setattr(live, "POLL", 0.01)
    monkeypatch.setattr(live, "MIN_PIECE", MIN)
    svc, engine, injector = _service(live_on=True)
    svc.toggle()
    _wait_for(lambda: injector.text == "ord5 ")  # skrevet, mens der optages
    assert svc.state.name == "RECORDING"
    svc.toggle()
    svc.wait(5)
    assert injector.text == "ord5 ord2 "


def test_capital_letter_after_full_stop_across_written_pieces() -> None:
    recording, written = _GrowingRecording(), []
    texts = iter(["Første sætning.", "anden sætning"])
    run = LiveTranscription(
        lambda audio: next(texts), recording.audio_since, _speech_where_loud, 0.01, written.append
    )
    run._min_piece = MIN
    run.start()
    recording.add(5, 1.0)
    recording.add(1, 0.0)
    _wait_for(lambda: written == ["Første sætning."])
    recording.add(2, 1.0)
    assert run.finish(recording.audio_since(0)) == "Anden sætning"


def test_writing_fails_then_the_rest_waits_for_the_end() -> None:
    recording, calls = _GrowingRecording(), []

    def broken(text):
        raise OSError("vinduet er lukket")

    run = LiveTranscription(
        _transcriber(calls), recording.audio_since, _speech_where_loud, 0.01, broken
    )
    run._min_piece = MIN
    run.start()
    recording.add(5, 1.0)
    recording.add(1, 0.0)
    _wait_for(lambda: len(calls) == 1)
    recording.add(2, 1.0)
    assert run.finish(recording.audio_since(0)) == "ord5 ord2"  # intet tabt


def test_read_back_gets_all_pieces_and_nothing_heard_is_not_said(monkeypatch) -> None:
    monkeypatch.setattr(live, "find_speech", _speech_where_loud)
    monkeypatch.setattr(live, "POLL", 0.01)
    monkeypatch.setattr(live, "MIN_PIECE", MIN)
    engine, injector, read, said = _Engine(), _Injector(), [], []

    class OnlyFirstPiece(_LiveRecorder):
        def start(self) -> None:
            self.add(5, 1.0)
            self.add(1, 0.0)

    svc = DictationService(
        OnlyFirstPiece(),
        engine,
        injector,
        live=lambda: True,
        read_back=read.append,
        tell_user=said.append,
    )
    svc.toggle()
    _wait_for(lambda: injector.text == "ord5 ")
    svc.toggle()  # resten er stilhed
    svc.wait(5)
    assert injector.text == "ord5 "
    assert read == ["ord5"]
    assert said == []  # bidden blev skrevet: ikke "Jeg hørte ikke noget"
