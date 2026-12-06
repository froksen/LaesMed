"""Mål reglerne mod en samling af sætninger: hvor mange fejl finder de, og hvor ofte
tager de fejl? Bruges af testene og scripts/maal_grammatik.py.

Samlingen er en .tsv-fil: sætning, tabulator, den rettede sætning. En rettelse er
rigtig, hvis den bringer sætningen nærmere den rettede (målt i tegn).
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from laesmed.ordmotor import grammatik


@dataclass
class RuleScore:
    right: int = 0
    wrong: list[str] = field(default_factory=list)  # sætningerne, den tog fejl i


@dataclass
class Score:
    rules: dict[str, RuleScore]
    sentences: int
    with_errors: int
    fixed: int  # sætninger, der blev helt rigtige
    missed: list[str]  # sætninger med fejl, der ikke blev helt rigtige


def read_corpus(path: Path) -> list[tuple[str, str]]:
    pairs = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            source, expected = line.split("\t")
            pairs.append((source, expected))
    return pairs


def _distance(a: str, b: str) -> int:
    previous = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        current = [i]
        for j, cb in enumerate(b, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (ca != cb)))
        previous = current
    return previous[-1]


def measure(
    pairs: list[tuple[str, str]], language: str = "da", options: grammatik.Options | None = None
) -> Score:
    rules: dict[str, RuleScore] = defaultdict(RuleScore)
    fixed = 0
    missed = []
    with_errors = 0
    for source, expected in pairs:
        corrections = grammatik.check(source, language, options)
        before = _distance(source, expected)
        for c in corrections:
            after = _distance(grammatik.apply(source, [c]), expected)
            if after < before:
                rules[c.rule].right += 1
            else:
                rules[c.rule].wrong.append(source)
        if source != expected:
            with_errors += 1
            if (
                grammatik.apply(
                    source, [c for c in corrections if c.rule not in _wrong_in(rules, source)]
                )
                == expected
            ):
                fixed += 1
            else:
                missed.append(source)
    return Score(dict(rules), len(pairs), with_errors, fixed, missed)


def _wrong_in(rules: dict[str, RuleScore], source: str) -> set[str]:
    return {name for name, score in rules.items() if source in score.wrong}
