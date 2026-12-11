"""Tjenesten 'diktér' – uafhængig af styresystem.

Klik én gang: optagelse starter. Klik igen: teksten genkendes og skrives ind,
hvor markøren står. Er "genkend undervejs" slået til, genkendes talen i bidder ved
pauser, mens der optages, så teksten kommer hurtigere (se live_dictation).
Er talte kommandoer slået til, udføres "ny linje", "nyt afsnit" og "slet det sidste"
i stedet for at blive skrevet (se voice_commands). Er det slået til, læses teksten
op bagefter, så man kan høre, om den blev rigtig.
"""

from __future__ import annotations

import enum
import logging
import threading
from collections import deque
from collections.abc import Callable
from typing import Protocol

import numpy as np

from laesmed.platform.base import TextInjector
from laesmed.services.live_dictation import LiveTranscription
from laesmed.services.silence_stop import SilenceWatch
from laesmed.services.voice_commands import Command, split_commands

log = logging.getLogger(__name__)

SAMPLE_RATE = 16000
MIN_SECONDS = 0.4  # kortere end dette regnes for et fejlklik

MSG_NOTHING_HEARD = "Jeg hørte ikke noget. Prøv igen."
MSG_ERROR = "Dikteringen virkede ikke. Prøv igen."
MSG_NOTHING_TO_DELETE = "Der er ikke mere at slette."

# Hvor mange indsatte stykker "slet det sidste" kan gå tilbage
HISTORY = 20
NEW_LINES = {Command.NEW_LINE: "\n", Command.NEW_PARAGRAPH: "\n\n"}


class DictationState(enum.Enum):
    IDLE = "klar"
    RECORDING = "optager"
    TRANSCRIBING = "skriver"


class Recorder(Protocol):
    on_limit_reached: Callable[[], None] | None

    def start(self) -> None: ...
    def stop(self) -> np.ndarray: ...


class Transcriber(Protocol):
    def transcribe(self, audio: np.ndarray) -> str: ...


class SoundCues(Protocol):
    def start(self) -> None: ...
    def stop(self) -> None: ...


