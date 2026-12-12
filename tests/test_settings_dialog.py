import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication  # noqa: E402

from laesmed import config as config_mod  # noqa: E402
from laesmed.config import Config, load_config  # noqa: E402
from laesmed.ui.settings import SettingsDialog, SettingsHooks, needs_restart  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


class FakeAutostart:
    def __init__(self, enabled=False):
        self.enabled = enabled

    def is_enabled(self):
        return self.enabled

    def set_enabled(self, enabled):
        self.enabled = enabled


@pytest.fixture
def hooks(tmp_path, monkeypatch):
    monkeypatch.setattr(config_mod, "config_dir", lambda: tmp_path)
    calls = {"speed": [], "said": [], "clip": [], "icons": [], "restart": 0}
    h = SettingsHooks(
        config=Config(),
        set_speed=calls["speed"].append,
        say=calls["said"].append,
        set_clipboard_fallback=calls["clip"].append,
        set_icon_visible=lambda n, v: calls["icons"].append((n, v)),
        restart=lambda: calls.__setitem__("restart", calls["restart"] + 1),
        autostart=FakeAutostart(),
    )
    return h, calls, tmp_path


def test_save_applies_live_without_restart(app, hooks) -> None:
    h, calls, tmp = hooks
    d = SettingsDialog(h)
    d.speed.setValue(80)
    d.clipboard.setChecked(True)
    d.icon_screen.setChecked(False)
    d.icon_pdf.setChecked(False)
    d.autostart.setChecked(True)
    d.read_sentence.setChecked(True)
    d.accept()
    saved = Config.from_toml((tmp / "config.toml").read_text())
    assert saved.speed == 0.8 and saved.use_clipboard_fallback
    assert saved.show_icons["skaerm"] is False
    assert calls["clip"] == [True]
    assert ("skaerm", False) in calls["icons"]
    assert saved.show_icons["pdf"] is False and ("pdf", False) in calls["icons"]
    assert h.autostart.enabled is True
    assert calls["restart"] == 0
    assert h.config.speed == 0.8  # det kørende program kender de nye værdier
    assert h.config.read_sentence_on_period is True  # virker med det samme
    assert saved.read_sentence_on_period and not saved.read_word_on_space


class BrokenAutostart:
    """Windows kan ikke spørges (fx blokeret af Smart App Control)."""

    def is_enabled(self):
        raise OSError("LæsMed kan ikke ændre start ved login lige nu.\nSlå det til i Windows.")

    def set_enabled(self, enabled):
        raise AssertionError("må ikke kaldes, når fluebenet er gråt")


def test_autostart_that_fails_is_explained_not_silent(app, hooks) -> None:
    h, _, _ = hooks
    h.autostart = BrokenAutostart()
    d = SettingsDialog(h)
    assert not d.autostart.isEnabled()
    assert not d.autostart_note.isHidden()
    assert "Slå det til i Windows" in d.autostart_note.text()
    d.accept()  # gemmer uden at prøve igen


def test_autostart_error_on_save_is_shown(app, hooks, monkeypatch) -> None:
    from laesmed.ui import settings as settings_mod

    class RefusingAutostart(FakeAutostart):
        def set_enabled(self, enabled):
            raise OSError("Start ved login er slået fra af skolens administrator.")

    shown = []
    monkeypatch.setattr(settings_mod.QMessageBox, "warning", lambda *a: shown.append(a[2]))
    h, _, _ = hooks
    h.autostart = RefusingAutostart()
    d = SettingsDialog(h)
    assert d.autostart_note.isHidden()
    d.autostart.setChecked(True)
    d.accept()
    assert shown == ["Start ved login er slået fra af skolens administrator."]


def test_changing_model_restarts(app, hooks) -> None:
    h, calls, _ = hooks
    d = SettingsDialog(h)
    d.model.setCurrentIndex(d.model.findData("dansk-turbo"))
    d.accept()
    assert calls["restart"] == 1


def test_cancel_restores_speed(app, hooks) -> None:
    h, calls, tmp = hooks
    d = SettingsDialog(h)
    d.speed.setValue(130)
    assert calls["speed"][-1] == 1.3  # forhåndsvisning
    d.reject()
    assert calls["speed"][-1] == 1.0
    assert not (tmp / "config.toml").exists()


