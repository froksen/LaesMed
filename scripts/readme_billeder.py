"""Skærmbilleder og en kort demo (GIF) til README.

Tegner LæsMeds rigtige vinduer (knaplinjen, velkomstguiden, indstillingerne,
ordforslagene og Ret teksten) uden at vise dem på skærmen og gemmer dem i docs/billeder/.

Brug (fra repoets rod):
  uv run --with pillow python scripts/readme_billeder.py

Skærmbilleder til Microsoft Store (packaging/windows/store/skaermbilleder/). Kør dem
på Windows, så skrifttypen er den samme, som eleven ser (Segoe UI):
  uv run python scripts/readme_billeder.py --store

Pillow skal kun bruges til at samle demoen til en GIF. Billederne bruger brugerens
rigtige indstillinger: de skrives i en midlertidig mappe.
"""

from __future__ import annotations

import sys
import tempfile
from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QApplication, QTabWidget, QWidget

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "billeder"
SCALE = 2  # skarpe skærmbilleder (devicePixelRatio)
STORE_OUT = ROOT / "packaging" / "windows" / "store" / "skaermbilleder"
STORE_SCALE = 2  # demoens 860x480 bliver 1720x960

# Demoen
W, H = 860, 480
DOC = QRect(30, 70, 800, 300)  # "dokumentet" i demoen
TEXT = "Vikingerne sejlede over havet i lange skibe. De handlede med pelse, sølv og rav."
DICTATED = "Om vinteren fortalte de historier."
BLUE, GREEN, PURPLE = QColor("#2f6fdf"), QColor("#2e9d55"), QColor("#7b4ae2")
# Ret teksten: en tekst med fem slags fejl
GRAMMAR_TEXT = (
    "Jeg vil gerne lærer at spille guitar. når jeg kommer hjem øver jeg hver dag men det "
    "er svært . Min lærer siger at jeg er god til det."
)


# -- LæsMeds vinduer --------------------------------------------------------------
class _FakeService:
    def add_listener(self, fn: Callable) -> None:
        pass

    def toggle(self) -> None:
        pass

    read_selection = stop = toggle


class _FakeAutostart:
    def is_enabled(self) -> bool:
        return True

    def set_enabled(self, enabled: bool) -> None:
        pass


class _FakeStore:
    def is_installed(self, model) -> bool:  # noqa: ANN001
        return False

    def download(self, model, progress=None, cancel=None) -> None:  # noqa: ANN001
        pass


def _isolate(tmp: Path) -> None:
    """Ingen af billederne må røre brugerens rigtige indstillinger."""
    from laesmed import config as config_mod
    from laesmed.ui import tray_help

    config_mod.config_dir = lambda: tmp
    tray_help.data_dir = lambda: tmp / "data"


def _hooks():
    from laesmed.config import Config
    from laesmed.ui.settings import SettingsHooks

    return SettingsHooks(
        config=Config(),
        set_speed=lambda v: None,
        say=lambda t: None,
        set_clipboard_fallback=lambda v: None,
        set_icon_visible=lambda n, v: None,
        restart=lambda: None,
        autostart=_FakeAutostart(),
    )


def _grammar_hooks(mode: str | None = None):
    from laesmed.config import COMMA_WITHOUT, Config
    from laesmed.ui.grammar_window import GrammarHooks

    cfg = Config()
    cfg.grammar_comma = COMMA_WITHOUT
    if mode is not None:
        cfg.grammar_mode = mode
    return GrammarHooks(
        config=cfg, save_config=lambda c: None, say=lambda t: None, insert=lambda t: None
    )


def _grammar_window(mode: str):  # noqa: ANN202
    """Ret teksten med en markeret tekst og fejlene understreget."""
    from laesmed.ui.grammar_window import GrammarWindow

    window = GrammarWindow(_grammar_hooks(mode))
    window.open_text(GRAMMAR_TEXT, from_selection=True)
    window.hide()
    window.resize(760, 640)
    return window


