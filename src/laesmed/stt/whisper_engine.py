"""Tale til tekst med Whisper (faster-whisper, offline)."""

from __future__ import annotations

import logging
import threading
from pathlib import Path

import numpy as np

log = logging.getLogger(__name__)

# Kun ét forsøg. Som standard prøver faster-whisper igen op til fem gange med højere
# temperatur, når teksten ligner en gentagelse (høj kompressionsrate). Men folk
# gentager sig, når de taler (og tøver). Målt december 2026 med "Dansk – hurtig" på
# Windows, 30 s tale med gentagne sætninger: 38-79 s med alle forsøg, 8-12 s med ét.
# Teksten var den samme (de mange forsøg satte endda vrøvl ind til sidst). Almindelig
# tale uden gentagelser tog lige lang tid (3 s for 25 s tale).
TEMPERATURE = 0.0


def resolve_model(name: str) -> str:
    """Kaldenavn fra indstillingerne (fx "dansk-hurtig") → det, faster-whisper skal hente.

    Ukendte navne bruges som de er (faster-whisper-navn eller Hugging Face-repo).
    """
    from laesmed.models.catalog import Kind, get

    model = get(name)
    return model.source if model is not None and model.kind is Kind.SPEECH else name


class WhisperEngine:
    def __init__(self, model: str, download_dir: Path, language: str = "da") -> None:
        self._model_name = model
        self._download_dir = download_dir
        self._language = language
        self._model = None
        self._lock = threading.Lock()

    @property
    def language(self) -> str:
        return self._language

    @property
    def model_name(self) -> str:
        """Kaldenavnet på den model, der bruges (fx "dansk-hurtig")."""
        return self._model_name

    @property
    def loaded(self) -> bool:
        """Er modellen indlæst? (Ellers indlæses den ved næste genkendelse.)"""
        return self._model is not None

    def switch(self, model: str, language: str) -> None:
        """Skift sprog (og evt. talemodel). En ny model indlæses ved næste brug."""
        with self._lock:
            self._language = language
            if model != self._model_name:
                log.info("Skifter talegenkendelse til %s", model)
                self._model_name = model
                self._model = None

    def preload(self) -> None:
        """Indlæs (og evt. hent) modellen, så første diktering går hurtigt."""
        self._get_model()

    def _get_model(self):  # noqa: ANN202
        with self._lock:
            if self._model is None:
                from faster_whisper import WhisperModel

                log.info("Indlæser talegenkendelse (%s) …", self._model_name)
                self._download_dir.mkdir(parents=True, exist_ok=True)
                local = self._local_model()
                self._model = WhisperModel(
                    str(local) if local is not None else resolve_model(self._model_name),
                    device="cpu",
                    compute_type="int8",
                    download_root=str(self._download_dir),
                )
                log.info("Talegenkendelse klar")
            return self._model

    def _local_model(self) -> Path | None:
        """Mappen med modellen i den korte sti (talegenkendelse/<kaldenavn>), eller None.

        Er en model fra kataloget slet ikke hentet (fx uden brugerflade), hentes den her,
        så den ikke ender i huggingface_hub's lange mapper (Windows tillader 260 tegn).
        En mappe gives til faster-whisper, som så ikke går på nettet.
        None: et navn uden for kataloget. Så finder (eller henter) faster-whisper den selv.
        """
        from laesmed.models.catalog import Kind, get
        from laesmed.models.store import ModelStore, speech_model_dir

        local = speech_model_dir(self._download_dir, self._model_name)
        model = get(self._model_name)
        if local is not None or model is None or model.kind is not Kind.SPEECH:
            return local
        store = ModelStore(self._download_dir, self._download_dir)
        if not store.is_installed(model):
            store.download(model)
        return speech_model_dir(self._download_dir, self._model_name)

    def transcribe(self, audio: np.ndarray) -> str:
        return " ".join(text for _, _, text in self.segments(audio)).strip()

    def segments(
        self, audio: np.ndarray, vad_filter: bool = True
    ) -> list[tuple[float, float, str]]:
        """Teksten i stykker med tider: [(start, slut, tekst), ...] i sekunder.

        vad_filter=False: stilheden er allerede fjernet (diktering undervejs).
        """
        model = self._get_model()
        segments, _ = model.transcribe(
            audio,
            language=self._language,
            beam_size=1,
            vad_filter=vad_filter,  # fjern stilhed – mindre risiko for "hallucinationer"
            condition_on_previous_text=False,
            temperature=TEMPERATURE,
        )
        return [(s.start, s.end, s.text.strip()) for s in segments if s.text.strip()]
