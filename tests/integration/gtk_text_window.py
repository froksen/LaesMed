"""Et lille GTK-vindue med kendt dansk tekst til AT-SPI-testen (kører med systemets Python).

Når vinduet er tegnet, skriver det som JSON, hvor testordene står, til filen i
LAESMED_TEST_POSITIONER: både i vinduets koordinater (Wayland) og på skærmen (X11).
Så afhænger testen ikke af skrifttype, tema og vinduesramme.
"""

import json
import os

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk, Pango  # noqa: E402

PARAGRAPHS = [
    "Hunden løb hjem. Den var træt! Så sov den.",
    "Næste afsnit kommer her.",
    "Og det sidste afsnit.",
]

window = Gtk.Window(title="LæsMed testvindue")
window.move(0, 0)
window.set_default_size(800, 300)
box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
for text in PARAGRAPHS:
    label = Gtk.Label(label=text, xalign=0)
    label.set_selectable(True)
    box.pack_start(label, False, False, 10)
window.add(box)
window.connect("destroy", Gtk.main_quit)

# Ord, testen peger på: (afsnit, ord)
TARGETS = {"var": (0, "var"), "naeste": (1, "Næste")}


def _word_center(label: Gtk.Label, word: str) -> tuple[float, float]:
    text = label.get_text()
    start = len(text[: text.index(word)].encode())
    end = start + len(word.encode())
    layout = label.get_layout()
    first, last = layout.index_to_pos(start), layout.index_to_pos(end - 1)
    # GTK 3: i koordinaterne for labelens GdkWindow, som er hele vinduets
    off_x, off_y = label.get_layout_offsets()
    scale = Pango.SCALE
    x = off_x + (first.x + last.x + last.width) / 2 / scale
    y = off_y + (first.y + first.height / 2) / scale
    return x, y


def _report(*_args) -> bool:
    path = os.environ.get("LAESMED_TEST_POSITIONER")
    if not path:
        return False
    origin = window.get_window().get_origin()
    labels = box.get_children()
    alloc = box.get_allocation()
    points = {name: _word_center(labels[i], word) for name, (i, word) in TARGETS.items()}
    # Tom plads: nederst til højre i vinduets indhold, langt fra teksten
    points["tom"] = box.translate_coordinates(window, alloc.width - 40, alloc.height - 40)
    data = {
        name: {"vindue": [x, y], "skaerm": [origin.x + x, origin.y + y]}
        for name, (x, y) in points.items()
    }
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f)
    os.replace(tmp, path)
    return False


window.connect("map-event", lambda *_: GLib.timeout_add(500, _report))
window.show_all()
Gtk.main()