def test_needs_restart() -> None:
    a = Config()
    assert not needs_restart(a, Config(speed=1.2))
    assert needs_restart(a, Config(dictation_enabled=False))
    assert needs_restart(a, Config(dictation_model="turbo"))
    assert needs_restart(a, Config(prediction_enabled=False))


def test_read_on_select_applies_live(app, hooks) -> None:
    h, calls, tmp = hooks
    seen: list[bool] = []
    h.set_read_on_select = seen.append
    d = SettingsDialog(h)
    assert d.read_on_select.isChecked() is False  # slået fra som standard
    d.read_on_select.setChecked(True)
    d.accept()
    assert seen == [True]
    assert calls["restart"] == 0
    assert Config.from_toml((tmp / "config.toml").read_text()).read_on_select is True


def test_read_at_pointer_needs_restart() -> None:
    assert needs_restart(Config(), Config(read_at_pointer=True))


def test_read_at_pointer_checkbox_saves(app, hooks) -> None:
    h, calls, tmp = hooks
    d = SettingsDialog(h)
    assert d.read_at_pointer.isChecked() is False  # slået fra som standard
    d.read_at_pointer.setChecked(True)
    d.accept()
    assert Config.from_toml((tmp / "config.toml").read_text()).read_at_pointer is True
    assert calls["restart"] == 1  # genvejene registreres ved start


def test_pdf_is_one_checkbox_and_applies_live(app, hooks) -> None:
    h, calls, tmp = hooks
    d = SettingsDialog(h)
    assert not hasattr(d, "pdf_ocr")  # ikke længere et ekstra flueben til menuen
    assert d.icon_pdf.isChecked()  # vist som standard
    d.icon_pdf.setChecked(False)
    d.accept()
    assert ("pdf", False) in calls["icons"]  # skjules med det samme
    assert calls["restart"] == 0
    assert Config.from_toml((tmp / "config.toml").read_text()).show_icons["pdf"] is False


class _ReadySetup:
    """Opsætningen til ordforslag er i orden, så statuslinjen vises."""

    def checks(self):
        from laesmed.platform.base import SetupCheck

        return [SetupCheck("IBus", True, "")]

    def guide(self):
        return []

    def open_settings(self):
        return False


def test_settings_are_split_into_tabs(app, hooks) -> None:
    """Flere faner, så der ikke er så meget at overskue ad gangen."""
    h, _calls, _tmp = hooks
    d = SettingsDialog(h)
    titles = [d._tabs.tabText(i) for i in range(d._tabs.count())]
    assert titles == ["Brug", "Læs op", "Diktering", "Skriv", "Knaplinjen", "Start og genveje"]

    def tab_of(widget):
        return next(i for i, (_, c) in enumerate(d._pages) if c.isAncestorOf(widget))

    assert tab_of(d.usage_buttons["alt"]) == 0
    assert tab_of(d.speed) == tab_of(d.read_at_pointer) == 1
    # Alt om diktering på én fane, også beskederne og valgene undervejs
    assert tab_of(d.dictation) == tab_of(d.messages_screen) == tab_of(d.live_dictation) == 2
    assert tab_of(d.prediction) == tab_of(d.grammar_options) == 3
    assert tab_of(d.view_toolbar) == tab_of(d.icon_pdf) == 4
    assert tab_of(d.autostart) == 5
    # Diktering er ikke længere ét stort kort med alle valgene
    assert not d.dictation_box.isAncestorOf(d.live_dictation)


def test_usage_hides_what_does_not_belong(app, hooks) -> None:
    h, _calls, _tmp = hooks
    d = SettingsDialog(h)

    def shown(control) -> bool:
        row = d.row_of(control)
        return row.isVisibleTo(row.parentWidget())

    assert d.usage == "alt" and d._tabs.isTabVisible(1) and d._tabs.isTabVisible(2)
    d.usage_buttons["diktering"].setChecked(True)
    assert not d._tabs.isTabVisible(1)  # Læs op
    assert d._tabs.isTabVisible(2)  # Diktering
    assert not d.typing_box.isVisibleTo(d.typing_box.parentWidget())
    assert not shown(d.icon_screen)
    assert shown(d.icon_mic)
    d.usage_buttons["oplaesning"].setChecked(True)
    assert d._tabs.isTabVisible(1)
    assert not d._tabs.isTabVisible(2)  # Diktering
    assert not shown(d.prediction)
    assert shown(d.read_word)
    assert not shown(d.icon_mic)