class DictationService:
    def __init__(
        self,
        recorder: Recorder,
        transcriber: Transcriber,
        injector: TextInjector,
        cues: SoundCues | None = None,
        before_recording: Callable[[], None] | None = None,
        tell_user: Callable[[str], None] | None = None,
        use_commands: Callable[[], bool] | None = None,
        read_back: Callable[[str], object] | None = None,
        language: Callable[[], str] | None = None,
        live: Callable[[], bool] | None = None,
        stop_on_silence: Callable[[], bool] | None = None,
    ) -> None:
        """:param language: sproget, der dikteres på lige nu (til talte kommandoer).
        :param live: genkend undervejs? Spørges ved hver optagelse (virker uden genstart).
        :param stop_on_silence: stop af sig selv, når der er talt færdig? Spørges også ved
            hver optagelse (silence_stop.py).
        """
        self._recorder = recorder
        self._transcriber = transcriber
        self._injector = injector
        self._cues = cues
        self._before_recording = before_recording
        self._tell_user = tell_user
        # Spørges ved hver diktering, så indstillingen virker uden genstart
        self._use_commands = use_commands or (lambda: False)
        self._language = language or (lambda: "da")
        # Det, diktering har skrevet ind (nyeste sidst), til "slet det sidste"
        self._history: deque[str] = deque(maxlen=HISTORY)
        # Læs den indsatte tekst op. Kaldes hver gang: funktionen afgør selv, om det er
        # slået til, så indstillingen virker uden genstart.
        self._read_back = read_back
        self._state = DictationState.IDLE
        self._lock = threading.Lock()
        self._listeners: list[Callable[[DictationState], None]] = []
        self._worker: threading.Thread | None = None
        self._live = live or (lambda: False)
        self._live_run: LiveTranscription | None = None
        self._written_live: list[str] = []  # skrevet undervejs i denne diktering
        self._stop_on_silence = stop_on_silence or (lambda: False)
        self._silence: SilenceWatch | None = None

    @property
    def state(self) -> DictationState:
        return self._state

    @property
    def level(self) -> float:
        """Lydniveauet fra mikrofonen (0-1), mens der optages. Ellers 0."""
        if self._state is not DictationState.RECORDING:
            return 0.0
        return float(getattr(self._recorder, "level", 0.0))

    def add_listener(self, callback: Callable[[DictationState], None]) -> None:
        """Kaldes ved hver tilstandsændring (fra en baggrundstråd)."""
        self._listeners.append(callback)

    def toggle(self) -> DictationState:
        """Start eller stop optagelse. Returnerer den tilstand, der blev skiftet til."""
        with self._lock:
            if self._state is DictationState.IDLE:
                self._start_locked()
                return self._state  # RECORDING, eller IDLE hvis mikrofonen fejlede
            if self._state is DictationState.RECORDING:
                self._finish_locked()
                return DictationState.TRANSCRIBING
            return self._state  # TRANSCRIBING: ignorér klik, til teksten er skrevet

    def finish(self) -> None:
        with self._lock:
            if self._state is DictationState.RECORDING:
                self._finish_locked()

    def insert_text(self, text: str) -> None:
        """Skriv tekst direkte (bruges til fejlfinding)."""
        self._injector.insert(text)

    def wait(self, timeout: float | None = None) -> None:
        if self._worker:
            self._worker.join(timeout)

    # -- intern ---------------------------------------------------------
    def _start_locked(self) -> None:
        if self._before_recording:
            self._before_recording()  # fx stop oplæsning, så den ikke bliver optaget
        if self._cues:
            self._cues.start()
        try:
            self._recorder.on_limit_reached = self.finish
            self._recorder.start()
        except Exception:
            log.exception("Kunne ikke starte optagelse")
            self._say(MSG_ERROR)
            return
        self._live_run = None
        audio_since = getattr(self._recorder, "audio_since", None)
        if audio_since is not None and self._live():
            self._written_live = []
            self._live_run = LiveTranscription(
                self._transcribe_squeezed, audio_since, on_piece=self._write_piece
            )
            self._live_run.start()
        self._silence = None
        if audio_since is not None and self._stop_on_silence():
            self._silence = SilenceWatch(audio_since, on_silence=self.finish)
            self._silence.start()
        self._set(DictationState.RECORDING)

    def _finish_locked(self) -> None:
        silence, self._silence = self._silence, None
        if silence is not None:
            silence.stop()
        audio = self._recorder.stop()
        if self._cues:
            self._cues.stop()
        self._set(DictationState.TRANSCRIBING)
        live, self._live_run = self._live_run, None
        self._worker = threading.Thread(
            target=self._transcribe_and_insert, args=(audio, live), daemon=True, name="dictation"
        )
        self._worker.start()

    def _transcribe_and_insert(
        self, audio: np.ndarray, live: LiveTranscription | None = None
    ) -> None:
        try:
            if len(audio) < MIN_SECONDS * SAMPLE_RATE:
                if live is not None:
                    live.finish(audio)  # stop den, intet at skrive
                log.info("Optagelsen var for kort")
                return
            if live is not None:
                text = live.finish(audio).strip()  # resten: bidderne er skrevet undervejs
                before = list(self._written_live)
            else:
                text = self._transcriber.transcribe(audio).strip()
                before = []
            # Selve teksten kun ved fejlfinding (-v): loggen må ikke gemme elevens tekst
            log.info("Dikteret %d tegn (og %d bidder undervejs)", len(text), len(before))
            log.debug("Dikteret: %r", text)
            if not text and not before:
                self._say(MSG_NOTHING_HEARD)
                return
            written = [*before, self._write(text)] if text else before
            written = [w for w in written if w]
            if written:  # kun kommandoer: intet at læse op
                self._read_back_text(" ".join(written))
        except Exception:
            log.exception("Fejl under diktering")
            self._say(MSG_ERROR)
        finally:
            self._set(DictationState.IDLE)

    def _write(self, text: str) -> str:
        """Skriv teksten ind (med kommandoer, hvis de er slået til). Giver det skrevne."""
        if self._use_commands():
            return self._write_with_commands(text)
        self._insert(text + " ")
        return text

    def _write_piece(self, text: str) -> None:
        """En bid fra diktering undervejs: skriv den ind, mens der stadig tales."""
        self._written_live.append(self._write(text))

    def _transcribe_squeezed(self, audio: np.ndarray) -> str:
        """Genkend lyd, hvor pauserne allerede er kortet ned (diktering undervejs)."""
        segments = getattr(self._transcriber, "segments", None)
        if segments is None:
            return self._transcriber.transcribe(audio)
        return " ".join(text for _, _, text in segments(audio, vad_filter=False))

    def _write_with_commands(self, text: str) -> str:
        """Skriv teksten og udfør kommandoerne. Returnerer den skrevne tekst (til oplæsning)."""
        pieces = split_commands(text, self._language())
        for i, piece in enumerate(pieces):
            if piece.command is None:
                following = pieces[i + 1].command if i + 1 < len(pieces) else None
                # Intet mellemrum lige før et linjeskift
                self._insert(piece.text + ("" if following in NEW_LINES else " "))
            elif piece.command in NEW_LINES:
                self._insert(NEW_LINES[piece.command])
            elif piece.command is Command.DELETE_LAST:
                self._delete_last()
            log.info("Kommando: %s", piece.command.value if piece.command else "tekst")
        return " ".join(piece.text for piece in pieces if piece.command is None)

    def _insert(self, text: str) -> None:
        self._injector.insert(text)
        self._history.append(text)

    def _delete_last(self) -> None:
        """Slet det sidst indsatte stykke (tekst eller linjeskift)."""
        if not self._history:
            self._say(MSG_NOTHING_TO_DELETE)
            return
        self._injector.delete_back(len(self._history.pop()))

    def _read_back_text(self, text: str) -> None:
        if self._read_back is None:
            return
        try:
            self._read_back(text)
        except Exception:  # teksten er skrevet: en fejl i oplæsningen må ikke melde fejl
            log.exception("Kunne ikke læse den dikterede tekst op")

    def _say(self, message: str) -> None:
        if self._tell_user:
            try:
                self._tell_user(message)
            except Exception:
                log.exception("Kunne ikke give besked til brugeren")

    def _set(self, state: DictationState) -> None:
        self._state = state
        for callback in self._listeners:
            try:
                callback(state)
            except Exception:
                log.exception("Fejl i lytter")
