"""Flaget i knaplinjen og menuen "Sprog": vælg sprog, og hent det, hvis det mangler."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from laesmed.config import Config  # noqa: E402
from laesmed.services.language import LanguageService  # noqa: E402
from laesmed.ui import language_menu as menu_mod  # noqa: E402
from laesmed.ui.flags import FLAGS, flag_pixmap  # noqa: E402
from laesmed.ui.language_menu import LanguageMenu, download_question  # noqa: E402

DANISH_MODELS = {"da_DK-talesyntese-medium", "dansk-hurtig"}
ALL = DANISH_MODELS | {"en_GB-alba-medium", "hurtig"}


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


class FakeStore:
    def __init__(self, installed):
        self.installed = set(installed)
        self.downloaded = []

    def is_installed(self, model):
        return model.id in self.installed

    def download(self, model, progress=None, cancel=None):
        if progress:
            progress(0.5)
        self.downloaded.append(model.id)
        self.installed.add(model.id)


def make(installed=ALL, cfg=None):
    cfg = cfg or Config()
    store = FakeStore(installed)
    service = LanguageService(cfg, store, lambda _c: None)
    messages = []
    menu = LanguageMenu(service, store, messages.append)
    return menu, service, store, messages, cfg


def wait_until(app, condition, timeout=3.0):
    import time

    end = time.monotonic() + timeout
    while not condition() and time.monotonic() < end:
        app.processEvents()
        time.sleep(0.01)
    assert condition()


def texts(menu):
    return [a.text() for a in menu.menu.actions()]


def test_every_language_has_a_flag(app) -> None:
    for code in ("da", "en"):
        assert code in FLAGS
        assert not flag_pixmap(code, 26).isNull()


def test_menu_shows_languages_and_marks_the_chosen(app) -> None:
    menu, *_ = make()
    assert texts(menu) == ["Dansk", "Engelsk"]
    assert [a.isChecked() for a in menu.menu.actions()] == [True, False]
    assert menu.tooltip == "Sprog: Dansk – klik for at skifte"


def test_missing_language_is_marked(app) -> None:
    menu, *_ = make(installed=DANISH_MODELS)
    assert texts(menu) == ["Dansk", "Engelsk  (ikke hentet)"]


def test_choosing_an_installed_language_switches(app) -> None:
    menu, service, _, messages, cfg = make()
    switched = []
    menu.add_listener(switched.append)
    menu.choose("en")
    wait_until(app, lambda: switched)
    assert cfg.language == "en" and service.current.code == "en"
    assert messages == ["Skifter til engelsk …", "Sproget er nu engelsk."]
    assert [a.isChecked() for a in menu.menu.actions()] == [False, True]
    assert menu.tooltip.startswith("Sprog: Engelsk")


def test_missing_language_asks_first_and_can_be_declined(app, monkeypatch) -> None:
    asked = []

    def no(_parent, title, text, *_args):
        asked.append((title, text))
        return QMessageBox.StandardButton.No

    monkeypatch.setattr(menu_mod.QMessageBox, "question", no)
    menu, _, store, messages, cfg = make(installed=DANISH_MODELS)
    menu.choose("en")
    assert asked and asked[0][0] == "Hent engelsk?"
    assert store.downloaded == [] and cfg.language == "da" and messages == []
    assert [a.isChecked() for a in menu.menu.actions()] == [True, False]


def test_missing_language_is_downloaded_and_then_chosen(app, monkeypatch) -> None:
    monkeypatch.setattr(
        menu_mod.QMessageBox, "question", lambda *_a: QMessageBox.StandardButton.Yes
    )
    menu, _, store, messages, cfg = make(installed=DANISH_MODELS)
    menu.choose("en")
    wait_until(app, lambda: cfg.language == "en" and len(messages) == 2)
    assert store.downloaded == ["en_GB-alba-medium", "hurtig"]
    assert texts(menu) == ["Dansk", "Engelsk"]


def test_download_question_says_what_and_how_much(app) -> None:
    menu, service, *_ = make(installed=DANISH_MODELS)
    english = service.languages()[1]
    text = download_question(english, service.missing(english))
    assert "hente stemmen og talegenkendelsen (549 MB)" in text
    assert text.startswith("Engelsk er ikke hentet") and "uden internet" in text