def test_changing_usage_saves_and_restarts(app, hooks) -> None:
    h, calls, tmp = hooks
    h.config.read_on_select = True
    d = SettingsDialog(h)
    d.usage_buttons["diktering"].setChecked(True)
    d.messages_screen.setChecked(True)
    d.accept()
    saved = Config.from_toml((tmp / "config.toml").read_text())
    assert saved.usage == "diktering" and saved.messages == "skaerm"
    assert saved.read_on_select  # fravalgt, men gemt til senere
    assert calls["restart"] == 1
    assert h.config.usage == "diktering"


def test_needs_restart_on_usage_and_voice() -> None:
    assert needs_restart(Config(), Config(usage="oplaesning"))
    # Kun diktering: skiftet fra beskeder på skærmen til oplæst kræver stemmen
    a = Config(usage="diktering", messages="skaerm")
    assert needs_restart(a, Config(usage="diktering", messages="oplaes"))
    # Med læs op er stemmen der i forvejen: beskederne skifter uden genstart
    assert not needs_restart(Config(messages="skaerm"), Config(messages="oplaes"))


@pytest.mark.parametrize("typing", [False, True])
@pytest.mark.parametrize("small", [False, True])
def test_no_label_is_clipped(app, hooks, small: bool, typing: bool) -> None:
    """Al tekst skal kunne ses helt, også på en lille skærm (så skal der rulles).

    Før blev en hjælpetekst klippet over, og "Talegenkendelse:" forsvandt, når vinduet
    ikke kunne være på skærmen.
    """
    from PySide6.QtWidgets import QLabel

    h, _calls, _tmp = hooks
    if typing:
        h.typing_setup = _ReadySetup()
        h.config.prediction_enabled = True
    d = SettingsDialog(h)
    d.show()
    if small:
        d.resize(d.width(), 300)  # meget lavere end indholdet
    app.processEvents()
    try:
        assert d.width() >= d.minimumSizeHint().width()
        for index, (scroll, content) in enumerate(d._pages):
            d._tabs.setCurrentIndex(index)
            app.processEvents()
            # Kun rullebjælke, når der ikke er plads. Om indholdet kan være på testskærmen
            # (800 px) afhænger af skrifttypen: Noto Sans på Fedora er højere end Ubuntus.
            no_room = scroll.viewport().height() < content.sizeHint().height()
            assert scroll.verticalScrollBar().isVisible() == no_room
            for label in content.findChildren(QLabel):
                assert not label.wordWrap(), f"brug faste linjeskift: {label.text()!r}"
                if not label.isVisible() or not label.text():
                    continue
                assert label.width() >= label.sizeHint().width(), label.text()
                assert label.height() >= label.sizeHint().height(), f"klippet: {label.text()!r}"
        if small:  # mindst én fane er for høj til 300 punkter og skal rulles
            assert any(s.viewport().height() < c.sizeHint().height() for s, c in d._pages)
    finally:
        d.close()


def test_show_text_checkbox_saves_and_restarts(app, hooks) -> None:
    h, calls, tmp = hooks
    d = SettingsDialog(h)
    assert d.show_text.isChecked() is False  # slået fra som standard
    d.show_text.setChecked(True)
    d.accept()
    assert Config.from_toml((tmp / "config.toml").read_text()).show_text_while_reading is True
    assert calls["restart"] == 1  # stemmen indlæses med ordtider ved start


