"""Faste beskeder som færdig lyd (services/message_sounds.py)."""

import numpy as np

from laesmed.services.message_sounds import MessageSounds, known_messages
from laesmed.tts.piper_engine import SpeechChunk


class FakeVoice:
    def __init__(self) -> None:
        self.speed = 1.0
        self.calls: list[str] = []

    def synthesize(self, text):  # noqa: ANN001, ANN201
        self.calls.append(text)
        for word in text.split():
            yield SpeechChunk(audio=np.zeros(len(word), dtype=np.int16), sample_rate=22050)


def make(messages=("Jeg hørte ikke noget.",)):  # noqa: ANN001, ANN201
    voice = FakeVoice()
    sounds = MessageSounds(voice.synthesize, lambda: voice.speed, messages)
    return voice, sounds


def test_message_is_only_synthesized_once() -> None:
    voice, sounds = make()
    first = list(sounds.synthesize("Jeg hørte ikke noget."))
    second = list(sounds.synthesize("Jeg hørte ikke noget."))
    assert len(first) == len(second) == 4
    assert voice.calls == ["Jeg hørte ikke noget."]


def test_other_text_goes_straight_through() -> None:
    voice, sounds = make()
    list(sounds.synthesize("Noget andet."))
    list(sounds.synthesize("Noget andet."))
    assert voice.calls == ["Noget andet.", "Noget andet."]


def test_new_speed_makes_the_sound_again() -> None:
    voice, sounds = make()
    list(sounds.synthesize("Jeg hørte ikke noget."))
    voice.speed = 1.3
    list(sounds.synthesize("Jeg hørte ikke noget."))
    assert len(voice.calls) == 2


def test_stopped_halfway_is_not_stored() -> None:
    voice, sounds = make()
    it = iter(sounds.synthesize("Jeg hørte ikke noget."))
    next(it)  # oplæsningen stoppes efter første stykke
    it.close()
    list(sounds.synthesize("Jeg hørte ikke noget."))
    assert len(voice.calls) == 2


def test_prepare_makes_all_messages_ready() -> None:
    voice, sounds = make(("Første besked.", "Anden besked."))
    sounds.prepare()
    assert sorted(voice.calls) == ["Anden besked.", "Første besked."]
    list(sounds.synthesize("Første besked."))
    assert len(voice.calls) == 2


def test_known_messages_are_the_real_ones() -> None:
    from laesmed.services.dictation import MSG_NOTHING_HEARD
    from laesmed.services.read_aloud import NOTHING_SELECTED_HINT

    messages = known_messages()
    assert NOTHING_SELECTED_HINT in messages and MSG_NOTHING_HEARD in messages
    assert all(m.strip() for m in messages)


def test_read_aloud_uses_the_stored_sound() -> None:
    import threading

    from laesmed.services.read_aloud import ReadAloudService

    voice = FakeVoice()
    played = []

    class Player:
        def play(self, chunks, stop, on_position=None):  # noqa: ANN001
            played.append(len(list(chunks)))

    class NoSelection:
        def selected_text(self):  # noqa: ANN201
            return ""

    service = ReadAloudService(voice, Player(), NoSelection())
    service.message_sounds = MessageSounds(voice.synthesize, lambda: 1.0, ["Hej med dig."])
    for _ in range(2):
        done = threading.Event()
        service.say("Hej med dig.", on_done=done.set)
        assert done.wait(5)
    assert played == [3, 3] and voice.calls == ["Hej med dig."]


def test_only_common_messages_are_prepared_at_start() -> None:
    from laesmed.services.message_sounds import common_messages

    assert set(common_messages()) <= set(known_messages())
    voice, sounds = make(("Første besked.", "Anden besked."))
    sounds.prepare(["Første besked.", "Ukendt tekst."])
    assert voice.calls == ["Første besked."]
