"""Filerne til oversættelse af brugerfladen (se src/laesmed/i18n.py).

    uv run python scripts/oversaettelser.py opdater en   # find teksterne, behold oversættelserne
    uv run python scripts/oversaettelser.py byg          # .ts -> .qm, som LæsMed læser

`opdater` uden sprog opdaterer alle de sprog, der findes. Et nyt sprog oprettes ved at
skrive dets kode. Oversæt filen med Qt Linguist: `uv run pyside6-linguist <fil>.ts`.
"""

from __future__ import annotations

import argparse
import ast
import string
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from laesmed.i18n import CONTEXT, SOURCE_LANGUAGE, TRANSLATIONS

PACKAGE = TRANSLATIONS.parent


def find_texts(package: Path = PACKAGE) -> dict[str, list[str]]:
    """Alle teksterne i tr("…"): {tekst: [filerne, den står i]}."""
    texts: dict[str, list[str]] = {}
    for path in sorted(package.rglob("*.py")):
        name = path.relative_to(package).as_posix()
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not (isinstance(node, ast.Call) and getattr(node.func, "id", None) == "tr"):
                continue
            arg = node.args[0] if len(node.args) == 1 else None
            if not (isinstance(arg, ast.Constant) and isinstance(arg.value, str)):
                raise ValueError(f"{name}:{node.lineno}: tr() skal have én fast tekst")
            files = texts.setdefault(arg.value, [])
            if name not in files:
                files.append(name)
    return texts


def read_translations(path: Path) -> dict[str, str]:
    """{dansk tekst: oversættelse} for det, der er oversat i en .ts-fil."""
    if not path.is_file():
        return {}
    messages = ET.parse(path).getroot().iter("message")
    pairs = ((m.findtext("source", ""), m.findtext("translation", "")) for m in messages)
    return {source: done for source, done in pairs if done}


def write_ts(path: Path, language: str, texts: dict[str, list[str]], done: dict[str, str]) -> None:
    root = ET.Element("TS", version="2.1", language=language, sourcelanguage=SOURCE_LANGUAGE)
    context = ET.SubElement(root, "context")
    ET.SubElement(context, "name").text = CONTEXT
    for text, files in texts.items():
        message = ET.SubElement(context, "message")
        for name in files:  # uden linjenumre: ellers ændres filen, hver gang koden gør
            ET.SubElement(message, "location", filename=f"../{name}")
        ET.SubElement(message, "source").text = text
        translation = ET.SubElement(message, "translation")
        if text in done:
            translation.text = done[text]
        else:
            translation.set("type", "unfinished")
    ET.indent(root, "    ")
    xml = ET.tostring(root, encoding="unicode")
    content = f'<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE TS>\n{xml}\n'
    path.parent.mkdir(exist_ok=True)
    path.write_text(content, encoding="utf-8", newline="\n")


def fields(text: str) -> set[str]:
    """Navnene i {}: de skal være de samme i oversættelsen."""
    return {name for _, name, _, _ in string.Formatter().parse(text) if name is not None}


def wrong_fields(done: dict[str, str]) -> list[str]:
    return [source for source, text in done.items() if fields(source) != fields(text)]


def build(path: Path) -> Path:
    """Lav .ts om til .qm."""
    if wrong := wrong_fields(read_translations(path)):
        raise ValueError(f"{path.name}: navnene i {{}} passer ikke: {wrong}")
    target = path.with_suffix(".qm")
    tool = Path(sys.executable).with_name("pyside6-lrelease")
    subprocess.run([str(tool), str(path), "-qm", str(target)], check=True)
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description="Oversættelse af brugerfladen")
    parser.add_argument("handling", choices=["opdater", "byg"])
    parser.add_argument("sprog", nargs="*", help="fx en (tom: alle, der findes)")
    args = parser.parse_args()
    found = sorted(p.stem.removeprefix("laesmed_") for p in TRANSLATIONS.glob("laesmed_*.ts"))
    for language in args.sprog or found:
        path = TRANSLATIONS / f"laesmed_{language}.ts"
        if args.handling == "byg":
            print(build(path))
            continue
        texts, done = find_texts(), read_translations(path)
        write_ts(path, language, texts, done)
        print(f"{path}: {len(texts)} tekster, {len(texts.keys() & done.keys())} oversat")


if __name__ == "__main__":
    main()
