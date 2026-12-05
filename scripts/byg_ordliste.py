"""Byg ordlisterne til ordforslag, der følger med LæsMed (src/laesmed/ordmotor/data).

Kræver Hunspell med ordbøgerne (Linux: hunspell, hunspell-da og hunspell-en-GB). Bygges
i CI af workflowen "Ordliste", som lægger filerne som artefakt. Byg dem igen og commit
dem, når LEXICON_VERSION, filteret i lexicon.py eller wordfreq ændres:

    uv run python scripts/byg_ordliste.py          # alle sprog
    uv run python scripts/byg_ordliste.py en       # kun engelsk
"""

import sys

from laesmed.ordmotor import lexicon
from laesmed.ordmotor.languages import WORD_LANGUAGES

# Ord, der skal være med (og ikke må være med) for at se, at Hunspell har filtreret
CHECKS = {
    "da": (["København"], ["københavn"]),
    "en": (["London", "colour", "I"], ["london", "color", "i"]),
}


def build(code: str) -> int:
    lang = WORD_LANGUAGES[code]
    if lexicon.hunspell_command(lang.hunspell) is None:
        print(f"Hunspell med ordbogen {lang.hunspell} mangler", file=sys.stderr)
        return 1
    entries = lexicon.build_entries(lang)
    words = {e.word for e in entries}
    must, must_not = CHECKS[code]
    # Hunspell kørte, men gav den svar? Uden svar ville alle ord være med, uden navne
    problems = [f"{w} mangler" for w in must if w not in words]
    problems += [f"{w} er med" for w in must_not if w in words]
    if len(entries) < 20_000:
        problems.append(f"kun {len(entries)} ord")
    if problems:
        print(f"Ordlisten ({code}) ser forkert ud: {', '.join(problems)}", file=sys.stderr)
        return 1
    path = lexicon.bundled_path(lang)
    lexicon.write_entries(path, entries, filtered=True, lang=lang)
    print(f"{path}: {len(entries)} ord")
    return 0


def main(codes: list[str]) -> int:
    return max(build(code) for code in codes or list(WORD_LANGUAGES))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
