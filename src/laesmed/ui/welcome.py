"""Velkomstguiden ved første start.

Enkel og med få ord, så den også er let for ordblinde og læsesvage:
1. En kort velkomst.
2. Hvad skal LæsMed hjælpe med? Læse op, diktere eller begge dele.
3. Én ting ad gangen med en lille animation, der viser, hvad den gør: tempo, læs ved
   markering, læs ordet ved mellemrum, læs sætningen ved punktum (kun med oplæsning) og
   start ved login.
4. Sprogmodeller: kun det, valget kræver, er sat flueben ved. Resten kan altid hentes
   senere under Indstillinger → Sprogmodeller.
5. LæsMed er klar: her er de andre indstillinger (⋯ → Indstillinger).

Alt andet har standardværdier og kan ændres i indstillingerne. Skifter man senere brug i
indstillingerne, og mangler der en model, vises kun siden med sprogmodeller ved næste
start (models_only).
"""

from __future__ import annotations

import logging
import sys

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSlider,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from laesmed.config import (
    KEYBOARD_PRIVACY_NOTE,
    MESSAGES_SCREEN,
    MESSAGES_SPEAK,
    USAGE_ALL,
    USAGE_DICTATION,
    USAGE_READ,
    VIEW_TRAY,
    Config,
    save_config,
)
from laesmed.i18n import tr
from laesmed.models.catalog import CATALOG, Kind, ModelInfo, of_kind, size_text
from laesmed.models.store import ModelStore
from laesmed.platform.base import Autostart
from laesmed.ui.cards import (
    Card,
    CardRow,
    StepDots,
    YesNo,
    big_label,
    choice_page,
    use_surface,
)
from laesmed.ui.model_manager import (
    FIRST_RUN_LANGUAGES,
    NETWORK_HELP,
    _Downloader,
    _ModelList,
)
from laesmed.ui.scenes import (
    AutostartScene,
    BothScene,
    DictateScene,
    ReadAloudScene,
    Scene,
    SelectScene,
    SentenceScene,
    SettingsMenuScene,
    SpeedScene,
    WelcomeScene,
    WordScene,
)

log = logging.getLogger(__name__)

# Valgene på siden om brug: (brug, overskrift, kort tekst, animation)
USAGE_CHOICES = (
    (USAGE_READ, tr("Læse op"), tr("LæsMed læser\ntekst op for dig."), ReadAloudScene),
    (USAGE_DICTATION, tr("Diktere"), tr("Du taler.\nLæsMed skriver."), DictateScene),
    (USAGE_ALL, tr("Begge dele"), tr("Det hele.\nOgså ordforslag."), BothScene),
)
(
    PAGE_WELCOME,
    PAGE_USAGE,
    PAGE_SPEED,
    PAGE_SELECT,
    PAGE_WORD,
    PAGE_SENTENCE,
    PAGE_AUTOSTART,
    PAGE_MODELS,
    PAGE_DONE,
) = range(9)
READING_PAGES = (PAGE_SPEED, PAGE_SELECT, PAGE_WORD, PAGE_SENTENCE)


