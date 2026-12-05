"""Velkomstguiden: velkomst, brug, én indstilling ad gangen og kun de nødvendige modeller."""

import os
import sys
import time

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QLabel, QMessageBox  # noqa: E402

from laesmed import config as config_mod  # noqa: E402
from laesmed.config import (  # noqa: E402
    MESSAGES_SCREEN,
    MESSAGES_SPEAK,
    USAGE_ALL,
    USAGE_DICTATION,
    USAGE_READ,
    VIEW_TOOLBAR,
    VIEW_TRAY,
    Config,
)
from laesmed.models.catalog import CATALOG, Kind, of_kind  # noqa: E402
from laesmed.ui import tray_help  # noqa: E402
from laesmed.ui.cards import YesNo  # noqa: E402
from laesmed.ui.model_manager import FIRST_RUN_LANGUAGES  # noqa: E402
from laesmed.ui.scenes import Scene  # noqa: E402
from laesmed.ui.welcome import (  # noqa: E402
    PAGE_AUTOSTART,
    PAGE_DONE,
    PAGE_MODELS,
    PAGE_SELECT,
    PAGE_SENTENCE,
    PAGE_SPEED,
    PAGE_USAGE,
    PAGE_WELCOME,
    PAGE_WORD,
    READING_PAGES,
)
from laesmed.ui.welcome import FirstRunDialog as Wizard  # noqa: E402

VOICE = of_kind(Kind.VOICE, FIRST_RUN_LANGUAGES)[0]


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(config_mod, "config_dir", lambda: tmp_path)
    monkeypatch.setattr(tray_help, "data_dir", lambda: tmp_path / "data")
    # Ingen rigtige beskedbokse i tests – svar altid "Ja"
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: None)


class FakeStore:
    def __init__(self, installed=(), fail=()):
        self.installed = set(installed)
        self.fail = set(fail)
        self.downloaded: list[str] = []

    def is_installed(self, model):
        return model.id in self.installed

    def download(self, model, progress=None, cancel=None):
        if model.id in self.fail:
            raise OSError("ingen forbindelse")
        for f in (0.3, 0.7):
            if progress:
                progress(f)
        self.installed.add(model.id)
        self.downloaded.append(model.id)


class FakeAutostart:
    def __init__(self) -> None:
        self.enabled = False

    def is_enabled(self) -> bool:
        return self.enabled

    def set_enabled(self, enabled: bool) -> None:
        self.enabled = enabled


def wait_until(predicate, timeout=5.0):
    end = time.time() + timeout
    while time.time() < end:
        QApplication.processEvents()
        if predicate():
            return True
        time.sleep(0.01)
    return False


def finish(dialog) -> None:
    """Hent og gem. Til sidst kommer siden om de andre indstillinger: Start LæsMed."""
    dialog._start()
    accepted = dialog.DialogCode.Accepted
    assert wait_until(
        lambda: dialog.result() == accepted or dialog.pages.currentIndex() == PAGE_DONE
    )
    if dialog.result() != accepted:
        dialog.start_button.click()
    assert dialog.result() == accepted


def saved(tmp_path) -> Config:
    return Config.from_toml((tmp_path / "config.toml").read_text("utf-8"))


def walk(dialog) -> list[int]:
    """Klik Næste til siden med sprogmodeller. Giver de sider, man kom forbi."""
    seen = [dialog.pages.currentIndex()]
    while dialog.pages.currentIndex() != PAGE_MODELS:
        dialog._next()
        seen.append(dialog.pages.currentIndex())
        assert len(seen) < 20
    return seen


def go_to_models(dialog, usage: str) -> None:
    dialog.usage_buttons[usage].setChecked(True)
    walk(dialog)


# -- indstillingsfilen ----------------------------------------------------------
def test_new_users_see_the_welcome_guide() -> None:
    cfg = Config.from_toml(Config().to_toml())
    assert cfg.welcome_done is False
    assert cfg.usage == USAGE_ALL and cfg.messages == MESSAGES_SPEAK


def test_old_config_without_usage_skips_the_guide() -> None:
    # Indstillinger fra før guiden: brugeren har allerede sat LæsMed op
    cfg = Config.from_toml("[oplaesning]\ntempo = 0.9\n")
    assert cfg.welcome_done is True and cfg.usage == USAGE_ALL


