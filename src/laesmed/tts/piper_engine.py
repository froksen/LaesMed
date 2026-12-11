"""Oplæsning med Piper (offline, neural dansk stemme)."""

from __future__ import annotations

import logging
import re
import threading
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from laesmed.tts.word_timing import WordMapper, WordTiming, count_phoneme_words, spoken_words

log = logging.getLogger(__name__)

# Piper deler én espeak for alle stemmer, og espeak tåler ikke to tråde på én gang.
# Afspilleren beregner næste sætning i en egen tråd, så al brug af Piper går gennem låsen.
_PIPER_LOCK = threading.Lock()

# Første sætning beregnes, før lyden kan begynde. Er den lang, deles den ved et komma,
# så lyden starter hurtigere (resten beregnes, mens den første del læses op).
FIRST_PART_MAX = 80  # tegn: kortere første sætninger deles ikke
FIRST_PART_MIN = 20  # tegn: ingen første del kortere end det (fx "Ja, ")
_SENTENCE_END = re.compile(r"[.!?:;](?:\s|$)|\n")
_COMMA = re.compile(r",\s+")


def split_long_start(text: str) -> list[str]:
    """Del en lang første sætning ved det første komma efter FIRST_PART_MIN tegn."""
    end = _SENTENCE_END.search(text)
    first_end = end.start() + 1 if end else len(text)
    if first_end <= FIRST_PART_MAX:
        return [text]
    for comma in _COMMA.finditer(text, 0, first_end):
        if comma.start() >= FIRST_PART_MIN:
            return [text[: comma.end()], text[comma.end() :]]
    return [text]


def _locked(chunks: Iterable) -> Iterator:  # noqa: ANN401
    """Hent Pipers sætninger én ad gangen under låsen (ikke mens de afspilles)."""
    it = iter(chunks)
    while True:
        with _PIPER_LOCK:
            chunk = next(it, None)
        if chunk is None:
            return
        yield chunk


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
        # Ændres på stedet: piper læser den for hver sætning, så en oplæsning, der er i
        # gang, får det nye tempo fra næste sætning (før først ved næste oplæsning).
        config = getattr(self, "_config", None)
        if config is None:
            self._config = self._make_config(length_scale=1.0 / value)
        else:
            config.length_scale = 1.0 / value

    @property
    def sample_rate(self) -> int:
        return self._voice.config.sample_rate

    def synthesize(self, text: str) -> Iterator[SpeechChunk]:
        """Giv lyd sætning for sætning, så oplæsningen kan starte med det samme."""
        parts = split_long_start(text)
        if not self.word_timing:
            for part in parts:
                for chunk in _locked(self._voice.synthesize(part, syn_config=self._config)):
                    yield SpeechChunk(audio=chunk.audio_int16_array, sample_rate=chunk.sample_rate)
            return
        mapper = WordMapper(text, self._count_spoken)  # ordene følger hinanden over delene
        for chunk in (
            c
            for part in parts
            for c in _locked(
                self._voice.synthesize(part, syn_config=self._config, include_alignments=True)
            )
        ):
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
        with _PIPER_LOCK:
            return count_phoneme_words(self._voice.phonemize(word))
