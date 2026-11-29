"""Ordtider til "vis teksten, mens der læses op": stemmens ord lagt ved tekstens ord."""

from dataclasses import dataclass

import numpy as np

from laesmed.tts.piper_engine import PiperEngine
from laesmed.tts.word_timing import (
    WordMapper,
    WordTiming,
    count_phoneme_words,
    spoken_words,
    utf16_offset,
    word_at,
)

# Hvor mange ord stemmen siger for hvert ord i teksten, som Piper ville gøre det
SPOKEN = {"123": 3, "2,5": 3, "–": 0}


def count(word: str) -> int:
    return SPOKEN.get(word, 1)


def words(n: int, start: int = 0, length: int = 100) -> list[tuple[int, int]]:
    """n stemmeord, der hver varer `length` lydprøver."""
    return [(start + i * length, start + (i + 1) * length) for i in range(n)]


def test_spoken_words_split_at_spaces_and_skip_punctuation() -> None:
    alignments = [("^", 5), ("h", 10), ("ˈʔu", 20), (" ", 3), ("l", 10), ("œb", 10), ("!", 4)]
    alignments += [(" ", 2), ("$", 1)]
    assert spoken_words(alignments) == [(5, 35), (38, 58)]


def test_count_phoneme_words_ignores_markers() -> None:
    assert count_phoneme_words([["^", "h", "j", " ", "v", "ε", ".", "$"]]) == 2
    assert count_phoneme_words([["^", "!", "$"]]) == 0


def test_words_line_up_with_the_text() -> None:
    text = "Hunden løb hjem. Den var træt!"
    mapper = WordMapper(text, count)
    span, timings = mapper.next_sentence(words(3))
    assert text[span[0] : span[1]] == "Hunden løb hjem."
    assert [text[t.start : t.end] for t in timings] == ["Hunden", "løb", "hjem."]
    assert timings[1] == WordTiming(7, 10, 100, 200)
    span, timings = mapper.next_sentence(words(3))
    assert text[span[0] : span[1]] == "Den var træt!"
    assert timings[0].first_sample == 0  # tiderne regnes fra sætningens begyndelse


def test_a_number_spoken_as_several_words_is_one_word_in_the_text() -> None:
    text = "Der var 123 elever og 2,5 lærere."
    _, timings = WordMapper(text, count).next_sentence(words(11))
    by_word = {text[t.start : t.end]: (t.first_sample, t.last_sample) for t in timings}
    assert by_word["123"] == (200, 500)  # "et hundrede treogtyve": tre stemmeord
    assert by_word["elever"] == (500, 600)
    assert by_word["2,5"] == (700, 1000)
    assert by_word["lærere."] == (1000, 1100)


def test_word_without_sound_belongs_to_the_sentence() -> None:
    text = "Husk navn – og klasse."
    span, timings = WordMapper(text, count).next_sentence(words(4))
    assert text[span[0] : span[1]] == text
    assert [text[t.start : t.end] for t in timings] == ["Husk", "navn", "og", "klasse."]


def test_word_split_between_two_sentences_keeps_the_rest_in_line() -> None:
    # Stemmen deler "123" (tre stemmeord): to i første sætning, ét i den næste
    text = "Vi er 123 elever"
    mapper = WordMapper(text, count)
    span, timings = mapper.next_sentence(words(4))
    assert [text[t.start : t.end] for t in timings] == ["Vi", "er"]
    span, timings = mapper.next_sentence(words(2))
    assert text[span[0] : span[1]] == "elever"
    assert timings == [WordTiming(10, 16, 100, 200)]  # efter resten af "123"


def test_too_few_words_in_the_text_gives_only_the_sentence() -> None:
    text = "Kun to"
    span, timings = WordMapper(text, count).next_sentence(words(5))
    assert span == (0, 6)
    assert timings == []


def test_without_alignments_the_sentence_is_found_from_the_count() -> None:
    text = "Et. To tre."
    mapper = WordMapper(text, count)
    assert mapper.next_sentence(None, 1) == ((0, 3), [])
    assert mapper.next_sentence(None, 2) == ((4, 11), [])
    assert mapper.next_sentence(None, 1) == (None, [])  # teksten er brugt


def test_word_at_gives_the_word_being_spoken() -> None:
    timings = [WordTiming(0, 3, 0, 100), WordTiming(4, 7, 120, 200)]
    assert word_at(timings, 50).start == 0
    assert word_at(timings, 110).start == 0  # pausen mellem ordene: det forrige
    assert word_at(timings, 150).start == 4
    assert word_at([], 10) is None


def test_utf16_offset_counts_emoji_as_two() -> None:
    assert utf16_offset("æøå", 2) == 2
    assert utf16_offset("😀 hej", 2) == 3


@dataclass
class _Alignment:
    phoneme: str
    num_samples: int


@dataclass
class _Chunk:
    phonemes: list[str]
    phoneme_alignments: list[_Alignment] | None
    sample_rate: int = 22050

    @property
    def audio_int16_array(self) -> np.ndarray:
        return np.zeros(10, dtype=np.int16)


class _FakeVoice:
    """Opfører sig som PiperVoice: en sætning pr. stykke, fonemer pr. ord."""

    def __init__(self, alignments: bool) -> None:
        self.alignments = alignments

    def phonemize(self, text: str) -> list[list[str]]:
        return [["^", *" ".join("ab" for _ in range(count(text))), "$"]]

    def synthesize(self, text, syn_config=None, include_alignments=False):  # noqa: ANN001, ANN201
        for sentence in ("Han har", "123 kr."):
            phonemes = ["^"]
            for word in sentence.split():
                phonemes += [*(["a", " "] * count(word))]
            aligned = [_Alignment(p, 10) for p in phonemes] if self.alignments else None
            yield _Chunk(phonemes, aligned)


def _engine(alignments: bool) -> PiperEngine:
    engine = PiperEngine.__new__(PiperEngine)
    engine._voice = _FakeVoice(alignments)
    engine._config = None
    engine.word_timing = True
    return engine


def test_engine_gives_sentence_and_words_with_times() -> None:
    text = "Han har 123 kr."
    chunks = list(_engine(alignments=True).synthesize(text))
    assert [text[c.span[0] : c.span[1]] for c in chunks] == ["Han har", "123 kr."]
    assert [text[t.start : t.end] for t in chunks[1].words] == ["123", "kr."]
    assert chunks[1].words[0].first_sample == 10  # efter "^"


def test_engine_without_alignments_still_gives_the_sentence() -> None:
    text = "Han har 123 kr."
    chunks = list(_engine(alignments=False).synthesize(text))
    assert [text[c.span[0] : c.span[1]] for c in chunks] == ["Han har", "123 kr."]
    assert all(c.words == [] for c in chunks)
