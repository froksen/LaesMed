"""Talte kommandoer i diktering: genkendelse i teksten og udførelse via tekstindsætteren."""

import numpy as np
import pytest

from laesmed.services.dictation import MSG_NOTHING_TO_DELETE, DictationService, DictationState
from laesmed.services.voice_commands import Command, Piece, split_commands


def text(t):
    return Piece(text=t)


def cmd(c):
    return Piece(command=c)


# -- genkendelse ---------------------------------------------------------------
@pytest.mark.parametrize(
    "said",
    ["ny linje", "Ny linje.", "NY LINJE!", "ny linie", "Ny, linje", " ny   linje ", "Nye linje."],
)
def test_new_line_regardless_of_case_and_punctuation(said) -> None:
    assert split_commands(said) == [cmd(Command.NEW_LINE)]


@pytest.mark.parametrize("said", ["nyt afsnit", "Nyt afsnit.", "Nyt afsnit?"])
def test_new_paragraph(said) -> None:
    assert split_commands(said) == [cmd(Command.NEW_PARAGRAPH)]


@pytest.mark.parametrize("said", ["slet det sidste", "Slet det sidste.", "Slet, det sidste!"])
def test_delete_last(said) -> None:
    assert split_commands(said) == [cmd(Command.DELETE_LAST)]


def test_command_in_the_middle_of_dictation() -> None:
    assert split_commands("Hej med dig. Ny linje. Hvordan går det?") == [
        text("Hej med dig."),
        cmd(Command.NEW_LINE),
        text("Hvordan går det?"),
    ]


def test_comma_before_the_command_belongs_to_the_command() -> None:
    assert split_commands("Kære Mette, nyt afsnit, tak for sidst.") == [
        text("Kære Mette"),
        cmd(Command.NEW_PARAGRAPH),
        text("tak for sidst."),
    ]


def test_only_whole_words_are_commands() -> None:
    for said in ("Hun fik en ny linjedommer.", "Det er et nyt afsnitsmærke.", "slettet"):
        assert split_commands(said) == [text(said)]


def test_text_without_commands_is_unchanged() -> None:
    assert split_commands("Jeg har en ny cykel.") == [text("Jeg har en ny cykel.")]
    # "nye linjer" (flertal) er almindelig tekst, kun "nye linje" regnes for kommandoen
    said = "Skriv to nye linjer."
    assert split_commands(said) == [text(said)]
    assert split_commands("") == []


def test_several_commands_after_each_other() -> None:
    assert split_commands("Ny linje. Ny linje. Slet det sidste.") == [
        cmd(Command.NEW_LINE),
        cmd(Command.NEW_LINE),
        cmd(Command.DELETE_LAST),
    ]


# -- udførelse i dikteringen ----------------------------------------------------
class FakeRecorder:
    on_limit_reached = None

    def start(self):
        pass

    def stop(self):
        return np.zeros(16000, dtype=np.float32)


class FakeTranscriber:
    def __init__(self):
        self.text = ""

    def transcribe(self, audio):
        return self.text


class FakeDocument:
    """Tekstindsætter, der husker teksten, som et program ville vise den."""

    def __init__(self):
        self.text = ""
        self.deleted = []

    def insert(self, text):
        self.text += text

    def delete_back(self, count):
        self.deleted.append(count)
        self.text = self.text[:-count]


def make(commands=True):
    transcriber, doc, said = FakeTranscriber(), FakeDocument(), []
    svc = DictationService(
        FakeRecorder(), transcriber, doc, tell_user=said.append, use_commands=lambda: commands
    )

    def dictate(t):
        transcriber.text = t
        svc.toggle()
        svc.toggle()
        svc.wait(2)
        assert svc.state is DictationState.IDLE

    return dictate, doc, said


def test_new_line_and_paragraph_are_typed_as_line_breaks() -> None:
    dictate, doc, said = make()
    dictate("Kære Mette. Nyt afsnit. Tak for sidst. Ny linje. Hilsen Ole.")
    assert doc.text == "Kære Mette.\n\nTak for sidst.\nHilsen Ole. "
    assert said == []


