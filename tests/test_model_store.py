"""Talemodeller hentes i en kort mappe, så stien holder sig under Windows' 260 tegn."""

import io
from pathlib import Path

import pytest

from laesmed.models import store as store_mod
from laesmed.models.catalog import get
from laesmed.models.store import ModelStore, speech_model_dir
from laesmed.stt import whisper_engine

MODEL = get("dansk-hurtig")
REPO_FILES = [
    ".gitattributes",
    "README.md",
    "config.json",
    "model.bin",
    "preprocessor_config.json",
    "tokenizer.json",
    "vocabulary.json",
]


@pytest.fixture
def fake_hub(monkeypatch):
    """Hugging Face uden net: en liste over filer, og hver fil er et par bytes."""
    fetched: list[str] = []

    class FakeApi:
        def list_repo_files(self, repo):
            assert repo == MODEL.source
            return REPO_FILES

    def fake_urlopen(url, timeout):
        fetched.append(url)
        return io.BytesIO(b"x" * 10)

    import huggingface_hub

    monkeypatch.setattr(huggingface_hub, "HfApi", FakeApi)
    monkeypatch.setattr(store_mod.urllib.request, "urlopen", fake_urlopen)
    return fetched


def test_speech_model_lands_in_a_short_folder(tmp_path, fake_hub) -> None:
    store = ModelStore(tmp_path / "stemmer", tmp_path / "talegenkendelse")
    assert not store.is_installed(MODEL)
    seen = []
    store.download(MODEL, progress=seen.append)
    folder = tmp_path / "talegenkendelse" / "dansk-hurtig"
    assert speech_model_dir(tmp_path / "talegenkendelse", "dansk-hurtig") == folder
    assert sorted(p.name for p in folder.iterdir()) == [
        "config.json",
        "model.bin",
        "preprocessor_config.json",
        "tokenizer.json",
        "vocabulary.json",
    ]
    assert fake_hub[-1].endswith("/model.bin")  # den store til sidst
    assert seen[-1] == 1.0
    assert store.is_installed(MODEL)
    store.delete(MODEL)
    assert not folder.exists() and not store.is_installed(MODEL)


def test_unfinished_download_does_not_count(tmp_path) -> None:
    folder = tmp_path / "dansk-hurtig"
    folder.mkdir()
    (folder / "config.json").write_text("{}")
    (folder / "model.bin.part").write_bytes(b"x")  # afbrudt midt i den store fil
    assert speech_model_dir(tmp_path, "dansk-hurtig") is None


def test_path_fits_windows_even_with_a_long_user_name() -> None:
    """Store-udgaven: data under %LOCALAPPDATA%\\Packages\\<pakke>\\LocalCache\\Local."""
    user = "a" * 40  # fx fornavn.mellemnavn.efternavn på en skolekonto
    base = (
        rf"C:\Users\{user}\AppData\Local\Packages\olefrandsen.LsMed_43f2sz0fk81c4"
        r"\LocalCache\Local\laesmed\laesmed\talegenkendelse"
    )
    longest = max(len(f) for f in REPO_FILES) + len(".part")
    longest_id = max(len(m.id) for m in store_mod_catalog_speech())
    assert len(base) + 1 + longest_id + 1 + longest < 260


def store_mod_catalog_speech():
    from laesmed.models.catalog import Kind, of_kind

    return of_kind(Kind.SPEECH)


def test_old_downloads_still_count(tmp_path, monkeypatch) -> None:
    import faster_whisper.utils

    monkeypatch.setattr(faster_whisper.utils, "download_model", lambda *a, **k: "gammel")
    assert ModelStore(tmp_path, tmp_path).is_installed(MODEL)


def test_engine_uses_the_short_folder(tmp_path, fake_hub) -> None:
    engine = whisper_engine.WhisperEngine("dansk-hurtig", tmp_path)
    # Ikke hentet endnu (fx uden brugerflade): hentes i den korte mappe
    assert engine._local_model() == tmp_path / "dansk-hurtig"
    assert len(fake_hub) == 5
    assert engine._local_model() == tmp_path / "dansk-hurtig"  # og ikke igen
    assert len(fake_hub) == 5


def test_engine_leaves_unknown_and_old_models_to_faster_whisper(tmp_path, monkeypatch) -> None:
    import faster_whisper.utils

    assert whisper_engine.WhisperEngine("large-v3", tmp_path)._local_model() is None
    monkeypatch.setattr(faster_whisper.utils, "download_model", lambda *a, **k: "gammel")
    assert whisper_engine.WhisperEngine("dansk-hurtig", tmp_path)._local_model() is None
    assert not Path(tmp_path / "dansk-hurtig").exists()
