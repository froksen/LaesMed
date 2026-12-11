"""Lydniveauet på mikrofonknappen, mens der dikteres."""

import os

import numpy as np
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication  # noqa: E402

from laesmed.audio.recorder import level_of  # noqa: E402
from laesmed.services.dictation import DictationService, DictationState  # noqa: E402
from laesmed.ui.level_icon import STEPS, LevelIcons, step_of  # noqa: E402


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def tone(amplitude: float) -> np.ndarray:
    t = np.arange(1600) / 16000
    return (amplitude * np.sin(2 * np.pi * 220 * t)).astype(np.float32).reshape(-1, 1)


def test_level_of_silence_speech_and_shouting() -> None:
    assert level_of(np.zeros((1600, 1), dtype=np.float32)) == 0.0
    assert level_of(np.zeros((0, 1), dtype=np.float32)) == 0.0
    normal = level_of(tone(0.05))  # almindelig tale: ca. -29 dB
    assert 0.4 < normal < 0.8
    assert level_of(tone(0.9)) == 1.0
    assert level_of(tone(0.001)) < level_of(tone(0.01)) < normal


def test_step_of_is_clamped() -> None:
    assert step_of(-1) == 0 and step_of(0) == 0 and step_of(1) == STEPS and step_of(5) == STEPS


def test_bar_rises_at_once_and_falls_slowly(app) -> None:
    from laesmed.ui.tray import _load_icon

    icons = LevelIcons(_load_icon("laesmed-mic-rec"), 26)
    loud = icons.icon_for(1.0)
    assert not loud.isNull()
    assert icons.icon_for(0.0) is not icons.icon_for(1.0)  # ny tegning pr. trin
    icons.reset()
    icons.icon_for(1.0)
    icons.icon_for(0.0)
    assert step_of(icons._shown) == round(STEPS * 0.75)  # falder kun lidt ad gangen
    assert icons.icon_for(1.0) is loud  # tegnes kun én gang pr. trin


class LevelRecorder:
    def __init__(self):
        self.level = 0.7
        self.on_limit_reached = None

    def start(self):
        pass

    def stop(self):
        return np.zeros(0, dtype=np.float32)


def test_dictation_level_only_while_recording() -> None:
    svc = DictationService(LevelRecorder(), transcriber=None, injector=None)
    assert svc.level == 0.0
    assert svc.toggle() is DictationState.RECORDING
    assert svc.level == 0.7
    svc.toggle()
    svc.wait(2)
    assert svc.level == 0.0


def test_toolbar_mic_shows_level_while_recording(app, monkeypatch, tmp_path) -> None:
    from laesmed import config as config_mod
    from laesmed.config import VIEW_TOOLBAR, Config
    from laesmed.ui.settings import SettingsHooks
    from laesmed.ui.tray import TrayApp

    monkeypatch.setattr(config_mod, "config_dir", lambda: tmp_path)

    class Service:
        def add_listener(self, fn):
            pass

        read_selection = stop = toggle = lambda self: None

    class Dictation(Service):
        state = DictationState.IDLE
        level = 0.0

    hooks = SettingsHooks(
        config=Config(),
        set_speed=lambda v: None,
        say=lambda t: None,
        set_clipboard_fallback=lambda v: None,
        set_icon_visible=lambda n, v: None,
        restart=lambda: None,
    )
    dictation = Dictation()
    tray = TrayApp(Service(), dictation, None, {}, hooks, Config().hotkeys)
    tray.set_view(VIEW_TOOLBAR)
    button = tray.toolbar.buttons["dikter"]
    tray._set_dictation_state(DictationState.RECORDING)
    assert tray._mic_level_timer.isActive()
    dictation.state, dictation.level = DictationState.RECORDING, 1.0
    tray._show_mic_level()
    assert button.icon().cacheKey() == tray._mic_levels.icon_for(1.0).cacheKey()
    tray._set_dictation_state(DictationState.TRANSCRIBING)
    assert not tray._mic_level_timer.isActive()