def test_close_text_when_done_saves_live_and_updates_the_window(app, hooks) -> None:
    h, calls, tmp = hooks
    window = []
    h.set_close_text_when_done = window.append
    h.config.show_text_while_reading = True
    d = SettingsDialog(h)
    assert d.close_text.isChecked() is False  # vinduet bliver åbent som standard
    d.close_text.setChecked(True)
    d.accept()
    assert Config.from_toml((tmp / "config.toml").read_text()).close_text_when_done is True
    assert window == [True]
    assert calls["restart"] == 0  # virker med det samme


def test_close_text_follows_show_text(app, hooks) -> None:
    h, _, _ = hooks
    d = SettingsDialog(h)
    assert not d.close_text.isEnabled()  # vis teksten er slået fra
    d.show_text.setChecked(True)
    assert d.close_text.isEnabled()


# -- samme udtryk som velkomstguiden: rækker med animation og store valg -----------
def test_every_choice_has_a_picture(app, hooks) -> None:
    from laesmed.ui.cards import Picture, SettingRow, YesNo
    from laesmed.ui.scenes import Scene

    h, _calls, _tmp = hooks
    d = SettingsDialog(h)
    rows = d.findChildren(SettingRow)
    assert len(rows) >= 14
    for row in rows:
        if isinstance(row.control, YesNo):
            pictures = row.findChildren(Scene) + row.findChildren(Picture)
            assert pictures, row.title.text()


def test_clicks_on_yes_no_and_cards_are_saved(app, hooks) -> None:
    h, _calls, tmp = hooks
    d = SettingsDialog(h)
    d.read_word.yes.click()
    d.clipboard.yes.click()
    d.prediction.no.click()
    d.view_tray.click()
    d.messages_screen.click()
    d.accept()
    saved = Config.from_toml((tmp / "config.toml").read_text())
    assert saved.read_word_on_space and saved.use_clipboard_fallback
    assert not saved.prediction_enabled
    assert saved.view == "ikoner" and saved.messages == "skaerm"


def test_animations_run_only_on_the_tab_shown(app, hooks) -> None:
    from laesmed.ui.scenes import Scene

    h, _calls, _tmp = hooks
    d = SettingsDialog(h)
    d.show()
    try:
        for index, (_scroll, content) in enumerate(d._pages):
            d._tabs.setCurrentIndex(index)
            app.processEvents()
            for scene in d.findChildren(Scene):
                if scene.isVisible():
                    assert content.isAncestorOf(scene) and scene.running
                else:
                    assert not scene.running
    finally:
        d.close()


