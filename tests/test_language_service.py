"""Skift sprog: stemme, talegenkendelse, tekstgenkendelse og ordforslag skifter sammen."""

import threading

from laesmed.config import Config
from laesmed.services.language import LanguageService, ensure_usable_language
from laesmed.tts.switchable import SwitchableVoice


class FakeVoice:
    def __init__(self, name):
        self.name, self.speed = name, 1.0

    def synthesize(self, text):
        return [f"{self.name}:{text}"]


class FakeStore:
    def __init__(self, installed=()):
        self.installed = set(installed)

    def is_installed(self, model):
        return model.id in self.installed


class FakeTranscriber:
    def __init__(self):
        self.switched, self.preloaded = [], threading.Event()

    def switch(self, model, language):
        self.switched.append((model, language))

    def preload(self):
        self.preloaded.set()


class FakeOcr:
    language = "dan"


class FakePrediction:
    def __init__(self, code):
        self.code, self.loaded, self.saved = code, False, False

    def load_in_background(self):
        self.loaded = True

    def save(self):
        self.saved = True


ALL = {"da_DK-talesyntese-medium", "dansk-hurtig", "en_GB-alba-medium", "hurtig"}


def make(cfg=None, installed=ALL):
    cfg = cfg or Config()
    saved, loaded = [], []
    voice = SwitchableVoice(FakeVoice("da"))
    transcriber, ocr = FakeTranscriber(), FakeOcr()
    service = LanguageService(
        cfg,
        FakeStore(installed),
        saved.append,
        voice=voice,
        load_voice=lambda lang: loaded.append(lang.code) or FakeVoice(lang.code),
        transcriber=transcriber,
        ocr=ocr,
        make_prediction=FakePrediction,
    )
    return service, cfg, voice, transcriber, ocr, saved, loaded


def test_switch_to_english_changes_everything() -> None:
    service, cfg, voice, transcriber, ocr, saved, _ = make()
    heard = []
    service.add_listener(heard.append)
    service.switch("en")
    assert voice.synthesize("hello") == ["en:hello"]
    assert transcriber.switched == [("hurtig", "en")]
    assert transcriber.preloaded.wait(2)
    assert ocr.language == "dan+eng"
    assert cfg.language == "en" and saved == [cfg]  # huskes til næste start
    assert [lang.code for lang in heard] == ["en"]
    assert service.prediction().code == "en"


def test_switch_back_reuses_the_loaded_voices() -> None:
    service, _, voice, transcriber, ocr, _, loaded = make()
    service.switch("en")
    service.switch("da")
    assert transcriber.switched[1] == ("dansk-hurtig", "da")
    assert ocr.language == "dan"
    assert voice.synthesize("hej") == ["da:hej"]
    service.switch("en")
    assert loaded == ["en"]  # dansk var indlæst fra start, engelsk kun én gang


def test_speed_follows_the_new_voice() -> None:
    service, _, voice, *_ = make()
    voice.speed = 1.3
    service.switch("en")
    assert voice.speed == 1.3 and voice.voice.speed == 1.3


def test_each_language_has_its_own_word_suggestions() -> None:
    service, *_ = make()
    danish = service.prediction()
    service.switch("en")
    english = service.prediction()
    assert danish.code == "da" and english.code == "en" and english.loaded
    service.switch("da")
    assert service.prediction() is danish  # indlæses ikke igen
    service.save()
    assert danish.saved and english.saved


def test_missing_models_are_listed() -> None:
    service, *_ = make(installed={"da_DK-talesyntese-medium", "dansk-hurtig"})
    english = next(lang for lang in service.languages() if lang.code == "en")
    assert [m.id for m in service.missing(english)] == ["en_GB-alba-medium", "hurtig"]
    assert service.missing(service.current) == []


def test_without_voice_or_dictation_only_the_rest_switches() -> None:
    cfg = Config()
    ocr = FakeOcr()
    service = LanguageService(cfg, FakeStore(ALL), lambda _c: None, ocr=ocr)
    service.switch("en")
    assert cfg.language == "en" and ocr.language == "dan+eng"
    assert service.prediction() is None


def test_start_falls_back_to_danish_when_models_are_gone() -> None:
    cfg = Config(language="en")
    ensure_usable_language(cfg, FakeStore({"da_DK-talesyntese-medium", "dansk-hurtig"}))
    assert cfg.language == "da"
    cfg = Config(language="en")
    ensure_usable_language(cfg, FakeStore(ALL))
    assert cfg.language == "en"
