"""Den stemme, der læser op lige nu. Skiftes, når eleven skifter sprog.

Oplæsningen (ReadAloudService) bruger altid denne, så den ikke skal vide, hvilket
sprog der er valgt. Tempoet følger med, når stemmen skiftes.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Protocol

from laesmed.tts.piper_engine import SpeechChunk


class Voice(Protocol):
    speed: float

    def synthesize(self, text: str) -> Iterable[SpeechChunk]: ...


class SwitchableVoice:
    def __init__(self, voice: Voice) -> None:
        self._voice = voice

    @property
    def voice(self) -> Voice:
        return self._voice

    @property
    def speed(self) -> float:
        return self._voice.speed

    @speed.setter
    def speed(self, value: float) -> None:
        self._voice.speed = value

    def set_voice(self, voice: Voice) -> None:
        """Skift stemme. Den nye får samme tempo. En oplæsning i gang læser færdig."""
        voice.speed = self._voice.speed
        self._voice = voice

    def synthesize(self, text: str) -> Iterable[SpeechChunk]:
        return self._voice.synthesize(text)
