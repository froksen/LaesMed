"""En stemme, der indlæses i baggrunden, så knaplinjen kan vises med det samme.

At indlæse en Piper-stemme tager et halvt sekund eller mere på en skole-pc. Før
ventede hele opstarten på det. Nu begynder indlæsningen med det samme i en egen
tråd, og en oplæsning, der startes inden, venter bare, til stemmen er klar.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable, Iterable

from laesmed.tts.piper_engine import SpeechChunk
from laesmed.tts.switchable import Voice

log = logging.getLogger(__name__)


class LazyVoice:
    def __init__(self, load: Callable[[], Voice], speed: float = 1.0) -> None:
        self._speed = speed
        self._voice: Voice | None = None
        self._lock = threading.Lock()
        self._ready = threading.Event()
        threading.Thread(target=self._load, args=(load,), daemon=True, name="stemme").start()

    def _load(self, load: Callable[[], Voice]) -> None:
        try:
            voice = load()
            with self._lock:  # tempoet kan være ændret, mens stemmen blev indlæst
                voice.speed = self._speed
                self._voice = voice
        except Exception:
            log.exception("Kunne ikke indlæse stemmen")
        finally:
            self._ready.set()

    @property
    def ready(self) -> bool:
        return self._ready.is_set()

    def wait(self, timeout: float | None = None) -> bool:
        return self._ready.wait(timeout)

    @property
    def speed(self) -> float:
        return self._speed

    @speed.setter
    def speed(self, value: float) -> None:
        with self._lock:
            if self._voice is not None:
                self._voice.speed = value  # tjekker også, at tempoet er gyldigt
            self._speed = value

    def synthesize(self, text: str) -> Iterable[SpeechChunk]:
        """Venter, til stemmen er indlæst. Kaldes fra oplæsningens egen tråd."""
        self._ready.wait()
        if self._voice is None:
            raise RuntimeError("Stemmen kunne ikke indlæses")
        return self._voice.synthesize(text)
