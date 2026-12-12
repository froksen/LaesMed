"""Om LæsMed: hvem der har lavet det, og hvilke frie projekter det bygger på.

LæsMed er lille. Det meste af arbejdet ligger i de open source-projekter, der står i
PROJECTS. Æren skal gå til dem, så listen skal holdes opdateret, når der kommer nye til.
"""

from __future__ import annotations

import html
from collections.abc import Callable
from dataclasses import dataclass
from importlib.metadata import PackageNotFoundError, version

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextBrowser,
    QVBoxLayout,
)

from laesmed.config import Config
from laesmed.i18n import tr
from laesmed.ui.colors import hint_color
from laesmed.ui.feedback import MENU_TITLE, feedback_menu

HOMEPAGE = "https://github.com/froksen/LaesMed"
LICENSE_NAME = "GPL-3.0-or-later"
LICENSE_URL = "https://www.gnu.org/licenses/gpl-3.0.html"

# (navn, rolle, GitHub-bruger)
AUTHORS: list[tuple[str, str, str]] = [
    ("Ole Frandsen", tr("hovedforfatter og vedligeholder"), "froksen"),
    ("qvisty", tr("bidragsyder: Windows-udgaven, læs ved markering og læs under musen"), "qvisty"),
]


@dataclass(frozen=True)
class Project:
    name: str
    what: str  # hvad LæsMed bruger det til (kort, i almindeligt dansk)
    license: str
    url: str