def test_usage_round_trips_and_rejects_unknown() -> None:
    cfg = Config(usage=USAGE_DICTATION, messages=MESSAGES_SCREEN, welcome_done=True)
    again = Config.from_toml(cfg.to_toml())
    assert (again.usage, again.messages, again.welcome_done) == (
        USAGE_DICTATION,
        MESSAGES_SCREEN,
        True,
    )
    odd = Config.from_toml('[brug]\nfunktioner = "alting"\nbeskeder = "brev"\n')
    assert odd.usage == USAGE_ALL and odd.messages == MESSAGES_SPEAK


def test_usage_decides_what_is_active() -> None:
    everything = dict(
        prediction_enabled=True,
        read_on_select=True,
        read_at_pointer=True,
        read_word_on_space=True,
        dictation_enabled=True,
    )
    read = Config(usage=USAGE_READ, **everything)
    assert not read.dictation_active and not read.prediction_active
    assert read.read_on_select_active and read.read_word_active and read.typing_help_enabled
    assert not read.button_allowed("dikter") and read.button_allowed("pdf")
    dictate = Config(usage=USAGE_DICTATION, **everything)
    assert dictate.dictation_active and not dictate.prediction_active
    assert not dictate.read_on_select_active and not dictate.read_at_pointer_active
    assert not dictate.typing_help_enabled
    assert dictate.button_allowed("dikter") and not dictate.button_allowed("laes")
    assert dictate.needs_voice  # beskeder læses op som standard
    dictate.messages = MESSAGES_SCREEN
    assert not dictate.needs_voice
    assert Config(**everything).prediction_active  # alle funktioner


# -- guiden: sider og rækkefølge --------------------------------------------------
def test_guide_starts_with_a_simple_welcome(app) -> None:
    dialog = Wizard(FakeStore(), Config())
    assert dialog.pages.currentIndex() == PAGE_WELCOME
    assert dialog.next_button.text() == "Kom i gang"
    assert not dialog.back_button.isVisibleTo(dialog)
    assert not dialog.start_button.isVisibleTo(dialog)
    dialog._next()
    assert dialog.pages.currentIndex() == PAGE_USAGE
    assert dialog.usage == USAGE_ALL  # alle funktioner er foreslået
    assert dialog.next_button.text() == "Næste" and dialog.back_button.isVisibleTo(dialog)


def test_one_thing_at_a_time_in_this_order(app) -> None:
    dialog = Wizard(FakeStore(), Config(), FakeAutostart())
    assert walk(dialog) == [
        PAGE_WELCOME,
        PAGE_USAGE,
        PAGE_SPEED,
        PAGE_SELECT,
        PAGE_WORD,
        PAGE_SENTENCE,
        PAGE_AUTOSTART,
        PAGE_MODELS,
    ]


def test_dictation_only_skips_the_reading_pages(app) -> None:
    dialog = Wizard(FakeStore(), Config(), FakeAutostart())
    dialog.usage_buttons[USAGE_DICTATION].setChecked(True)
    seen = walk(dialog)
    assert not set(READING_PAGES) & set(seen)
    assert PAGE_AUTOSTART in seen


def test_without_autostart_support_the_page_is_skipped(app) -> None:
    dialog = Wizard(FakeStore(), Config(), autostart=None)
    assert PAGE_AUTOSTART not in walk(dialog)


def test_back_walks_the_same_way(app) -> None:
    dialog = Wizard(FakeStore(), Config(), FakeAutostart())
    dialog.usage_buttons[USAGE_DICTATION].setChecked(True)
    walk(dialog)
    dialog._back()
    assert dialog.pages.currentIndex() == PAGE_AUTOSTART
    dialog._back()
    assert dialog.pages.currentIndex() == PAGE_USAGE


def test_step_dots_follow_the_pages(app) -> None:
    dialog = Wizard(FakeStore(), Config(), FakeAutostart())
    assert dialog.dots.count == 0  # ingen prikker på velkomsten
    dialog._next()
    assert (dialog.dots.current, dialog.dots.count) == (0, 8)
    dialog.usage_buttons[USAGE_DICTATION].setChecked(True)
    assert dialog.dots.count == 4  # brug, start ved login, sprogmodeller og til sidst


