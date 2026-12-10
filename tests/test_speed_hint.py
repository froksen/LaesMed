"""Forslag om den hurtige talegenkendelse, når den valgte er for langsom."""

import numpy as np

from laesmed.config import Config, load_config, save_config
from laesmed.services.speed_hint import SpeedWatch


class _Engine:
    def __init__(self, model: str, seconds_per_call: list[float], clock) -> None:
        self.model_name = model
        self.loaded = True
        self.language = "da"
        self._seconds = seconds_per_call
        self._clock = clock

    def transcribe(self, audio):
        self._clock.now += self._seconds.pop(0)
        return "tekst"

    def segments(self, audio, vad_filter=True):
        self.vad_filter = vad_filter
        return [(0.0, 1.0, self.transcribe(audio))]


class _Clock:
    now = 0.0

    def __call__(self) -> float:
        return self.now


def _watch(model: str, seconds: list[float]):
    clock = _Clock()
    told: list[str] = []
    shown = {"vist": False}
    engine = _Engine(model, seconds, clock)
    watch = SpeedWatch(
        engine,
        told.append,
        already_shown=lambda: shown["vist"],
        mark_shown=lambda: shown.update(vist=True),
        clock=clock,
    )
    return watch, engine, told, shown


def _audio(seconds: float) -> np.ndarray:
    return np.zeros(int(seconds * 16000), dtype=np.float32)


def test_slow_model_gives_one_hint() -> None:
    watch, _, told, shown = _watch("dansk-turbo", [6.0, 2.0, 7.0, 9.0, 9.0])
    for _ in range(5):
        assert watch.transcribe(_audio(5)) == "tekst"
    assert len(told) == 1 and "Dansk – hurtig" in told[0]
    assert shown["vist"]


def test_one_slow_time_is_not_enough() -> None:
    watch, _, told, _ = _watch("dansk-turbo", [6.0, 2.0, 2.0])
    for _ in range(3):
        watch.transcribe(_audio(5))
    assert told == []


def test_the_fast_model_gives_no_hint() -> None:
    watch, _, told, _ = _watch("dansk-hurtig", [9.0, 9.0, 9.0])
    for _ in range(3):
        watch.transcribe(_audio(5))
    assert told == []


def test_short_recordings_and_first_load_do_not_count() -> None:
    watch, engine, told, _ = _watch("dansk-turbo", [9.0, 9.0, 9.0, 9.0])
    watch.transcribe(_audio(1))  # for kort
    watch.transcribe(_audio(1))
    engine.loaded = False  # modellen indlæses i denne genkendelse
    watch.transcribe(_audio(5))
    watch.transcribe(_audio(5))
    assert told == []


def test_hint_shown_earlier_is_not_repeated() -> None:
    watch, _, told, shown = _watch("turbo", [9.0, 9.0, 9.0])
    shown["vist"] = True
    for _ in range(3):
        watch.transcribe(_audio(5))
    assert told == []


def test_other_attributes_pass_through() -> None:
    watch, *_ = _watch("dansk-turbo", [])
    assert watch.language == "da"


def test_hint_flag_is_saved(tmp_path, monkeypatch) -> None:
    from laesmed import config

    monkeypatch.setattr(config, "config_path", lambda: tmp_path / "config.toml")
    cfg = Config()
    assert not cfg.speed_hint_shown
    cfg.speed_hint_shown = True
    save_config(cfg)
    assert load_config().speed_hint_shown


def test_pieces_from_live_dictation_are_measured_too() -> None:
    """Diktering undervejs bruger segments: de stykker tæller også."""
    watch, engine, told, _ = _watch("dansk-turbo", [9.0, 9.0])
    assert watch.segments(_audio(5), vad_filter=False) == [(0.0, 1.0, "tekst")]
    assert engine.vad_filter is False
    watch.segments(_audio(5), vad_filter=False)
    assert len(told) == 1
