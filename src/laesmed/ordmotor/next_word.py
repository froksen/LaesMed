"""Ord, der ofte kommer efter hinanden: efter "jeg" er "har" og "er" gode bud.

Modellen bygges på forhånd af scripts/byg_naeste_ord.py ud fra danske tekster med
licensen CC-0 og følger med i pakken (data/naeste_ord.json.gz). For hvert ord står de
ord, der oftest kommer efter det, med et tal for, hvor meget hyppigere de er efter netop
det ord end ellers (log10). Alt sker på computeren.
"""

from __future__ import annotations

import gzip
import json
import logging
from pathlib import Path

log = logging.getLogger(__name__)

MODEL_VERSION = 1
MAX_SCORE = 2.0  # højst 100 gange hyppigere: ellers fylder sjældne faste udtryk for meget
BUNDLED = Path(__file__).with_name("data") / "naeste_ord.json.gz"
SOURCES = (
    "Danish Dynaword (danish-foundation-models/danish-dynaword), kun kilder med licensen "
    "CC-0: {kilder}"
)

NextWords = dict[str, dict[str, float]]


def write_model(path: Path, model: dict[str, list[tuple[str, float]]], sources: str) -> None:
    data = {
        "version": MODEL_VERSION,
        "kilder": SOURCES.format(kilder=sources),
        "naeste": {a: [[b, s] for b, s in followers] for a, followers in sorted(model.items())},
    }
    raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    path.parent.mkdir(parents=True, exist_ok=True)
    # mtime=0: samme model giver samme fil, så git ikke ser en ændring uden grund
    path.write_bytes(gzip.compress(raw, compresslevel=9, mtime=0))


def load_model(path: Path = BUNDLED) -> NextWords:
    """Ord -> {næste ord: bonus}. Tom, hvis modellen mangler eller er fra en anden version."""
    try:
        data = json.loads(gzip.decompress(path.read_bytes()).decode("utf-8"))
        if data.get("version") != MODEL_VERSION:
            log.warning("Modellen over næste ord har en anden version: bruges ikke")
            return {}
        return {a: {b: float(s) for b, s in followers} for a, followers in data["naeste"].items()}
    except (OSError, ValueError, KeyError, TypeError, EOFError):
        log.warning("Modellen over næste ord kunne ikke læses: bruges ikke")
        return {}
