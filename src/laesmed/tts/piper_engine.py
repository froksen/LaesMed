"""Oplæsning med Piper (offline, neural dansk stemme)."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from laesmed.tts.word_timing import WordMapper, WordTiming, count_phoneme_words, spoken_words

log = logging.getLogger(__name__)


@dataclass
class SpeechChunk:
    """Lyd for én sætning."""

    audio: np.ndarray  # int16, mono
    sample_rate: int
    # Kun når ordene skal fremhæves: sætningens tegn i teksten og hvornår hvert ord siges
    span: tuple[int, int] | None = None
    words: list[WordTiming] = field(default_factory=list)


def ensure_voice(voice: str, directory: Path) -> Path:
    """Hent stemmen fra Hugging Face, hvis den ikke allerede ligger lokalt."""
    model = directory / f"{voice}.onnx"
    if not model.exists() or not (directory / f"{voice}.onnx.json").exists():
        from piper.download_voices import download_voice

        directory.mkdir(parents=True, exist_ok=True)
        log.info("Henter stemmen %s til %s ...", voice, directory)
        download_voice(voice, directory)
    return model


class PiperEngine:
    def __init__(self, model_path: Path, speed: float = 1.0, word_timing: bool = False) -> None:
        """`word_timing`: find ud af, hvornår hvert ord siges (vis teksten, mens der læses).

        Det kræver pakken onnx og gør indlæsningen et halvt sekund langsommere, så det
        sker kun, når funktionen er slået til. Uden onnx fremhæves kun sætningen.
        """
        from piper import PiperVoice, SynthesisConfig

        self._voice = PiperVoice.load(model_path, include_alignments=word_timing)
        self._make_config = SynthesisConfig
        self.word_timing = word_timing
        self.speed = speed

    @property
    def speed(self) -> float:
        return self._speed

    @speed.setter
    def speed(self, value: float) -> None:
        """Taletempo – kan ændres, mens programmet kører."""
        if value <= 0:
            raise ValueError("tempo skal være større end 0")
        self._speed = value
        # Piper: length_scale > 1 er langsommere. Vores "tempo" er det omvendte.
        self._config = self._make_config(length_scale=1.0 / value)

    @property
    def sample_rate(self) -> int:
        return self._voice.config.sample_rate

    def synthesize(self, text: str) -> Iterator[SpeechChunk]:
        """Giv lyd sætning for sætning, så oplæsningen kan starte med det samme."""
        if not self.word_timing:
            for chunk in self._voice.synthesize(text, syn_config=self._config):
                yield SpeechChunk(audio=chunk.audio_int16_array, sample_rate=chunk.sample_rate)
            return
        mapper = WordMapper(text, self._count_spoken)
        chunks = self._voice.synthesize(text, syn_config=self._config, include_alignments=True)
        for chunk in chunks:
            alignments = chunk.phoneme_alignments
            if alignments:
                words = spoken_words((a.phoneme, a.num_samples) for a in alignments)
                span, timings = mapper.next_sentence(words)
            else:  # stemmen gav ingen tider (fx uden onnx): kun sætningen
                span, timings = mapper.next_sentence(None, count_phoneme_words([chunk.phonemes]))
            yield SpeechChunk(
                audio=chunk.audio_int16_array,
                sample_rate=chunk.sample_rate,
                span=span,
                words=timings,
            )

    def _count_spoken(self, word: str) -> int:
        """Hvor mange ord stemmen gør et ord i teksten til ("123" bliver til tre)."""
        return count_phoneme_words(self._voice.phonemize(word))
