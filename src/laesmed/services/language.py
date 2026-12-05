"""Skift sprog: stemme, talegenkendelse, tekstgenkendelse og ordforslag på én gang.

Brugerfladen er altid på dansk. Sproget her er det, eleven læser og skriver på.
Skiftet sker, mens LæsMed kører (uden genstart), og huskes i indstillingerne.
Mangler sprogets sprogmodeller, skal de hentes først (det spørger brugerfladen om).
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable
from typing import Protocol

from laesmed.config import Config
from laesmed.languages import (
    DANISH,
    LANGUAGES,
    Language,
    get_language,
    needed_models,
    speech_model_for,
)
from laesmed.models.catalog import ModelInfo
from laesmed.services.word_prediction import WordPredictionService
from laesmed.tts.switchable import SwitchableVoice, Voice

log = logging.getLogger(__name__)


class Store(Protocol):
    def is_installed(self, model: ModelInfo) -> bool: ...


class Transcriber(Protocol):
    def switch(self, model: str, language: str) -> None: ...
    def preload(self) -> None: ...


class Ocr(Protocol):
    language: str


def ensure_usable_language(cfg: Config, store: Store) -> None:
    """Ved start: mangler det gemte sprogs modeller (fx slettet), bruges dansk."""
    lang = get_language(cfg.language)
    if lang is DANISH:
        return
    if any(not store.is_installed(m) for m in needed_models(cfg, lang)):
        log.warning("Sprogmodellerne til %s mangler: bruger dansk", lang.name.lower())
        cfg.language = DANISH.code


class LanguageService:
    def __init__(
        self,
        cfg: Config,
        store: Store,
        save_config: Callable[[Config], None],
        voice: SwitchableVoice | None = None,
        load_voice: Callable[[Language], Voice] | None = None,
        transcriber: Transcriber | None = None,
        ocr: Ocr | None = None,
        make_prediction: Callable[[str], WordPredictionService] | None = None,
    ) -> None:
        """:param voice: stemmen, der læser op (None: LæsMed læser ikke op).
        :param load_voice: indlæser sprogets stemme (hentes, hvis den mangler).
        :param transcriber: talegenkendelsen (None: diktering er slået fra).
        :param ocr: tekstgenkendelsen til læs fra skærmen (None: slået fra).
        :param make_prediction: laver ordforslag til sproget med koden (indlæses først,
            når de skal bruges).
        """
        self._cfg = cfg
        self._store = store
        self._save_config = save_config
        self._voice = voice
        self._load_voice = load_voice
        self._transcriber = transcriber
        self._ocr = ocr
        self._make_prediction = make_prediction
        self._voices: dict[str, Voice] = {}
        if voice is not None:
            self._voices[get_language(cfg.language).code] = voice.voice
        self._predictions: dict[str, WordPredictionService] = {}
        self._listeners: list[Callable[[Language], None]] = []
        self._lock = threading.Lock()

    # -- hvad der er valgt, og hvad der kan vælges ------------------------------
    @property
    def store(self) -> Store:
        """Sprogmodellerne (til at hente dem, der mangler)."""
        return self._store

    @property
    def current(self) -> Language:
        return get_language(self._cfg.language)

    @staticmethod
    def languages() -> list[Language]:
        return list(LANGUAGES.values())

    def missing(self, lang: Language) -> list[ModelInfo]:
        """Sprogmodellerne, der skal hentes, før man kan skifte til sproget."""
        return [m for m in needed_models(self._cfg, lang) if not self._store.is_installed(m)]

    def add_listener(self, callback: Callable[[Language], None]) -> None:
        """Kaldes med det nye sprog, når der er skiftet (fra den tråd, der skiftede)."""
        self._listeners.append(callback)

    def ocr_language(self) -> str:
        """Tesseracts sprog til det valgte sprog (fx til at gøre en PDF søgbar)."""
        return self.current.ocr

    # -- skift ----------------------------------------------------------------
    def switch(self, code: str) -> Language:
        """Skift til sproget. Tager lidt tid (stemmen indlæses): kald fra en baggrundstråd.

        Sprogmodellerne skal være hentet (se missing). Stemmen og talegenkendelsen
        bliver ved med at virke på det gamle sprog, til det nye er klar.
        """
        lang = get_language(code)
        with self._lock:
            if self._voice is not None and self._load_voice is not None:
                voice = self._voices.get(lang.code)
                if voice is None:
                    log.info("Indlæser stemmen til %s", lang.name.lower())
                    voice = self._load_voice(lang)
                    self._voices[lang.code] = voice
                self._voice.set_voice(voice)
            if self._transcriber is not None:
                model = speech_model_for(lang, self._cfg.dictation_model)
                self._transcriber.switch(model, lang.code)
            if self._ocr is not None:
                self._ocr.language = lang.ocr
            self._cfg.language = lang.code
            try:
                self._save_config(self._cfg)
            except OSError:
                log.exception("Kunne ikke gemme sproget")
            log.info("Sprog: %s", lang.name)
        for callback in self._listeners:
            try:
                callback(lang)
            except Exception:
                log.exception("Fejl i lytter")
        if self._cfg.prediction_active:
            self.prediction()  # begynd at indlæse ordlisten, så den er klar
        if self._transcriber is not None:  # så første diktering på det nye sprog går hurtigt
            threading.Thread(target=self._preload, daemon=True, name="whisper-load").start()
        return lang

    def _preload(self) -> None:
        assert self._transcriber is not None
        try:
            self._transcriber.preload()
        except Exception:
            log.exception("Kunne ikke indlæse talegenkendelsen")

    # -- ordforslag --------------------------------------------------------------
    def prediction(self) -> WordPredictionService | None:
        """Ordforslag på det valgte sprog (begynder at indlæse første gang)."""
        if self._make_prediction is None:
            return None
        code = self.current.code
        with self._lock:
            service = self._predictions.get(code)
            if service is None:
                service = self._make_prediction(code)
                service.load_in_background()
                self._predictions[code] = service
        return service

    def save(self) -> None:
        """Gem elevens egne ord på alle sprog, der har været brugt."""
        for service in list(self._predictions.values()):
            service.save()
