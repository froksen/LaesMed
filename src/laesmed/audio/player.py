"""Afspilning af lyd, der kan stoppes midt i en sætning."""

from __future__ import annotations

import threading
from collections.abc import Callable, Iterable

import numpy as np
import sounddevice as sd

from laesmed.tts.piper_engine import SpeechChunk

_BLOCK = 1024  # frames pr. skrivning (~45 ms ved 22050 Hz)
_PAUSE = 0.15  # sekunders pause mellem sætninger

# Kaldes under afspilning med sætningen og hvor mange af dens lydprøver, der er hørt
PositionCallback = Callable[[SpeechChunk, int], None]


class PlaybackClock:
    """Holder styr på, hvilken sætning og lydprøve eleven hører lige nu.

    Lyden skrives til lydkortet før den høres: `latency` lydprøver ligger i bufferen.
    Det, der høres, er altså det skrevne minus bufferen, og det kan stadig være den
    forrige sætning.
    """

    def __init__(self, latency: int) -> None:
        self._latency = max(0, latency)
        self._written = 0
        self._chunks: list[tuple[int, SpeechChunk]] = []  # (første lydprøve i alt, sætning)

    def begin(self, chunk: SpeechChunk) -> None:
        self._chunks.append((self._written, chunk))

    def wrote(self, samples: int) -> tuple[SpeechChunk, int] | None:
        """Der er skrevet `samples` mere. Giver (sætningen, lydprøve i den), der høres."""
        self._written += samples
        heard = self._written - self._latency
        current = None
        for start, chunk in self._chunks:
            if start > heard:
                break
            current = (chunk, heard - start)
        # Glem sætninger, der er hørt færdig
        while len(self._chunks) > 1 and self._chunks[1][0] <= heard:
            self._chunks.pop(0)
        return current


class Player:
    def play(
        self,
        chunks: Iterable[SpeechChunk],
        stop: threading.Event,
        on_position: PositionCallback | None = None,
    ) -> None:
        """Afspil sætninger efterhånden som de bliver klar. Returnerer når færdig/stoppet."""
        stream: sd.OutputStream | None = None
        clock: PlaybackClock | None = None

        def write(data: np.ndarray) -> None:
            stream.write(data)
            if clock is not None and on_position is not None:
                heard = clock.wrote(len(data))
                if heard is not None:
                    on_position(*heard)

        try:
            for chunk in chunks:
                if stop.is_set():
                    return
                if stream is None:
                    stream = sd.OutputStream(
                        samplerate=chunk.sample_rate, channels=1, dtype="int16"
                    )
                    stream.start()
                    if on_position is not None:
                        clock = PlaybackClock(round(stream.latency * chunk.sample_rate))
                if clock is not None:
                    clock.begin(chunk)
                audio = np.ascontiguousarray(chunk.audio, dtype=np.int16).reshape(-1, 1)
                for start in range(0, len(audio), _BLOCK):
                    if stop.is_set():
                        stream.abort()
                        return
                    write(audio[start : start + _BLOCK])
                # kort pause mellem sætninger
                write(np.zeros((int(chunk.sample_rate * _PAUSE), 1), dtype=np.int16))
        finally:
            if stream is not None:
                if not stop.is_set():
                    stream.stop()  # lad bufferen spille færdig
                stream.close()