def make_tray():
    from laesmed.config import VIEW_TOOLBAR, Config
    from laesmed.services.language import LanguageService
    from laesmed.ui.tray import TrayApp

    service = _FakeService()
    hooks = _hooks()
    # Flaget forrest i knaplinjen (dansk valgt) og den røde pen (Ret teksten)
    languages = LanguageService(hooks.config, _FakeStore(), lambda _cfg: None)
    tray = TrayApp(
        service,
        _FakeService(),
        _FakeService(),
        {},
        hooks,
        Config().hotkeys,
        languages,
        _grammar_hooks(),
    )
    tray.set_view(VIEW_TOOLBAR)
    tray.toolbar.hide()
    tray.toolbar._shrink()
    return tray


def _size(image: QImage) -> QSize:
    """Billedets størrelse i punkter (uden devicePixelRatio)."""
    return image.deviceIndependentSize().toSize()


def grab(widget: QWidget, scale: float = SCALE) -> QImage:
    """Tegn et vindue, uden at det vises på skærmen."""
    widget.ensurePolished()
    if widget.layout() is not None:
        widget.layout().activate()
    size = widget.size()
    image = QImage(int(size.width() * scale), int(size.height() * scale), QImage.Format_ARGB32)
    image.setDevicePixelRatio(scale)
    image.fill(Qt.GlobalColor.transparent)
    widget.render(image)
    return image


def _usage_page_of_guide(dialog_class):  # noqa: ANN001, ANN202
    """Velkomstguiden på siden "Hvad skal LæsMed hjælpe med?" med animationerne midt i."""
    from laesmed.config import Config
    from laesmed.ui.scenes import Scene
    from laesmed.ui.welcome import PAGE_USAGE

    wizard = dialog_class(_FakeStore(), Config(), _FakeAutostart())
    wizard._show_page(PAGE_USAGE)
    for scene in wizard.findChildren(Scene):
        scene.freeze(int(scene.PERIOD * 0.6))
    wizard.resize(wizard.sizeHint().expandedTo(wizard.minimumSizeHint()))
    return wizard


def _settings_on_reading_tab(dialog_class, height: int = 760):  # noqa: ANN001, ANN202
    """Indstillingerne på fanen "Læs op" med animationerne midt i."""
    from laesmed.ui.scenes import Scene

    dialog = dialog_class(_hooks())
    dialog.findChild(QTabWidget).setCurrentIndex(1)  # "Læs op": stemme og tempo
    for scene in dialog.findChildren(Scene):
        scene.freeze(int(scene.PERIOD * 0.6))
    dialog.resize(dialog.width(), height)  # 760: hele fanen uden rullebjælke
    return dialog


def screenshots(tray) -> None:
    from laesmed.ui.settings import SettingsDialog
    from laesmed.ui.suggestions import SuggestionPopup
    from laesmed.ui.welcome import FirstRunDialog

    grab(tray.toolbar).save(str(OUT / "knaplinje.png"))

    wizard = _usage_page_of_guide(FirstRunDialog)
    grab(wizard).save(str(OUT / "velkomst.png"))

    dialog = _settings_on_reading_tab(SettingsDialog)
    grab(dialog).save(str(OUT / "indstillinger.png"))

    popup = SuggestionPopup(lambda: None, lambda: (0, 0))
    popup._show(["skole", "skolen", "skoler", "skov"], 0)
    popup.hide()
    grab(popup).save(str(OUT / "ordforslag.png"))

    from laesmed.config import GRAMMAR_ONE

    grab(_grammar_window(GRAMMAR_ONE)).save(str(OUT / "ret-teksten.png"))


# -- demoen ---------------------------------------------------------------------------
def _font(size: int, bold: bool = False) -> QFont:
    font = QApplication.font()
    font.setPointSizeF(size)
    font.setBold(bold)
    return font


