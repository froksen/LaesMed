"""Talemodeller hentes i en kort mappe, så stien holder sig under Windows' 260 tegn."""

import io
import sys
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


def _can_symlink(tmp_path: Path) -> bool:
    if sys.platform != "win32":
        return True  # på Linux skal testen altid køre
    try:
        (tmp_path / "proeve-genvej").symlink_to(tmp_path)
    except OSError:
        return False
    (tmp_path / "proeve-genvej").unlink()
    return True


def _old_layout(speech_dir: Path, repo: str, symlinks: bool) -> Path:
    """En model hentet på den gamle måde (huggingface_hub's mapper)."""
    old = speech_dir / f"models--{repo.replace('/', '--')}"
    snapshot = old / "snapshots" / ("a" * 40)
    snapshot.mkdir(parents=True)
    (old / "blobs").mkdir()
    for name in REPO_FILES[2:]:  # uden .gitattributes og README.md
        if symlinks:  # sådan på Linux
            blob = old / "blobs" / f"blob-{name}"
            blob.write_text(name)
            (snapshot / name).symlink_to(Path("../..") / "blobs" / blob.name)
        else:  # sådan på Windows uden genveje
            (snapshot / name).write_text(name)
    (speech_dir / ".locks" / old.name).mkdir(parents=True)
    return old


@pytest.mark.parametrize("symlinks", [True, False])
def test_old_download_is_moved_to_the_short_folder(tmp_path, symlinks) -> None:
    if symlinks and not _can_symlink(tmp_path):
        # Windows kræver udviklertilstand eller administrator for at lave genveje.
        # Så bruger huggingface_hub rigtige filer, og det tester [False].
        pytest.skip("Windows uden ret til at lave genveje")
    old = _old_layout(tmp_path, MODEL.source, symlinks)
    store = ModelStore(tmp_path, tmp_path)
    assert not store.is_installed(MODEL)  # den gamle mappe tæller ikke
    (tmp_path / "CACHEDIR.TAG").write_text("x")
    assert store_mod.move_old_speech_models(tmp_path) == ["dansk-hurtig"]
    assert store.is_installed(MODEL)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["dansk-hurtig"]
    assert (tmp_path / "dansk-hurtig" / "model.bin").read_text() == "model.bin"
    assert not old.exists() and not (tmp_path / ".locks" / old.name).exists()
    assert store_mod.move_old_speech_models(tmp_path) == []  # kun én gang


def test_old_copy_is_removed_when_the_short_folder_exists(tmp_path) -> None:
    old = _old_layout(tmp_path, MODEL.source, symlinks=False)
    short = tmp_path / "dansk-hurtig"
    short.mkdir()
    (short / "model.bin").write_text("ny")
    (short / "config.json").write_text("{}")
    assert store_mod.move_old_speech_models(tmp_path) == []
    assert not old.exists()
    assert (short / "model.bin").read_text() == "ny"


def test_half_old_download_is_not_moved(tmp_path) -> None:
    old = tmp_path / f"models--{MODEL.source.replace('/', '--')}" / "snapshots" / "b"
    old.mkdir(parents=True)
    (old / "config.json").write_text("{}")  # model.bin mangler
    assert store_mod.move_old_speech_models(tmp_path) == []
    assert not (tmp_path / "dansk-hurtig").exists()
    assert not ModelStore(tmp_path, tmp_path).is_installed(MODEL)


def test_nothing_to_move_does_not_import_faster_whisper(tmp_path, monkeypatch) -> None:
    import sys

    monkeypatch.setitem(sys.modules, "faster_whisper.utils", None)  # import fejler
    assert store_mod.move_old_speech_models(tmp_path) == []


def test_engine_uses_the_short_folder(tmp_path, fake_hub) -> None:
    engine = whisper_engine.WhisperEngine("dansk-hurtig", tmp_path)
    # Ikke hentet endnu (fx uden brugerflade): hentes i den korte mappe
    assert engine._local_model() == tmp_path / "dansk-hurtig"
    assert len(fake_hub) == 5
    assert engine._local_model() == tmp_path / "dansk-hurtig"  # og ikke igen
    assert len(fake_hub) == 5


def test_engine_leaves_unknown_models_to_faster_whisper(tmp_path) -> None:
    assert whisper_engine.WhisperEngine("large-v3", tmp_path)._local_model() is None