# Grupperet efter hvad de gør. Licenserne er dem, projekterne selv oplyser.
PROJECTS: list[tuple[str, list[Project]]] = [
    (
        tr("Oplæsning"),
        [
            Project(
                "Piper",
                tr("læser teksten op med en dansk eller engelsk stemme"),
                "GPL-3.0",
                "https://github.com/OHF-Voice/piper1-gpl",
            ),
            Project(
                "Stemmen da_DK-talesyntese",
                tr("den danske stemme til Piper"),
                "CC0, træningsdata",
                "https://huggingface.co/rhasspy/piper-voices",
            ),
            Project(
                "Stemmen en_GB-alba",
                tr("den britiske stemme til Piper, efter optagelser fra University of Edinburgh"),
                "CC BY 4.0, træningsdata",
                # Licensen kræver, at ophavet nævnes: Alba speech corpus, University of Edinburgh
                "https://datashare.ed.ac.uk/handle/10283/3270",
            ),
            Project(
                "eSpeak NG",
                tr("udtale af ordene til Piper"),
                "GPL-3.0",
                "https://github.com/espeak-ng/espeak-ng",
            ),
            Project(
                "ONNX Runtime",
                tr("kører stemmen på computeren"),
                "MIT",
                "https://onnxruntime.ai",
            ),
        ],
    ),
    (
        tr("Diktering"),
        [
            Project(
                "Whisper",
                tr("talegenkendelse fra OpenAI"),
                "MIT",
                "https://github.com/openai/whisper",
            ),
            Project(
                tr("Danske Whisper-modeller"),
                tr("thorhojhus og CoRal (røst) har gjort Whisper bedre til dansk"),
                "MIT / OpenRAIL",
                "https://huggingface.co/thorhojhus/whisper-small-danish",
            ),
            Project(
                tr("Modellerne gjort klar til faster-whisper"),
                tr("lucasw89, q-henric og pluttodk har omdannet de danske modeller"),
                "MIT / OpenRAIL",
                "https://huggingface.co/lucasw89/whisper-small-danish-ct2-int8",
            ),
            Project(
                "faster-whisper",
                tr("kører Whisper hurtigt på computeren"),
                "MIT",
                "https://github.com/SYSTRAN/faster-whisper",
            ),
            Project(
                "CTranslate2",
                tr("regnemotoren bag faster-whisper"),
                "MIT",
                "https://github.com/OpenNMT/CTranslate2",
            ),
            Project(
                "PyAV og FFmpeg",
                tr("læser lyd"),
                # FFmpeg i PyAV's pakke er bygget som LGPL-3.0+ og har x264 og x265 (GPL-2.0+) med
                "BSD-3-Clause / LGPL-3.0+ / GPL-2.0+",
                "https://github.com/PyAV-Org/PyAV",
            ),
            Project(
                "Hugging Face Hub",
                tr("henter sprogmodellerne"),
                "Apache-2.0",
                "https://github.com/huggingface/huggingface_hub",
            ),
        ],
    ),
    (
        tr("Ordforslag"),
        [
            Project(
                tr("Den danske ordbog fra Stavekontrolden.dk"),
                tr("de rigtige danske ord, og udsagnsordenes former til Ret teksten"),
                "GPL-2.0+ / LGPL-2.1+ / MPL-1.1",
                "https://stavekontrolden.dk",
            ),
            Project(
                tr("Den britiske engelske ordbog fra LibreOffice"),
                tr("de rigtige engelske ord (britisk stavning)"),
                "LGPL",
                "https://github.com/LibreOffice/dictionaries",
            ),
            Project(
                "Hunspell",
                tr("fandt de rigtige ord til ordlisten, fx navne som København"),
                "GPL-2.0+ / LGPL-2.1+ / MPL-1.1",
                "https://hunspell.github.io",
            ),
            Project(
                "wordfreq",
                tr("hvor ofte ordene bruges"),
                "Apache-2.0, data CC-BY-SA-4.0",
                "https://github.com/rspeer/wordfreq",
            ),
            Project(
                "Danish Dynaword",
                tr("danske tekster, der viser, hvilke ord der ofte følger efter hinanden"),
                "CC0",
                "https://huggingface.co/datasets/danish-foundation-models/danish-dynaword",
            ),
            Project(
                "RapidFuzz",
                tr("finder ord, der ligner det skrevne"),
                "MIT",
                "https://github.com/rapidfuzz/RapidFuzz",
            ),
        ],
    ),
    (
        tr("Ret teksten"),
        [
            Project(
                "Wiktionary (via kaikki.org)",
                tr("ordklasser: hvilke ord der er navneord, udsagnsord og tillægsord"),
                "CC-BY-SA-4.0",
                "https://kaikki.org",
            ),
        ],
    ),
    (
        tr("Læs fra skærmen og søgbare PDF'er"),
        [
            Project(
                "Tesseract",
                tr("genkender tekst i billeder"),
                "Apache-2.0",
                "https://github.com/tesseract-ocr/tesseract",
            ),
            Project(
                "PDFium og pypdfium2",
                tr("læser og samler PDF'er"),
                "Apache-2.0 / BSD-3-Clause",
                "https://github.com/pypdfium2-team/pypdfium2",
            ),
        ],
    ),
    (
        tr("Fundamentet"),
        [
            Project(
                "Python",
                tr("programmeringssproget, LæsMed er skrevet i"),
                "PSF-2.0",
                "https://www.python.org",
            ),
            Project(
                "Qt og Qt for Python (PySide6)",
                tr("vinduer, knapper og menuer"),
                "LGPL-3.0",
                "https://www.qt.io/qt-for-python",
            ),
            Project("NumPy", tr("regner med lyd"), "BSD-3-Clause", "https://numpy.org"),
            Project(
                "sounddevice og PortAudio",
                tr("afspiller og optager lyd"),
                "MIT",
                "https://github.com/spatialaudio/python-sounddevice",
            ),
            Project(
                "platformdirs",
                tr("finder mapperne til indstillinger og modeller"),
                "MIT",
                "https://github.com/tox-dev/platformdirs",
            ),
        ],
    ),
    (
        "Linux",
        [
            Project(
                "dbus-fast",
                tr("taler med skrivebordet (genveje, skærmbilleder, IBus)"),
                "MIT",
                "https://github.com/Bluetooth-Devices/dbus-fast",
            ),
            Project(
                "IBus",
                tr("ordforslag, mens du skriver"),
                "LGPL-2.1+",
                "https://github.com/ibus/ibus",
            ),
            Project(
                "AT-SPI",
                tr("finder teksten under musen"),
                "LGPL-2.1+",
                "https://gitlab.gnome.org/GNOME/at-spi2-core",
            ),
            Project(
                "xdg-desktop-portal",
                tr("genveje og skærmbilleder"),
                "LGPL-2.1+",
                "https://github.com/flatpak/xdg-desktop-portal",
            ),
            Project(
                "wl-clipboard",
                tr("markeret tekst og udklipsholderen"),
                "GPL-3.0+",
                "https://github.com/bugaevc/wl-clipboard",
            ),
        ],
    ),
    (
        tr("Windows-pakken"),
        [
            Project(
                "PyInstaller",
                tr("pakker LæsMed, så Python ikke skal installeres"),
                "GPL-2.0 med undtagelse",
                "https://pyinstaller.org",
            ),
            Project(
                "MSYS2",
                tr("Tesseract til Windows"),
                "BSD-3-Clause",
                "https://www.msys2.org",
            ),
        ],
    ),
]


