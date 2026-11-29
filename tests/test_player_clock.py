"""Afspillerens ur: hvilken sætning og lydprøve eleven hører lige nu."""

import numpy as np

from laesmed.audio.player import PlaybackClock
from laesmed.tts.piper_engine import SpeechChunk


def chunk() -> SpeechChunk:
    return SpeechChunk(audio=np.zeros(1000, dtype=np.int16), sample_rate=22050)


def test_what_is_heard_lags_behind_what_is_written() -> None:
    clock = PlaybackClock(latency=300)
    first = chunk()
    clock.begin(first)
    assert clock.wrote(200) is None  # alt ligger stadig i lydkortets buffer
    assert clock.wrote(300) == (first, 200)


def test_the_previous_sentence_is_heard_while_the_next_is_written() -> None:
    clock = PlaybackClock(latency=300)
    first, second = chunk(), chunk()
    clock.begin(first)
    clock.wrote(1000)
    clock.begin(second)
    assert clock.wrote(100) == (first, 800)
    assert clock.wrote(400) == (second, 200)


def test_no_latency() -> None:
    clock = PlaybackClock(latency=0)
    only = chunk()
    clock.begin(only)
    assert clock.wrote(10) == (only, 10)
