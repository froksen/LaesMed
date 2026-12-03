"""Læs den dikterede tekst op: forbindelsen mellem indstillingen og stemmen i daemon."""

from laesmed.config import Config
from laesmed.daemon import _make_read_back


class FakeService:
    def __init__(self):
        self.said = []

    def say(self, text):
        self.said.append(text)
        return True


def test_reads_only_when_turned_on_and_follows_changes_without_restart() -> None:
    cfg, service = Config(), FakeService()
    read_back = _make_read_back(cfg, service)
    assert read_back("Hej.") is False
    assert service.said == []
    cfg.read_back_dictation = True  # som når indstillingerne gemmes
    assert read_back("Hej.") is True
    assert service.said == ["Hej."]


def test_does_not_read_without_the_voice() -> None:
    cfg = Config(read_back_dictation=True, usage="diktering", messages="skaerm")
    service = FakeService()
    assert _make_read_back(cfg, service)("Hej.") is False
    assert service.said == []
