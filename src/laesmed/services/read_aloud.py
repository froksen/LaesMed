"""Tjenesten 'læs op' – uafhængig af styresystem."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from typing import Protocol

from laesmed.platform.base import SelectionProvider
from laesmed.textutil import normalize_for_speech
from laesmed.tts.piper_engine import SpeechChunk
from laesmed.tts.word_timing import word_at

log = logging.getLogger(__name__)

NOTHING_SELECTED_HINT = "Markér noget tekst først."
# Læs ved markering springer meget lange markeringer over (fx Ctrl+A i et dokument)
AUTO_READ_MAX_CHARS = 3000


class Synthesizer(Protocol):
    def synthesize(self, text: str) -> Iterable[SpeechChunk]: ...


class MessageSoundsLike(Protocol):
    def synthesize(self, text: str) -> Iterable[SpeechChunk]: ...


class AudioPlayer(Protocol):
    def play(
        self,
        chunks: Iterable[SpeechChunk],
        stop: threading.Event,
        on_position: Callable[[SpeechChunk, int], None] | None = None,
    ) -> None: ...


@dataclass(frozen=True)
class ReadingProgress:
    """Til vinduet, der viser teksten: hvad der læses, og hvor langt oplæsningen er.

    `text` er None, når oplæsningen er slut. `sentence` og `word` er (start, slut) i
    `text` (Pythons tegnindeks), eller None, når de ikke kendes endnu.
    """

    text: str | None
    sentence: tuple[int, int] | None = None
    word: tuple[int, int] | None = None


class ReadAloudService:
    def __init__(
        self,
        tts: Synthesizer,
        player: AudioPlayer,
        selection: SelectionProvider,
        use_clipboard_fallback: bool = True,
        nothing_selected_hint: str | None = NOTHING_SELECTED_HINT,
    ) -> None:
        """:param nothing_selected_hint: læses op, når der ikke er markeret noget. Sæt
        on_nothing_selected for at give beskeden på en anden måde (fx på skærmen).
        """
        self._tts = tts
        self._player = player
        self._selection = selection
        self._use_clipboard = use_clipboard_fallback
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._worker: threading.Thread | None = None
        self._hint = nothing_selected_hint
        self.on_nothing_selected: Callable[[str], None] | None = None
        self._listeners: list[Callable[[bool], None]] = []
        self._sound_listeners: list[Callable[[], None]] = []
        self._progress_listeners: list[Callable[[ReadingProgress], None]] = []
        # Faste beskeder som færdig lyd (message_sounds.py). Sættes af daemon.
        self.message_sounds: MessageSoundsLike | None = None

    def add_listener(self, callback: Callable[[bool], None]) -> None:
        """Kaldes med True når oplæsning starter og False når den slutter.

        Bemærk: kaldes fra en baggrundstråd.
        """
        self._listeners.append(callback)

    def add_sound_listener(self, callback: Callable[[], None]) -> None:
        """Kaldes, når den første lyd er klar (oplæsningen er gjort klar).

        Mellem "starter" (add_listener) og dette regnes den første sætning ud. Det kan
        tage et øjeblik, og brugerfladen viser imens, at LæsMed arbejder.
        Bemærk: kaldes fra en baggrundstråd.
        """
        self._sound_listeners.append(callback)

    def add_progress_listener(self, callback: Callable[[ReadingProgress], None]) -> None:
        """Følg teksten, mens den læses (vis teksten, mens der læses op).

        Kaldes kun for tekst, eleven har valgt at få læst (ikke beskeder som
        "Markér noget tekst først"). Bemærk: kaldes fra en baggrundstråd.
        """
        self._progress_listeners.append(callback)

    @property
    def use_clipboard_fallback(self) -> bool:
        return self._use_clipboard

    @use_clipboard_fallback.setter
    def use_clipboard_fallback(self, value: bool) -> None:
        self._use_clipboard = value

    @property
    def speaking(self) -> bool:
        return self._worker is not None and self._worker.is_alive()

    def say(
        self, text: str, on_done: Callable[[], None] | None = None, show_text: bool = False
    ) -> bool:
        """Læs tekst op i baggrunden. Afbryder evt. igangværende oplæsning.

        `show_text`: teksten er valgt af eleven og må vises i vinduet med teksten.
        Beskeder og ord, der læses mens der skrives, vises ikke.
        """
        text = normalize_for_speech(text)
        if not text:
            return False
        with self._lock:
            self._stop_locked()
            self._stop = threading.Event()
            stop = self._stop
            self._set_paused(False)  # en ny oplæsning holder aldrig pause
            self._worker = threading.Thread(
                target=self._run,
                args=(text, stop, on_done, show_text),
                daemon=True,
                name="read-aloud",
            )
            self._worker.start()
        return True

    def read_selection(self) -> bool:
        text = self._selection.selected_text()
        if not text and self._use_clipboard:
            text = self._selection.clipboard_text()
        if not text:
            log.info("Ingen markeret tekst")
            if self._hint and self.on_nothing_selected is not None:
                self.on_nothing_selected(self._hint)
            elif self._hint:
                self.say(self._hint)
            return False
        return self.say(text, show_text=True)

    def read_text(self, text: str) -> bool:
        """Læs tekst op, som eleven har valgt (fx under musen eller fra skærmen)."""
        return self.say(text, show_text=True)

    def read_new_selection(self, max_chars: int = AUTO_READ_MAX_CHARS) -> bool:
        """Læs en ny markering op uden hjælpebesked og uden udklipsholderen.

        Bruges af læs ved markering, hvor oplæsningen sker af sig selv.
        """
        text = self._selection.selected_text()
        if not text:
            return False
        if len(text) > max_chars:
            log.info("Markeringen er for lang til at blive læst automatisk (%d tegn)", len(text))
            return False
        return self.say(text, show_text=True)

    def toggle(self) -> bool:
        """Læs markeret tekst – eller stop, hvis der allerede læses op."""
        if self.speaking:
            self.stop()
            return False
        return self.read_selection()

    def stop(self) -> None:
        with self._lock:
            self._stop_locked()

    def wait(self, timeout: float | None = None) -> None:
        worker = self._worker
        if worker:
            worker.join(timeout)

    @property
    def paused(self) -> bool:
        event = getattr(self._player, "paused", None)
        return event is not None and event.is_set()

    def toggle_pause(self) -> bool:
        """Hold pause i oplæsningen, eller fortsæt, hvor den var. Giver: holder pause nu.

        Gør ingenting, når der ikke læses op (eller afspilleren ikke kan holde pause).
        """
        if getattr(self._player, "paused", None) is None or not self.speaking:
            return False
        self._set_paused(not self.paused)
        return self.paused

    def _set_paused(self, paused: bool) -> None:
        event = getattr(self._player, "paused", None)
        if event is None:
            return
        if paused:
            event.set()
        else:
            event.clear()

    def _stop_locked(self) -> None:
        self._set_paused(False)  # ellers venter afspilningen på at fortsætte
        self._stop.set()
        if self._worker and self._worker is not threading.current_thread():
            self._worker.join(timeout=2)

    def _run(
        self,
        text: str,
        stop: threading.Event,
        on_done: Callable[[], None] | None,
        show_text: bool = False,
    ) -> None:
        self._notify(True)
        follow = show_text and bool(self._progress_listeners)
        try:
            sounds = self.message_sounds
            source = sounds.synthesize if sounds is not None else self._tts.synthesize
            chunks = self._first_sound(source(text))
            if follow:
                self._progress(ReadingProgress(text))
                self._player.play(chunks, stop, on_position=self._follower(text, stop))
            else:
                self._player.play(chunks, stop)
        except Exception:
            log.exception("Fejl under oplæsning")
        finally:
            if on_done:
                on_done()
            # Meld kun "slut", hvis ingen nyere oplæsning har overtaget
            if self._stop is stop:
                if follow:
                    self._progress(ReadingProgress(None))
                self._notify(False)

    def _first_sound(self, chunks: Iterable[SpeechChunk]) -> Iterator[SpeechChunk]:
        """Giv besked, når første sætning er regnet ud, og lyden kan begynde."""
        first = True
        for chunk in chunks:
            if first:
                first = False
                for callback in self._sound_listeners:
                    try:
                        callback()
                    except Exception:
                        log.exception("Fejl i lytter")
            yield chunk

    def _follower(self, text: str, stop: threading.Event) -> Callable[[SpeechChunk, int], None]:
        """Omsæt afspillerens position til sætning og ord. Meld kun, når de skifter."""
        last: list[ReadingProgress | None] = [None]

        def on_position(chunk: SpeechChunk, sample: int) -> None:
            if stop.is_set():
                return
            timing = word_at(chunk.words, sample)
            word = (timing.start, timing.end) if timing else None
            progress = ReadingProgress(text, chunk.span, word)
            if progress != last[0]:
                last[0] = progress
                self._progress(progress)

        return on_position

    def _progress(self, progress: ReadingProgress) -> None:
        for callback in self._progress_listeners:
            try:
                callback(progress)
            except Exception:
                log.exception("Fejl i lytter")

    def _notify(self, speaking: bool) -> None:
        for callback in self._listeners:
            try:
                callback(speaking)
            except Exception:
                log.exception("Fejl i lytter")
