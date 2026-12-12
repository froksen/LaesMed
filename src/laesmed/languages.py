"""De sprog, LæsMed kan læse op, diktere og give ordforslag på.

Brugerfladen er altid på dansk. Sproget her er det, teksten er skrevet på: det
bestemmer stemmen, talegenkendelsen, tekstgenkendelsen (Tesseract) og ordforslagene.

Et nyt sprog tilføjes ved at skrive det ind her, lægge stemmen i modelkataloget
(models/catalog.py), tegne flaget (ui/flags.py) og lave ordforslagene
(ordmotor/languages.py). Talte kommandoer står i services/voice_commands.py.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from laesmed.i18n import tr
from laesmed.models.catalog import Kind, ModelInfo, get, of_kind

if TYPE_CHECKING:
    from laesmed.config import Config


@dataclass(frozen=True)
class Language:
    code: str  # ISO 639-1, fx "da". Gemmes i indstillingerne og bruges af Whisper
    name: str  # navnet på dansk, som det vises i menuen
    voice: str  # stemmen i modelkataloget
    speech_model: str  # talegenkendelsen, hvis den valgte ikke kan sproget
    # Sprog til Tesseract. Dansk først, så æ, ø og å stadig læses rigtigt i blandet tekst
    ocr: str


DANISH = Language("da", tr("Dansk"), "da_DK-talesyntese-medium", "dansk-hurtig", "dan")
ENGLISH = Language("en", tr("Engelsk"), "en_GB-alba-medium", "hurtig", "dan+eng")

LANGUAGES: dict[str, Language] = {lang.code: lang for lang in (DANISH, ENGLISH)}
DEFAULT = DANISH.code


def get_language(code: str) -> Language:
    """Sproget med koden. Ukendte koder giver dansk."""
    return LANGUAGES.get(code, DANISH)


def voice_for(lang: Language, chosen_voice: str) -> str:
    """Stemmen til sproget. På dansk den, der er valgt i indstillingerne."""
    return chosen_voice if lang is DANISH else lang.voice


def speech_model_for(lang: Language, chosen_model: str) -> str:
    """Talegenkendelsen til sproget.

    På dansk den valgte. På andre sprog den valgte, hvis den er flersproget (så skal der
    ikke hentes en ny), ellers sprogets egen.
    """
    if lang is DANISH:
        return chosen_model
    model = get(chosen_model)
    if model is not None and model.kind is Kind.SPEECH and model.language in (None, lang.code):
        return chosen_model
    return lang.speech_model


def models_for(
    lang: Language, chosen_voice: str, chosen_model: str, voice: bool, speech: bool
) -> list[ModelInfo]:
    """De sprogmodeller, sproget kræver: stemmen og/eller talegenkendelsen."""
    wanted: list[ModelInfo | None] = []
    if voice:
        source = voice_for(lang, chosen_voice)
        wanted.append(next((m for m in of_kind(Kind.VOICE) if m.source == source), None))
    if speech:
        wanted.append(get(speech_model_for(lang, chosen_model)))
    return [m for m in wanted if m is not None]


def needed_models(cfg: Config, lang: Language) -> list[ModelInfo]:
    """Det, sproget kræver med det, LæsMed bruges til (læse op, diktere eller begge)."""
    return models_for(lang, cfg.voice, cfg.dictation_model, cfg.needs_voice, cfg.dictation_active)
