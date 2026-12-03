"""Dansk lydnøgle: ord, der lyder ens, får samme nøgle.

Reglerne dækker typiske fejl hos ordblinde og yngre elever:
stumme bogstaver (hvad, hjem, mand, dejlig), b/p-d/t-g/k efter s (sgole),
dobbeltkonsonanter, c/k/s, æ/e, å/o, endelser som -er/-re/-a, j-lyden (jai = jeg,
majet = meget), u som v (sjou = sjov) og sj-lyden (sjorte = skjorte).

Nøglen bruges kun til at *finde* kandidater – rækkefølgen afgøres bagefter af
hyppighed og hvor tæt stavningen er på.
"""

from __future__ import annotations

import re

# Rækkefølgen betyder noget: længere mønstre før kortere.
_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(p), r)
    for p, r in [
        # Fremmedord og særlige bogstaver
        (r"tion", "sjon"),
        (r"sch|sh|ch", "sj"),
        (r"ph", "f"),
        (r"ck", "k"),
        (r"c(?=[eiyæø])", "s"),
        (r"c", "k"),
        (r"q", "k"),
        (r"x", "ks"),
        (r"z", "s"),
        (r"w", "v"),
        (r"é", "e"),
        # sj-lyden: skjorte = sjorte, tjener = sjener, kjole = kole, gjorde = jorde
        (r"^skj", "sj"),
        (r"^tj", "sj"),
        (r"^kj", "k"),
        (r"^gj", "j"),
        # i efter en vokal er en j-lyd: jai = jeg, tøi = tøj, vai = vej
        (r"(?<=[aeouyæøå])i(?=[^aeiouyæøå]|$)", "j"),
        (r"aa", "å"),
        # Stumme bogstaver i starten: hvad, hvor, hjem, hjælpe
        (r"^hv", "v"),
        (r"^hj", "j"),
        # b/p, d/t, g/k efter s udtales ens: sgole = skole, sbille = spille
        (r"sb", "sp"),
        (r"sd", "st"),
        (r"sg", "sk"),
        # Stumt d: mand, hold, bord, fødselsdag, bedstemor, mindst, spændende
        (r"(?<=[lnr])d(?=[^aeiouyæøå]|$)", ""),
        (r"(?<=[lnr])d(?=e)", ""),
        (r"ds", "s"),
        (r"dst", "st"),
        # mig, dig og sig udtales maj, daj og saj
        (r"^([mds])ig$", r"\1aj"),
        # Stumt g: dejlig, pludselig, selvfølgelig, sjov/sjo
        (r"ig(?=e?$|t$|s$)", "i"),
        (r"lgel", "lel"),
        # eg foran e er en j-lyd: meget = majet, lege = leje, egentlig = ejentlig
        (r"(?<=e)g(?=e)", "j"),
        (r"(?<=[aeiouyæøå])g(?=e)", ""),
        # g efter a/o/å i slutningen: dag → da, bog → bo
        (r"(?<=[aoå])g$", ""),
        # r efter vokal før konsonant udtales næsten ikke: lørdag → lødag, tirsdag
        (r"(?<=[aeiouyæøå])r(?=[^aeiouyæøå])", ""),
        # u efter vokal lyder som v: sjou = sjov, haun = havn, tou = tog
        (r"(?<=[aeoyæøå])u(?=[^aeiouyæøå]|$)", "v"),
        # v efter vokal i slutningen: sjov → sjo, selv → sel
        (r"(?<=[aeiouyæøå])v$", ""),
        (r"(?<=l)v(?=f)", ""),
        # Vokaler, der ofte forveksles
        (r"æ", "e"),
        (r"å", "o"),
        (r"ej|aj|eg(?=[^aeiouyæøå]|$)", "aj"),
        # Endelser: sover/sova, lærer/læra, større/størra
        (r"(er|re|ar|or)$", "a"),
        (r"(?<=[^aeiouyæøå])e$", "e"),
        # kk og gg efter vokal lyder ens: ikke = igge, kigge = kikke
        (r"(?<=[aeiouyæøå])(kk|gg)", "g"),
        # Dobbeltkonsonanter → én
        (r"([bdfgjklmnprstv])\1+", r"\1"),
    ]
]
_NON_LETTERS = re.compile(r"[^a-zæøåé]")


def danish_key(word: str) -> str:
    """Lydnøgle for et (helt eller delvist) dansk ord."""
    key = _NON_LETTERS.sub("", word.lower())
    for pattern, replacement in _RULES:
        key = pattern.sub(replacement, key)
    return key
