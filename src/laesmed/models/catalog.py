"""Katalog over de sprogmodeller, LæsMed kan hente.

Alle modeller er færdige og vedligeholdes af andre – LæsMed henter dem bare.
Nye modeller (fx flere stemmer) tilføjes ved at skrive dem ind her.
"""

from __future__ import annotations

import enum
from dataclasses import dataclass

from laesmed.i18n import tr


class Kind(enum.Enum):
    VOICE = "stemme"  # oplæsning (Piper)
    SPEECH = "tale"  # talegenkendelse/diktering (faster-whisper)


@dataclass(frozen=True)
class ModelInfo:
    id: str  # stemmenavn (Piper) eller kaldenavn i indstillingerne (Whisper)
    kind: Kind
    title: str
    description: str
    size_mb: int
    source: str  # Piper-stemmenavn eller Hugging Face-repo/faster-whisper-navn
    recommended: bool = False
    # Sproget (fx "da" eller "en"), eller None for en flersproget talemodel
    language: str | None = "da"


CATALOG: list[ModelInfo] = [
    ModelInfo(
        "da_DK-talesyntese-medium",
        Kind.VOICE,
        tr("Dansk stemme"),
        tr("Læser tekst op med en naturlig dansk stemme."),
        63,
        "da_DK-talesyntese-medium",
        recommended=True,
    ),
    ModelInfo(
        "en_GB-alba-medium",
        Kind.VOICE,
        tr("Engelsk stemme"),
        tr("Læser engelsk tekst op med en britisk stemme."),
        63,
        "en_GB-alba-medium",
        language="en",
    ),
    ModelInfo(
        "dansk-hurtig",
        Kind.SPEECH,
        tr("Dansk – hurtig"),
        tr("Hurtig dansk talegenkendelse. Passer til de fleste computere."),
        249,
        "lucasw89/whisper-small-danish-ct2-int8",
        recommended=True,
    ),
    ModelInfo(
        "dansk-turbo",
        Kind.SPEECH,
        tr("Dansk – præcis"),
        tr("Mere præcis, men langsommere. Kræver en hurtig computer."),
        1621,
        "q-henric/whisper-large-v3-turbo-danish-ct2",
    ),
    ModelInfo(
        "dansk-stor",
        Kind.SPEECH,
        tr("Dansk – CoRal røst"),
        tr("Trænet på mange danske dialekter, men langsom og uden tegnsætning."),
        3092,
        "pluttodk/roest-v3-whisper-1.5b-ct2",
    ),
    ModelInfo(
        "hurtig",
        Kind.SPEECH,
        tr("Flersproget – hurtig"),
        tr("Generel model (også engelsk), svagere på dansk."),
        486,
        "small",
        language=None,
    ),
    ModelInfo(
        "turbo",
        Kind.SPEECH,
        tr("Flersproget – præcis"),
        tr("Generel model (også engelsk), langsommere."),
        1621,
        "large-v3-turbo",
        language=None,
    ),
]

_BY_ID = {m.id: m for m in CATALOG}


def get(model_id: str) -> ModelInfo | None:
    return _BY_ID.get(model_id)


def of_kind(kind: Kind, languages: tuple[str | None, ...] | None = None) -> list[ModelInfo]:
    """Modellerne af en slags. languages: kun disse sprog (None i listen = flersproget)."""
    return [m for m in CATALOG if m.kind is kind and (languages is None or m.language in languages)]


def size_text(size_mb: int) -> str:
    if size_mb >= 1000:
        return f"{size_mb / 1000:.1f} GB".replace(".", ",")
    return f"{size_mb} MB"
