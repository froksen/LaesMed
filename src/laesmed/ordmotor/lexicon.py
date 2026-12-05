"""Ordliste med hyppigheder – bygget af færdige, vedligeholdte kilder.

* Hyppigheder: wordfreq (dansk eller engelsk).
* Filter og store bogstaver: Hunspell-ordbogen (dansk fra Stavekontrolden.dk,
  britisk engelsk fra LibreOffice), så fremmede ord, tal og stavefejl fra internettet
  ikke bliver foreslået.

Listen bygges, når LæsMed udgives (scripts/byg_ordliste.py), og følger med i
pakken (data/ordliste.json). Så skal Hunspell ikke køre hos eleven, hvor fx
Smart App Control på Windows kan blokere den. Mangler den medfølgende liste, eller
er den fra en anden version af koden, bygges listen som før hos eleven og gemmes.
"""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from laesmed.ordmotor.languages import DANISH, WordLanguage

log = logging.getLogger(__name__)

LEXICON_VERSION = 1
MAX_WORDS = 100_000
BUNDLED = Path(__file__).with_name("data") / "ordliste.json"  # den danske
SOURCES = {
    "da": (
        "Hyppigheder fra wordfreq (data CC-BY-SA-4.0), filtreret med den danske ordbog "
        "fra Stavekontrolden.dk (GPL-2.0+ / LGPL-2.1+ / MPL-1.1) og Hunspell."
    ),
    "en": (
        "Hyppigheder fra wordfreq (data CC-BY-SA-4.0), filtreret med den britiske "
        "engelske ordbog fra LibreOffice (en_GB, LGPL) og Hunspell."
    ),
}


def bundled_path(lang: WordLanguage = DANISH) -> Path:
    """Ordlisten, der følger med LæsMed, for sproget."""
    return BUNDLED.with_name(lang.lexicon_file)


@dataclass(frozen=True)
class Entry:
    word: str  # sådan ordet skal skrives (fx "København")
    zipf: float  # hyppighed, 1 (sjælden) – 7 (meget hyppig)


def hunspell_command(dictionary: str = DANISH.hunspell) -> list[str] | None:
    """Hunspell med ordbogen: fra en ældre Windows-installation eller systemet (None = mangler)."""
    from laesmed import bundled

    exe = bundled.tool("hunspell")
    if exe is not None:  # ordbogen ligger ved siden af programmet
        return [str(exe), "-d", str(exe.parent / dictionary)]
    if shutil.which("hunspell") is None:
        return None
    return ["hunspell", "-d", dictionary]


def _hunspell_accepts(words: list[str], dictionary: str) -> set[str] | None:
    """Ord, som Hunspell-ordbogen godkender (None hvis Hunspell mangler)."""
    command = hunspell_command(dictionary)
    if command is None:
        return None
    try:
        result = subprocess.run(
            [*command, "-G", "-i", "utf-8"],
            input="\n".join(words).encode(),
            capture_output=True,
            timeout=120,
            check=False,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),  # intet konsolvindue
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if result.returncode != 0 or not result.stdout:
        return None
    return set(result.stdout.decode("utf-8").split())


def build_entries(lang: WordLanguage = DANISH) -> list[Entry]:
    from wordfreq import top_n_list, zipf_frequency

    words = [
        w
        for w in top_n_list(lang.wordfreq, MAX_WORDS)
        if lang.word.fullmatch(w) and len(w) > 1 or w in lang.short_words
    ]
    if lang.foreign:  # fx engelske ord fra sociale medier: meget hyppigere på engelsk
        words = [
            w
            for w in words
            if not (
                zipf_frequency(w, lang.foreign) > 5.0
                and zipf_frequency(w, lang.foreign) - zipf_frequency(w, lang.wordfreq) > 1.0
            )
        ]
    capitalized = [w[:1].upper() + w[1:] for w in words]
    accepted = _hunspell_accepts(words + capitalized, lang.hunspell)
    if accepted is None:
        log.warning("Hunspell (%s) ikke fundet – ordlisten bliver ikke filtreret", lang.hunspell)
    elif lang.code == "en":  # "I" skrives altid med stort, men ordbogen kender også "i"
        accepted.discard("i")

    entries: list[Entry] = []
    for word, cap in zip(words, capitalized, strict=True):
        if accepted is None or word in accepted:
            entries.append(Entry(word, zipf_frequency(word, lang.wordfreq)))
        elif cap in accepted:  # findes kun med stort: navne og stednavne
            entries.append(Entry(cap, zipf_frequency(word, lang.wordfreq)))
    return entries


def _read(path: Path) -> tuple[list[Entry], bool] | None:
    """Ordene og om de er filtreret med Hunspell (None = mangler eller forældet)."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        if raw.get("version") != LEXICON_VERSION:
            return None
        return [Entry(w, z) for w, z in raw["words"]], raw.get("hunspell", True)
    except (OSError, ValueError, KeyError, TypeError):
        return None


def write_entries(
    path: Path, entries: list[Entry], filtered: bool, lang: WordLanguage = DANISH
) -> None:
    """Gem listen med ét ord pr. linje, så ændringer kan læses i git."""
    head = json.dumps(
        {"version": LEXICON_VERSION, "hunspell": filtered, "kilder": SOURCES[lang.code]},
        ensure_ascii=False,
        indent=1,
    )
    words = ",\n".join(json.dumps([e.word, round(e.zipf, 2)], ensure_ascii=False) for e in entries)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(f'{head[:-2]},\n "words": [\n{words}\n ]\n}}\n', encoding="utf-8")
    tmp.replace(path)


def load_entries(cache: Path, lang: WordLanguage = DANISH) -> list[Entry]:
    bundled = _read(bundled_path(lang))
    if bundled is not None and bundled[1]:
        return bundled[0]
    cached = _read(cache)
    # En ordliste uden Hunspell bygges igen, når Hunspell er kommet til
    has_hunspell = hunspell_command(lang.hunspell) is not None
    if cached is not None and (cached[1] or not has_hunspell):
        return cached[0]
    log.info("Bygger ordliste (%s) …", lang.code)
    entries = build_entries(lang)
    write_entries(cache, entries, has_hunspell, lang)
    log.info("Ordliste klar: %d ord", len(entries))
    return entries
