"""Stop dikteringen af sig selv, når man holder op med at tale (slås til i indstillingerne).

Så skal man kun klikke én gang: tal, hold en pause, og teksten bliver skrevet. Det
hjælper fx dem, der har svært ved at ramme knappen igen, eller som glemmer at klikke.

Hvert kvarte sekund ser vagten på de sidste sekunders lyd med Silero-VAD (den samme,
som finder pauser i "Genkend undervejs"). Når der har været tale, og der derefter har
været stille i SILENCE sekunder, stopper den. Er der slet ikke blevet talt efter
NO_SPEECH sekunder, stopper den også (så kommer beskeden "Jeg hørte ikke noget").
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable

from laesmed.services.live_dictation import SAMPLE_RATE, AudioSince, FindSpeech, find_speech

log = logging.getLogger(__name__)

SILENCE = 2.0  # sekunders stilhed efter tale, før der stoppes
NO_SPEECH = 15.0  # sekunder uden nogen tale: så stoppes der også
POLL = 0.25  # sekunder mellem hvert kig på lyden
WINDOW = 3.0  # sekunder lyd, der ses på hver gang (mere end SILENCE)


class SilenceWatch:
    def __init__(
        self,
        audio_since: AudioSince,
        on_silence: Callable[[], None],
        find: FindSpeech | None = None,
        poll: float | None = None,
    ) -> None:
        self._audio_since = audio_since
        self._on_silence = on_silence
        self._find = find or find_speech
        self._poll = POLL if poll is None else poll
        self._stop = threading.Event()
        self._offset = 0  # hvor i optagelsen det næste vindue begynder (lydprøver)
        self._heard = False
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, daemon=True, name="stilhed")
        self._thread.start()

    def stop(self) -> None:
        """Stop vagten. Venter ikke: kan kaldes fra vagtens egen tråd (via on_silence)."""
        self._stop.set()

    def _run(self) -> None:
        while not self._stop.wait(self._poll):
            try:
                silent = self.check()
            except Exception:  # noqa: BLE001 - så stopper man selv, som uden vagten
                log.exception("Kunne ikke lytte efter stilhed")
                return
            if silent and not self._stop.is_set():
                log.info("Stilhed: stopper dikteringen")
                self._on_silence()
                return

    def check(self) -> bool:
        """Kig på den nyeste lyd. True: der er talt færdig (eller slet ikke talt)."""
        audio = self._audio_since(self._offset)
        total = self._offset + len(audio)
        window = audio[-int(WINDOW * SAMPLE_RATE) :]
        self._offset = max(0, total - int(WINDOW * SAMPLE_RATE))
        speech = self._find(window) if len(window) else []
        if speech:
            self._heard = True
            silent_for = (len(window) - max(end for _, end in speech)) / SAMPLE_RATE
        else:
            silent_for = len(window) / SAMPLE_RATE
        if self._heard:
            return silent_for >= SILENCE
        return total / SAMPLE_RATE >= NO_SPEECH
