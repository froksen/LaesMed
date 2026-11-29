"""Byg ordlisten til ordforslag, der følger med LæsMed (src/laesmed/ordmotor/data).

Kræver Hunspell med dansk ordbog (Linux: hunspell og hunspell-da). Bygges i CI af
workflowen "Ordliste", som lægger filen som artefakt. Byg den igen og commit den,
når LEXICON_VERSION, filteret i lexicon.py eller wordfreq ændres:

    uv run python scripts/byg_ordliste.py
"""

import sys

from laesmed.ordmotor import lexicon


def main() -> int:
    if lexicon.hunspell_command() is None:
        print("Hunspell med dansk ordbog mangler: listen bliver ikke filtreret", file=sys.stderr)
        return 1
    entries = lexicon.build_entries()
    words = {e.word for e in entries}
    # Hunspell kørte, men gav den svar? Uden svar ville alle ord være med, uden navne
    problems = [
        text
        for text, bad in [
            ("København mangler", "København" not in words),
            ("københavn med lille", "københavn" in words),
            (f"kun {len(entries)} ord", len(entries) < 20_000),
        ]
        if bad
    ]
    if problems:
        print(f"Ordlisten ser forkert ud: {', '.join(problems)}", file=sys.stderr)
        return 1
    lexicon.write_entries(lexicon.BUNDLED, entries, filtered=True)
    print(f"{lexicon.BUNDLED}: {len(entries)} ord")
    return 0


if __name__ == "__main__":
    sys.exit(main())
