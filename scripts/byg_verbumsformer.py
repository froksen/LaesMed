"""Byg listen over udsagnsord i nutid og navneform til grammatikrettelsen.

Grammatikreglerne skal vide, at "lærer" er nutid af "lære", og at "spise" er navneform
med nutid "spiser". Det tages fra Hunspell-ordbogens ordanalyse (hunspell -m) for ordene
i ordlisten. Kræver Hunspell med dansk ordbog (Linux: hunspell hunspell-da). Byg listen
igen og commit den, når ordlisten ændres:

    uv run python scripts/byg_verbumsformer.py

Filen (src/laesmed/ordmotor/data/verbumsformer_<sprog>.tsv) har en linje for hver form:
"nutid" eller "datid", formen, navneformen og "1", hvis formen også er et andet ord
(fx "lærer", der også er et navneord). Kolonnerne er adskilt af tabulator.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from collections import defaultdict

from laesmed.ordmotor import lexicon
from laesmed.ordmotor.grammatik.verbs import verbs_path
from laesmed.ordmotor.languages import DANISH

# Uregelmæssige og meget hyppige udsagnsord, som ordbogens analyse ikke kalder nutid
IRREGULAR = {"er": "være", "har": "have", "gør": "gøre", "ser": "se", "tør": "turde"}
# Hjælpe- og mådesudsagnsord: de står selv foran navneformen og rettes aldrig
NEVER = {"kan", "vil", "skal", "må", "bør", "gider", "var", "får"}


def analyse(words: list[str]) -> dict[str, list[tuple[str, str]]]:
    """Ordet -> [(stamme, mærke)] fra hunspell -m."""
    command = lexicon.hunspell_command(DANISH.hunspell)
    if command is None:
        raise SystemExit("Hunspell med dansk ordbog mangler")
    out = subprocess.run(
        [*command, "-m", "-i", "utf-8"],
        input="\n".join(words).encode(),
        capture_output=True,
        check=True,
        timeout=600,
    ).stdout.decode("utf-8")
    result: dict[str, list[tuple[str, str]]] = defaultdict(list)
    for line in out.splitlines():
        m = re.match(r"^(\S+)\s+st:(\S+)\s*(\+\S+)?", line)
        if m:
            result[m.group(1)].append((m.group(2), m.group(3) or ""))
    return result


# Uregelmæssig datid, som ordbogen ikke mærker
IRREGULAR_PAST = {"var": "være", "havde": "have", "kunne": "kunne", "ville": "ville"}


def build() -> list[tuple[str, str, str, bool]]:
    """[(nutid/datid, form, navneform, også andet ord)]"""
    data = json.loads(lexicon.bundled_path(DANISH).read_text(encoding="utf-8"))
    words = sorted({w[0] for w in data["words"] if w[0].islower()})
    readings = analyse(words)
    present: dict[str, tuple[str, bool]] = {}
    past: dict[str, tuple[str, bool]] = {}
    for word, found in readings.items():
        other = any(stem == word for stem, _ in found)  # fx "lærer" (navneord)
        stems = {stem for stem, tag in found if tag == "+NUTID"}
        if word.endswith("r"):
            # Uregelmæssige: "kommer st:komme", "går st:gå" (stammen + r, uden mærke)
            stems |= {
                stem for stem, tag in found if not tag and stem != word and stem + "r" == word
            }
        if stems and word not in NEVER:
            present[word] = (sorted(stems)[0], other)
    for word, infinitive in IRREGULAR.items():
        present[word] = (infinitive, False)
    infinitives = {inf for inf, _ in present.values()}
    for word, found in readings.items():
        other = any(stem == word for stem, _ in found)
        stems = {stem for stem, tag in found if tag == "+DATID"}
        # Uregelmæssige: "kom st:komme", "sagde st:sige"
        stems |= {
            s
            for s, tag in found
            if not tag
            and s != word
            and s in infinitives
            and not word.endswith("r")
            and not word.endswith("et")  # "løbet", "kommet": kort tillægsform, ikke datid
        }
        if stems and word not in present:
            past[word] = (sorted(stems)[0], other)
    for word, infinitive in IRREGULAR_PAST.items():
        past[word] = (infinitive, False)
    rows = [("nutid", w, inf, o) for w, (inf, o) in sorted(present.items())]
    rows += [("datid", w, inf, o) for w, (inf, o) in sorted(past.items())]
    return rows


def main() -> int:
    rows = build()
    forms = {(kind, w): inf for kind, w, inf, _ in rows}
    if len(rows) < 2000 or forms.get(("nutid", "lærer")) != "lære" or ("datid", "kom") not in forms:
        print(f"Listen ser forkert ud ({len(rows)} former)", file=sys.stderr)
        return 1
    path = verbs_path(DANISH.code)
    lines = [f"{kind}\t{w}\t{inf}\t{int(other)}" for kind, w, inf, other in rows]
    header = "# nutid/datid\tform\tnavneform\togså andet ord\n"
    path.write_text(header + "\n".join(lines) + "\n", encoding="utf-8")
    print(f"{path}: {len(rows)} former")
    return 0


if __name__ == "__main__":
    sys.exit(main())
