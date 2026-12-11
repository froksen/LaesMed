"""Afspilning af lyd, der kan stoppes midt i en sætning."""

from __future__ import annotations

import queue
import threading
from collections.abc import Callable, Iterable, Iterator
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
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


class _Failed:
    def __init__(self, error: BaseException) -> None:
        self.error = error


_DONE = object()


def read_ahead(chunks: Iterable[SpeechChunk], stop: threading.Event) -> Iterator[SpeechChunk]:
    """Beregn næste sætning, mens den nuværende afspilles.

    Før blev næste sætning først beregnet, når den forrige var skrevet til lydkortet.
    På en langsom computer gav det en pause mellem sætningerne.
    """
    ahead: queue.Queue = queue.Queue(maxsize=1)
    quit_ = threading.Event()  # afspilningen er slut eller stoppet

    def put(item: object) -> bool:
        while not quit_.is_set():
            try:
                ahead.put(item, timeout=0.1)
                return True
            except queue.Full:
                continue
        return False

    def produce() -> None:
        try:
            for chunk in chunks:
                if stop.is_set() or not put(chunk):
                    return
        except Exception as exc:  # noqa: BLE001 - gives videre til afspilningen
            put(_Failed(exc))
            return
        finally:
            put(_DONE)

    threading.Thread(target=produce, daemon=True, name="stemme-forud").start()
    try:
        while True:
            try:
                item = ahead.get(timeout=0.1)
            except queue.Empty:
                if stop.is_set():
                    return
                continue
            if item is _DONE:
                return
            if isinstance(item, _Failed):
                raise item.error
            yield item
    finally:
        quit_.set()


class Player:
    """Afspiller lyd. `paused` holder pause i afspilningen, så længe den er sat."""

    def __init__(self) -> None:
        self.paused = threading.Event()

    def _wait_while_paused(self, stream, stop: threading.Event) -> None:  # noqa: ANN001
        """Pause: lad lydkortet spille bufferen færdig og vent, til der fortsættes."""
        if not self.paused.is_set():
            return
        stream.stop()
        while self.paused.is_set() and not stop.is_set():
            stop.wait(0.05)
        if not stop.is_set():
            stream.start()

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
            for chunk in read_ahead(chunks, stop):
                if stop.is_set():
                    return
                if stream is None:
                    import sounddevice as sd  # sent: se audio/__init__.py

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
                    self._wait_while_paused(stream, stop)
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
