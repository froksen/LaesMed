"""Danske grammatikregler.

Hver regel er en funktion, der får teksten og giver rettelser. Reglerne retter kun,
hvor sætningen afgør det (fx efter "vil" eller "for at"), for mange ord er både
udsagnsord og navneord ("min lærer", "jeg lærer").

Reglerne ligger i et modul for hver slags fejl, næsten som fluebenene i vinduet.
Ny regel: skriv funktionen dér, tilføj den i RULES og dens navn i CATEGORIES herunder,
og sæt både rigtige og forkerte sætninger i tests/ordmotor/grammatik/korpus_da.tsv.
"""

from __future__ import annotations

from laesmed.i18n import tr
from laesmed.ordmotor.grammatik import Rule
from laesmed.ordmotor.grammatik.dansk.commas import (
    comma_after_interjection,
    comma_after_relative,
    comma_after_subordinate,
    comma_before_men,
    comma_before_question,
    comma_between_main_clauses,
    comma_in_list,
    comma_new_sentence,
    startkomma,
)
from laesmed.ordmotor.grammatik.dansk.mix_ups import ene_ende, hjem_hjemme, ligge_laegge
from laesmed.ordmotor.grammatik.dansk.small_words import (
    at_after_verb,
    de_og_dem,
    indbyrdes_hinanden,
)
from laesmed.ordmotor.grammatik.dansk.typography import (
    capital_after_full_stop,
    repeated_word,
    space_before_mark,
)
from laesmed.ordmotor.grammatik.dansk.verb_forms import (
    missing_present_r,
    nutid_after_og,
    present_after_at,
    present_after_modal,
)
from laesmed.ordmotor.grammatik.dansk.word_order import ikke_stilling, verb_second

RULES: list[Rule] = [
    present_after_modal,
    present_after_at,
    missing_present_r,
    at_after_verb,
    nutid_after_og,
    de_og_dem,
    indbyrdes_hinanden,
    ikke_stilling,
    verb_second,
    comma_before_men,
    comma_after_subordinate,
    comma_before_question,
    comma_between_main_clauses,
    comma_after_interjection,
    comma_in_list,
    comma_new_sentence,
    comma_after_relative,
    startkomma,
    capital_after_full_stop,
    repeated_word,
    space_before_mark,
    ligge_laegge,
    hjem_hjemme,
    ene_ende,
]


# De slags fejl, eleven kan slå til og fra i vinduet: {nøgle: (navn, regler)}
CATEGORIES: dict[str, tuple[str, tuple[str, ...]]] = {
    "nutids-r": (tr("Nutids-r"), ("nutids-r", "manglende-nutids-r", "nutid-efter-og")),
    "småord": (tr("Små ord"), ("at-og", "de-dem", "indbyrdes-hinanden")),
    "ordstilling": (tr("Ordstilling"), ("ikke-stilling", "verb-anden")),
    "komma": (
        tr("Komma"),
        (
            "komma-men",
            "komma-ledsætning",
            "komma-spørgsmål",
            "komma-helsætning",
            "komma-udråb",
            "komma-opremsning",
            "komma-ny-sætning",
            "komma-ledsætning-midt",
            "startkomma",
        ),
    ),
    "stort-bogstav": (tr("Stort bogstav"), ("stort-bogstav",)),
    "dobbelt-ord": (tr("Ord to gange"), ("dobbelt-ord",)),
    "mellemrum": (tr("Mellemrum"), ("mellemrum",)),
    "forvekslinger": (tr("Forvekslinger"), ("ligge-lægge", "hjem-hjemme", "ene-ende")),
}

# Nye slags fejl er slået fra, til eleven vælger dem i vinduet
OFF_BY_DEFAULT = frozenset(["forvekslinger"])