class FirstRunDialog(QDialog):
    """Velkomstguiden. models_only: kun siden med sprogmodeller (guiden er vist før)."""

    def __init__(
        self,
        store: ModelStore,
        cfg: Config,
        autostart: Autostart | None = None,
        models_only: bool = False,
    ) -> None:
        super().__init__()
        self._store = store
        self._cfg = cfg
        self._autostart = autostart
        self._models_only = models_only
        self._queue: list[ModelInfo] = []
        self._total_mb = 0
        self._done_mb = 0
        self._installed: set[str] = set()
        self.list: _ModelList | None = None
        self.setWindowTitle(tr("Velkommen til LæsMed"))
        use_surface(self)  # én baggrund bag kort og animationer
        font = self.font()  # lidt større tekst i hele guiden
        font.setPointSizeF(font.pointSizeF() * 1.15)
        self.setFont(font)

        self.pages = QStackedWidget()
        for build in (
            self._build_welcome_page,
            self._build_usage_page,
            self._build_speed_page,
            self._build_select_page,
            self._build_word_page,
            self._build_sentence_page,
            self._build_autostart_page,
            self._build_models_page,
            self._build_done_page,
        ):
            self.pages.addWidget(build())

        self.back_button = QPushButton(tr("Tilbage"))
        self.back_button.clicked.connect(self._back)
        self.next_button = QPushButton(tr("Næste"))
        self.next_button.clicked.connect(self._next)
        self.start_button = QPushButton(tr("Hent og start"))
        self.start_button.clicked.connect(self._start)
        self.quit_button = QPushButton(tr("Afslut"))
        self.quit_button.clicked.connect(self.reject)
        for button in (self.back_button, self.next_button, self.start_button):
            button.setMinimumSize(110, 36)
        self.dots = StepDots()
        buttons = QHBoxLayout()
        buttons.addWidget(self.quit_button)
        buttons.addWidget(self.dots, 1)
        buttons.addWidget(self.back_button)
        buttons.addWidget(self.next_button)
        buttons.addWidget(self.start_button)

        layout = QVBoxLayout(self)
        layout.addWidget(self.pages, 1)
        layout.addLayout(buttons)

        self._downloader = _Downloader(store)
        self._downloader.progress.connect(self._on_progress)
        self._downloader.finished.connect(self._on_finished)
        self._show_page(PAGE_MODELS if models_only else PAGE_WELCOME)
        self._fit_to_screen()

    # -- siderne (byggeklodserne ligger i cards.py og scenes.py) ----------------
    def _build_welcome_page(self) -> QWidget:
        self.welcome_scene = WelcomeScene()
        return choice_page(
            tr("Velkommen til LæsMed"),
            tr("LæsMed kan læse op for dig\nog skrive det, du siger."),
            self.welcome_scene,
            big_label(tr("Nu skal du vælge et par ting.\nDet tager kun et minut."), 1.1),
            note=tr("Du kan altid ændre det senere."),
        )

    def _build_usage_page(self) -> QWidget:
        self.usage_buttons: dict[str, Card] = {}
        self.usage_scenes: dict[str, Scene] = {}
        for usage, title, text, scene_class in USAGE_CHOICES:
            self.usage_scenes[usage] = scene_class()
            self.usage_buttons[usage] = Card(title, text, top=self.usage_scenes[usage])
        cards = CardRow(list(self.usage_buttons.values()))
        self.usage_group = cards.group
        current = self._cfg.usage if self._cfg.welcome_done else USAGE_ALL
        self.usage_buttons.get(current, self.usage_buttons[USAGE_ALL]).setChecked(True)
        self.usage_group.buttonToggled.connect(lambda *_: self._update_dots())
        return choice_page(
            tr("Hvad skal LæsMed hjælpe med?"), tr("Klik på det, du vil have."), cards
        )

    @property
    def usage(self) -> str:
        for usage, button in self.usage_buttons.items():
            if button.isChecked():
                return usage
        return USAGE_ALL

    def _build_speed_page(self) -> QWidget:
        self.speed_scene = SpeedScene()
        self.speed = QSlider(Qt.Orientation.Horizontal)
        self.speed.setRange(60, 150)  # samme som i indstillingerne
        self.speed.setSingleStep(5)
        self.speed.setPageStep(10)
        self.speed.setValue(round(self._cfg.speed * 100))
        self.speed.setMinimumWidth(240)
        self.speed.setAccessibleName(tr("Tempo"))
        self.speed.valueChanged.connect(lambda v: self.speed_scene.set_speed(v / 100))
        self.speed_scene.set_speed(self.speed.value() / 100)
        slider = QWidget()
        row = QHBoxLayout(slider)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(big_label(tr("Langsomt"), 1.1, bold=True))
        row.addWidget(self.speed, 1)
        row.addWidget(big_label(tr("Hurtigt"), 1.1, bold=True))
        return choice_page(
            tr("Hvor hurtigt skal LæsMed læse?"),
            tr("Træk i knappen, og se ordene."),
            self.speed_scene,
            slider,
        )

    def _build_select_page(self) -> QWidget:
        self.select_scene = SelectScene()
        self.read_on_select = YesNo(self._cfg.read_on_select, tr("læs op, når der markeres"))
        return choice_page(
            tr("Læse op, når du markerer tekst?"),
            tr("Markér tekst med musen.\nSå læser LæsMed den op."),
            self.select_scene,
            self.read_on_select,
        )

    def _build_word_page(self) -> QWidget:
        self.word_scene = WordScene()
        self.read_word = YesNo(self._cfg.read_word_on_space, tr("læs ordet ved mellemrum"))
        return choice_page(
            tr("Læse ordet op, når du skriver?"),
            tr("Skriv et ord, og tryk på mellemrum.\nSå hører du ordet."),
            self.word_scene,
            self.read_word,
            note=KEYBOARD_PRIVACY_NOTE,
        )

    def _build_sentence_page(self) -> QWidget:
        self.sentence_scene = SentenceScene()
        self.read_sentence = YesNo(
            self._cfg.read_sentence_on_period, tr("læs sætningen ved punktum")
        )
        return choice_page(
            tr("Læse sætningen op, når du skriver?"),
            tr("Skriv en sætning, og sæt punktum.\nSå hører du hele sætningen."),
            self.sentence_scene,
            self.read_sentence,
            note=KEYBOARD_PRIVACY_NOTE,
        )

    def _build_autostart_page(self) -> QWidget:
        self.autostart_scene = AutostartScene()
        self.autostart = YesNo(self._autostart is not None, tr("start LæsMed af sig selv"))
        return choice_page(
            tr("Skal LæsMed starte af sig selv?"),
            tr("Når du logger ind på computeren,\ner LæsMed klar med det samme."),
            self.autostart_scene,
            self.autostart,
        )

    def _build_done_page(self) -> QWidget:
        """Sidst: LæsMed er klar, og der er flere indstillinger. Her er de."""
        tray = self._cfg.view == VIEW_TRAY
        self.done_scene = SettingsMenuScene(tray=tray)
        where = (
            tr("Højreklik på LæsMed-ikonet ved uret,\nog vælg Indstillinger.")
            if tray
            else tr("Klik på ⋯ i knaplinjen,\nog vælg Indstillinger.")
        )
        return choice_page(
            tr("Nu er LæsMed klar"),
            tr("Der er flere indstillinger.\nFx vis teksten, læs under musen og ordforslag."),
            self.done_scene,
            big_label(where, 1.15, bold=True),
            note=tr("Du kan altid ændre det, du har valgt her."),
        )

    # -- hvilke sider, og i hvilken rækkefølge -------------------------------------
    def _order(self) -> list[int]:
        if self._models_only:
            return [PAGE_MODELS]
        order = [PAGE_WELCOME, PAGE_USAGE]
        if self.usage != USAGE_DICTATION:
            order += READING_PAGES
        if self._autostart is not None:
            order.append(PAGE_AUTOSTART)
        return [*order, PAGE_MODELS, PAGE_DONE]

    def _update_dots(self) -> None:
        steps = [page for page in self._order() if page != PAGE_WELCOME]
        current = self.pages.currentIndex()
        # Tom i stedet for skjult, så knapperne bliver på deres plads
        if len(steps) > 1 and current in steps:
            self.dots.set_step(steps.index(current), len(steps))
        else:
            self.dots.set_step(0, 0)

    def collect(self) -> Config:
        """Valgene i guiden lagt ind i en kopi af indstillingerne (uden modellerne)."""
        import copy

        cfg = copy.deepcopy(self._cfg)
        if self._models_only:
            return cfg
        cfg.usage = self.usage
        # Kun diktering: beskeder på skærmen, så stemmen ikke skal hentes
        cfg.messages = MESSAGES_SCREEN if cfg.usage == USAGE_DICTATION else MESSAGES_SPEAK
        cfg.speed = self.speed.value() / 100
        cfg.read_on_select = self.read_on_select.isChecked()
        cfg.read_word_on_space = self.read_word.isChecked()
        cfg.read_sentence_on_period = self.read_sentence.isChecked()
        return cfg

    # -- sidste side: sprogmodeller --------------------------------------------------
    def _build_models_page(self) -> QWidget:
        page = QWidget()
        self._models_layout = QVBoxLayout(page)
        self._models_layout.setContentsMargins(0, 0, 0, 0)
        self.models_intro = QLabel()
        self._models_layout.addWidget(self.models_intro)
        self._list_holder = QVBoxLayout()
        self._models_layout.addLayout(self._list_holder, 1)
        self.summary = QLabel()
        self.overall = QProgressBar()
        self.overall.setRange(0, 100)
        self.overall.setVisible(False)
        self._models_layout.addWidget(self.summary)
        self._models_layout.addWidget(self.overall)
        return page

    def _needed_kinds(self, cfg: Config) -> tuple[bool, bool]:
        """(stemme, talegenkendelse): hvad det valgte brug har brug for."""
        speech = cfg.uses_dictation and (cfg.dictation_enabled or not self._models_only)
        return cfg.needs_voice, speech

    def _fill_models(self) -> None:
        """Byg listen ud fra valgene: kun det nødvendige har flueben."""
        cfg = self.collect()
        need_voice, need_speech = self._needed_kinds(cfg)
        kinds = [k for k, need in ((Kind.VOICE, need_voice), (Kind.SPEECH, need_speech)) if need]
        if self.list is not None:
            self.list.setParent(None)
            self.list.deleteLater()
        self.list = _ModelList(choose=True, kinds=kinds, languages=FIRST_RUN_LANGUAGES)
        self.list.setMinimumHeight(160)
        self._list_holder.addWidget(self.list)
        self._installed = set()
        chosen_speech = cfg.dictation_model
        for row in self.list.rows.values():
            assert row.check is not None
            installed = self._store.is_installed(row.model)
            if installed:
                self._installed.add(row.model.id)
            if row.model.kind is Kind.VOICE:
                wanted = installed or row.model.source == cfg.voice or row.model.recommended
            else:  # én talegenkendelse er nok: den valgte eller den anbefalede
                wanted = installed or row.model.id == chosen_speech
            row.check.setChecked(wanted)
            if installed:
                row.check.setEnabled(False)
                row.status.setText(tr("✓ Hentet"))
            row.check.toggled.connect(self._update_summary)
        # Er der kun én stemme og skal den bruges, kan den ikke fravælges
        voices = of_kind(Kind.VOICE, FIRST_RUN_LANGUAGES)
        if need_voice and len(voices) == 1:
            only = self.list.rows[voices[0].id]
            assert only.check is not None
            only.check.setChecked(True)
            only.check.setEnabled(False)
            if not only.status.text():
                only.status.setText(tr("Påkrævet"))
        if self._models_only:
            intro = tr(
                "<h2>Der mangler sprogmodeller</h2>"
                "Det, du har valgt i indstillingerne, kræver sprogmodeller, som ikke er "
                "hentet.<br>De hentes <b>én gang</b> og virker derefter uden internet."
            )
        else:
            intro = tr(
                "<h2>Sprogmodeller</h2>"
                "LæsMed henter kun det, du har valgt. Det hentes <b>én gang</b> og "
                "virker derefter uden internet.<br>Flere kan altid hentes senere under "
                "<i>Indstillinger → Sprogmodeller</i>."
            )
        self.models_intro.setText(intro)
        self.models_intro.setTextFormat(Qt.TextFormat.RichText)
        self._update_summary()

    def chosen(self, only_missing: bool = False) -> list[ModelInfo]:
        if self.list is None:
            return []
        result = []
        for row in self.list.rows.values():
            assert row.check is not None
            if row.check.isChecked() and not (only_missing and row.model.id in self._installed):
                result.append(row.model)
        return result

    def _update_summary(self) -> None:
        cfg = self.collect()
        chosen = self.chosen()
        missing = self.chosen(only_missing=True)
        has_voice = any(m.kind is Kind.VOICE for m in chosen)
        has_speech = any(m.kind is Kind.SPEECH for m in chosen)
        if cfg.needs_voice and not has_voice:
            problem = tr("Vælg mindst én stemme.")
        elif cfg.usage == USAGE_DICTATION and not has_speech:
            problem = tr("Vælg mindst én talegenkendelse.")
        else:
            problem = ""
        self.start_button.setEnabled(not problem and not self._downloader.busy)
        if problem:
            self.summary.setText(problem)
        elif missing:
            self.summary.setText(
                tr("Der skal hentes {size}.").format(
                    size=size_text(sum(m.size_mb for m in missing))
                )
            )
            self.start_button.setText(tr("Hent og start") if self._models_only else tr("Hent"))
        else:
            self.summary.setText(tr("Alt er hentet."))
            self.start_button.setText(tr("Start") if self._models_only else tr("Næste"))

    # -- sider og knapper ---------------------------------------------------------
    def _show_page(self, index: int) -> None:
        if index == PAGE_MODELS:
            self._fill_models()
        self.pages.setCurrentIndex(index)
        order = self._order()
        last = index in (PAGE_MODELS, PAGE_DONE)
        done = index == PAGE_DONE
        # Til sidst er alt gemt: der er ikke noget at gå tilbage til eller afslutte
        self.back_button.setVisible(order.index(index) > 0 and not done)
        self.quit_button.setVisible(not done)
        self.next_button.setVisible(not last)
        self.next_button.setText(tr("Kom i gang") if index == PAGE_WELCOME else tr("Næste"))
        self.start_button.setVisible(last)
        if done:
            self.start_button.setText(tr("Start LæsMed"))
            self.start_button.setEnabled(True)
        (self.start_button if last else self.next_button).setDefault(True)
        self._update_dots()

    def _next(self) -> None:
        order = self._order()
        here = order.index(self.pages.currentIndex())
        self._show_page(order[min(here + 1, len(order) - 1)])

    def _back(self) -> None:
        order = self._order()
        here = order.index(self.pages.currentIndex())
        self._show_page(order[max(here - 1, 0)])

    def _start(self) -> None:
        if self.pages.currentIndex() == PAGE_DONE:
            self.accept()
            return
        if self.pages.currentIndex() != PAGE_MODELS:
            self._show_page(PAGE_MODELS)
        self._queue = self.chosen(only_missing=True)
        if not self._queue:
            self._finish()
            return
        assert self.list is not None
        for row in self.list.rows.values():
            assert row.check is not None
            row.check.setEnabled(False)
        self.start_button.setEnabled(False)
        self.back_button.setEnabled(False)
        self._total_mb = sum(m.size_mb for m in self._queue)
        self._done_mb = 0
        self.overall.setVisible(True)
        self._downloader.start(list(self._queue))

    def _on_progress(self, model_id: str, fraction: float) -> None:
        assert self.list is not None
        model = next(m for m in CATALOG if m.id == model_id)
        row = self.list.rows[model_id]
        row.bar.setVisible(True)
        row.bar.setValue(int(fraction * 100))
        row.status.setText(tr("Henter …"))
        done = self._done_mb + fraction * model.size_mb
        self.overall.setValue(int(100 * done / max(1, self._total_mb)))
        self.summary.setText(tr("Henter {name} …").format(name=model.title))

    def _on_finished(self, model_id: str, error: str) -> None:
        assert self.list is not None
        row = self.list.rows[model_id]
        if error:
            row.status.setText(tr("Fejl"))
            QMessageBox.warning(
                self,
                tr("Kunne ikke hente"),
                tr("{name} kunne ikke hentes.").format(name=row.model.title)
                + f"\n\n{NETWORK_HELP}",
            )
            self.start_button.setEnabled(True)
            self.start_button.setText(tr("Prøv igen"))
            self.back_button.setEnabled(True)
            return
        row.status.setText(tr("✓ Hentet"))
        row.bar.setVisible(False)
        self._installed.add(model_id)
        self._done_mb += row.model.size_mb
        self._queue = [m for m in self._queue if m.id != model_id]
        if not self._queue:
            self._finish()

    def _finish(self) -> None:
        new = self.collect()
        chosen = self.chosen()
        voices = [m for m in chosen if m.kind is Kind.VOICE]
        speech = [m for m in chosen if m.kind is Kind.SPEECH]
        if voices:
            new.voice = voices[0].source
        if speech:
            if new.dictation_model not in {m.id for m in speech}:
                new.dictation_model = speech[0].id
            new.dictation_enabled = True
        elif new.uses_dictation:  # ingen talegenkendelse valgt: diktering slås fra
            new.dictation_enabled = False
        new.welcome_done = True
        save_config(new)
        # LæsMed starter med det samme med valgene
        self._cfg.__dict__.update(new.__dict__)
        if self._autostart is not None and not self._models_only:
            try:
                self._autostart.set_enabled(self.autostart.isChecked())
            except OSError as exc:
                log.warning("Kunne ikke ændre autostart: %s", exc)
        if sys.platform == "win32" and not self._models_only:
            from laesmed.ui import tray_help

            try:
                tray_help.request_help_on_start(new.view == VIEW_TRAY)
            except OSError as exc:
                log.warning("Kunne ikke huske valget om ikonerne: %s", exc)
        if self._models_only:
            self.accept()
        else:  # sidste side: hvor de andre indstillinger er
            self._show_page(PAGE_DONE)

    def _fit_to_screen(self) -> None:
        """Så højt som indholdet, men aldrig højere end skærmen."""
        size = self.sizeHint()
        size.setWidth(max(size.width(), 680))
        size.setHeight(max(size.height(), 520))
        screen = self.screen()
        if screen is not None:
            size.setHeight(min(size.height(), int(screen.availableGeometry().height() * 0.9)))
        self.resize(size)

    def reject(self) -> None:  # noqa: D102
        if self.pages.currentIndex() == PAGE_DONE:  # alt er gemt: luk = start
            self.accept()
            return
        if self._downloader.busy:
            answer = QMessageBox.question(
                self,
                tr("Afslut?"),
                tr("Der hentes stadig. Vil du afslutte? Hentningen fortsætter næste gang."),
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        super().reject()
