"""Vælg sprog: flaget i knaplinjen og menupunktet "Sprog".

Menuen viser alle sprog med flag. Det valgte har et flueben. Mangler et sprogs
sprogmodeller, står der "(ikke hentet)", og LæsMed spørger, om de skal hentes, når
man vælger det. Skiftet sker i baggrunden, og en kort besked fortæller, når det er sket.
Selve LæsMed er altid på dansk: sproget er det, der læses op, dikteres og foreslås ord på.
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QAction, QActionGroup, QIcon
from PySide6.QtWidgets import QMenu, QMessageBox, QProgressDialog, QWidget

from laesmed.i18n import tr
from laesmed.languages import Language
from laesmed.models.catalog import Kind, ModelInfo, size_text
from laesmed.services.language import LanguageService
from laesmed.ui.flags import flag_icon
from laesmed.ui.model_manager import NETWORK_HELP, _Downloader

log = logging.getLogger(__name__)


def tooltip(lang: Language) -> str:
    return tr("Sprog: {name} – klik for at skifte").format(name=lang.name)


def download_question(lang: Language, missing: list[ModelInfo]) -> str:
    """Spørgsmålet, før et sprog hentes: hvad der hentes, og hvor meget det fylder."""
    what = tr(" og ").join(
        tr("stemmen") if m.kind is Kind.VOICE else tr("talegenkendelsen") for m in missing
    )
    size = size_text(sum(m.size_mb for m in missing))
    return tr(
        "{name} er ikke hentet endnu.\n\n"
        "LæsMed skal hente {what} ({size}).\n"
        "Det sker én gang, og bagefter virker det uden internet.\n\n"
        "Vil du hente {lower_name} nu?"
    ).format(name=lang.name, what=what, size=size, lower_name=lang.name.lower())


class _Bridge(QObject):
    switched = Signal(object)  # Language: skiftet er færdigt (fra en baggrundstråd)
    failed = Signal(object)  # Language


class LanguageMenu(QObject):
    """Menuen med sprogene og det, der sker, når man vælger et.

    :param show_message: viser en kort besked (i knaplinjen eller ved uret).
    """

    def __init__(
        self,
        languages: LanguageService,
        store,  # noqa: ANN001 - ModelStore: kan hente modeller
        show_message: Callable[[str], None],
        parent_widget: QWidget | None = None,
    ) -> None:
        super().__init__()
        self._languages = languages
        self._store = store
        self._show_message = show_message
        self._parent = parent_widget
        self._busy = False
        self._icons = {lang.code: flag_icon(lang.code) for lang in languages.languages()}
        self._listeners: list[Callable[[Language], None]] = []
        self.menu = QMenu(tr("Sprog"))
        self.menu.setToolTipsVisible(True)
        self._group = QActionGroup(self.menu)
        self._group.setExclusive(True)
        self._actions: dict[str, QAction] = {}
        for lang in languages.languages():
            action = QAction(self._icons[lang.code], lang.name, self.menu)
            action.setCheckable(True)
            action.triggered.connect(lambda _=False, code=lang.code: self.choose(code))
            self._group.addAction(action)
            self.menu.addAction(action)
            self._actions[lang.code] = action
        self.menu.setIcon(self.icon)
        self.menu.aboutToShow.connect(self.refresh)
        self._bridge = _Bridge()
        self._bridge.switched.connect(self._on_switched)
        self._bridge.failed.connect(self._on_failed)
        self._download_dialog: QProgressDialog | None = None
        self.refresh()

    @property
    def icon(self) -> QIcon:
        """Flaget for det valgte sprog."""
        return self._icons[self._languages.current.code]

    @property
    def tooltip(self) -> str:
        return tooltip(self._languages.current)

    def add_listener(self, callback: Callable[[Language], None]) -> None:
        """Kaldes i Qt's hovedtråd, når sproget er skiftet (fx for at skifte flaget)."""
        self._listeners.append(callback)

    def refresh(self) -> None:
        """Flueben ved det valgte sprog, og "(ikke hentet)" ved dem, der mangler noget."""
        current = self._languages.current
        for lang in self._languages.languages():
            action = self._actions[lang.code]
            missing = self._languages.missing(lang)
            action.setText(lang.name + (tr("  (ikke hentet)") if missing else ""))
            action.setChecked(lang.code == current.code)
            action.setEnabled(not self._busy)

    # -- vælg ---------------------------------------------------------------
    def choose(self, code: str) -> None:
        lang = next(lg for lg in self._languages.languages() if lg.code == code)
        if self._busy or lang.code == self._languages.current.code:
            self.refresh()
            return
        missing = self._languages.missing(lang)
        if not missing:
            self._switch(lang)
            return
        answer = QMessageBox.question(
            self._parent,
            tr("Hent {name}?").format(name=lang.name.lower()),
            download_question(lang, missing),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        if answer != QMessageBox.StandardButton.Yes:
            self.refresh()  # fluebenet bliver ved det gamle sprog
            return
        self._download(lang, missing)

    def _download(self, lang: Language, missing: list[ModelInfo]) -> None:
        self._busy = True
        dialog = QProgressDialog(
            tr("Henter {name} …").format(name=lang.name.lower()), "", 0, 100, self._parent
        )
        dialog.setWindowTitle("LæsMed")
        dialog.setCancelButton(None)  # hentningen kan ikke afbrydes halvvejs
        dialog.setMinimumDuration(0)
        dialog.setAutoClose(False)
        dialog.setAutoReset(False)
        dialog.show()
        self._download_dialog = dialog
        total = sum(m.size_mb for m in missing) or 1
        done_mb = {"done": 0}
        downloader = _Downloader(self._store)
        self._downloader = downloader  # behold reference

        def progress(model_id: str, fraction: float) -> None:
            size = next(m.size_mb for m in missing if m.id == model_id)
            dialog.setValue(int(100 * (done_mb["done"] + fraction * size) / total))

        def finished(model_id: str, error: str) -> None:
            if error:
                dialog.close()
                self._busy = False
                self.refresh()
                QMessageBox.warning(
                    self._parent,
                    tr("Kunne ikke hente"),
                    tr("{name} kunne ikke hentes.").format(name=lang.name) + f"\n\n{NETWORK_HELP}",
                )
                return
            done_mb["done"] += next(m.size_mb for m in missing if m.id == model_id)
            if model_id == missing[-1].id:
                dialog.close()
                self._busy = False
                self._switch(lang)

        downloader.progress.connect(progress)
        downloader.finished.connect(finished)
        downloader.start(missing)

    def _switch(self, lang: Language) -> None:
        self._busy = True
        self.refresh()
        self._show_message(tr("Skifter til {name} …").format(name=lang.name.lower()))

        def work() -> None:
            try:
                self._languages.switch(lang.code)
            except Exception:
                log.exception("Kunne ikke skifte sprog")
                self._bridge.failed.emit(lang)
                return
            self._bridge.switched.emit(lang)

        threading.Thread(target=work, daemon=True, name="skift-sprog").start()

    def _on_switched(self, lang: Language) -> None:
        self._busy = False
        self.menu.setIcon(self.icon)
        self.refresh()
        self._show_message(tr("Sproget er nu {name}.").format(name=lang.name.lower()))
        for callback in self._listeners:
            callback(lang)

    def _on_failed(self, lang: Language) -> None:
        self._busy = False
        self.refresh()
        self._show_message(
            tr("Kunne ikke skifte til {name}. Prøv igen.").format(name=lang.name.lower())
        )