# -- kortene og animationerne -------------------------------------------------------
def test_cards_are_chosen_with_a_click(app) -> None:
    dialog = Wizard(FakeStore(), Config())
    dialog.show()
    dialog._next()
    QTest.mouseClick(dialog.usage_buttons[USAGE_READ], Qt.MouseButton.LeftButton)
    assert dialog.usage == USAGE_READ
    assert not dialog.usage_buttons[USAGE_ALL].isChecked()  # kun ét ad gangen
    dialog.close()


def test_yes_no_works_like_a_checkbox(app) -> None:
    choice = YesNo(False, "prøve")
    changes = []
    choice.toggled.connect(changes.append)
    assert not choice.isChecked() and choice.no.isChecked()
    choice.setChecked(True)
    assert choice.isChecked() and not choice.no.isChecked()
    choice.no.click()
    assert not choice.isChecked()
    assert changes == [True, False]
    assert choice.yes.accessibleName() == "Ja: prøve"


def test_animations_run_only_while_seen(app) -> None:
    dialog = Wizard(FakeStore(), Config(), FakeAutostart())
    dialog.show()
    app.processEvents()
    assert dialog.welcome_scene.running
    assert not dialog.select_scene.running
    dialog._show_page(PAGE_SELECT)
    app.processEvents()
    assert dialog.select_scene.running and not dialog.welcome_scene.running
    dialog.close()


