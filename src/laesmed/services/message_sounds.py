"""LæsMeds faste beskeder som færdig lyd, så de siges med det samme.

Beskeder som "Markér noget tekst først" og "Jeg hørte ikke noget" er altid de samme.
Før blev lyden regnet ud, hver gang de skulle siges. Nu gemmes lyden første gang, og
kort efter opstart regnes de hyppigste ud i baggrunden (prepare). Skifter tempoet eller
stemmen (fx et andet sprog), regnes de ud igen.

Kun de kendte beskeder gemmes. Al anden tekst går lige igennem.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable, Iterable, Iterator

from laesmed.textutil import normalize_for_speech
from laesmed.tts.piper_engine import SpeechChunk

log = logging.getLogger(__name__)


def known_messages() -> list[str]:
    """Alle de faste beskeder, der kan blive læst op."""
    from laesmed.services import dictation, pointer_read, read_aloud, screen_read

    return [
        read_aloud.NOTHING_SELECTED_HINT,
        dictation.MSG_NOTHING_HEARD,
        dictation.MSG_ERROR,
        dictation.MSG_NOTHING_TO_DELETE,
        screen_read.MSG_NO_TEXT,
        screen_read.MSG_NO_OCR,
        screen_read.MSG_ERROR,
        pointer_read.MSG_NOTHING,
    ]


def common_messages() -> list[str]:
    """De beskeder, der oftest siges. De gøres klar ved opstart.

    De andre gemmes først, når de bruges første gang: at gøre alle otte klar tog
    5,8 s på en hurtig bærbar (december 2026), mens resten af LæsMed også starter.
    """
    from laesmed.services import dictation, pointer_read, read_aloud, screen_read

    return [
        read_aloud.NOTHING_SELECTED_HINT,
        dictation.MSG_NOTHING_HEARD,
        pointer_read.MSG_NOTHING,
        screen_read.MSG_NO_TEXT,
    ]


class MessageSounds:
    """Lyden til de faste beskeder. `signature` siger, hvilken stemme og hvilket tempo
    lyden passer til (ændres den, regnes lyden ud igen)."""

    def __init__(
        self,
        synthesize: Callable[[str], Iterable[SpeechChunk]],
        signature: Callable[[], object],
        messages: Iterable[str],
    ) -> None:
        self._synthesize = synthesize
        self._signature = signature
        self._messages = {normalize_for_speech(m) for m in messages}
        self._lock = threading.Lock()
        self._sounds: dict[str, list[SpeechChunk]] = {}
        self._made_for: object = None

    def knows(self, text: str) -> bool:
        return text in self._messages

    def synthesize(self, text: str) -> Iterable[SpeechChunk]:
        """Lyden til teksten: gemt, hvis den findes, ellers regnet ud (og gemt)."""
        if not self.knows(text):
            return self._synthesize(text)
        signature = self._signature()
        with self._lock:
            if self._made_for != signature:  # nyt tempo eller ny stemme
                self._sounds.clear()
                self._made_for = signature
            stored = self._sounds.get(text)
        if stored is not None:
            return iter(stored)
        return self._store_while_playing(text, signature)

    def _store_while_playing(self, text: str, signature: object) -> Iterator[SpeechChunk]:
        """Giv lyden videre, mens den regnes ud. Gem den, når den er regnet helt ud."""
        chunks: list[SpeechChunk] = []
        for chunk in self._synthesize(text):
            chunks.append(chunk)
            yield chunk
        with self._lock:
            if self._made_for == signature:
                self._sounds[text] = chunks

    def prepare(self, messages: Iterable[str] | None = None) -> None:
        """Regn beskederne ud (i baggrunden kort efter opstart). None: dem alle."""
        wanted = self._messages
        if messages is not None:
            wanted = {normalize_for_speech(m) for m in messages} & self._messages
        for text in sorted(wanted):
            try:
                for _ in self.synthesize(text):
                    pass
            except Exception:  # noqa: BLE001 - beskederne regnes så ud, når de bruges
                log.exception("Kunne ikke gøre beskederne klar")
                return
        log.info("%d beskeder er klar som lyd", len(self._sounds))
