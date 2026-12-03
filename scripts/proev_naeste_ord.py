"""Afprøv modellen over næste ord på tekst, den ikke er bygget af.

Bruger <mappe>/proeve.txt fra scripts/byg_naeste_ord.py. For en tilfældig stikprøve af
ordpar (forrige, næste) skrives de første 1, 2 og 3 bogstaver af det næste ord, og der
tælles, hvor tit det rigtige ord er første forslag og blandt de fem, med og uden
modellen og med forskellige vægte:

    uv run python scripts/proev_naeste_ord.py <mappe> [antal par]
"""

from __future__ import annotations

import random
import re
import sys
from pathlib import Path

from laesmed.ordmotor import predictor as predictor_module
from laesmed.ordmotor.lexicon import BUNDLED, _read
from laesmed.ordmotor.predictor import Predictor

_SENTENCE = re.compile(r"[.!?\n]+")
_WORD = re.compile(r"[a-zæøåéü]+(?:-[a-zæøåéü]+)?")


def main(argv: list[str]) -> int:
    folder = Path(argv[0])
    count = int(argv[1]) if len(argv) > 1 else 5000
    p = Predictor(_read(BUNDLED)[0])
    pairs = []
    for part in _SENTENCE.split((folder / "proeve.txt").read_text(encoding="utf-8").lower()):
        words = _WORD.findall(part)
        pairs.extend(
            (a, b) for a, b in zip(words, words[1:], strict=False) if p.knows(b) and len(b) >= 3
        )
    random.Random(1).shuffle(pairs)
    pairs = pairs[:count]
    print(f"{len(pairs)} ordpar")
    for weight in (None, 0.5, 1.0, 1.5, 2.0):
        predictor_module.NEXT_WORD_WEIGHT = weight or 0.0
        row = []
        for letters in (1, 2, 3):
            top1 = top5 = 0
            for a, b in pairs:
                got = [
                    s.word.lower() for s in p.suggest(b[:letters], 5, "" if weight is None else a)
                ]
                top1 += got[:1] == [b]
                top5 += b in got
            one, five = 100 * top1 / len(pairs), 100 * top5 / len(pairs)
            row.append(f"{letters} bogst.: {one:4.1f} % / {five:4.1f} %")
        name = "uden model" if weight is None else f"vægt {weight}"
        print(f"{name:11} " + "   ".join(row))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
