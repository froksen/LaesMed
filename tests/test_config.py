import pytest

from laesmed.config import Config

DEFAULT_CONFIG = Config().to_toml()


def test_default_config_parses() -> None:
    cfg = Config.from_toml(DEFAULT_CONFIG)
    assert cfg.voice == "da_DK-talesyntese-medium"
    assert cfg.speed == 1.0
    assert cfg.hotkeys == {
        "laes": "CTRL+ALT+L",
        "stop": "CTRL+ALT+S",
        "dikter": "CTRL+ALT+D",
        "skaerm": "CTRL+ALT+B",
        "laes_ord": "CTRL+ALT+1",
        "laes_saetning": "CTRL+ALT+2",
        "laes_herfra": "CTRL+ALT+3",
    }
    assert cfg.dictation_enabled is True
    assert cfg.dictation_model == "dansk-hurtig"


def test_partial_config_keeps_defaults() -> None:
    cfg = Config.from_toml('[oplaesning]\ntempo = 0.8\n[genveje]\nlaes = "META+R"\n')
    assert cfg.speed == 0.8
    assert cfg.voice == "da_DK-talesyntese-medium"
    assert cfg.hotkeys == {
        "laes": "META+R",
        "stop": "CTRL+ALT+S",
        "dikter": "CTRL+ALT+D",
        "skaerm": "CTRL+ALT+B",
        "laes_ord": "CTRL+ALT+1",
        "laes_saetning": "CTRL+ALT+2",
        "laes_herfra": "CTRL+ALT+3",
    }


def test_invalid_speed_rejected() -> None:
    with pytest.raises(ValueError):
        Config.from_toml("[oplaesning]\ntempo = 0\n")


def test_model_names_resolve_via_catalog() -> None:
    from laesmed.stt.whisper_engine import resolve_model

    assert resolve_model("dansk-hurtig") == "lucasw89/whisper-small-danish-ct2-int8"
    assert resolve_model("hurtig") == "small"
    assert resolve_model("noget/andet") == "noget/andet"


def test_roundtrip_keeps_all_values() -> None:
    cfg = Config(
        speed=0.85,
        use_clipboard_fallback=True,
        dictation_enabled=False,
        dictation_model="dansk-turbo",
    )
    cfg.show_icons["skaerm"] = False
    cfg.hotkeys["laes"] = "META+L"
    again = Config.from_toml(cfg.to_toml())
    assert again == cfg


def test_strings_with_quotes_are_escaped() -> None:
    cfg = Config(voice='mærkelig "stemme"')
    assert Config.from_toml(cfg.to_toml()).voice == 'mærkelig "stemme"'


def test_read_on_select_is_off_by_default_and_roundtrips() -> None:
    assert Config().read_on_select is False
    assert Config.from_toml(DEFAULT_CONFIG).read_on_select is False
    cfg = Config(read_on_select=True)
    assert Config.from_toml(cfg.to_toml()).read_on_select is True
    assert Config.from_toml("[oplaesning]\nlaes_ved_markering = true\n").read_on_select


def test_read_at_pointer_is_off_by_default_and_roundtrips() -> None:
    assert Config.from_toml(DEFAULT_CONFIG).read_at_pointer is False
    assert Config.from_toml(Config(read_at_pointer=True).to_toml()).read_at_pointer is True
    assert Config.from_toml("[oplaesning]\nlaes_under_musen = true\n").read_at_pointer


def test_pdf_is_one_setting_and_old_menu_setting_is_ignored() -> None:
    assert Config.from_toml(DEFAULT_CONFIG).show_icons["pdf"] is True
    assert "[pdf]" not in DEFAULT_CONFIG and "soegbar" not in DEFAULT_CONFIG
    # Filer fra version 0.4 og før har stadig [pdf] soegbar: den må ikke give fejl
    old = Config.from_toml("[pdf]\nsoegbar = false\n[ikoner]\npdf = true\n")
    assert old.show_icons["pdf"] is True
    assert not hasattr(old, "pdf_ocr_enabled")


def test_show_text_is_off_by_default_and_roundtrips() -> None:
    assert Config.from_toml(DEFAULT_CONFIG).show_text_while_reading is False
    cfg = Config(show_text_while_reading=True)
    assert Config.from_toml(cfg.to_toml()).show_text_while_reading is True
    assert Config.from_toml("[oplaesning]\nvis_teksten = true\n").show_text_active
    # Kun diktering: der læses ikke op, så der vises heller ingen tekst
    assert not Config(show_text_while_reading=True, usage="diktering").show_text_active


def test_close_text_when_done_roundtrips() -> None:
    assert Config.from_toml(DEFAULT_CONFIG).close_text_when_done is False
    assert Config.from_toml(Config(close_text_when_done=True).to_toml()).close_text_when_done


def test_voice_commands_are_off_by_default_and_roundtrip() -> None:
    assert Config().voice_commands is False
    assert Config.from_toml("").voice_commands is False
    cfg = Config(voice_commands=True)
    assert "talte_kommandoer = true" in cfg.to_toml()
    assert Config.from_toml(cfg.to_toml()).voice_commands is True
    assert cfg.voice_commands_active
    assert not Config(voice_commands=True, dictation_enabled=False).voice_commands_active
    assert not Config(voice_commands=True, usage="oplaesning").voice_commands_active


def test_read_back_dictation_is_off_by_default_and_roundtrips() -> None:
    assert Config().read_back_dictation is False
    assert Config.from_toml("").read_back_dictation is False
    cfg = Config(read_back_dictation=True)
    assert Config.from_toml(cfg.to_toml()).read_back_dictation is True
    assert "laes_op_bagefter = true" in cfg.to_toml()


def test_read_back_dictation_needs_dictation_and_the_voice() -> None:
    assert not Config().read_back_dictation_active  # slået fra som standard
    assert Config(read_back_dictation=True).read_back_dictation_active
    assert not Config(read_back_dictation=True, dictation_enabled=False).read_back_dictation_active
    assert not Config(read_back_dictation=True, usage="oplaesning").read_back_dictation_active
    # Kun diktering med beskeder på skærmen: stemmen er ikke hentet
    no_voice = Config(read_back_dictation=True, usage="diktering", messages="skaerm")
    assert not no_voice.needs_voice and not no_voice.read_back_dictation_active
    voice = Config(read_back_dictation=True, usage="diktering", messages="oplaes")
    assert voice.read_back_dictation_active
