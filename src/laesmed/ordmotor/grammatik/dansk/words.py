"""Ordlister, som flere af reglerne bruger."""

from __future__ import annotations

MODALS = frozenset(
    [
        "kan",
        "vil",
        "skal",
        "må",
        "bør",
        "tør",
        "gider",
        "kunne",
        "ville",
        "skulle",
        "måtte",
        "burde",
        "turde",
        "gad",
    ]
)


SUBJECTS = frozenset(["jeg", "du", "han", "hun", "vi", "i", "de", "man", "den", "det", "der"])


# Ord, der kan se ud som nutid, men næsten altid er noget andet her ("du kan, når du vil")
NOT_VERBS = frozenset(["når", "under", "over", "efter", "før"])


# Ord før "at", der gør "at" til navneformens "at" ("for at spise")
AT_PREPOSITIONS = frozenset(
    ["for", "om", "uden", "ved", "efter", "til", "med", "af", "på", "i", "end"]
)


# Udsagnsord, der typisk følges af "at" + navneform ("prøve at lave", "glemme at sige").
# Kun med dem må "og" tydes som en forkert skrevet "at" ("Vi prøver og hjælpe")
AT_VERBS = frozenset(
    [
        "prøver",
        "prøvede",
        "prøv",
        "forsøger",
        "forsøgte",
        "forsøg",
        "glemmer",
        "glemte",
        "glem",
        "husker",
        "huskede",
        "husk",
        "håber",
        "håbede",
        "håb",
        "elsker",
        "elskede",
        "hader",
        "hadede",
        "begynder",
        "begyndte",
        "fortsætter",
        "fortsatte",
        "vælger",
        "valgte",
        "vælg",
        "tør",
        "turde",
        "gider",
    ]
)


# Tidsord, der kan stå først i en sætning ("I morgen skal jeg …"). Med et grundled lige
# efter er verbet ikke det andet led ("I morgen jeg skal …" -> "I morgen skal jeg …")
TIME_ADVERBIALS = frozenset(
    [
        "nu",
        "snart",
        "bagefter",
        "tit",
        "ofte",
        "altid",
        "aldrig",
        "måske",
        "heldigvis",
        "pludselig",
        "sikkert",
        "egentlig",
        "normalt",
        "desværre",
        "tidligere",
        "samtidig",
        "straks",
    ]
)


TIME_OF_DAY = frozenset(
    ["morgen", "dag", "går", "aften", "weekenden", "vinter", "sommer", "natten", "året"]
)


SENTENCE_END = frozenset(".!?")


FINITE_SMALL = frozenset(["er", "har", "var", "havde", "blev", "bliver", "får", "fik"])


RELATIVE = frozenset(["som", "der"])
