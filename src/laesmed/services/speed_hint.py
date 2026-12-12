"""Foreslå den hurtige talegenkendelse, hvis den valgte er for langsom til computeren.

Standard er "Dansk – hurtig". Vælger man en præcis model på en langsom computer, kan
man komme til at vente længere på teksten, end man har talt. Så får man én gang et
forslag om at skifte. Det afgøres ud fra målinger, ikke ud fra antal kerner.
"""

from __future__ import annotations

import logging
import time
from collections import deque
from collections.abc import Callable
from typing import TypeVar

import numpy as np

from laesmed.i18n import tr

log = logging.getLogger(__name__)
T = TypeVar("T")

SAMPLE_RATE = 16000
MIN_SECONDS = 3.0  # kortere optagelser siger ikke meget om hastigheden
SLOW_RATIO = 1.0  # genkendelsen tager længere tid end selve talen
SLOW_OF_LAST = (2, 3)  # langsom 2 af de sidste 3 gange
# Langsom model -> den hurtige på samme sprog
FASTER = {"dansk-turbo": "dansk-hurtig", "dansk-stor": "dansk-hurtig", "turbo": "hurtig"}
HINT = tr(
    "Diktering er langsom på denne computer. Vælg talegenkendelsen "
    "»{title}« i indstillingerne, så kommer teksten hurtigere."
)


class SpeedWatch:
    """Pakker talegenkendelsen ind og måler, hvor længe teksten er om at komme."""

    def __init__(
        self,
        transcriber,  # noqa: ANN001 - WhisperEngine
        tell_user: Callable[[str], None],
        already_shown: Callable[[], bool],
        mark_shown: Callable[[], None],
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._transcriber = transcriber
        self._tell_user = tell_user
        self._already_shown = already_shown
        self._mark_shown = mark_shown
        self._clock = clock
        self._slow: deque[bool] = deque(maxlen=SLOW_OF_LAST[1])

    def __getattr__(self, name: str):  # noqa: ANN204 - resten går videre (fx language)
        return getattr(self._transcriber, name)

    def transcribe(self, audio: np.ndarray) -> str:
        return self._timed(audio, lambda: self._transcriber.transcribe(audio))

    def segments(self, audio: np.ndarray, vad_filter: bool = True):  # noqa: ANN201
        """Tekst med tider (diktering undervejs). Måles som transcribe."""
        return self._timed(audio, lambda: self._transcriber.segments(audio, vad_filter=vad_filter))

    def _timed(self, audio: np.ndarray, work: Callable[[], T]) -> T:
        warm = getattr(self._transcriber, "loaded", True)  # første indlæsning tæller ikke
        start = self._clock()
        result = work()
        seconds = len(audio) / SAMPLE_RATE
        if warm and seconds >= MIN_SECONDS:
            self._measured((self._clock() - start) / seconds)
        return result

    def _measured(self, ratio: float) -> None:
        model = getattr(self._transcriber, "model_name", "")
        faster = FASTER.get(model)
        if faster is None or self._already_shown():
            return
        self._slow.append(ratio > SLOW_RATIO)
        log.info("Talegenkendelse: %.1f s pr. sekund tale (%s)", ratio, model)
        if sum(self._slow) < SLOW_OF_LAST[0]:
            return
        from laesmed.models.catalog import get

        info = get(faster)
        self._mark_shown()
        self._tell_user(HINT.format(title=info.title if info else faster))
