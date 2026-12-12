"""Ret teksten: find typiske grammatiske fejl (nutids-r, komma, stort bogstav …).

Alt sker på computeren med LæsMeds egne regler (ingen AI og intet internet). Hvert sprog
har sine egne regler. Indtil videre findes kun dansk (mappen `dansk`). Et nyt sprog får sit
eget modul med en liste over regler og en linje i `_RULES` herunder.

    for c in check("Jeg vil gerne lærer at spille.", "da"):
        print(c.original, "->", c.replacement, c.explanation)

Hver rettelse er enten *sikker* (må rettes automatisk) eller et *forslag* (eleven
afgør det selv). En regel må kun være sikker, hvis den aldrig tager fejl i samlingen
af testsætninger (`tests/ordmotor/grammatik/korpus_<sprog>.tsv`).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass

from laesmed.ordmotor.grammatik.tokens import Token, tokenize


@dataclass(frozen=True)
class Options:
    """Elevens valg.

    `startkomma`: komma før ledsætninger (fx "Jeg tror, at …").
    `skip`: slags fejl, der ikke skal kigges efter (nøglerne fra `categories()`).
    """

    startkomma: bool = False
    skip: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Correction:
    start: int  # tegn i teksten
    end: int
    original: str
    replacement: str
    rule: str  # reglens navn, fx "nutids-r"
    title: str  # kort overskrift til eleven, fx "Nutids-r"
    explanation: str  # én sætning, der kan læses op
    safe: bool  # sikker: må rettes automatisk


@dataclass(frozen=True)
class Text:
    """Teksten, som reglerne ser den."""

    text: str
    tokens: list[Token]
    options: Options

    def correction(
        self,
        start: int,
        end: int,
        replacement: str,
        rule: str,
        title: str,
        explanation: str,
        safe: bool,
    ) -> Correction:
        return Correction(
            start, end, self.text[start:end], replacement, rule, title, explanation, safe
        )


Rule = Callable[[Text], Iterable[Correction]]


def _language(language: str):  # noqa: ANN202 - modulet med sprogets regler
    """Sprogets modul: RULES (reglerne) og CATEGORIES ({slags: (navn, [regler])})."""
    if language == "da":
        from laesmed.ordmotor.grammatik import dansk

        return dansk
    return None


def is_supported(language: str) -> bool:
    """Kan teksten rettes på dette sprog (koden fra laesmed.languages, fx "da")?"""
    return _language(language) is not None


def categories(language: str = "da") -> list[tuple[str, str]]:
    """De slags fejl, eleven kan vælge at kigge efter: [(nøgle, navn til eleven)]."""
    module = _language(language)
    if module is None:
        return []
    return [(key, name) for key, (name, _rules) in module.CATEGORIES.items()]


def skipped(language: str, skip: Iterable[str] = (), chosen: Iterable[str] = ()) -> frozenset[str]:
    """De slags fejl, der ikke kigges efter: dem, eleven har fravalgt (`skip`), og dem,
    der er slået fra som standard, og som eleven ikke har valgt (`chosen`)."""
    module = _language(language)
    off = getattr(module, "OFF_BY_DEFAULT", frozenset()) if module else frozenset()
    return frozenset(skip) | (off - frozenset(chosen))


def off_by_default(language: str = "da") -> frozenset[str]:
    """Slags fejl, der er slået fra, til eleven vælger dem (nye regler)."""
    module = _language(language)
    return getattr(module, "OFF_BY_DEFAULT", frozenset()) if module else frozenset()


def check(text: str, language: str = "da", options: Options | None = None) -> list[Correction]:
    """Rettelserne i teksten, i rækkefølge og uden overlap. Tom på et ukendt sprog."""
    module = _language(language)
    if module is None:
        return []
    options = options or Options()
    skipped = {r for key in options.skip for r in module.CATEGORIES.get(key, ("", ()))[1]}
    doc = Text(text, tokenize(text), options)
    found = sorted(
        (c for rule in module.RULES for c in rule(doc) if c.rule not in skipped),
        key=lambda c: (c.start, c.end),
    )
    result: list[Correction] = []
    for c in found:  # to regler om samme sted: den første vinder
        if result and c.start < result[-1].end:
            continue
        result.append(c)
    return result


def apply(text: str, corrections: Iterable[Correction]) -> str:
    """Teksten med rettelserne (de må ikke overlappe)."""
    for c in sorted(corrections, key=lambda c: c.start, reverse=True):
        text = text[: c.start] + c.replacement + text[c.end :]
    return text
