"""Vis, hvor godt grammatikreglerne virker på samlingen af testsætninger.

    uv run python scripts/maal_grammatik.py

For hver regel: hvor mange fejl den rettede rigtigt, og hvor ofte den tog fejl.
"""

import sys
from pathlib import Path

from laesmed.ordmotor.grammatik.measure import measure, read_corpus

CORPUS = (
    Path(__file__).resolve().parent.parent / "tests" / "ordmotor" / "grammatik" / "korpus_da.tsv"
)


def main() -> int:
    score = measure(read_corpus(CORPUS))
    print(f"{score.sentences} sætninger, {score.with_errors} med fejl", end=", ")
    print(f"{score.fixed} blev helt rigtige\n")
    print(f"{'regel':22} {'rigtige':>8} {'forkerte':>9}")
    for name, rule in sorted(score.rules.items()):
        print(f"{name:22} {rule.right:>8} {len(rule.wrong):>9}")
        for sentence in rule.wrong:
            print(f"    tog fejl: {sentence}")
    for sentence in score.missed:
        print(f"ikke helt rettet: {sentence}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
