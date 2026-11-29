"""Ordliste med hyppigheder – bygget af færdige, vedligeholdte kilder.

* Hyppigheder: wordfreq (dansk).
* Filter og store bogstaver: den danske Hunspell-ordbog (Stavekontrolden.dk),
  så engelske ord, tal og stavefejl fra internettet ikke bliver foreslået.

Listen bygges, når LæsMed udgives (scripts/byg_ordliste.py), og følger med i
pakken (data/ordliste.json). Så skal Hunspell ikke køre hos eleven, hvor fx
Smart App Control på Windows kan blokere den. Mangler den medfølgende liste, eller
er den fra en anden version af koden, bygges listen som før hos eleven og gemmes.
"""

from __future__ import annotations

import json
import logging
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger(__name__)

LEXICON_VERSION = 1
MAX_WORDS = 100_000
BUNDLED = Path(__file__).with_name("data") / "ordliste.json"
SOURCES = (
    "Hyppigheder fra wordfreq (data CC-BY-SA-4.0), filtreret med den danske ordbog "
    "fra Stavekontrolden.dk (GPL-2.0+ / LGPL-2.1+ / MPL-1.1) og Hunspell."
)
_WORD = re.compile(r"[a-zæøåéü]+(?:-[a-zæøåéü]+)?")


@dataclass(frozen=True)
class Entry:
    word: str  # sådan ordet skal skrives (fx "København")
    zipf: float  # hyppighed, 1 (sjælden) – 7 (meget hyppig)


def hunspell_command() -> list[str] | None:
    """Hunspell med dansk ordbog: fra Windows-installeren eller systemet (None = mangler)."""
    from laesmed import bundled

    exe = bundled.tool("hunspell")
    if exe is not None:  # ordbogen ligger ved siden af programmet
        return [str(exe), "-d", str(exe.parent / "da_DK")]
    if shutil.which("hunspell") is None:
        return None
    return ["hunspell", "-d", "da_DK"]


def _hunspell_accepts(words: list[str]) -> set[str] | None:
    """Ord, som den danske Hunspell-ordbog godkender (None hvis Hunspell mangler)."""
    command = hunspell_command()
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


def build_entries() -> list[Entry]:
    from wordfreq import top_n_list, zipf_frequency

    words = [
        w
        for w in top_n_list("da", MAX_WORDS)
        if _WORD.fullmatch(w) and len(w) > 1 or w in ("i", "å", "ø")
    ]
    # Engelske ord fra sociale medier: meget hyppigere på engelsk end på dansk
    words = [
        w
        for w in words
        if not (
            zipf_frequency(w, "en") > 5.0
            and zipf_frequency(w, "en") - zipf_frequency(w, "da") > 1.0
        )
    ]
    capitalized = [w[:1].upper() + w[1:] for w in words]
    accepted = _hunspell_accepts(words + capitalized)
    if accepted is None:
        log.warning("Hunspell (da_DK) ikke fundet – ordlisten bliver ikke filtreret")

    entries: list[Entry] = []
    for word, cap in zip(words, capitalized, strict=True):
        if accepted is None or word in accepted:
            entries.append(Entry(word, zipf_frequency(word, "da")))
        elif cap in accepted:  # findes kun med stort: navne og stednavne
            entries.append(Entry(cap, zipf_frequency(word, "da")))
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


def write_entries(path: Path, entries: list[Entry], filtered: bool) -> None:
    """Gem listen med ét ord pr. linje, så ændringer kan læses i git."""
    head = json.dumps(
        {"version": LEXICON_VERSION, "hunspell": filtered, "kilder": SOURCES},
        ensure_ascii=False,
        indent=1,
    )
    words = ",\n".join(json.dumps([e.word, round(e.zipf, 2)], ensure_ascii=False) for e in entries)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(f'{head[:-2]},\n "words": [\n{words}\n ]\n}}\n', encoding="utf-8")
    tmp.replace(path)


def load_entries(cache: Path) -> list[Entry]:
    bundled = _read(BUNDLED)
    if bundled is not None and bundled[1]:
        return bundled[0]
    cached = _read(cache)
    # En ordliste uden Hunspell bygges igen, når Hunspell er kommet til
    if cached is not None and (cached[1] or hunspell_command() is None):
        return cached[0]
    log.info("Bygger ordliste …")
    filtered = hunspell_command() is not None
    entries = build_entries()
    write_entries(cache, entries, filtered)
    log.info("Ordliste klar: %d ord", len(entries))
    return entries
