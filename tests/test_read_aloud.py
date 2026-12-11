import threading
from collections.abc import Iterable

import numpy as np

from laesmed.services.read_aloud import ReadAloudService
from laesmed.tts.piper_engine import SpeechChunk


class FakeTTS:
    def __init__(self) -> None:
        self.texts: list[str] = []

    def synthesize(self, text: str) -> Iterable[SpeechChunk]:
        self.texts.append(text)
        yield SpeechChunk(audio=np.zeros(10, dtype=np.int16), sample_rate=22050)


class FakePlayer:
    """Spiller 'for evigt', indtil der bliver trykket stop."""

    def __init__(self, block: bool = False) -> None:
        self.block = block
        self.started = threading.Event()

    def play(self, chunks: Iterable[SpeechChunk], stop: threading.Event) -> None:
        list(chunks)
        self.started.set()
        if self.block:
            stop.wait(5)


class FakeSelection:
    def __init__(self, selected: str | None, clipboard: str | None = None) -> None:
        self.selected, self.clipboard = selected, clipboard

    def selected_text(self) -> str | None:
        return self.selected

    def clipboard_text(self) -> str | None:
        return self.clipboard


def make(selected=None, clipboard=None, block=False, fallback=True, hint=None):
    tts, player = FakeTTS(), FakePlayer(block)
    svc = ReadAloudService(
        tts, player, FakeSelection(selected, clipboard), fallback, nothing_selected_hint=hint
    )
    return svc, tts, player


def test_reads_selection_normalized() -> None:
    svc, tts, _ = make("Hej\n  verden")
    assert svc.read_selection()
    svc.wait(2)
    assert tts.texts == ["Hej verden"]


def test_falls_back_to_clipboard() -> None:
    svc, tts, _ = make(None, "fra udklipsholder")
    assert svc.read_selection()
    svc.wait(2)
    assert tts.texts == ["fra udklipsholder"]


def test_no_fallback_when_disabled() -> None:
    svc, tts, _ = make(None, "fra udklipsholder", fallback=False)
    assert not svc.read_selection()
    assert tts.texts == []


def test_nothing_selected() -> None:
    svc, _, _ = make(None, None)
    assert not svc.read_selection()
    assert not svc.speaking


def test_toggle_stops_while_speaking() -> None:
    svc, _, player = make("lang tekst", block=True)
    assert svc.toggle()
    assert player.started.wait(2)
    assert svc.speaking
    assert not svc.toggle()  # andet tryk stopper
    svc.wait(2)
    assert not svc.speaking


def test_new_text_interrupts_old() -> None:
    svc, tts, player = make(block=True)
    svc.say("første")
    assert player.started.wait(2)
    svc.say("anden")
    svc.stop()
    svc.wait(2)
    assert tts.texts == ["første", "anden"]


def test_hint_spoken_when_nothing_selected() -> None:
    svc, tts, _ = make(None, None, hint="Markér noget tekst først.")
    assert not svc.read_selection()
    svc.wait(2)
    assert tts.texts == ["Markér noget tekst først."]


def test_listeners_get_start_and_stop() -> None:
    svc, _, player = make("tekst", block=True)
    events: list[bool] = []
    svc.add_listener(events.append)
    svc.toggle()
    assert player.started.wait(2)
    svc.stop()
    svc.wait(2)
    assert events == [True, False]


def test_listener_errors_do_not_break_reading() -> None:
    svc, tts, _ = make("tekst")

    def broken(_: bool) -> None:
        raise RuntimeError("ups")

    svc.add_listener(broken)
    assert svc.read_selection()
    svc.wait(2)
    assert tts.texts == ["tekst"]


def test_read_new_selection_reads_without_hint_or_clipboard() -> None:
    svc, tts, _ = make(None, "fra udklipsholder", fallback=True, hint="Markér noget")
    assert not svc.read_new_selection()
    svc.wait(2)
    assert tts.texts == []  # hverken udklipsholder eller talt hjælpebesked


def test_read_new_selection_reads_selected_word() -> None:
    svc, tts, _ = make("skole")
    assert svc.read_new_selection()
    svc.wait(2)
    assert tts.texts == ["skole"]


