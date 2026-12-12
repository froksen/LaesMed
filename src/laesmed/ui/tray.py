"""Ikon ved uret: ét klik læser op, et klik mere stopper.

Qt virker på Linux, Windows og macOS, så denne fil ligger uden for platform/.
"""

from __future__ import annotations

import logging
import signal
import sys
import threading
from collections.abc import Callable
from importlib.resources import as_file, files

# Indlæser Qt6Svg.dll, før Qt skal tegne ikonerne (SVG). I en MSIX-pakke leder Windows
# ikke efter DLL'er i PATH, så Qt's SVG-modul kunne ellers ikke finde Qt6Svg.dll, og
# knapperne blev tomme. Importen får også PyInstaller til at tage QtSvg med.
import PySide6.QtSvg  # noqa: F401
from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QIcon
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from laesmed import config
from laesmed.config import APP_ID, VIEW_TOOLBAR, VIEW_TRAY
from laesmed.i18n import tr
from laesmed.services.dictation import DictationService, DictationState
from laesmed.services.read_aloud import ReadAloudService
from laesmed.services.screen_read import ScreenReadService
from laesmed.ui.busy import READ_COLOR, WAIT_COLOR, BusyIcon
from laesmed.ui.feedback import feedback_menu

log = logging.getLogger(__name__)

TOOLTIP_IDLE = tr("LæsMed – markér tekst og klik her for at få den læst op")
TOOLTIP_MENU = tr("LæsMed – klik for indstillinger, genveje og luk")
TOOLTIP_SPEAKING = tr("LæsMed – klik for at stoppe")
TOOLTIP_PREPARING = tr("LæsMed gør klar til at læse op … klik for at stoppe")
MIC_TOOLTIPS = {
    DictationState.IDLE: tr("Diktér – klik og tal. Klik igen, når du er færdig"),
    DictationState.RECORDING: tr("Jeg lytter … klik, når du er færdig"),
    DictationState.TRANSCRIBING: tr("Jeg skriver det, du sagde …"),
}
MIC_ICONS = {
    DictationState.IDLE: "laesmed-mic",
    DictationState.RECORDING: "laesmed-mic-rec",
    DictationState.TRANSCRIBING: "laesmed-mic-wait",
}


MESSAGE_MS = 6000  # så længe en besked vises
LEVEL_MS = 80  # lydniveauet på mikrofonknappen opdateres ca. 12 gange i sekundet

PDF_TOOLTIP = tr("Gør en scannet PDF søgbar, så teksten kan markeres og læses op")
GRAMMAR_TOOLTIP = tr("Ret teksten – markér tekst, og klik her")
GRAMMAR_ONLY_DANISH = tr("Ret teksten virker kun på dansk indtil videre")


def _load_icon(name: str) -> QIcon:
    resource = files("laesmed.ui").joinpath("icons", f"{name}.svg")
    with as_file(resource) as path:
        icon = QIcon(str(path))
        # Tving rasterisering mens filen findes (as_file kan være midlertidig)
        for size in (16, 22, 24, 32, 48, 64, 128):
            icon.addPixmap(icon.pixmap(size, size))
    return icon


class _Bridge(QObject):
    """Flytter beskeder fra baggrundstråde over i Qt's hovedtråd."""

    speaking_changed = Signal(bool)
    sound_started = Signal()  # første sætning er regnet ud: lyden begynder
    dictation_changed = Signal(object)
    message = Signal(str)  # en besked til eleven, fx fra diktering
    notice = Signal(str)  # en længere besked i et vindue, der bliver, til man lukker det
    screen_requested = Signal()
    screenshot_ready = Signal(object)  # bytes eller None
    screen_done = Signal()
    reading_progress = Signal(object)  # ReadingProgress: teksten, der læses op
    grammar_text = Signal(object)  # den markerede tekst til Ret teksten (str eller None)


