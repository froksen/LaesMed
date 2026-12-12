"""Indstillingsvindue i faner: brug, læs op, skriv, knapper, start og genveje.

Samme udtryk som velkomstguiden: hver indstilling er en række med en lille animation,
der viser, hvad den gør, en kort tekst og store valg (Ja/Nej eller kort).
"""

from __future__ import annotations

import copy
import logging
import sys
from collections.abc import Callable
from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from laesmed.config import (
    COMMA_UNSET,
    COMMA_WITH,
    COMMA_WITHOUT,
    KEYBOARD_PRIVACY_NOTE,
    MESSAGES_SCREEN,
    MESSAGES_SPEAK,
    USAGE_ALL,
    USAGE_DICTATION,
    USAGE_READ,
    VIEW_TOOLBAR,
    VIEW_TRAY,
    Config,
    save_config,
)
from laesmed.i18n import tr
from laesmed.models.catalog import Kind, of_kind, size_text
from laesmed.models.store import ModelStore
from laesmed.platform.base import Autostart, TypingSetup
from laesmed.ui.cards import (
    Card,
    CardRow,
    Picture,
    SettingRow,
    YesNo,
    big_label,
    style_tabs,
    use_surface,
)
from laesmed.ui.colors import hint_style
from laesmed.ui.reading_window import CLOSE_TEXT_LABEL
from laesmed.ui.scenes import (
    AutostartScene,
    ClipboardScene,
    DictateScene,
    MessageScreenScene,
    MessageSpeakScene,
    PointerScene,
    PredictionScene,
    SelectScene,
    SentenceScene,
    ShortcutScene,
    ShowTextScene,
    SpeedScene,
    ToolbarScene,
    TrayScene,
    WordScene,
)
from laesmed.ui.shortcuts import POINTER_ACTIONS, shortcut_for
from laesmed.ui.typing_setup import OK_COLOR, TypingSetupDialog, all_ok, summary
from laesmed.ui.welcome import USAGE_CHOICES

log = logging.getLogger(__name__)

PREVIEW_TEXT = tr("Hej! Sådan lyder jeg, når jeg læser op for dig.")
KEYS_HELP_LINUX = tr("Tastaturgenveje ændres i Systemindstillinger →\nTastaturgenveje → LæsMed.")
VOICE_COMMANDS_LABEL = tr('Talte kommandoer: "ny linje", "nyt afsnit"\nog "slet det sidste"')
VOICE_COMMANDS_NOTE = tr("Sig kommandoen, når du dikterer.\nDen bliver udført og ikke skrevet.")
READ_BACK_LABEL = tr("Læs teksten op, når den er skrevet")
LIVE_LABEL = tr("Genkend talen undervejs")
LIVE_NOTE = tr(
    "Ved hver pause skrives det, du har\nsagt, mens du taler videre.\nSå kommer teksten hurtigere."
)
SILENCE_LABEL = tr("Stop, når jeg holder op med at tale")
SILENCE_NOTE = tr("Efter 2 sekunders stilhed skrives teksten.\nSå skal du kun klikke én gang.")
READ_BACK_NEEDS_VOICE = tr(
    'Oplæsning kræver stemmen. Vælg "Læs op" under\n"Beskeder fra diktering" på fanen Brug.'
)
KEYS_HELP_WINDOWS = tr("Tastaturgenveje ændres under [genveje]\ni indstillingsfilen (config.toml).")
SMALL = 0.56  # animationerne i rækkerne: mindre end i velkomstguiden
ROW_SPACING = 10
TAB_READ = 1  # fanen Læs op
TAB_DICTATION = 2  # fanen Diktering


def _note(text: str) -> QLabel:
    """Grå hjælpetekst. Brug faste linjeskift (\\n), aldrig setWordWrap."""
    label = QLabel(text)
    label.setStyleSheet(hint_style())
    return label


@dataclass
class SettingsHooks:
    """Det, indstillingsvinduet må ændre i det kørende program."""

    config: Config
    set_speed: Callable[[float], None]
    say: Callable[[str], object]
    set_clipboard_fallback: Callable[[bool], None]
    set_icon_visible: Callable[[str, bool], None]
    restart: Callable[[], None]
    autostart: Autostart | None = None
    models: ModelStore | None = None
    set_read_on_select: Callable[[bool], None] | None = None
    typing_setup: TypingSetup | None = None
    set_view: Callable[[str], None] | None = None  # knaplinje eller ikoner ved uret
    set_close_text_when_done: Callable[[bool], None] | None = None  # fluebenet i vinduet
    set_grammar_enabled: Callable[[bool], None] | None = None  # Ret teksten: knap og menu