def app_version() -> str:
    try:
        return version("laesmed")
    except PackageNotFoundError:
        return tr("ukendt")


def credits_html() -> str:
    """Hele teksten i dialogen som HTML (links åbnes i browseren)."""
    e = html.escape
    parts = [f"<h3>{tr('Lavet af')}</h3><ul>"]
    for name, role, user in AUTHORS:
        parts.append(
            f'<li><b>{e(name)}</b> (<a href="https://github.com/{e(user)}">@{e(user)}</a>):'
            f" {e(role)}</li>"
        )
    parts.append("</ul>")
    parts.append(
        tr(
            "<h3>Tak til</h3>"
            "<p>LæsMed bygger på disse frie og open source-projekter. Uden dem kunne LæsMed"
            " ikke læse op, forstå tale eller foreslå ord. Æren er deres.</p>"
        )
    )
    for group, projects in PROJECTS:
        parts.append(f"<h4>{e(group)}</h4><ul>")
        for p in projects:
            parts.append(
                f'<li><a href="{e(p.url)}"><b>{e(p.name)}</b></a>: {e(p.what)}'
                f' <span style="color:{hint_color()}">({e(p.license)})</span></li>'
            )
        parts.append("</ul>")
    license_link = f'<a href="{LICENSE_URL}">{LICENSE_NAME}</a>'
    parts.append(
        f"<h3>{tr('Licens')}</h3><p>"
        + tr(
            "LæsMed er fri software under {license}. Du må gerne bruge, dele og ændre det."
        ).format(license=license_link)
        + "</p>"
    )
    return "".join(parts)


class AboutDialog(QDialog):
    def __init__(
        self,
        icon: QIcon | None = None,
        parent=None,  # noqa: ANN001
        get_config: Callable[[], Config | None] = lambda: None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("Om LæsMed"))

        layout = QVBoxLayout(self)
        head = QHBoxLayout()
        if icon is not None:
            picture = QLabel()
            picture.setPixmap(icon.pixmap(64, 64))
            head.addWidget(picture, 0, Qt.AlignmentFlag.AlignTop)
        title = QLabel(
            f"<h2>LæsMed {html.escape(app_version())}</h2>"
            f"{tr('Dansk læse- og skrivehjælp')}<br>"
            f'<a href="{HOMEPAGE}">{HOMEPAGE.removeprefix("https://")}</a>'
        )
        title.setTextFormat(Qt.TextFormat.RichText)
        title.setOpenExternalLinks(True)
        head.addWidget(title, 1)
        layout.addLayout(head)

        # QTextBrowser bryder selv linjerne og kan rulles, også på små skærme
        self.browser = QTextBrowser()
        self.browser.setOpenExternalLinks(True)
        self.browser.setHtml(credits_html())
        layout.addWidget(self.browser, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.button(QDialogButtonBox.StandardButton.Close).setText(tr("Luk"))
        self.feedback = QPushButton(f"{MENU_TITLE} …")
        self.feedback.setMenu(feedback_menu(self, get_config))
        buttons.addButton(self.feedback, QDialogButtonBox.ButtonRole.ActionRole)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.resize(560, 520)