def test_every_animation_in_the_settings_draws(app, hooks) -> None:
    from PySide6.QtGui import QImage

    from laesmed.ui.scenes import Scene

    h, _calls, _tmp = hooks
    d = SettingsDialog(h)
    for scene in d.findChildren(Scene):
        image = QImage(scene.size(), QImage.Format.Format_ARGB32)
        for step in range(12):
            scene.freeze(scene.PERIOD * step // 12)
            scene.render(image)


def test_wider_for_readability_but_fits_a_small_school_screen(app, hooks) -> None:
    h, _calls, _tmp = hooks
    d = SettingsDialog(h)
    # 1366x768 med 125 % skalering giver ca. 1093x614 punkter
    assert 760 <= d.minimumSizeHint().width() <= 1050
    assert d.minimumSizeHint().height() <= 600


# -- talte kommandoer ----------------------------------------------------------
def test_voice_commands_are_off_by_default_save_and_apply_without_restart(app, hooks) -> None:
    h, calls, tmp = hooks
    d = SettingsDialog(h)
    assert not d.voice_commands.isChecked()
    assert next(i for i, (_, c) in enumerate(d._pages) if c.isAncestorOf(d.voice_commands)) == 2
    d.voice_commands.setChecked(True)
    d.accept()
    assert Config.from_toml((tmp / "config.toml").read_text()).voice_commands is True
    assert h.config.voice_commands is True
    assert calls["restart"] == 0


def test_voice_commands_follow_dictation(app, hooks) -> None:
    h, _calls, _tmp = hooks
    d = SettingsDialog(h)
    assert d.voice_commands.isEnabled()
    d.dictation.setChecked(False)
    assert not d.voice_commands.isEnabled()


# -- læs den dikterede tekst op ----------------------------------------------------
def test_read_back_is_off_by_default_saves_and_applies_without_restart(app, hooks) -> None:
    h, calls, tmp = hooks
    d = SettingsDialog(h)
    assert not d.read_back.isChecked() and d.read_back.isEnabled()
    assert tab_of_widget(d, d.read_back) == 2  # fanen Diktering
    d.read_back.setChecked(True)
    d.accept()
    assert Config.from_toml((tmp / "config.toml").read_text()).read_back_dictation is True
    assert h.config.read_back_dictation is True
    assert calls["restart"] == 0


def test_read_back_is_only_offered_with_the_voice(app, hooks) -> None:
    h, _calls, _tmp = hooks
    d = SettingsDialog(h)
    assert d.read_back_note.isHidden()
    d.usage_buttons["diktering"].setChecked(True)
    d.messages_screen.setChecked(True)  # kun diktering, beskeder på skærmen: ingen stemme
    assert not d.read_back.isEnabled()
    assert not d.read_back_note.isHidden()
    d.messages_speak.setChecked(True)
    assert d.read_back.isEnabled()
    assert d.read_back_note.isHidden()
    d.dictation.setChecked(False)
    assert not d.read_back.isEnabled()


def tab_of_widget(d, widget) -> int:
    return next(i for i, (_, c) in enumerate(d._pages) if c.isAncestorOf(widget))


def test_language_changed_while_the_settings_are_open_is_kept(app, hooks) -> None:
    """Skifter man sprog med flaget, mens indstillingerne er åbne, må OK ikke skifte tilbage."""
    h, _calls, tmp = hooks
    d = SettingsDialog(h)
    h.config.language = "en"  # flaget i knaplinjen
    d.accept()
    assert h.config.language == "en"
    assert load_config().language == "en"


def test_grammar_settings_save_and_apply_live(app, hooks) -> None:
    """Ret teksten: slås til uden genstart, og måden og kommaet gemmes."""
    from laesmed.config import COMMA_WITH

    h, calls, tmp = hooks
    enabled: list[bool] = []
    h.set_grammar_enabled = enabled.append
    h.config.grammar_enabled = False
    d = SettingsDialog(h)
    assert not d.grammar.isChecked() and not d.grammar_options.isEnabled()
    d.grammar.setChecked(True)
    assert d.grammar_options.isEnabled()
    # Knappen slås til og fra på fanen Knaplinjen, valgene står på fanen Skriv
    tabs = [i for i, (_, c) in enumerate(d._pages) if c.isAncestorOf(d.grammar)]
    assert [d._tabs.tabText(i) for i in tabs] == ["Knaplinjen"]
    assert d._pages[3][1].isAncestorOf(d.grammar_options)
    d.grammar_comma.setCurrentIndex(d.grammar_comma.findData(COMMA_WITH))
    assert not d.grammar_live.isChecked()  # ny funktion: slået fra som standard
    d.grammar_live.setChecked(True)
    d.accept()
    saved = Config.from_toml((tmp / "config.toml").read_text())
    assert saved.grammar_enabled
    assert not hasattr(d, "grammar_all")  # måden vælges i vinduet Ret teksten
    assert saved.grammar_comma == COMMA_WITH
    assert saved.grammar_live
    assert enabled == [True] and calls["restart"] == 0


# -- stop ved stilhed --------------------------------------------------------------
def test_stop_on_silence_is_off_by_default_saves_and_applies_without_restart(app, hooks) -> None:
    h, calls, tmp = hooks
    d = SettingsDialog(h)
    assert not d.stop_on_silence.isChecked()
    assert next(i for i, (_, c) in enumerate(d._pages) if c.isAncestorOf(d.stop_on_silence)) == 2
    d.stop_on_silence.setChecked(True)
    d.accept()
    assert Config.from_toml((tmp / "config.toml").read_text()).stop_on_silence is True
    assert h.config.stop_on_silence is True
    assert calls["restart"] == 0


def test_stop_on_silence_follows_dictation(app, hooks) -> None:
    h, _calls, _tmp = hooks
    d = SettingsDialog(h)
    assert d.stop_on_silence.isEnabled()
    d.dictation.setChecked(False)
    assert not d.stop_on_silence.isEnabled()