def test_every_animation_draws_all_the_way_through(app) -> None:
    from PySide6.QtGui import QImage

    dialog = Wizard(FakeStore(), Config(), FakeAutostart())
    scenes = dialog.findChildren(Scene)
    assert len(scenes) == 10
    for scene in scenes:
        image = QImage(scene.size(), QImage.Format.Format_ARGB32)
        for step in range(20):
            scene.freeze(scene.PERIOD * step // 20)
            scene.render(image)


def test_speed_animation_follows_the_slider(app) -> None:
    dialog = Wizard(FakeStore(), Config())
    dialog.speed.setValue(80)
    assert dialog.speed_scene.speed == 0.8


# -- valgene gemmes -------------------------------------------------------------------
def test_guide_saves_the_choices(app, tmp_path) -> None:
    cfg = Config()
    autostart = FakeAutostart()
    dialog = Wizard(FakeStore({VOICE.id, "dansk-hurtig"}), cfg, autostart)
    assert dialog.autostart.isChecked()  # foreslået som standard
    assert not dialog.read_on_select.isChecked()  # nye ting er slået fra som standard
    dialog.speed.setValue(80)
    dialog.read_on_select.setChecked(True)
    dialog.read_word.setChecked(True)
    dialog.read_sentence.setChecked(True)
    finish(dialog)
    assert autostart.enabled
    cfg_saved = saved(tmp_path)
    assert cfg_saved.speed == 0.8 and cfg_saved.read_on_select
    assert cfg_saved.read_word_on_space and cfg_saved.read_sentence_on_period
    assert cfg.read_on_select  # LæsMed starter med det samme med valgene
    # Det, guiden ikke spørger om, har standardværdierne
    assert cfg_saved.prediction_enabled and not cfg_saved.show_text_while_reading
    assert not cfg_saved.read_at_pointer and cfg_saved.view == VIEW_TOOLBAR


def test_no_to_autostart(app) -> None:
    autostart = FakeAutostart()
    autostart.enabled = True
    dialog = Wizard(FakeStore({VOICE.id, "dansk-hurtig"}), Config(), autostart)
    dialog.autostart.no.click()
    finish(dialog)
    assert not autostart.enabled


# -- sprogmodeller ----------------------------------------------------------------------
def test_all_functions_preselects_recommended(app) -> None:
    dialog = Wizard(FakeStore(), Config())
    go_to_models(dialog, USAGE_ALL)
    chosen = {m.id for m in dialog.chosen()}
    assert chosen == {m.id for m in CATALOG if m.recommended}
    assert not dialog.list.rows[VOICE.id].check.isEnabled()  # eneste stemme
    assert "312 MB" in dialog.summary.text()


def test_first_run_does_not_ask_about_other_languages(app) -> None:
    """Velkomsten handler om at komme i gang: andre sprog vælges senere med flaget."""
    dialog = Wizard(FakeStore(), Config())
    go_to_models(dialog, USAGE_ALL)
    assert "en_GB-alba-medium" not in dialog.list.rows
    assert all(dialog.list.rows[i].model.language in ("da", None) for i in dialog.list.rows)


def test_read_only_fetches_only_the_voice(app, tmp_path) -> None:
    store = FakeStore()
    cfg = Config()
    dialog = Wizard(store, cfg)
    go_to_models(dialog, USAGE_READ)
    assert set(dialog.list.rows) == {m.id for m in of_kind(Kind.VOICE, FIRST_RUN_LANGUAGES)}
    finish(dialog)
    assert store.downloaded == [VOICE.id]
    assert saved(tmp_path).usage == USAGE_READ and saved(tmp_path).welcome_done
    assert cfg.usage == USAGE_READ  # LæsMed starter med det samme med valget
    assert cfg.dictation_enabled  # gemt til senere, hvis brugeren vælger alle funktioner


def test_dictation_only_shows_messages_on_screen_and_skips_the_voice(app, tmp_path) -> None:
    store = FakeStore()
    dialog = Wizard(store, Config())
    go_to_models(dialog, USAGE_DICTATION)
    assert VOICE.id not in dialog.list.rows
    for row in dialog.list.rows.values():
        row.check.setChecked(False)
    assert not dialog.start_button.isEnabled()  # en talegenkendelse er nødvendig
    assert "talegenkendelse" in dialog.summary.text()
    dialog.list.rows["dansk-hurtig"].check.setChecked(True)
    finish(dialog)
    assert store.downloaded == ["dansk-hurtig"]
    cfg = saved(tmp_path)
    assert cfg.usage == USAGE_DICTATION and cfg.messages == MESSAGES_SCREEN
    assert cfg.dictation_active and not cfg.needs_voice


def test_with_reading_messages_are_spoken(app, tmp_path) -> None:
    dialog = Wizard(FakeStore({VOICE.id, "dansk-hurtig"}), Config(messages=MESSAGES_SCREEN))
    finish(dialog)
    assert saved(tmp_path).messages == MESSAGES_SPEAK  # stemmen er der alligevel


def test_back_and_change_rebuilds_the_list(app) -> None:
    dialog = Wizard(FakeStore(), Config())
    go_to_models(dialog, USAGE_READ)
    assert "dansk-hurtig" not in dialog.list.rows
    dialog._show_page(PAGE_USAGE)
    go_to_models(dialog, USAGE_ALL)
    assert "dansk-hurtig" in dialog.list.rows


def test_guide_downloads_and_saves_speech_choice(app, tmp_path) -> None:
    store = FakeStore()
    cfg = Config()
    dialog = Wizard(store, cfg)
    go_to_models(dialog, USAGE_ALL)
    dialog.list.rows["dansk-hurtig"].check.setChecked(False)
    dialog.list.rows["dansk-turbo"].check.setChecked(True)
    finish(dialog)
    assert store.downloaded == [VOICE.id, "dansk-turbo"]
    assert cfg.dictation_model == "dansk-turbo" and cfg.dictation_enabled
    assert saved(tmp_path).dictation_model == "dansk-turbo"


def test_all_functions_without_speech_disables_dictation(app) -> None:
    cfg = Config()
    dialog = Wizard(FakeStore(), cfg)
    go_to_models(dialog, USAGE_ALL)
    dialog.list.rows["dansk-hurtig"].check.setChecked(False)
    finish(dialog)
    assert cfg.dictation_enabled is False


def test_guide_skips_already_installed(app) -> None:
    store = FakeStore({VOICE.id})
    dialog = Wizard(store, Config())
    finish(dialog)  # "Hent og start" direkte: alle funktioner
    assert store.downloaded == ["dansk-hurtig"]


def test_guide_failure_allows_retry(app) -> None:
    store = FakeStore(fail={"dansk-hurtig"})
    dialog = Wizard(store, Config())
    dialog._start()
    assert wait_until(lambda: dialog.start_button.text() == "Prøv igen")
    assert dialog.result() != dialog.DialogCode.Accepted
    store.fail.clear()
    finish(dialog)


def test_models_only_after_changing_usage(app, tmp_path) -> None:
    # Brugeren skiftede fra kun læs op til alle funktioner: kun talegenkendelsen mangler
    cfg = Config(usage=USAGE_ALL, welcome_done=True, speed=1.2)
    store = FakeStore({VOICE.id})
    dialog = Wizard(store, cfg, FakeAutostart(), models_only=True)
    assert dialog.pages.currentIndex() == PAGE_MODELS
    assert not dialog.back_button.isVisibleTo(dialog)
    assert dialog.dots.count == 0
    assert "mangler" in dialog.models_intro.text()
    finish(dialog)
    assert store.downloaded == ["dansk-hurtig"]
    assert saved(tmp_path).speed == 1.2  # de andre indstillinger er urørte


# -- små skærme og bred skrift -----------------------------------------------------------
ALL_PAGES = [
    PAGE_DONE,
    PAGE_WELCOME,
    PAGE_USAGE,
    PAGE_SPEED,
    PAGE_SELECT,
    PAGE_WORD,
    PAGE_SENTENCE,
    PAGE_AUTOSTART,
    PAGE_MODELS,
]


@pytest.mark.parametrize("page", ALL_PAGES)
def test_guide_fits_small_school_screen(app, page) -> None:
    dialog = Wizard(FakeStore(), Config(), FakeAutostart())
    dialog._show_page(page)
    # 1366x768 med 125 % skalering giver ca. 1093x614 punkter
    hint = dialog.minimumSizeHint()
    assert hint.height() <= 600 and hint.width() <= 1000


@pytest.mark.parametrize("page", ALL_PAGES[:-1])  # listen med modeller kan rulles
def test_no_label_is_clipped(app, page) -> None:
    dialog = Wizard(FakeStore(), Config(), FakeAutostart())
    dialog.show()
    dialog._show_page(page)
    app.processEvents()
    for label in dialog.pages.currentWidget().findChildren(QLabel):
        if label.isVisibleTo(dialog) and label.text():
            hint = label.sizeHint()
            assert label.width() >= hint.width(), label.text()
            assert label.height() >= hint.height(), label.text()
    dialog.close()


# -- ikonerne ved uret (Windows) ----------------------------------------------------------
@pytest.mark.skipif(sys.platform != "win32", reason="ikonerne ved uret: kun Windows")
def test_tray_icon_help_only_with_icons_by_the_clock(app) -> None:
    dialog = Wizard(FakeStore({VOICE.id, "dansk-hurtig"}), Config(view=VIEW_TRAY))
    finish(dialog)
    assert tray_help.take_help_request()  # vejledningen åbnes ved start
    assert not tray_help.take_help_request()  # kun én gang

    dialog = Wizard(FakeStore({VOICE.id, "dansk-hurtig"}), Config())
    finish(dialog)  # med knaplinjen er der ikke noget at vise
    assert not tray_help.take_help_request()


# -- sidste side: hvor de andre indstillinger er -----------------------------------
def test_last_page_tells_where_the_other_settings_are(app, tmp_path) -> None:
    cfg = Config()
    dialog = Wizard(FakeStore({VOICE.id, "dansk-hurtig"}), cfg)
    dialog._start()
    assert dialog.pages.currentIndex() == PAGE_DONE
    assert saved(tmp_path).welcome_done  # gemt, før siden vises
    assert dialog.start_button.text() == "Start LæsMed" and dialog.start_button.isEnabled()
    assert not dialog.back_button.isVisibleTo(dialog)
    assert not dialog.quit_button.isVisibleTo(dialog)
    texts = [label.text() for label in dialog.pages.currentWidget().findChildren(QLabel)]
    assert any("⋯" in text and "Indstillinger" in text for text in texts)
    dialog.reject()  # lukkes vinduet her, starter LæsMed alligevel: alt er gemt
    assert dialog.result() == dialog.DialogCode.Accepted


def test_last_page_with_icons_by_the_clock(app) -> None:
    dialog = Wizard(FakeStore(), Config(view=VIEW_TRAY))
    texts = [label.text() for label in dialog.pages.widget(PAGE_DONE).findChildren(QLabel)]
    assert any("Højreklik" in text for text in texts)
    assert dialog.done_scene.tray


def test_models_only_skips_the_last_page(app) -> None:
    cfg = Config(usage=USAGE_ALL, welcome_done=True)
    dialog = Wizard(FakeStore({VOICE.id}), cfg, models_only=True)
    dialog._start()
    assert wait_until(lambda: dialog.result() == dialog.DialogCode.Accepted)
