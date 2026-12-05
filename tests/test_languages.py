"""Sprogene: hvad hvert sprog kræver, og at det valgte sprog huskes."""

from laesmed.config import Config
from laesmed.languages import (
    DANISH,
    ENGLISH,
    LANGUAGES,
    get_language,
    needed_models,
    speech_model_for,
    voice_for,
)
from laesmed.models.catalog import CATALOG, Kind, get, of_kind


def test_only_danish_and_english_for_now() -> None:
    assert list(LANGUAGES) == ["da", "en"]
    assert get_language("xx") is DANISH


def test_every_language_has_its_models_in_the_catalog() -> None:
    for lang in LANGUAGES.values():
        voice = next(m for m in of_kind(Kind.VOICE) if m.source == lang.voice)
        assert voice.language == lang.code
        speech = get(lang.speech_model)
        assert speech is not None and speech.language in (None, lang.code)


def test_english_voice_is_british() -> None:
    assert ENGLISH.voice.startswith("en_GB")


def test_danish_uses_the_chosen_models() -> None:
    assert voice_for(DANISH, "min-stemme") == "min-stemme"
    assert speech_model_for(DANISH, "dansk-turbo") == "dansk-turbo"


def test_english_reuses_a_multilingual_speech_model() -> None:
    """Har man valgt en flersproget talemodel, skal der ikke hentes en ny til engelsk."""
    assert speech_model_for(ENGLISH, "turbo") == "turbo"
    assert speech_model_for(ENGLISH, "hurtig") == "hurtig"
    assert speech_model_for(ENGLISH, "dansk-hurtig") == ENGLISH.speech_model


def test_needed_models_follow_what_laesmed_is_used_for() -> None:
    ids = lambda cfg: [m.id for m in needed_models(cfg, ENGLISH)]  # noqa: E731
    assert ids(Config()) == ["en_GB-alba-medium", "hurtig"]
    assert ids(Config(usage="oplaesning")) == ["en_GB-alba-medium"]
    assert ids(Config(usage="diktering", messages="skaerm")) == ["hurtig"]


def test_language_is_saved_in_the_settings() -> None:
    cfg = Config(language="en")
    assert Config.from_toml(cfg.to_toml()).language == "en"
    assert "[sprog]" in cfg.to_toml()


def test_unknown_or_missing_language_gives_danish() -> None:
    assert Config.from_toml("").language == "da"
    assert Config.from_toml('[sprog]\nvalgt = "klingon"\n').language == "da"


def test_first_run_models_are_only_danish_or_multilingual() -> None:
    from laesmed.ui.model_manager import FIRST_RUN_LANGUAGES

    first_run = [m for m in CATALOG if m.language in FIRST_RUN_LANGUAGES]
    assert "en_GB-alba-medium" not in {m.id for m in first_run}
