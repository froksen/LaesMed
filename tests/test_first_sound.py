"""Hurtigere første lyd: lang første sætning deles ved komma, og næste sætning beregnes forud."""

import re
import threading
import time
from dataclasses import dataclass

import numpy as np
import pytest

from laesmed.audio.player import read_ahead
from laesmed.tts import piper_engine
from laesmed.tts.piper_engine import FIRST_PART_MAX, PiperEngine, split_long_start

LONG = (
    "Dette er en meget lang første sætning, som fortsætter med mange ord, fordi der ikke "
    "kom et punktum. Og så en kort."
)


def test_long_first_sentence_is_split_at_a_comma() -> None:
    assert split_long_start(LONG) == [
        "Dette er en meget lang første sætning, ",
        "som fortsætter med mange ord, fordi der ikke kom et punktum. Og så en kort.",
    ]
    assert "".join(split_long_start(LONG)) == LONG


@pytest.mark.parametrize(
    "text",
    [
        "Kort sætning, med komma. " + "x " * FIRST_PART_MAX,  # første sætning er kort
        "Ja, " + "ord " * 30 + "uden flere kommaer.",  # kun et komma for tidligt
        "ord " * 40,  # intet komma
        "",
    ],
)
def test_short_or_unsplittable_text_is_left_alone(text) -> None:
    assert split_long_start(text) == [text]


def test_a_number_with_comma_is_not_split() -> None:
    text = "Prisen var 12,50 kr. " + "og så videre " * 10
    assert split_long_start(text) == [text]


@dataclass
class _Alignment:
    phoneme: str
    num_samples: int


@dataclass
class _Chunk:
    phonemes: list[str]
    phoneme_alignments: list[_Alignment]
    sample_rate: int = 22050

    @property
    def audio_int16_array(self) -> np.ndarray:
        return np.zeros(10, dtype=np.int16)


class _TextVoice:
    """Som PiperVoice: en sætning pr. punktum, et stemmeord pr. ord i teksten."""

    def __init__(self) -> None:
        self.texts: list[str] = []

    def phonemize(self, text: str) -> list[list[str]]:
        return [["a", " "] * len(text.split())]

    def synthesize(self, text, syn_config=None, include_alignments=False):  # noqa: ANN001, ANN201
        self.texts.append(text)
        for sentence in re.findall(r"[^.]+\.?", text):
            if not sentence.strip():
                continue
            phonemes = ["a", " "] * len(sentence.split())
            yield _Chunk(phonemes, [_Alignment(p, 10) for p in phonemes])


def test_words_still_line_up_after_the_split() -> None:
    engine = PiperEngine.__new__(PiperEngine)
    engine._voice = _TextVoice()
    engine._config = None
    engine.word_timing = True
    chunks = list(engine.synthesize(LONG))
    assert engine._voice.texts == split_long_start(LONG)
    spans = [LONG[c.span[0] : c.span[1]] for c in chunks]
    assert spans[0] == "Dette er en meget lang første sætning,"
    assert spans[-1] == "Og så en kort."
    words = [LONG[w.start : w.end] for c in chunks for w in c.words]
    assert words == LONG.split()


def test_next_sentence_is_made_while_the_first_plays() -> None:
    made: list[float] = []

    def slow():
        for i in range(3):
            time.sleep(0.05)
            made.append(time.monotonic())
            yield i

    got = []
    for chunk in read_ahead(slow(), threading.Event()):
        got.append(chunk)
        time.sleep(0.2)  # "afspilning"
        if chunk == 0:
            assert len(made) >= 2  # sætning 2 er klar, før sætning 1 er spillet
    assert got == [0, 1, 2]


def test_read_ahead_passes_errors_on() -> None:
    def broken():
        yield 1
        raise ValueError("stemmen fejlede")

    it = read_ahead(broken(), threading.Event())
    assert next(it) == 1
    with pytest.raises(ValueError):
        next(it)


def test_read_ahead_stops() -> None:
    stop = threading.Event()

    def endless():
        i = 0
        while True:
            yield i
            i += 1

    got = []
    for chunk in read_ahead(endless(), stop):
        got.append(chunk)
        if chunk == 2:
            stop.set()
    assert got[:3] == [0, 1, 2] and len(got) <= 4


def test_piper_is_never_used_by_two_threads_at_once(monkeypatch) -> None:
    busy = threading.Lock()
    clashes: list[int] = []

    class _Voice(_TextVoice):
        def synthesize(self, text, syn_config=None, include_alignments=False):  # noqa: ANN001, ANN201
            for chunk in super().synthesize(text):
                if not busy.acquire(blocking=False):
                    clashes.append(1)
                    yield chunk
                    continue
                time.sleep(0.01)
                busy.release()
                yield chunk

    def engine() -> PiperEngine:
        e = PiperEngine.__new__(PiperEngine)
        e._voice = _Voice()
        e._config = None
        e.word_timing = False
        return e

    threads = [
        threading.Thread(target=lambda: list(engine().synthesize("En. To. Tre. Fire.")))
        for _ in range(4)
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join(5)
    assert clashes == []
    assert piper_engine._PIPER_LOCK.acquire(blocking=False)
    piper_engine._PIPER_LOCK.release()
