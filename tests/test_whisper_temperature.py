"""Talegenkendelsen prøver kun én gang (ingen nye forsøg ved gentagelser)."""

from types import SimpleNamespace

import numpy as np

from laesmed.stt import whisper_engine
from laesmed.stt.whisper_engine import WhisperEngine


class FakeModel:
    def __init__(self) -> None:
        self.kwargs: dict = {}

    def transcribe(self, audio, **kwargs):  # noqa: ANN001, ANN201
        self.kwargs = kwargs
        return [SimpleNamespace(start=0.0, end=1.0, text=" Hej med dig. ")], None


def test_only_one_attempt(tmp_path, monkeypatch) -> None:
    model = FakeModel()
    engine = WhisperEngine("dansk-hurtig", tmp_path)
    monkeypatch.setattr(engine, "_get_model", lambda: model)
    assert engine.transcribe(np.zeros(16000, dtype=np.float32)) == "Hej med dig."
    # Et tal (ikke en liste): faster-whisper prøver så ikke igen med højere temperatur
    assert model.kwargs["temperature"] == whisper_engine.TEMPERATURE == 0.0