def needs_restart(old: Config, new: Config) -> bool:
    """Ændringer, der kun kan træde i kraft ved en genstart."""

    # Læs under musen bruger genveje, som kun kan registreres ved start. Vis teksten
    # kræver, at stemmen indlæses med ordtider, og det sker ved start. Et andet brug
    # (kun læs op, kun diktering) ændrer knapper, genveje og måske hvilke modeller der
    # skal hentes: det sker ved start.
    def started_with(cfg: Config) -> tuple:
        return (
            cfg.usage,
            cfg.needs_voice,
            cfg.dictation_active,
            cfg.dictation_model,
            cfg.typing_help_enabled,
            cfg.read_at_pointer_active,
            cfg.show_text_active,  # stemmen indlæses med ordtider (onnx) ved start
        )

    return started_with(old) != started_with(new)


class SettingsDialog(QDialog):
    def __init__(self, hooks: SettingsHooks) -> None:
        super().__init__()
        self._hooks = hooks
        self._original = copy.deepcopy(hooks.config)
        cfg = hooks.config
        self.setWindowTitle(tr("LæsMed – indstillinger"))
        font = self.font()  # lidt større tekst, så det er let at læse
        font.setPointSizeF(font.pointSizeF() * 1.1)
        self.setFont(font)
        # Seks faner, så der ikke er for meget at se på ad gangen. Hver indstilling er en
        # række med en lille animation, der viser, hvad den gør (cards.py og scenes.py).
        # Hver fane kan rulles: på en lille skærm (fx 1366x768 med 125 % skalering) er
        # der ikke plads til det hele, og så ville Qt klemme tekst sammen eller skjule den
        use_surface(self)  # én baggrund bag faner, rækker og animationer
        self._tabs = QTabWidget()
        style_tabs(self._tabs)
        self._pages: list[tuple[QScrollArea, QWidget]] = []

        self._usage_page(cfg)
        self._read_page(cfg)
        self._dictation_page(cfg)
        self._typing_page(cfg)
        self._toolbar_page(cfg)
        self._start_page(cfg)

        for _, content in self._pages:
            content.layout().addStretch(1)  # rækkerne øverst, ikke spredt ud
        widest = max(content.sizeHint().width() for _, content in self._pages)
        for scroll, _ in self._pages:
            scrollbar = scroll.verticalScrollBar().sizeHint().width()
            scroll.setMinimumWidth(max(760, widest) + scrollbar)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText(tr("Gem"))
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(tr("Annullér"))
        for button in buttons.buttons():
            button.setMinimumSize(110, 36)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        outer = QVBoxLayout(self)
        outer.addWidget(self._tabs, 1)
        outer.addWidget(buttons)
        self._outer = outer
        self._buttons = buttons
        self._fit_to_screen()
        self._speed_changed(self.speed.value())
        for button in self.usage_buttons.values():
            button.toggled.connect(self._update_usage)
        self._update_usage()

    # -- fanerne --------------------------------------------------------------
    def _usage_page(self, cfg: Config) -> None:
        """Fanen Brug."""
        layout = self._add_page(tr("Brug"))
        layout.addWidget(big_label(tr("Hvad skal LæsMed hjælpe med?"), 1.3, bold=True))
        self.usage_buttons: dict[str, Card] = {}
        for usage, title, text, scene_class in USAGE_CHOICES:
            self.usage_buttons[usage] = Card(title, text, top=scene_class())
        usage_row = CardRow(list(self.usage_buttons.values()))
        layout.addWidget(usage_row, 0, Qt.AlignmentFlag.AlignHCenter)
        self.usage_buttons.get(cfg.usage, self.usage_buttons[USAGE_ALL]).setChecked(True)
        layout.addWidget(
            big_label(
                tr(
                    "Det fravalgte bliver gemt og kommer igen, hvis du vælger det igen.\n"
                    "Mangler der en sprogmodel, spørger LæsMed, når den starter igen."
                ),
                0.9,
                gray=True,
            )
        )

    def _read_page(self, cfg: Config) -> None:
        """Fanen Læs op."""
        layout = self._add_page(tr("Læs op"))
        self.speed = QSlider(Qt.Orientation.Horizontal)
        self.speed.setRange(60, 150)  # 0,60 – 1,50
        self.speed.setSingleStep(5)
        self.speed.setPageStep(10)
        self.speed.setValue(round(cfg.speed * 100))
        self.speed.setMinimumWidth(220)
        self.speed.setAccessibleName(tr("Tempo"))
        self.speed_label = QLabel()
        self.speed_scene = SpeedScene(scale=SMALL)
        self.speed.valueChanged.connect(self._speed_changed)
        preview = QPushButton(tr("▶  Prøv stemmen"))
        preview.clicked.connect(lambda: self._hooks.say(PREVIEW_TEXT))
        speed_box = QWidget()
        scol = QVBoxLayout(speed_box)
        scol.setContentsMargins(0, 4, 0, 0)
        row = QHBoxLayout()
        row.addWidget(QLabel(tr("Langsomt")))
        row.addWidget(self.speed, 1)
        row.addWidget(QLabel(tr("Hurtigt")))
        scol.addLayout(row)
        row = QHBoxLayout()
        row.addWidget(self.speed_label)
        row.addStretch()
        row.addWidget(preview)
        scol.addLayout(row)
        layout.addWidget(
            SettingRow(
                tr("Tempo"),
                tr("Hvor hurtigt LæsMed læser op."),
                self.speed_scene,
                extras=(speed_box,),
            )
        )

        self.show_text = YesNo(cfg.show_text_while_reading, tr("vis teksten"), compact=True)
        self.close_text = QCheckBox(CLOSE_TEXT_LABEL)
        self.close_text.setChecked(cfg.close_text_when_done)
        self.close_text.setEnabled(cfg.show_text_while_reading)
        self.show_text.toggled.connect(self.close_text.setEnabled)
        layout.addWidget(
            SettingRow(
                tr("Vis teksten"),
                tr("Teksten står i et vindue,\nog ordet, der læses, lyser gult."),
                ShowTextScene(scale=SMALL),
                self.show_text,
                extras=(self.close_text, _note(tr("LæsMed starter forfra, når det slås til."))),
            )
        )

        self.read_on_select = YesNo(cfg.read_on_select, tr("læs, når der markeres"), compact=True)
        layout.addWidget(
            SettingRow(
                tr("Læs, når du markerer"),
                tr(
                    "Markér tekst med musen,\nså læses den op.\n"
                    "Dobbeltklik: ét ord.\nTrippelklik: hele linjen."
                ),
                SelectScene(scale=SMALL),
                self.read_on_select,
            )
        )

        self.read_at_pointer = YesNo(cfg.read_at_pointer, tr("læs under musen"), compact=True)
        keys = {a: shortcut_for(cfg.hotkeys, a) for a in POINTER_ACTIONS}
        where = (
            tr("Word, Edge og Notesblok")
            if sys.platform == "win32"
            else tr("Firefox og LibreOffice")
        )
        layout.addWidget(
            SettingRow(
                tr("Læs under musen"),
                tr(
                    "Peg på teksten, og tryk:\n{word} ordet, {sentence} sætningen,\n"
                    "{onwards} herfra og videre.\nVirker fx i {where}."
                ).format(
                    word=keys["laes_ord"],
                    sentence=keys["laes_saetning"],
                    onwards=keys["laes_herfra"],
                    where=where,
                ),
                PointerScene(scale=SMALL),
                self.read_at_pointer,
            )
        )

        self.clipboard = YesNo(cfg.use_clipboard_fallback, tr("læs det kopierede"), compact=True)
        layout.addWidget(
            SettingRow(
                tr("Læs det kopierede"),
                tr("Er intet markeret, læses det,\ndu har kopieret (Ctrl+C)."),
                ClipboardScene(scale=SMALL),
                self.clipboard,
            )
        )

    def _dictation_page(self, cfg: Config) -> None:
        """Fanen Diktering."""
        layout = self._add_page(tr("Diktering"))
        self.dictation = YesNo(cfg.dictation_enabled, "diktering", compact=True)
        self.model = QComboBox()
        self._fill_models(cfg.dictation_model)
        self.dictation.toggled.connect(self._update_model_enabled)
        manage = QPushButton(tr("Sprogmodeller …"))
        manage.setToolTip(tr("Hent flere stemmer og talemodeller, eller slet dem"))
        manage.clicked.connect(self._open_model_manager)
        manage.setEnabled(self._hooks.models is not None)
        model_box = QWidget()
        mcol = QVBoxLayout(model_box)
        mcol.setContentsMargins(0, 4, 0, 0)
        mcol.addWidget(QLabel(tr("Talegenkendelse:")))
        mcol.addWidget(self.model)
        mcol.addWidget(manage, 0, Qt.AlignmentFlag.AlignLeft)  # under: vinduet bliver smallere
        self.voice_commands = QCheckBox(VOICE_COMMANDS_LABEL)
        self.voice_commands.setChecked(cfg.voice_commands)
        # Læs op bagefter: så kan man høre, om teksten blev rigtig. Kræver stemmen.
        self.read_back = QCheckBox(READ_BACK_LABEL)
        self.read_back.setChecked(cfg.read_back_dictation)
        self.read_back_note = _note(READ_BACK_NEEDS_VOICE)
        self.live_dictation = QCheckBox(LIVE_LABEL)
        self.live_dictation.setChecked(cfg.live_dictation)
        self.stop_on_silence = QCheckBox(SILENCE_LABEL)
        self.stop_on_silence.setChecked(cfg.stop_on_silence)
        self.dictation_box = SettingRow(
            tr("Diktering"),
            tr("Tal, og LæsMed skriver det, du siger."),
            DictateScene(),
            self.dictation,
            extras=(model_box,),
        )
        layout.addWidget(self.dictation_box)
        # Valgene står i deres eget kort, så der ikke er syv ting i ét kort
        self.dictation_options = SettingRow(
            tr("Mens du dikterer"),
            tr("Slå det til, du har brug for."),
            Picture("laesmed-mic"),
            extras=(
                self.stop_on_silence,
                _note(SILENCE_NOTE),
                self.live_dictation,
                _note(LIVE_NOTE),
                self.read_back,
                self.read_back_note,
                self.voice_commands,
                _note(VOICE_COMMANDS_NOTE),
            ),
        )
        layout.addWidget(self.dictation_options)
        self.messages_screen = Card(
            tr("På skærmen"), top=MessageScreenScene(scale=0.6), compact=True
        )
        self.messages_speak = Card(tr("Læs op"), top=MessageSpeakScene(scale=0.6), compact=True)
        (self.messages_speak if cfg.speaks_messages else self.messages_screen).setChecked(True)
        self.messages_box = SettingRow(
            tr("Beskeder fra diktering"),
            tr('Fx "Jeg hørte ikke noget".\nLæs op kræver stemmen.'),
            control=CardRow([self.messages_screen, self.messages_speak]),
        )
        layout.addWidget(self.messages_box)
        self._update_model_enabled()
        self.voice_commands.setEnabled(self.dictation.isChecked())
        self.dictation.toggled.connect(self.voice_commands.setEnabled)
        self.live_dictation.setEnabled(self.dictation.isChecked())
        self.dictation.toggled.connect(self.live_dictation.setEnabled)
        self.stop_on_silence.setEnabled(self.dictation.isChecked())
        self.dictation.toggled.connect(self.stop_on_silence.setEnabled)
        self.dictation.toggled.connect(self._update_read_back)
        self.messages_speak.toggled.connect(self._update_read_back)

    def _typing_page(self, cfg: Config) -> None:
        """Fanen Skriv (med tastaturet)."""
        layout = self._add_page(tr("Skriv"))
        self.typing_box = QWidget()
        col = QVBoxLayout(self.typing_box)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(ROW_SPACING)
        self.prediction = YesNo(cfg.prediction_enabled, "ordforslag", compact=True)
        col.addWidget(
            SettingRow(
                tr("Ordforslag"),
                tr("Mens du skriver,\nforeslår LæsMed ord.\nKlik på ordet, så er det skrevet."),
                PredictionScene(scale=0.7),
                self.prediction,
            )
        )
        self.read_word = YesNo(cfg.read_word_on_space, tr("læs ordet ved mellemrum"), compact=True)
        col.addWidget(
            SettingRow(
                tr("Læs ordet"),
                tr("Skriv et ord, og tryk på mellemrum.\nSå hører du ordet."),
                WordScene(scale=SMALL),
                self.read_word,
            )
        )
        self.read_sentence = YesNo(
            cfg.read_sentence_on_period, tr("læs sætningen ved punktum"), compact=True
        )
        col.addWidget(
            SettingRow(
                tr("Læs sætningen"),
                tr("Skriv en sætning, og sæt\npunktum, ! eller ?\nSå hører du hele sætningen."),
                SentenceScene(scale=SMALL),
                self.read_sentence,
            )
        )
        col.addWidget(_note(KEYBOARD_PRIVACY_NOTE))
        self._add_typing_status(col)
        layout.addWidget(self.typing_box)

        self.grammar = YesNo(cfg.grammar_enabled, tr("ret teksten"), compact=True)
        self.grammar_comma = QComboBox()
        for value, text in (
            (COMMA_UNSET, tr("Ikke valgt – spørg første gang")),
            (COMMA_WITHOUT, tr("Uden startkomma")),
            (COMMA_WITH, tr("Med startkomma")),
        ):
            self.grammar_comma.addItem(text, value)
        self.grammar_comma.setCurrentIndex(max(0, self.grammar_comma.findData(cfg.grammar_comma)))
        self.grammar_options = QWidget()
        gcol = QVBoxLayout(self.grammar_options)
        gcol.setContentsMargins(0, 4, 0, 0)
        gcol.addWidget(QLabel(tr("Komma:")))
        gcol.addWidget(self.grammar_comma)
        self.grammar_live = QCheckBox(tr("Sig, om der er fejl,\nnår du sætter punktum"))
        self.grammar_live.setChecked(cfg.grammar_live)
        self.grammar_live.setToolTip(
            tr(
                "Mens du skriver i vinduet Ret teksten: hver sætning tjekkes, når den får\n"
                "punktum, og LæsMed siger, om der måske er en fejl i den (men ikke hvilken)."
            )
        )
        gcol.addWidget(self.grammar_live)
        self.grammar_options.setEnabled(cfg.grammar_enabled)
        self.grammar.toggled.connect(self.grammar_options.setEnabled)
        # Selve knappen slås til og fra på fanen Knaplinjen sammen med de andre knapper
        self.grammar_row = SettingRow(
            tr("Ret teksten"),
            tr(
                "Hvilket komma du skriver med, og om LæsMed\n"
                "skal tjekke hver sætning, du skriver.\n"
                "Det andet vælger du i vinduet Ret teksten.\n"
                "Ret teksten slås til og fra på fanen Knaplinjen."
            ),
            Picture("laesmed-ret"),
            extras=(self.grammar_options,),
        )
        layout.addWidget(self.grammar_row)

    def _toolbar_page(self, cfg: Config) -> None:
        """Fanen Knaplinjen."""
        layout = self._add_page(tr("Knaplinjen"))
        self.view_toolbar = Card(tr("Knaplinje"), top=ToolbarScene(scale=0.7), compact=True)
        self.view_tray = Card(tr("Ved uret"), top=TrayScene(scale=0.7), compact=True)
        (self.view_tray if cfg.view == VIEW_TRAY else self.view_toolbar).setChecked(True)
        # Windows 11 gemmer nye ikoner under ^. Kun brugeren kan vælge at vise dem.
        self.tray_help = QPushButton(tr("Vis ikonerne ved uret …"))
        self.tray_help.setToolTip(tr("Sådan bliver ikonerne synlige i stedet for gemt under ^"))
        self.tray_help.clicked.connect(self._open_tray_help)
        self.view_tray.toggled.connect(
            lambda on: self.tray_help.setVisible(on and sys.platform == "win32")
        )
        self.tray_help.setVisible(self.view_tray.isChecked() and sys.platform == "win32")
        layout.addWidget(
            SettingRow(
                tr("Hvor skal knapperne være?"),
                tr(
                    "En lille knaplinje på skærmen,\neller et ikon for hver knap ved uret.\n"
                    "Knaplinjen kan flyttes og foldes ind med ‹."
                ),
                control=CardRow([self.view_toolbar, self.view_tray]),
                extras=(self.tray_help,),
            )
        )
        layout.addWidget(big_label(tr("Vis disse knapper ud over læs op:"), 1.1, bold=True))
        self.icon_mic = YesNo(cfg.show_icons.get("dikter", True), "mikrofonen", compact=True)
        self.icon_screen = YesNo(
            cfg.show_icons.get("skaerm", True), tr("læs fra skærmen"), compact=True
        )
        self.icon_pdf = YesNo(
            cfg.show_icons.get("pdf", True), tr("gør en PDF søgbar"), compact=True
        )
        for title, text, name, control in (
            (tr("Mikrofon"), tr("Knappen til diktering."), "laesmed-mic", self.icon_mic),
            (
                tr("Læs fra skærmen"),
                tr("Læser tekst, der står i et billede\npå skærmen."),
                "laesmed-screen",
                self.icon_screen,
            ),
            (
                tr("Gør en PDF søgbar"),
                tr(
                    "Laver en kopi af en scannet PDF,\nså teksten kan markeres og læses op.\n"
                    "Den gamle PDF bliver ikke ændret.\nFindes også i menuen."
                ),
                "laesmed-pdf",
                self.icon_pdf,
            ),
            (
                tr("Ret teksten"),
                tr(
                    "Finder fejl som nutids-r og komma.\nMarkér tekst, og klik på den røde pen.\n"
                    "Findes også i menuen."
                ),
                "laesmed-ret",
                self.grammar,
            ),
        ):
            layout.addWidget(SettingRow(title, text, Picture(name), control))

    def _start_page(self, cfg: Config) -> None:
        """Fanen Start og genveje."""
        layout = self._add_page(tr("Start og genveje"))
        self.autostart = YesNo(False, tr("start ved login"), compact=True)
        self.autostart_note = QLabel()
        self.autostart_note.setVisible(False)
        if self._hooks.autostart is None:
            self.autostart.setEnabled(False)
        else:
            try:
                self.autostart.setChecked(self._hooks.autostart.is_enabled())
            except OSError as exc:  # fx når Windows ikke kan spørges (forklaringen står i exc)
                log.warning("Kunne ikke læse autostart: %s", exc)
                self.autostart.setEnabled(False)
                self.autostart_note.setText(str(exc))
                self.autostart_note.setVisible(True)
        layout.addWidget(
            SettingRow(
                tr("Start af sig selv"),
                tr("Når du logger ind på computeren,\ner LæsMed klar med det samme."),
                AutostartScene(scale=SMALL),
                self.autostart,
                extras=(self.autostart_note,),
            )
        )
        show_keys = QPushButton(tr("Vis alle genveje …"))
        show_keys.setToolTip(tr("Oversigt over alle genveje og tasterne til ordforslag"))
        show_keys.clicked.connect(self._open_shortcuts)
        layout.addWidget(
            SettingRow(
                tr("Tastaturgenveje"),
                KEYS_HELP_WINDOWS if sys.platform == "win32" else KEYS_HELP_LINUX,
                ShortcutScene(scale=SMALL),
                extras=(show_keys,),
            )
        )

    # -- brug: kun læs op, kun diktering eller alle funktioner -------------------
    @property
    def usage(self) -> str:
        for usage, button in self.usage_buttons.items():
            if button.isChecked():
                return usage
        return USAGE_ALL

    @staticmethod
    def row_of(control: QWidget) -> QWidget:
        """Rækken, et valg står i (det er rækken, der vises eller skjules)."""
        return control.parentWidget()

    def _update_usage(self) -> None:
        """Vis kun det, der hører til det valgte brug."""
        usage = self.usage
        reading = usage != USAGE_DICTATION
        dictating = usage != USAGE_READ
        self._tabs.setTabVisible(TAB_READ, reading)
        self._tabs.setTabVisible(TAB_DICTATION, dictating)
        self.row_of(self.prediction).setVisible(usage == USAGE_ALL)
        self.row_of(self.read_word).setVisible(reading)
        self.row_of(self.read_sentence).setVisible(reading)
        self.typing_box.setVisible(reading or usage == USAGE_ALL)
        self.row_of(self.icon_mic).setVisible(dictating)
        for control in (self.icon_screen, self.icon_pdf):
            self.row_of(control).setVisible(reading)
        if hasattr(self, "_typing_row"):
            self._update_typing_status()
        self._update_read_back()

    def _voice_chosen(self) -> bool:
        """Bliver stemmen hentet med de valg, der står i vinduet nu? (som Config.needs_voice)"""
        return self.usage != USAGE_DICTATION or self.messages_speak.isChecked()

    def _update_read_back(self) -> None:
        """Læs op bagefter tilbydes kun, når diktering er slået til, og stemmen er der."""
        voice = self._voice_chosen()
        self.read_back.setEnabled(self.dictation.isChecked() and voice)
        self.read_back_note.setVisible(not voice)

    def _add_page(self, title: str) -> QVBoxLayout:
        """En ny fane, der kan rulles. Returnerer layoutet, som rækkerne lægges i."""
        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setSpacing(ROW_SPACING)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(content)
        for widget in (scroll, scroll.viewport(), content):
            use_surface(widget)  # ellers er rulleområdet gråt bag rækkerne
        self._tabs.addTab(scroll, title)
        self._pages.append((scroll, content))
        return layout

    # -- ordforslag: er systemet sat op (IBus på Linux)? ---------------------
    def _add_typing_status(self, col: QVBoxLayout) -> None:
        self._typing_boxes = (self.prediction, self.read_word, self.read_sentence)
        setup = self._hooks.typing_setup
        if setup is None:  # fx macOS: findes endnu ikke
            note = QLabel(tr("Ordforslag og læs mens du skriver findes endnu ikke her."))
            note.setStyleSheet(hint_style())
            col.addWidget(note)
            return
        self.typing_status = QLabel()
        help_button = QPushButton(tr("Hjælp til opsætning …"))
        help_button.setToolTip(tr("Vejledning og tjek af, om ordforslag er sat op"))
        help_button.clicked.connect(self._open_typing_setup)
        self._typing_row = QWidget()
        row = QHBoxLayout(self._typing_row)
        row.setContentsMargins(0, 0, 0, 0)
        row.addWidget(self.typing_status, 1)
        row.addWidget(help_button)
        col.addWidget(self._typing_row)
        for box in self._typing_boxes:
            box.toggled.connect(self._update_typing_status)
        self._update_typing_status()

    def _update_typing_status(self) -> None:
        setup = self._hooks.typing_setup
        # Kun det, der hører til det valgte brug (fanen kan være skjult, så ikke isVisible)
        usage = self.usage if hasattr(self, "usage_buttons") else USAGE_ALL
        allowed = {
            self.prediction: usage == USAGE_ALL,
            self.read_word: usage != USAGE_DICTATION,
            self.read_sentence: usage != USAGE_DICTATION,
        }
        wanted = any(box.isChecked() and allowed[box] for box in self._typing_boxes)
        self._typing_row.setVisible(wanted)
        if setup is None or not wanted:
            return
        checks = setup.checks()
        if not all_ok(checks) and all_ok(checks[:-1]) and not self._original.typing_help_enabled:
            # Alt er sat op – LæsMed kobler sig først på (IBus/tastaturet), når der gemmes
            text, color = tr("✔ Klar – virker, når du gemmer"), OK_COLOR
        else:
            text, color = summary(checks)
        self.typing_status.setText(text)
        self.typing_status.setStyleSheet(f"color: {color}")

    def _open_shortcuts(self) -> None:
        from laesmed.ui.shortcuts import ShortcutsDialog

        ShortcutsDialog(self.collect(), self).exec()

    def _open_tray_help(self) -> None:
        from laesmed.platform import open_tray_icon_settings
        from laesmed.ui.tray_help import TrayIconsHelpDialog

        TrayIconsHelpDialog(open_tray_icon_settings, self).exec()

    def _open_typing_setup(self) -> None:
        assert self._hooks.typing_setup is not None
        TypingSetupDialog(self._hooks.typing_setup, self).exec()
        self._update_typing_status()

    def _fill_models(self, selected: str) -> None:
        """Kun hentede talemodeller kan vælges."""
        store = self._hooks.models
        self.model.clear()
        for model in of_kind(Kind.SPEECH):
            if store is None or store.is_installed(model):
                self.model.addItem(f"{model.title} ({size_text(model.size_mb)})", model.id)
        if selected and self.model.findData(selected) < 0 and store is None:
            self.model.addItem(selected, selected)  # selvvalgt model fra filen
        if self.model.count() == 0:
            self.model.addItem(tr("Ingen hentet – klik på Sprogmodeller …"), "")
        self.model.setCurrentIndex(max(0, self.model.findData(selected)))

    def _update_model_enabled(self) -> None:
        self.model.setEnabled(self.dictation.isChecked() and bool(self.model.currentData()))

    def _open_model_manager(self) -> None:
        from laesmed.ui.model_manager import ModelManagerDialog

        assert self._hooks.models is not None
        current = str(self.model.currentData() or "")
        dialog = ModelManagerDialog(self._hooks.models, self._hooks.config)
        dialog.exec()
        self._fill_models(current)
        self._update_model_enabled()

    def _fit_to_screen(self) -> None:
        """Så højt som den højeste fane, men aldrig højere end skærmen."""
        tallest = max(content.sizeHint().height() for _, content in self._pages)
        tab_bar = self._tabs.tabBar().sizeHint().height()
        margins = self._outer.contentsMargins()
        wanted = (
            tallest
            + tab_bar
            + 8  # fanens kant
            + self._outer.spacing()
            + self._buttons.sizeHint().height()
            + margins.top()
            + margins.bottom()
        )
        screen = self.screen()
        if screen is not None:
            wanted = min(wanted, int(screen.availableGeometry().height() * 0.9))
        self.resize(self.minimumSizeHint().width(), wanted)

    def _speed_changed(self, value: int) -> None:
        speed = value / 100
        self.speed_label.setText(f"{speed:.2f}".replace(".", ",") + tr(" × normal"))
        self._hooks.set_speed(speed)  # så "Prøv stemmen" bruger det nye tempo

    def collect(self) -> Config:
        # Fra de indstillinger, der gælder nu, ikke dem fra da vinduet blev åbnet: sproget
        # kan være skiftet med flaget imens, og det skal ikke skrives tilbage til det gamle
        cfg = copy.deepcopy(self._hooks.config)
        cfg.usage = self.usage
        cfg.messages = MESSAGES_SPEAK if self.messages_speak.isChecked() else MESSAGES_SCREEN
        cfg.speed = self.speed.value() / 100
        cfg.use_clipboard_fallback = self.clipboard.isChecked()
        cfg.read_on_select = self.read_on_select.isChecked()
        cfg.read_at_pointer = self.read_at_pointer.isChecked()
        cfg.show_text_while_reading = self.show_text.isChecked()
        cfg.close_text_when_done = self.close_text.isChecked()
        cfg.dictation_enabled = self.dictation.isChecked()
        cfg.dictation_model = str(self.model.currentData() or cfg.dictation_model)
        cfg.voice_commands = self.voice_commands.isChecked()
        cfg.read_back_dictation = self.read_back.isChecked()
        cfg.live_dictation = self.live_dictation.isChecked()
        cfg.stop_on_silence = self.stop_on_silence.isChecked()
        # Ingen talemodel hentet: diktering forbliver valgt, og LæsMed spørger, om
        # modellen skal hentes, når den starter igen (velkomstguidens side med modeller)
        cfg.prediction_enabled = self.prediction.isChecked()
        cfg.read_word_on_space = self.read_word.isChecked()
        cfg.read_sentence_on_period = self.read_sentence.isChecked()
        cfg.show_icons["dikter"] = self.icon_mic.isChecked()
        cfg.show_icons["skaerm"] = self.icon_screen.isChecked()
        cfg.show_icons["pdf"] = self.icon_pdf.isChecked()
        cfg.view = VIEW_TRAY if self.view_tray.isChecked() else VIEW_TOOLBAR
        cfg.grammar_enabled = self.grammar.isChecked()
        cfg.grammar_comma = str(self.grammar_comma.currentData())
        cfg.grammar_live = self.grammar_live.isChecked()
        return cfg

    def accept(self) -> None:  # noqa: D102
        new = self.collect()
        hooks = self._hooks
        save_config(new)
        hooks.set_clipboard_fallback(new.use_clipboard_fallback)
        if hooks.set_read_on_select is not None:
            hooks.set_read_on_select(new.read_on_select_active)
        hooks.config.view = new.view  # set_icon_visible ser på den valgte visning
        if hooks.set_close_text_when_done is not None:
            hooks.set_close_text_when_done(new.close_text_when_done)
        if hooks.set_view is not None and new.view != self._original.view:
            hooks.set_view(new.view)
        for name in ("dikter", "skaerm", "pdf"):
            hooks.set_icon_visible(name, new.show_icons[name])
        if hooks.autostart is not None and self.autostart.isEnabled():
            try:
                hooks.autostart.set_enabled(self.autostart.isChecked())
            except OSError as exc:
                log.warning("Kunne ikke ændre autostart: %s", exc)
                QMessageBox.warning(self, tr("Start ved login"), str(exc))
        restart = needs_restart(self._original, new)
        hooks.config.__dict__.update(copy.deepcopy(new).__dict__)
        if hooks.set_grammar_enabled is not None:
            hooks.set_grammar_enabled(new.grammar_enabled)
        super().accept()
        if restart:
            log.info("Genstarter med de nye indstillinger")
            hooks.restart()

    def reject(self) -> None:  # noqa: D102
        self._hooks.set_speed(self._original.speed)  # fortryd forhåndsvisning
        super().reject()
