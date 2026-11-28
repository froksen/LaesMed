"""Programmet hed før Ordhjælp: elevens indstillinger skal følge med til LæsMed."""

import sys

import pytest

from laesmed import navneskift


def test_old_dir_is_moved_to_the_new_name(tmp_path) -> None:
    old = tmp_path / "ordhjaelp"
    (old / "stemmer").mkdir(parents=True)
    (old / "config.toml").write_text('voice = "da_DK-talesyntese"\n', encoding="utf-8")
    new = tmp_path / "laesmed"

    assert navneskift.move_dir(old, new)
    assert not old.exists()
    assert (new / "config.toml").read_text(encoding="utf-8") == 'voice = "da_DK-talesyntese"\n'
    assert (new / "stemmer").is_dir()


def test_existing_new_dir_is_never_overwritten(tmp_path) -> None:
    old = tmp_path / "ordhjaelp"
    old.mkdir()
    (old / "config.toml").write_text("gammel", encoding="utf-8")
    new = tmp_path / "laesmed"
    new.mkdir()
    (new / "config.toml").write_text("ny", encoding="utf-8")

    assert not navneskift.move_dir(old, new)
    assert (new / "config.toml").read_text(encoding="utf-8") == "ny"
    assert old.exists()  # den gamle bliver liggende urørt


def test_nothing_to_move(tmp_path) -> None:
    assert not navneskift.move_dir(tmp_path / "ordhjaelp", tmp_path / "laesmed")
    assert not (tmp_path / "laesmed").exists()


def test_empty_outer_windows_folder_is_removed(tmp_path) -> None:
    # Windows: %LOCALAPPDATA%\ordhjaelp\ordhjaelp
    old = tmp_path / "ordhjaelp" / "ordhjaelp"
    old.mkdir(parents=True)
    new = tmp_path / "laesmed" / "laesmed"

    assert navneskift.move_dir(old, new)
    assert new.is_dir()
    assert not (tmp_path / "ordhjaelp").exists()


@pytest.mark.skipif(sys.platform != "linux", reason="kun Linux")
def test_linux_old_autostart_becomes_laesmed(tmp_path, monkeypatch) -> None:
    from laesmed.platform.linux import install

    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    menu = tmp_path / "data" / "applications"
    autostart = tmp_path / "config" / "autostart"
    for folder in (menu, autostart):
        folder.mkdir(parents=True)
        (folder / install.OLD_DESKTOP_NAME).write_text("Exec=ordhjaelp start\n", "utf-8")

    install.migrate_old_name()

    for folder in (menu, autostart):
        assert not (folder / install.OLD_DESKTOP_NAME).exists()
        assert "LæsMed" in (folder / install.DESKTOP_NAME).read_text("utf-8")


@pytest.mark.skipif(sys.platform != "linux", reason="kun Linux")
def test_linux_without_old_files_changes_nothing(tmp_path, monkeypatch) -> None:
    from laesmed.platform.linux import install

    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))

    install.migrate_old_name()

    assert not (tmp_path / "data" / "applications").exists()
    assert not (tmp_path / "config" / "autostart").exists()
