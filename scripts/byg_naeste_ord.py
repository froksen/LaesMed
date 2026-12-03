"""Byg modellen over ord, der ofte kommer efter hinanden (src/laesmed/ordmotor/data).

Ordforslag bruger den til at give en bonus til ord, der passer efter det forrige ord:
efter "jeg" er "har" og "er" gode bud, efter "i" er "går" og "dag" det.

Teksterne er fra Danish Dynaword (https://huggingface.co/datasets/danish-foundation-models/
danish-dynaword). Kun kilder med licensen CC-0 bruges, så der ikke følger krav med til
LæsMed. Hent dem først (ca. 1 GB, kun på udviklerens computer, aldrig hos brugeren):

    curl -L -o <mappe>/<kilde>.parquet \\
      https://huggingface.co/datasets/danish-foundation-models/danish-dynaword/resolve/main/data/<kilde>/data.parquet

Byg så modellen og commit den:

    uv run --with pyarrow python scripts/byg_naeste_ord.py <mappe>

De sidste 2 % af teksterne i hver kilde bruges ikke, men gemmes i <mappe>/proeve.txt, så
modellen kan afprøves på tekst, den ikke har set (scripts/proev_naeste_ord.py).
"""

from __future__ import annotations

import math
import re
import sys
from collections import Counter
from pathlib import Path

from laesmed.ordmotor import next_word
from laesmed.ordmotor.lexicon import BUNDLED, _read

# Kilde -> højst så mange ord (de store kilder ville ellers fylde det hele). Alle CC-0.
SOURCES = {
    "hest": 25_000_000,  # debatforum: hverdagssprog
    "nordjyllandnews": 15_000_000,  # nyheder fra TV2 Nord
    "ft": 10_000_000,  # Folketingets møder (talt sprog)
    "danske-taler": 3_000_000,  # taler
    "spont": 2_000_000,  # optagede samtaler
    "nota": 3_000_000,  # oplæste tekster fra Nota
}
HOLD_OUT = 0.02  # den sidste del af hver kilde gemmes til afprøvning
MIN_PREVIOUS = 50  # ord, der forekommer sjældnere, får ingen liste
MIN_PAIR = 4  # par, der forekommer sjældnere, er for usikre
MIN_SCORE = 0.3  # mindst 2 gange så hyppigt efter det forrige ord som ellers
MAX_NEXT = 30  # højst så mange næste ord pr. ord

_SENTENCE = re.compile(r"[.!?\n]+")
_WORD = re.compile(r"[a-zæøåéü]+(?:-[a-zæøåéü]+)?")


def sentences(text: str):
    for part in _SENTENCE.split(text.lower()):
        words = _WORD.findall(part)
        if len(words) > 1:
            yield words


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    folder = Path(argv[0])
    import pyarrow.parquet as pq

    known = {e.word.lower() for e in _read(BUNDLED)[0]}
    single: Counter[str] = Counter()
    pairs: Counter[tuple[str, str]] = Counter()
    held_out: list[str] = []
    for source, limit in SOURCES.items():
        texts = pq.read_table(folder / f"{source}.parquet", columns=["text"])["text"]
        texts = [t.as_py() or "" for t in texts]
        cut = int(len(texts) * (1 - HOLD_OUT))
        held_out.extend(texts[cut:])
        used = 0
        for text in texts[:cut]:
            for words in sentences(text):
                used += len(words)
                single.update(w for w in words if w in known)
                pairs.update(
                    (a, b)
                    for a, b in zip(words, words[1:], strict=False)
                    if a in known and b in known
                )
            if used >= limit:
                break
        print(f"{source}: {used:,} ord", file=sys.stderr)

    total = sum(single.values())
    model: dict[str, list[tuple[str, float]]] = {}
    by_previous: dict[str, list[tuple[str, int]]] = {}
    for (a, b), n in pairs.items():
        if n >= MIN_PAIR and single[a] >= MIN_PREVIOUS:
            by_previous.setdefault(a, []).append((b, n))
    for a, followers in by_previous.items():
        scored = []
        for b, n in followers:
            # Hvor mange gange hyppigere er b efter a end ellers (log10)
            score = math.log10((n / single[a]) / (single[b] / total))
            if score >= MIN_SCORE:
                scored.append((b, round(min(score, next_word.MAX_SCORE), 2), n))
        scored.sort(key=lambda x: x[2], reverse=True)
        if scored:
            model[a] = [(b, s) for b, s, _ in scored[:MAX_NEXT]]

    next_word.write_model(next_word.BUNDLED, model, ", ".join(SOURCES))
    (folder / "proeve.txt").write_text("\n".join(held_out), encoding="utf-8")
    size = next_word.BUNDLED.stat().st_size / 1e6
    print(f"{next_word.BUNDLED}: {len(model):,} ord, {size:.1f} MB", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