def test_a_command_alone_is_carried_out_and_not_written() -> None:
    dictate, doc, _ = make()
    dictate("Hej.")
    dictate("Ny linje.")
    dictate("Hvordan går det?")
    assert doc.text == "Hej. \nHvordan går det? "


def test_delete_last_removes_the_last_dictation() -> None:
    dictate, doc, said = make()
    dictate("Jeg hedder Ole.")
    dictate("Jeg bor i Århus.")
    dictate("Slet det sidste.")
    assert doc.text == "Jeg hedder Ole. "
    assert doc.deleted == [len("Jeg bor i Århus. ")]
    dictate("Slet det sidste.")
    assert doc.text == ""
    dictate("Slet det sidste.")  # intet tilbage: der slettes ikke mere, end der blev skrevet
    assert doc.text == "" and said == [MSG_NOTHING_TO_DELETE]


def test_delete_last_in_the_same_dictation() -> None:
    dictate, doc, _ = make()
    dictate("Jeg hedder Ola, slet det sidste, jeg hedder Ole.")
    assert doc.text == "jeg hedder Ole. "


def test_delete_last_removes_a_line_break() -> None:
    dictate, doc, _ = make()
    dictate("Hej. Ny linje. Slet det sidste.")
    assert doc.text == "Hej."


def test_commands_are_written_as_text_when_turned_off() -> None:
    dictate, doc, _ = make(commands=False)
    dictate("Hej. Ny linje. Slet det sidste.")
    assert doc.text == "Hej. Ny linje. Slet det sidste. "
    assert doc.deleted == []


def test_read_back_hears_the_text_but_not_the_commands() -> None:
    transcriber, doc, read = FakeTranscriber(), FakeDocument(), []
    svc = DictationService(
        FakeRecorder(), transcriber, doc, use_commands=lambda: True, read_back=read.append
    )
    for said in ("Hej. Ny linje. Hvordan går det?", "Nyt afsnit."):
        transcriber.text = said
        svc.toggle()
        svc.toggle()
        svc.wait(2)
    assert doc.text == "Hej.\nHvordan går det? \n\n"
    assert read == ["Hej. Hvordan går det?"]  # kun kommandoer: intet læses op


# -- engelsk ---------------------------------------------------------------------
@pytest.mark.parametrize(
    ("said", "command"),
    [
        ("New line.", Command.NEW_LINE),
        ("newline", Command.NEW_LINE),
        ("New paragraph!", Command.NEW_PARAGRAPH),
        ("Delete that.", Command.DELETE_LAST),
        ("scratch that", Command.DELETE_LAST),
    ],
)
def test_english_commands(said, command) -> None:
    assert split_commands(said, "en") == [cmd(command)]


def test_commands_follow_the_language() -> None:
    """Man siger kommandoerne på det sprog, man dikterer på."""
    assert split_commands("Ny linje.", "en") == [text("Ny linje.")]
    assert split_commands("New line.", "da") == [text("New line.")]
    assert split_commands("Hello. New line. Bye", "en") == [
        text("Hello."),
        cmd(Command.NEW_LINE),
        text("Bye"),
    ]


def test_language_without_commands_gives_only_text() -> None:
    assert split_commands("ny linje", "xx") == [text("ny linje")]


def test_dictation_uses_the_chosen_language() -> None:
    transcriber, doc = FakeTranscriber(), FakeDocument()
    language = ["da"]
    svc = DictationService(
        FakeRecorder(),
        transcriber,
        doc,
        use_commands=lambda: True,
        language=lambda: language[0],
    )
    language[0] = "en"  # sproget skiftes, mens LæsMed kører
    transcriber.text = "Dear Tom. New paragraph. Thanks."
    svc.toggle()
    svc.toggle()
    svc.wait(2)
    assert doc.text == "Dear Tom.\n\nThanks. "