def _pointer(p: QPainter, at: QPoint) -> None:
    """En musepil med spidsen i at."""
    x, y = at.x(), at.y()
    arrow = QPolygonF(
        [
            QPointF(x + dx, y + dy)
            for dx, dy in [(0, 0), (0, 22), (6, 17), (10, 26), (14, 24), (10, 15), (17, 15)]
        ]
    )
    p.setPen(QPen(Qt.GlobalColor.white, 1.5))
    p.setBrush(Qt.GlobalColor.black)
    p.drawPolygon(arrow)


class Demo:
    """Bygger demoens billeder ét ad gangen. Hvert billede vises i et antal millisekunder."""

    def __init__(self, tray, scale: float = 1) -> None:
        self.tray = tray
        self.scale = scale  # 1 til README-demoen, 2 til Microsoft Store
        self.frames: list[tuple[QImage, int]] = []
        self.marks: dict[str, int] = {}  # billeder, der også bruges i Store
        from laesmed.ui.suggestions import SuggestionPopup

        self.popup = SuggestionPopup(lambda: None, lambda: (0, 0))

    # Byggeklodser
    def _canvas(self, caption: str, step: str = "") -> tuple[QImage, QPainter]:
        image = QImage(int(W * self.scale), int(H * self.scale), QImage.Format_RGB32)
        image.setDevicePixelRatio(self.scale)
        image.fill(QColor("#e9edf3"))
        p = QPainter(image)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        p.setPen(QColor("#1d2733"))
        p.setFont(_font(15, bold=True))
        p.drawText(QRect(30, 14, W - 60, 44), Qt.AlignmentFlag.AlignVCenter, caption)
        if step:
            p.setFont(_font(10))
            p.setPen(QColor("#5b6675"))
            p.drawText(
                QRect(30, 14, W - 60, 44),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                step,
            )
        return image, p

    def _document(self, p: QPainter, text: str, selected: str = "", caret: bool = False) -> QPoint:
        """Et tekstdokument. Giver punktet lige efter den sidste tekst (til markøren)."""
        p.setPen(QPen(QColor("#c5ccd6"), 1))
        p.setBrush(Qt.GlobalColor.white)
        p.drawRoundedRect(DOC, 8, 8)
        p.setBrush(QColor("#f4f6f9"))
        p.drawRect(QRect(DOC.x() + 1, DOC.y() + 1, DOC.width() - 2, 28))
        p.setPen(QColor("#5b6675"))
        p.setFont(_font(9))
        p.drawText(
            QRect(DOC.x() + 12, DOC.y(), 400, 30), Qt.AlignmentFlag.AlignVCenter, "Vikinger.docx"
        )

        font = _font(14)
        p.setFont(font)
        metrics = p.fontMetrics()
        left, top, width = DOC.x() + 30, DOC.y() + 55, DOC.width() - 60
        line_h = int(metrics.height() * 1.5)
        x, y = left, top
        sel_start = text.find(selected) if selected else -1
        sel_end = sel_start + len(selected)
        pos = 0
        for word in text.split(" "):
            token = word + " "
            w = metrics.horizontalAdvance(token)
            if x + metrics.horizontalAdvance(word) > left + width:
                x, y = left, y + line_h
            if sel_start <= pos < sel_end:
                last = pos + len(word) >= sel_end
                box_w = metrics.horizontalAdvance(word) if last else w
                p.fillRect(
                    QRect(x, y - metrics.ascent(), box_w, metrics.height()), QColor("#b9d3fb")
                )
            p.setPen(QColor("#1d2733"))
            p.drawText(QPoint(x, y), word)
            x += w
            pos += len(token)
        end = QPoint(x - metrics.horizontalAdvance(" "), y)
        if caret:
            p.setPen(QPen(QColor("#1d2733"), 2))
            p.drawLine(end.x() + 2, y - metrics.ascent(), end.x() + 2, y + metrics.descent())
        return end

    def _toolbar(self, p: QPainter) -> QRect:
        bar = grab(self.tray.toolbar, self.scale)
        size = _size(bar)
        place = QPoint(W - size.width() - 30, H - size.height() - 22)
        p.drawImage(place, bar)
        return QRect(place, size)

    def _button(self, bar: QRect, index: int) -> QPoint:
        """Midten af knap nr. index (0 = læs op) i knaplinjen. Flaget tælles ikke med."""
        buttons = [b for name, b in self.tray.toolbar.buttons.items() if name != "sprog"]
        button = buttons[index]
        return bar.topLeft() + button.geometry().center() + self.tray.toolbar._frame.pos()

    def _bubble(self, p: QPainter, text: str, near: QPoint, color: QColor) -> None:
        p.setFont(_font(11, bold=True))
        w = p.fontMetrics().horizontalAdvance(text) + 28
        box = QRect(near.x() - w // 2, near.y() - 62, w, 34)
        box.moveRight(min(box.right(), W - 12))
        path = QPainterPath()
        path.addRoundedRect(QRectF(box), 10, 10)
        p.fillPath(path, color)
        p.setPen(Qt.GlobalColor.white)
        p.drawText(box, Qt.AlignmentFlag.AlignCenter, text)

    def add(self, image: QImage, p: QPainter, ms: int) -> None:
        p.end()
        self.frames.append((image, ms))

    def mark(self, name: str) -> None:
        """Det sidste billede bruges også som skærmbillede i Microsoft Store."""
        self.marks[name] = len(self.frames) - 1

    # Scenerne
    def title(self) -> None:
        image, p = self._canvas("")
        p.setPen(QColor("#1d2733"))
        p.setFont(_font(30, bold=True))
        p.drawText(QRect(0, 140, W, 60), Qt.AlignmentFlag.AlignCenter, "LæsMed")
        p.setFont(_font(15))
        p.setPen(QColor("#3a4654"))
        p.drawText(
            QRect(0, 205, W, 40),
            Qt.AlignmentFlag.AlignCenter,
            "Gratis læse- og skrivehjælp til danske elever",
        )
        bar = grab(self.tray.toolbar, self.scale)
        p.drawImage(QPoint((W - _size(bar).width()) // 2, 280), bar)
        self.add(image, p, 2200)

    def read_aloud(self) -> None:
        step = "1 / 4  Læs op"
        image, p = self._canvas("Markér tekst, og klik på den blå knap", step)
        self._document(p, TEXT, selected=TEXT)
        bar = self._toolbar(p)
        _pointer(p, self._button(bar, 0))
        self.add(image, p, 2200)

        self.tray._set_speaking(True)
        image, p = self._canvas("LæsMed læser teksten op med en dansk stemme", step)
        self._document(p, TEXT, selected=TEXT)
        bar = self._toolbar(p)
        self._bubble(p, "Læser op …", self._button(bar, 0), BLUE)
        self.add(image, p, 2400)
        self.mark("1-laes-op")
        self.tray._set_speaking(False)

    def dictation(self) -> None:
        from laesmed.services.dictation import DictationState

        step = "2 / 4  Diktering"
        image, p = self._canvas("Klik på den grønne knap, og sig det, du vil skrive", step)
        self._document(p, TEXT, caret=True)
        bar = self._toolbar(p)
        _pointer(p, self._button(bar, 1))
        self.add(image, p, 2000)

        self.tray._set_dictation_state(DictationState.RECORDING)
        image, p = self._canvas("LæsMed lytter …", step)
        self._document(p, TEXT, caret=True)
        bar = self._toolbar(p)
        self._bubble(p, "Jeg lytter …", self._button(bar, 1), GREEN)
        self.add(image, p, 1800)

        self.tray._set_dictation_state(DictationState.IDLE)
        words = DICTATED.split(" ")
        for n in range(1, len(words) + 1):
            image, p = self._canvas("… og skriver det, du sagde, hvor markøren står", step)
            self._document(p, TEXT + " " + " ".join(words[:n]), caret=True)
            self._toolbar(p)
            self.add(image, p, 2000 if n == len(words) else 250)
        self.mark("2-diktering")

    def suggestions(self) -> None:
        step = "3 / 4  Ordforslag"
        base = "Jeg går i "
        typed = "sgole"
        for n in range(1, len(typed) + 1):
            image, p = self._canvas(
                "Skriv, og få forslag, også når ordet staves, som det lyder", step
            )
            end = self._document(p, base + typed[:n], caret=True)
            self._toolbar(p)
            if n >= 3:
                self.popup._show(
                    ["skole", "skolen", "skoler", "skov"][: 2 + n // 2], 0 if n == 5 else -1
                )
                self.popup.hide()
                p.drawImage(QPoint(end.x() - 20, end.y() + 14), grab(self.popup, self.scale))
            self.add(image, p, 1800 if n == len(typed) else 300)
        self.mark("3-ordforslag")

        image, p = self._canvas("Tryk Tab, så står der det rigtige ord", step)
        self._document(p, base + "skole", caret=True)
        self._toolbar(p)
        self.add(image, p, 2200)

    def screen_read(self) -> None:
        step = "4 / 4  Læs fra skærmen"
        poster = QRect(60, 90, 420, 250)

        def scene(caption: str, sel: float, ms: int, bubble: bool = False) -> None:
            image, p = self._canvas(caption, step)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#f3e3c3"))
            p.drawRoundedRect(poster, 6, 6)
            p.setBrush(QColor("#b5552f"))
            p.drawRect(QRect(poster.x(), poster.y(), poster.width(), 48))
            p.setPen(Qt.GlobalColor.white)
            p.setFont(_font(16, bold=True))
            p.drawText(
                QRect(poster.x(), poster.y(), poster.width(), 48),
                Qt.AlignmentFlag.AlignCenter,
                "BILLEDE / SCANNET SIDE",
            )
            p.setPen(QColor("#3b2a1a"))
            p.setFont(_font(15, bold=True))
            p.drawText(
                QRect(poster.x() + 20, poster.y() + 80, poster.width() - 40, 120),
                Qt.TextFlag.TextWordWrap,
                "Skibene kunne sejle\nbåde på havet og op\nad floderne.",
            )
            bar = self._toolbar(p)
            if sel > 0:
                area = QRect(
                    poster.x() + 10, poster.y() + 70, int((poster.width() - 20) * sel), 120
                )
                p.setBrush(QColor(123, 74, 226, 40))
                p.setPen(QPen(PURPLE, 2, Qt.PenStyle.DashLine))
                p.drawRect(area)
                _pointer(p, area.bottomRight())
            else:
                _pointer(p, self._button(bar, 2))
            if bubble:
                self._bubble(p, "Læser op …", self._button(bar, 2), PURPLE)
            self.add(image, p, ms)

        scene("Tekst i et billede eller en scannet PDF? Klik på den lilla knap", 0, 2000)
        for f in (0.3, 0.6, 0.9, 1.0):
            scene("Træk en firkant om teksten", f, 300 if f < 1 else 1200)
        scene("LæsMed finder teksten og læser den op", 1.0, 2200, bubble=True)
        self.mark("4-laes-fra-skaermen")

    def window(self, name: str, caption: str, window: QImage) -> None:
        """Et af LæsMeds vinduer midt på billedet (til Microsoft Store)."""
        image, p = self._canvas(caption)
        room = QRect(30, 70, W - 60, H - 86)
        size = _size(window).scaled(room.size(), Qt.AspectRatioMode.KeepAspectRatio)
        size = size.boundedTo(_size(window))  # aldrig større end vinduet selv
        target = QRect(QPoint(0, 0), size)
        target.moveCenter(room.center())
        p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
        p.drawImage(target, window)
        self.add(image, p, 0)
        self.mark(name)

    def end(self) -> None:
        image, p = self._canvas("")
        p.setPen(QColor("#1d2733"))
        p.setFont(_font(24, bold=True))
        p.drawText(QRect(0, 150, W, 50), Qt.AlignmentFlag.AlignCenter, "LæsMed")
        p.setFont(_font(14))
        p.setPen(QColor("#3a4654"))
        lines = [
            "Gratis og open source",
            "Kører uden internet: intet sendes ud",
            "Til Windows og Fedora Linux (KDE Plasma)",
        ]
        for i, line in enumerate(lines):
            p.drawText(QRect(0, 215 + i * 34, W, 30), Qt.AlignmentFlag.AlignCenter, line)
        self.add(image, p, 3500)


def store_screenshots(tray) -> None:
    """Skærmbilleder til Microsoft Store: 1720x960 (Store kræver mindst 1366x768)."""
    from laesmed.ui.settings import SettingsDialog
    from laesmed.ui.welcome import FirstRunDialog

    demo = Demo(tray, scale=STORE_SCALE)
    demo.read_aloud()
    demo.dictation()
    demo.suggestions()
    demo.screen_read()

    wizard = _usage_page_of_guide(FirstRunDialog)
    demo.window("5-velkomst", "Vælg selv, hvad LæsMed skal hjælpe med", grab(wizard, STORE_SCALE))
    dialog = _settings_on_reading_tab(SettingsDialog, height=520)  # større tekst i billedet
    demo.window(
        "6-indstillinger",
        "Hver indstilling viser, hvad den gør",
        grab(dialog, STORE_SCALE),
    )

    from laesmed.config import GRAMMAR_ALL, GRAMMAR_ONE

    demo.window(
        "7-ret-teksten",
        "Ret teksten: find og forstå fejlene",
        grab(_grammar_window(GRAMMAR_ONE), STORE_SCALE),
    )
    demo.window(
        "8-ret-alle",
        "Ret alle fejl på én gang",
        grab(_grammar_window(GRAMMAR_ALL), STORE_SCALE),
    )

    STORE_OUT.mkdir(parents=True, exist_ok=True)
    for name, index in demo.marks.items():
        demo.frames[index][0].save(str(STORE_OUT / f"{name}.png"))


def save_gif(frames: list[tuple[QImage, int]], path: Path) -> None:
    try:
        from PIL import Image
    except ImportError:
        sys.exit("Pillow mangler. Kør: uv run --with pillow python scripts/readme_billeder.py")
    images = []
    for image, _ms in frames:
        rgb = image.convertToFormat(QImage.Format_RGB888)
        raw = bytes(rgb.constBits())[: rgb.sizeInBytes()]
        pil = Image.frombuffer(
            "RGB", (rgb.width(), rgb.height()), raw, "raw", "RGB", rgb.bytesPerLine(), 1
        )
        images.append(pil.convert("P", palette=Image.Palette.ADAPTIVE, colors=128))
    images[0].save(
        path,
        save_all=True,
        append_images=images[1:],
        duration=[ms for _img, ms in frames],
        loop=0,
        optimize=True,
        disposal=1,
    )


def main() -> int:
    store = "--store" in sys.argv
    app = QApplication.instance() or QApplication(sys.argv)
    OUT.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        _isolate(Path(tmp))
        tray = make_tray()
        if store:
            store_screenshots(tray)
            tray.tray.hide()
            for f in sorted(STORE_OUT.iterdir()):
                print(f"{f.relative_to(ROOT)}  {f.stat().st_size // 1024} kB")
            return 0
        screenshots(tray)
        demo = Demo(tray)
        demo.title()
        demo.read_aloud()
        demo.dictation()
        demo.suggestions()
        demo.screen_read()
        demo.end()
        save_gif(demo.frames, OUT / "demo.gif")
        tray.tray.hide()
    del app
    for f in sorted(OUT.iterdir()):
        print(f"{f.relative_to(ROOT)}  {f.stat().st_size // 1024} kB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
