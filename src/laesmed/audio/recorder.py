"""Optagelse fra mikrofonen (16 kHz mono, som Whisper vil have det)."""

from __future__ import annotations

import threading
from collections.abc import Callable
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    import sounddevice as sd

SAMPLE_RATE = 16000
MAX_SECONDS = 120  # sikkerhed: stop af sig selv efter 2 minutter
# Lydniveauet vises fra -60 dB (stille værelse) til -10 dB (højt tæt på mikrofonen)
QUIET_DB = -60.0
LOUD_DB = -10.0


def level_of(block: np.ndarray) -> float:
    """Hvor højt der tales i en lydblok, fra 0 (stille) til 1 (højt)."""
    if block.size == 0:
        return 0.0
    rms = float(np.sqrt(np.mean(np.square(block, dtype=np.float64))))
    db = 20 * np.log10(rms + 1e-10)
    return float(np.clip((db - QUIET_DB) / (LOUD_DB - QUIET_DB), 0.0, 1.0))


class Recorder:
    def __init__(self) -> None:
        self._stream: sd.InputStream | None = None
        self._blocks: list[np.ndarray] = []
        self._lock = threading.Lock()
        self.on_limit_reached: Callable[[], None] | None = None
        self.level = 0.0  # lydniveauet i den seneste blok (0-1), vises på knappen

    @property
    def recording(self) -> bool:
        return self._stream is not None

    def start(self) -> None:
        with self._lock:
            if self._stream is not None:
                return
            self._blocks = []
            self.level = 0.0
            import sounddevice as sd  # sent: se audio/__init__.py

            self._stream = sd.InputStream(
                samplerate=SAMPLE_RATE, channels=1, dtype="float32", callback=self._callback
            )
            self._stream.start()

    def stop(self) -> np.ndarray:
        """Stop og returnér lyden som float32-array i [-1, 1]."""
        with self._lock:
            stream, self._stream = self._stream, None
            self.level = 0.0
            if stream is not None:
                stream.stop()
                stream.close()
            if not self._blocks:
                return np.zeros(0, dtype=np.float32)
            audio = np.concatenate(self._blocks).reshape(-1)
            self._blocks = []
            return audio

    def audio_since(self, start: int) -> np.ndarray:
        """Lyden fra lydprøve nummer start og frem, mens der optages (til diktering
        undervejs). Optagelsen fortsætter."""
        with self._lock:
            blocks = list(self._blocks)
        if not blocks:
            return np.zeros(0, dtype=np.float32)
        return np.concatenate(blocks).reshape(-1)[start:]

    def _callback(self, indata: np.ndarray, frames: int, time, status) -> None:  # noqa: ANN001
        self._blocks.append(indata.copy())
        self.level = level_of(indata)
        if sum(len(b) for b in self._blocks) >= MAX_SECONDS * SAMPLE_RATE and self.on_limit_reached:
            cb, self.on_limit_reached = self.on_limit_reached, None
            threading.Thread(target=cb, daemon=True).start()