def test_read_new_selection_skips_very_long_text() -> None:
    svc, tts, _ = make("ord " * 2000)  # fx Ctrl+A i et langt dokument
    assert not svc.read_new_selection(max_chars=3000)
    svc.wait(2)
    assert tts.texts == []


# -- vis teksten, mens der læses op --------------------------------------------
from laesmed.services.read_aloud import ReadingProgress  # noqa: E402
from laesmed.tts.word_timing import WordTiming  # noqa: E402


class TimedTTS:
    """Én sætning med to ord: "Hej" (lydprøve 0-100) og "du" (120-200)."""

    def synthesize(self, text: str) -> Iterable[SpeechChunk]:
        yield SpeechChunk(
            audio=np.zeros(200, dtype=np.int16),
            sample_rate=22050,
            span=(0, len(text)),
            words=[WordTiming(0, 3, 0, 100), WordTiming(4, 6, 120, 200)],
        )


class PositionPlayer:
    """Melder positioner som den rigtige afspiller (nogle gange den samme to gange)."""

    def __init__(self) -> None:
        self.followed = False

    def play(self, chunks, stop, on_position=None) -> None:  # noqa: ANN001
        for c in chunks:
            if on_position is None:
                continue
            self.followed = True
            for sample in (10, 50, 150, 190):
                on_position(c, sample)


def make_timed(selected="Hej du"):
    player = PositionPlayer()
    svc = ReadAloudService(TimedTTS(), player, FakeSelection(selected), False)
    seen: list[ReadingProgress] = []
    svc.add_progress_listener(seen.append)
    return svc, player, seen


def test_progress_follows_the_words_of_the_selection() -> None:
    svc, _, seen = make_timed()
    assert svc.read_selection()
    svc.wait(2)
    assert seen == [
        ReadingProgress("Hej du"),
        ReadingProgress("Hej du", (0, 6), (0, 3)),
        ReadingProgress("Hej du", (0, 6), (4, 6)),  # kun når ordet skifter
        ReadingProgress(None),
    ]


def test_messages_and_typed_words_are_not_shown() -> None:
    svc, player, seen = make_timed()
    assert svc.say("Markér noget tekst først.")
    svc.wait(2)
    assert seen == []
    assert player.followed is False  # afspilleren skal ikke følge med


def test_read_text_is_shown() -> None:
    svc, _, seen = make_timed()
    assert svc.read_text("Hej du")
    svc.wait(2)
    assert seen[0] == ReadingProgress("Hej du")


# -- pause -------------------------------------------------------------------------
class _PausablePlayer:
    """Spiller 'lyd' ved at vente, til der stoppes; holder øje med pausen."""

    def __init__(self) -> None:
        import threading

        self.paused = threading.Event()
        self.playing = threading.Event()

    def play(self, chunks, stop, on_position=None):  # noqa: ANN001
        list(chunks)
        self.playing.set()
        stop.wait(5)


class _Selection:
    def selected_text(self):  # noqa: ANN201
        return ""


class _Voice:
    speed = 1.0

    def synthesize(self, text):  # noqa: ANN001, ANN201
        import numpy as np

        from laesmed.tts.piper_engine import SpeechChunk

        yield SpeechChunk(audio=np.zeros(10, dtype=np.int16), sample_rate=22050)


def test_pause_and_resume_while_reading() -> None:
    player = _PausablePlayer()
    service = ReadAloudService(_Voice(), player, _Selection())
    assert service.toggle_pause() is False  # intet læses op: ingen pause
    service.say("Hej med dig.")
    assert player.playing.wait(5)
    assert service.toggle_pause() is True and player.paused.is_set()
    assert service.toggle_pause() is False and not player.paused.is_set()
    service.toggle_pause()
    service.stop()  # stop fjerner pausen, så afspilningen ikke venter
    assert not player.paused.is_set()


def test_new_reading_is_never_paused() -> None:
    player = _PausablePlayer()
    service = ReadAloudService(_Voice(), player, _Selection())
    service.say("Første.")
    assert player.playing.wait(5)
    service.toggle_pause()
    service.say("Anden.")
    assert not service.paused
    service.stop()


def test_player_without_pause_cannot_pause() -> None:
    class Plain:
        def play(self, chunks, stop, on_position=None):  # noqa: ANN001
            list(chunks)

    service = ReadAloudService(_Voice(), Plain(), _Selection())
    assert service.toggle_pause() is False and service.paused is False