class TrayApp:
    def __init__(
        self,
        service: ReadAloudService,
        dictation: DictationService | None = None,
        screen: ScreenReadService | None = None,
        ui_actions: dict[str, Callable[..., None]] | None = None,
        settings=None,  # noqa: ANN001 - SettingsHooks (importeres først ved brug)
        hotkeys: dict[str, str] | None = None,
        languages=None,  # noqa: ANN001 - LanguageService: sproget, der læses og skrives på
        grammar=None,  # noqa: ANN001 - GrammarHooks: Ret teksten (None: findes ikke)
    ) -> None:
        """:param hotkeys: de aktive genveje (vises i menuerne), None uden genveje.
        :param languages: skift sprog med flaget i knaplinjen og under "Sprog" i menuen.
        """
        from laesmed.ui.shortcuts import shortcut_for, with_shortcut

        self._hotkeys = hotkeys
        # Kun diktering: ingen knapper eller menupunkter til at læse op
        self._reading = settings is None or settings.config.uses_reading
        self.app = QApplication.instance() or QApplication(sys.argv)
        self.app.setApplicationName("LæsMed")
        self.app.setDesktopFileName(APP_ID)
        self.app.setQuitOnLastWindowClosed(False)

        self._service = service
        self._icon_idle = _load_icon("laesmed")
        self._icon_stop = _load_icon("laesmed-stop")
        self.app.setWindowIcon(self._icon_idle)

        self.tray = QSystemTrayIcon(self._icon_idle)
        read_key = shortcut_for(hotkeys, "laes")
        self._tooltip_idle = TOOLTIP_IDLE + (
            tr(" (eller tryk {key})").format(key=read_key) if read_key else ""
        )
        if not self._reading:
            self._tooltip_idle = TOOLTIP_MENU
        self.tray.setToolTip(self._tooltip_idle)
        self.tray.activated.connect(self._on_activated)

        menu = QMenu()
        self._act_read = QAction(with_shortcut(tr("Læs markeret tekst op"), hotkeys, "laes"), menu)
        self._act_read.triggered.connect(service.read_selection)
        self._act_stop = QAction(with_shortcut(tr("Stop"), hotkeys, "stop"), menu)
        self._act_stop.triggered.connect(service.stop)
        self._act_stop.setEnabled(False)
        act_quit = QAction(tr("Luk LæsMed"), menu)
        act_quit.triggered.connect(self.app.quit)
        menu.addAction(self._act_read)
        menu.addAction(self._act_stop)
        self._act_read.setVisible(self._reading)
        self._act_stop.setVisible(self._reading)
        # Sprog: det, der læses op, dikteres og foreslås ord på (LæsMed selv er på dansk)
        self._languages = languages
        self.language_menu = None
        if languages is not None:
            from laesmed.ui.language_menu import LanguageMenu

            self.language_menu = LanguageMenu(languages, languages.store, self.show_message)
            self.language_menu.add_listener(self._set_language)
            menu.addMenu(self.language_menu.menu)
        menu.addSeparator()
        # Følger PDF-knappen: vises begge eller ingen af dem
        self._act_pdf = QAction(tr("Gør en PDF søgbar …"), menu)
        self._act_pdf.triggered.connect(self.open_pdf_ocr)
        self._act_pdf.setVisible(
            (settings is None or settings.config.show_icons.get("pdf", True)) and self._reading
        )
        menu.addAction(self._act_pdf)
        # Ret teksten: vises, når det er slået til i indstillingerne
        self._grammar = grammar
        self._grammar_window = None
        self._act_grammar = QAction(tr("Ret en tekst …"), menu)
        self._act_grammar.triggered.connect(lambda: self.open_grammar(""))
        menu.addAction(self._act_grammar)
        self._pdf_jobs: list = []  # behold referencer, mens de kører
        act_keys = QAction(tr("Genveje …"), menu)
        act_keys.triggered.connect(self.open_shortcuts)
        menu.addAction(act_keys)
        self._tray_help_dialog = None
        if sys.platform == "win32":  # Windows 11 gemmer nye ikoner under ^
            act_tray_help = QAction(tr("Vis ikonerne ved uret …"), menu)
            act_tray_help.triggered.connect(self.open_tray_help)
            menu.addAction(act_tray_help)
        self._settings = settings
        self._settings_dialog = None
        self._shortcuts_dialog = None
        self._view = settings.config.view if settings is not None else VIEW_TOOLBAR
        if settings is not None:
            settings.set_icon_visible = self.set_icon_visible
            settings.set_view = self.set_view
            settings.set_grammar_enabled = self.set_grammar_enabled
            act_settings = QAction(tr("Indstillinger …"), menu)
            act_settings.triggered.connect(self.open_settings)
            menu.addAction(act_settings)
        self._feedback_menu = feedback_menu(None, self._current_config)
        menu.addMenu(self._feedback_menu)
        self._about_dialog = None
        self._act_about = QAction(tr("Om LæsMed …"), menu)
        self._act_about.triggered.connect(self.open_about)
        menu.addAction(self._act_about)
        menu.addAction(act_quit)
        self._menu = menu  # behold reference
        self.tray.setContextMenu(menu)

        self._bridge = _Bridge()
        self._bridge.speaking_changed.connect(self._set_speaking)
        service.add_listener(self._bridge.speaking_changed.emit)
        # Fra klik til lyd: prikker på knappen, så det ses, at LæsMed arbejder
        self._speaking = False
        self._read_busy = BusyIcon(
            READ_COLOR, lambda icon: self.toolbar.set_button("laes", icon, self._preparing_tip)
        )
        self._bridge.sound_started.connect(self._on_sound_started)
        if hasattr(service, "add_sound_listener"):
            service.add_sound_listener(self._bridge.sound_started.emit)
        self._bridge.message.connect(self.show_message)
        self._bridge.notice.connect(self.show_notice)
        self._notice: QMessageBox | None = None
        self._bridge.grammar_text.connect(self._on_grammar_text)
        # Vis teksten, mens den læses op (slås til i indstillingerne, kræver genstart)
        self.reading_window = None
        if settings is not None and settings.config.show_text_active:
            from laesmed.ui.reading_window import ReadingWindow

            self.reading_window = ReadingWindow(
                stop=service.stop,
                close_when_done=settings.config.close_text_when_done,
                on_close_when_done_changed=self._save_close_text_when_done,
                toggle_pause=service.toggle_pause,
            )
            settings.set_close_text_when_done = self.reading_window.set_close_when_done
            self._bridge.reading_progress.connect(self.reading_window.update_progress)
            service.add_progress_listener(self._bridge.reading_progress.emit)
        if ui_actions is not None:
            ui_actions["besked"] = self._bridge.message.emit  # kaldes fra baggrundstråde
            ui_actions["vindue"] = self._bridge.notice.emit

        # Mikrofon-ikon (eget ikon ved uret, så det er let at forstå for børn)
        self.mic: QSystemTrayIcon | None = None
        if dictation is not None:
            self._dictation = dictation
            self._mic_icons = {st: _load_icon(name) for st, name in MIC_ICONS.items()}
            self._mic_busy = BusyIcon(
                WAIT_COLOR,
                lambda icon: self.toolbar.set_button(
                    "dikter", icon, self._mic_tips[DictationState.TRANSCRIBING]
                ),
            )
            self.mic = QSystemTrayIcon(self._mic_icons[DictationState.IDLE])
            self.mic.setToolTip(MIC_TOOLTIPS[DictationState.IDLE])
            self.mic.activated.connect(self._on_mic_activated)
            mic_menu = QMenu()
            act_dictate = QAction(
                with_shortcut(tr("Start/stop diktering"), hotkeys, "dikter"), mic_menu
            )
            act_dictate.triggered.connect(dictation.toggle)
            mic_menu.addAction(act_dictate)
            self._mic_menu = mic_menu
            self.mic.setContextMenu(mic_menu)
            self._bridge.dictation_changed.connect(self._set_dictation_state)
            dictation.add_listener(self._bridge.dictation_changed.emit)
            # Lydniveauet på knappen i knaplinjen, mens der optages (ikke ved uret: der
            # skal ikonet ikke skifte hele tiden)
            from laesmed.ui.level_icon import LevelIcons
            from laesmed.ui.toolbar import ICON_SIZE

            self._mic_levels = LevelIcons(self._mic_icons[DictationState.RECORDING], ICON_SIZE)
            self._mic_level_timer = QTimer()
            self._mic_level_timer.setInterval(LEVEL_MS)
            self._mic_level_timer.timeout.connect(self._show_mic_level)

        # Læs-fra-skærmen-ikon
        self.screen_icon: QSystemTrayIcon | None = None
        self._screen = screen
        self._screen_busy = False
        self._picker = None
        if screen is not None:
            self._screen_icons = {
                False: _load_icon("laesmed-screen"),
                True: _load_icon("laesmed-screen-wait"),
            }
            self._screen_busy_icon = BusyIcon(
                WAIT_COLOR,
                lambda icon: self.toolbar.set_button(
                    "skaerm", icon, tr("Læser teksten på skærmen …")
                ),
            )
            self.screen_icon = QSystemTrayIcon(self._screen_icons[False])
            self.screen_icon.setToolTip(tr("Læs fra skærmen – klik og træk en firkant om teksten"))
            self.screen_icon.activated.connect(self._on_screen_activated)
            screen_menu = QMenu()
            act_screen = QAction(
                with_shortcut(tr("Læs tekst fra skærmen"), hotkeys, "skaerm"), screen_menu
            )
            act_screen.triggered.connect(self.start_screen_read)
            screen_menu.addAction(act_screen)
            self._screen_menu = screen_menu
            self.screen_icon.setContextMenu(screen_menu)
            self._bridge.screen_requested.connect(self.start_screen_read)
            self._bridge.screenshot_ready.connect(self._on_screenshot)
            self._bridge.screen_done.connect(lambda: self._set_screen_busy(False))
            if ui_actions is not None:
                # Genvejen kommer fra en baggrundstråd – send den via Qt-signal
                ui_actions["skaerm"] = self._bridge.screen_requested.emit

        # Gør en scannet PDF søgbar (OCR). Vises som standard som knap
        self._pdf_icon = _load_icon("laesmed-pdf")
        self.pdf_icon = QSystemTrayIcon(self._pdf_icon)
        self.pdf_icon.setToolTip(PDF_TOOLTIP)
        self.pdf_icon.activated.connect(self._on_pdf_activated)

        # Ret teksten (den røde pen)
        self._grammar_icon = _load_icon("laesmed-ret")
        self.grammar_icon = QSystemTrayIcon(self._grammar_icon)
        self.grammar_icon.setToolTip(GRAMMAR_TOOLTIP)
        self.grammar_icon.activated.connect(self._on_grammar_activated)

        self._build_toolbar(hotkeys)
        self._update_grammar()

    def _build_toolbar(self, hotkeys: dict[str, str] | None) -> None:
        """Knaplinjen med de samme funktioner som ikonerne ved uret."""
        from laesmed.platform import pin_window_in_corner
        from laesmed.ui.toolbar import Toolbar, tooltip_with_key

        bar = Toolbar(
            self._icon_idle,
            self._menu,
            config.config_dir() / "knaplinje.json",
            wayland_placer=pin_window_in_corner,
        )
        self._read_tip = tooltip_with_key(tr("Læs markeret tekst op"), hotkeys, "laes")
        self._stop_tip = tooltip_with_key(tr("Stop oplæsningen"), hotkeys, "stop")
        self._preparing_tip = tr("Gør klar til at læse op …") + f"\n{self._stop_tip}"
        if self.language_menu is not None:  # flaget står forrest
            bar.add_menu_button(
                "sprog",
                self.language_menu.icon,
                self.language_menu.tooltip,
                self.language_menu.menu,
            )
        bar.add_button("laes", self._icon_idle, self._read_tip, self._service.toggle)
        bar.set_button_visible("laes", self._reading)
        if self.mic is not None:
            self._mic_tips = {
                st: tooltip_with_key(tip, hotkeys, "dikter") for st, tip in MIC_TOOLTIPS.items()
            }
            bar.add_button(
                "dikter",
                self._mic_icons[DictationState.IDLE],
                self._mic_tips[DictationState.IDLE],
                self._dictation.toggle,
            )
        if self.screen_icon is not None:
            self._screen_tip = tooltip_with_key(
                tr("Læs fra skærmen – træk en firkant om teksten"), hotkeys, "skaerm"
            )
            bar.add_button(
                "skaerm", self._screen_icons[False], self._screen_tip, self.start_screen_read
            )
        bar.add_button("pdf", self._pdf_icon, PDF_TOOLTIP, self.open_pdf_ocr)
        bar.add_button("ret", self._grammar_icon, GRAMMAR_TOOLTIP, self.grammar_from_selection)
        self.toolbar = bar

    @staticmethod
    def available() -> bool:
        if QApplication.instance() is None:
            QApplication(sys.argv)
        return QSystemTrayIcon.isSystemTrayAvailable()

    def run(self, on_started: Callable[[], None] | None = None) -> int:
        self.set_view(self._view)
        if sys.platform == "win32" and self._view == VIEW_TRAY:  # knaplinjen er ikke gemt
            QTimer.singleShot(3000, self._first_run_tray_tip)
        # Lad Ctrl+C/SIGTERM lukke pænt: Python ser kun signaler, når den får lov at køre.
        signal.signal(signal.SIGINT, lambda *_: self.app.quit())
        signal.signal(signal.SIGTERM, lambda *_: self.app.quit())
        timer = QTimer()
        timer.start(250)
        timer.timeout.connect(lambda: None)
        if on_started:
            QTimer.singleShot(0, on_started)
        return self.app.exec()

    # -- intern ---------------------------------------------------------
    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        # Kun enkeltklik: et dobbeltklik ville ellers starte og stoppe med det samme
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            if self._reading:
                self._service.toggle()
            else:  # kun diktering: der er ikke noget at læse op, så vis menuen
                from PySide6.QtGui import QCursor

                self._menu.popup(QCursor.pos())

    def show_notice(self, text: str) -> None:
        """En længere besked i et vindue (fx at LæsMed er installeret to gange)."""
        box = QMessageBox(QMessageBox.Icon.Information, "LæsMed", text)
        box.setWindowIcon(self._icon_idle)
        box.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        box.show()  # ikke exec(): knaplinjen skal virke imens
        self._notice = box  # ellers rydder Python vinduet op med det samme

    def show_message(self, text: str) -> None:
        """Vis en kort besked: i knaplinjen eller som en boble ved uret."""
        if self._view == VIEW_TRAY and self.tray.isVisible():
            self.tray.showMessage("LæsMed", text, self._icon_idle, MESSAGE_MS)
        else:
            self.toolbar.show_message(text, MESSAGE_MS)

    # -- indstillinger --------------------------------------------------
    def open_settings(self) -> None:
        from laesmed.ui.settings import SettingsDialog

        if self._settings_dialog is not None:  # allerede åben – vis den igen
            self._settings_dialog.raise_()
            self._settings_dialog.activateWindow()
            return
        dialog = SettingsDialog(self._settings)
        dialog.setWindowIcon(self._icon_idle)
        dialog.finished.connect(lambda _: setattr(self, "_settings_dialog", None))
        self._settings_dialog = dialog
        dialog.show()

    # -- ikonerne ved uret (Windows 11 gemmer dem under ^) -------------
    def _first_run_tray_tip(self) -> None:
        """Første gang: fortæl, at ikonerne måske er gemt, og hvordan de vises."""
        from laesmed.ui import tray_help

        try:
            if tray_help.take_help_request():  # valgt i velkomstvinduet
                self.open_tray_help()
                return
            if not tray_help.should_show_first_run_tip():
                return
            tray_help.remember_first_run_tip()
        except OSError:
            return
        self.tray.messageClicked.connect(self.open_tray_help)
        self.tray.showMessage(tray_help.TIP_TITLE, tray_help.TIP_TEXT, self._icon_idle, 15000)

    def open_tray_help(self) -> None:
        from laesmed.platform import open_tray_icon_settings
        from laesmed.ui.tray_help import TrayIconsHelpDialog

        if self._tray_help_dialog is None:
            self._tray_help_dialog = TrayIconsHelpDialog(open_tray_icon_settings)
            self._tray_help_dialog.setWindowIcon(self._icon_idle)
        self._tray_help_dialog.show()
        self._tray_help_dialog.raise_()
        self._tray_help_dialog.activateWindow()

    def open_shortcuts(self) -> None:
        from laesmed.config import Config
        from laesmed.ui.shortcuts import ShortcutsDialog

        cfg = self._settings.config if self._settings is not None else Config()
        if self._hotkeys is not None:
            cfg.hotkeys = dict(self._hotkeys)
        if self._shortcuts_dialog is None:
            self._shortcuts_dialog = ShortcutsDialog(cfg)
        self._shortcuts_dialog.show()
        self._shortcuts_dialog.raise_()
        self._shortcuts_dialog.activateWindow()

    def _current_config(self) -> config.Config | None:
        return self._settings.config if self._settings is not None else None

    def open_about(self) -> None:
        from laesmed.ui.about import AboutDialog

        if self._about_dialog is None:
            self._about_dialog = AboutDialog(self._icon_idle, get_config=self._current_config)
            self._about_dialog.setWindowIcon(self._icon_idle)
        self._about_dialog.show()
        self._about_dialog.raise_()
        self._about_dialog.activateWindow()

    def open_pdf_ocr(self) -> None:
        from laesmed.ui.pdf_ocr import PdfOcrJob, choose_pdf

        src = choose_pdf()
        if src is None:
            return
        language = self._languages.ocr_language() if self._languages is not None else "dan"
        job = PdfOcrJob(src, language=language)
        job.dialog.setWindowIcon(self._icon_idle)
        job.on_done = lambda: self._pdf_jobs.remove(job)
        self._pdf_jobs.append(job)
        job.start()

    def _allowed(self, name: str) -> bool:
        """Hører knappen med til det, LæsMed bruges til (kun læs op, kun diktering)?"""
        return self._settings is None or self._settings.config.button_allowed(name)

    def set_icon_visible(self, name: str, visible: bool) -> None:
        if self._settings is not None:
            self._settings.config.show_icons[name] = visible
        visible = visible and self._allowed(name)
        if name == "pdf":
            self._act_pdf.setVisible(visible)
        icon = {"dikter": self.mic, "skaerm": self.screen_icon, "pdf": self.pdf_icon}.get(name)
        if icon is not None:
            icon.setVisible(visible and self._view == VIEW_TRAY)
        self.toolbar.set_button_visible(name, visible)

    # -- knaplinje eller ikoner ved uret ----------------------------------
    def _save_close_text_when_done(self, enabled: bool) -> None:
        """Fluebenet i vinduet med teksten: gem det, og vis det i en åben indstillingsdialog."""
        self._settings.config.close_text_when_done = enabled
        config.save_config(self._settings.config)
        dialog = self._settings_dialog
        if dialog is not None and dialog.isVisible():
            dialog.close_text.setChecked(enabled)

    def set_view(self, view: str) -> None:
        """Skift mellem knaplinjen og ikonerne ved uret (uden genstart).

        Med knaplinjen vises intet ved uret: menuen ligger under ⋯ i linjen.
        Med ikoner ved uret har det blå ikon menuen.
        """
        self._view = view
        icons = self._settings.config.show_icons if self._settings else {}
        for name, icon in (
            ("dikter", self.mic),
            ("skaerm", self.screen_icon),
            ("pdf", self.pdf_icon),
        ):
            shown = icons.get(name, True) and self._allowed(name)
            if icon is not None:
                icon.setVisible(view == VIEW_TRAY and shown)
            self.toolbar.set_button_visible(name, shown)
        self.tray.setVisible(view == VIEW_TRAY)
        self._update_grammar()
        if view == VIEW_TOOLBAR:
            if not self.toolbar.isVisible():
                self.toolbar.show_at_saved_place()
        else:
            self.toolbar.hide()

    # -- læs fra skærmen -----------------------------------------------
    def _on_screen_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.start_screen_read()

    def start_screen_read(self) -> None:
        if self._screen is None or self._screen_busy:
            return
        self._set_screen_busy(True)
        screen = self._screen
        threading.Thread(
            target=lambda: self._bridge.screenshot_ready.emit(screen.take_screenshot()),
            daemon=True,
            name="screenshot",
        ).start()

    def _on_screenshot(self, png: bytes | None) -> None:
        if png is None:
            self._set_screen_busy(False)
            return
        from laesmed.ui.region_picker import RegionPicker

        self._picker = RegionPicker(png, self._on_region_picked, self._on_region_cancelled)
        self._picker.show()

    def _on_region_picked(self, png: bytes) -> None:
        self._picker = None
        screen = self._screen
        assert screen is not None

        def work() -> None:
            try:
                screen.read_image(png)
            finally:
                self._bridge.screen_done.emit()

        threading.Thread(target=work, daemon=True, name="ocr").start()

    def _on_region_cancelled(self) -> None:
        self._picker = None
        self._set_screen_busy(False)

    def _set_screen_busy(self, busy: bool) -> None:
        self._screen_busy = busy
        if self.screen_icon:
            self.screen_icon.setIcon(self._screen_icons[busy])
            tip = tr("Læser teksten på skærmen …") if busy else self._screen_tip
            self.toolbar.set_button("skaerm", self._screen_icons[busy], tip)
            if busy:
                self._screen_busy_icon.start()
            else:
                self._screen_busy_icon.stop()

    def _on_pdf_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.open_pdf_ocr()

    def _on_mic_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self._dictation.toggle()

    def _set_dictation_state(self, state: DictationState) -> None:
        assert self.mic is not None
        self.mic.setIcon(self._mic_icons[state])
        self.mic.setToolTip(MIC_TOOLTIPS[state])
        self.toolbar.set_button("dikter", self._mic_icons[state], self._mic_tips[state])
        if state is DictationState.RECORDING:
            self._mic_levels.reset()
            self._mic_level_timer.start()
        else:
            self._mic_level_timer.stop()
        if state is DictationState.TRANSCRIBING:
            self._mic_busy.start()  # ved uret: de stille prikker (ikonet skifter ikke hele tiden)
        else:
            self._mic_busy.stop()

    def _show_mic_level(self) -> None:
        if self._dictation.state is not DictationState.RECORDING:
            return  # tilstanden skifter lige om lidt (signalet er på vej)
        icon = self._mic_levels.icon_for(self._dictation.level)
        self.toolbar.set_button("dikter", icon, self._mic_tips[DictationState.RECORDING])

    def _set_language(self, _lang) -> None:  # noqa: ANN001
        """Sproget er skiftet: vis det nye flag."""
        assert self.language_menu is not None
        self.toolbar.set_button("sprog", self.language_menu.icon, self.language_menu.tooltip)
        self._update_grammar()

    # -- ret teksten -----------------------------------------------------
    def _grammar_enabled(self) -> bool:
        return self._grammar is not None and self._grammar.config.grammar_enabled

    def set_grammar_enabled(self, enabled: bool) -> None:
        """Fra indstillingerne: vis eller skjul knappen og menupunktet (uden genstart)."""
        if self._grammar is not None:
            self._grammar.config.grammar_enabled = enabled
        self._update_grammar()

    def _update_grammar(self) -> None:
        """Knap, ikon og menupunkt: vises, når det er slået til. Grå på andre sprog end dansk."""
        from laesmed.ordmotor.grammatik import is_supported

        enabled = self._grammar_enabled()
        self._act_grammar.setVisible(enabled)
        self.grammar_icon.setVisible(enabled and self._view == VIEW_TRAY)
        self.toolbar.set_button_visible("ret", enabled)
        if self._grammar is None:
            return
        supported = is_supported(self._grammar.config.language)
        tip = GRAMMAR_TOOLTIP if supported else GRAMMAR_ONLY_DANISH
        self.toolbar.set_button("ret", self._grammar_icon, tip)
        self.toolbar.buttons["ret"].setEnabled(supported)
        self.grammar_icon.setToolTip(tip)

    def _on_grammar_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.grammar_from_selection()

    def grammar_from_selection(self) -> None:
        """Knappen: ret den markerede tekst. Markeringen hentes i baggrunden."""
        grammar = self._grammar
        if grammar is None:
            return
        from laesmed.ordmotor.grammatik import is_supported

        if not is_supported(grammar.config.language):
            self.show_message(GRAMMAR_ONLY_DANISH)
            return
        if grammar.selected_text is None:
            self.open_grammar("")
            return
        get = grammar.selected_text

        def work() -> None:
            try:
                text = get()
            except Exception:  # noqa: BLE001 - så åbnes vinduet tomt
                log.exception("Kunne ikke læse den markerede tekst")
                text = None
            log.info("Ret teksten: %d tegn markeret", len(text or ""))
            self._bridge.grammar_text.emit(text)

        threading.Thread(target=work, daemon=True, name="grammar-selection").start()

    def _on_grammar_text(self, text: str | None) -> None:
        if not text:  # intet markeret: skriv eller indsæt teksten i vinduet
            self.show_message(tr("Ingen tekst markeret. Skriv eller indsæt teksten i vinduet."))
        self.open_grammar(text or "", from_selection=bool(text))

    def open_grammar(self, text: str, from_selection: bool = False) -> None:
        from laesmed.ui.grammar_window import GrammarWindow

        if self._grammar is None:
            return
        if self._grammar_window is None:
            self._grammar_window = GrammarWindow(self._grammar)
            self._grammar_window.setWindowIcon(self._grammar_icon)
        self._grammar_window.open_text(text, from_selection)

    def _set_speaking(self, speaking: bool) -> None:
        """Oplæsningen starter eller slutter. Lige efter start: prikker, til lyden kommer."""
        self._speaking = speaking
        self._act_stop.setEnabled(speaking)
        if speaking:
            self.tray.setIcon(self._read_busy.frames[0])
            self.tray.setToolTip(TOOLTIP_PREPARING)
            self._read_busy.start()
            return
        self._read_busy.stop()
        self.tray.setIcon(self._icon_idle)
        self.tray.setToolTip(self._tooltip_idle)
        self.toolbar.set_button("laes", self._icon_idle, self._read_tip)

    def _on_sound_started(self) -> None:
        if not self._speaking:  # allerede slut (fx stoppet)
            return
        self._read_busy.stop()
        self.tray.setIcon(self._icon_stop)
        self.tray.setToolTip(TOOLTIP_SPEAKING)
        self.toolbar.set_button("laes", self._icon_stop, self._stop_tip)
