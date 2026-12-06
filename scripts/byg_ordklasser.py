"""Byg listen over ordklasser (navneord, udsagnsord, tillægsord …) til grammatikrettelsen.

Grammatikreglerne skal vide, at "æbler" er et navneord, og at "røde" er et tillægsord,
fx for at sætte komma i en opremsning ("æbler, pærer og bananer"). Hunspell-ordbogen
kan ikke skelne dem, så ordklasserne tages fra Wiktionary via kaikki.org (CC BY-SA 4.0).
Filen hentes kun, når listen bygges, og der kører ingen model hos brugeren:

    uv run python scripts/byg_ordklasser.py                # henter fra kaikki.org
    uv run python scripts/byg_ordklasser.py da.jsonl       # en hentet fil

Resultatet (src/laesmed/ordmotor/data/ordklasser_da.tsv.gz) har en linje for hver
ordform: ordet, tabulator og ordklasserne som bogstaver (se grammatik/wordclasses.py).
"""

from __future__ import annotations

import gzip
import json
import sys
import tempfile
import urllib.request
from collections import defaultdict
from pathlib import Path

from laesmed.ordmotor.grammatik.wordclasses import CLASSES_FROM_WIKTIONARY, classes_path

URL = "https://kaikki.org/dictionary/Danish/kaikki.org-dictionary-Danish.jsonl"
SKIP_TAGS = {"inflection-template", "table-tags"}
# Almindelige ord, som Wiktionary mangler eller kun har som noget andet ("i" er kun
# bogstavet). Tilføjes til ordklasserne derfra.
EXTRA = {"i": "P", "altså": "D", "flot": "A", "ok": "I", "okay": "I", "fokus": "N"}


def build(source: Path) -> dict[str, set[str]]:
    classes: dict[str, set[str]] = defaultdict(set)
    with source.open(encoding="utf-8") as lines:
        for line in lines:
            entry = json.loads(line)
            letter = CLASSES_FROM_WIKTIONARY.get(entry.get("pos", ""))
            word = entry.get("word", "")
            if not letter or not word or " " in word:
                continue
            forms = {word}
            for form in entry.get("forms", []):
                text = form.get("form", "")
                if text and " " not in text and not SKIP_TAGS & set(form.get("tags", [])):
                    forms.add(text)
            for form in forms:
                if form.islower():  # navne (store bogstaver) genkendes på det store bogstav
                    classes[form].add(letter)
    for word, letters in EXTRA.items():
        classes[word] |= set(letters)
    return classes


def main(args: list[str]) -> int:
    if args:
        source = Path(args[0])
    else:
        source = Path(tempfile.mkdtemp()) / "da.jsonl"
        print(f"Henter {URL} …")
        urllib.request.urlretrieve(URL, source)  # noqa: S310 - fast https-adresse
    classes = build(source)
    checks = {"æbler": "N", "røde": "A", "kom": "V", "og": "C", "på": "P", "i": "P"}
    wrong = [w for w, c in checks.items() if c not in classes.get(w, set())]
    if len(classes) < 50_000 or wrong:
        print(f"Listen ser forkert ud ({len(classes)} ord, mangler {wrong})", file=sys.stderr)
        return 1
    path = classes_path("da")
    lines = [f"{w}\t{''.join(sorted(c))}" for w, c in sorted(classes.items())]
    with gzip.open(path, "wt", encoding="utf-8", compresslevel=9) as out:
        out.write("# ord\tordklasser (Wiktionary via kaikki.org, CC BY-SA 4.0)\n")
        out.write("\n".join(lines) + "\n")
    print(f"{path}: {len(classes)} ord")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
