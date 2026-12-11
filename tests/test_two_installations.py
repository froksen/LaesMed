"""LæsMed installeret både fra Microsoft Store og med PowerShell."""

import sys
import tomllib
from pathlib import Path

import pytest

from laesmed import daemon
from laesmed import platform as plat
from laesmed.config import Config
from laesmed.platform.windows import installations

ROOT = Path(__file__).resolve().parents[1]


def test_store_identity_matches_the_package() -> None:
    raw = tomllib.loads((ROOT / "packaging/windows/store/identitet.toml").read_text("utf-8"))
    assert raw["navn"] == installations.STORE_NAME
    assert raw["udgiver"] == installations.STORE_PUBLISHER


def test_publisher_hash_is_the_one_windows_uses() -> None:
    # Set på en pc med Store-udgaven: %LOCALAPPDATA%\Packages\olefrandsen.LsMed_43f2sz0fk81c4
    assert installations.STORE_FAMILY == "olefrandsen.LsMed_43f2sz0fk81c4"


def test_install_script_writes_the_key_we_look_for() -> None:
    script = (ROOT / "packaging/windows/install.ps1").read_text("utf-8")
    assert "HKCU:\\" + installations.UNINSTALL_KEY in script
    assert "InstallLocation = $Mappe" in script
    assert installations.EXE_NAME in script


@pytest.mark.parametrize(
    ("store_app", "frozen", "store", "powershell", "expected"),
    [
        (True, True, True, True, "powershell"),  # Store kører, PowerShell findes også
        (True, True, True, False, None),
        (False, True, True, True, "store"),  # PowerShell kører, Store findes også
        (False, True, False, True, None),
        (False, False, True, True, None),  # fra kildekoden: aldrig
    ],
)
def test_other_installation(monkeypatch, store_app, frozen, store, powershell, expected) -> None:
    if sys.platform != "win32":
        assert plat.other_installation() is None  # kun Windows
        return
    monkeypatch.setattr(plat, "is_store_app", lambda: store_app)
    monkeypatch.setattr(sys, "frozen", frozen, raising=False)
    monkeypatch.setattr(installations, "store_installed", lambda: store)
    monkeypatch.setattr(
        installations, "powershell_folder", lambda: Path("C:/x") if powershell else None
    )
    assert plat.other_installation() == expected


def test_warning_is_shown_once_and_remembered(monkeypatch, tmp_path) -> None:
    from laesmed import config as config_mod

    monkeypatch.setattr(config_mod, "config_path", lambda: tmp_path / "config.toml")
    monkeypatch.setattr(daemon, "save_config", config_mod.save_config)
    monkeypatch.setattr(plat, "other_installation", lambda: "store")
    shown: list[str] = []
    cfg = Config()
    daemon._warn_two_installations(cfg, {"vindue": shown.append})
    daemon._warn_two_installations(cfg, {"vindue": shown.append})
    assert shown == [daemon.TWO_INSTALLS_MESSAGE]
    assert config_mod.load_config().two_installs_shown is True


def test_no_warning_with_one_installation(monkeypatch) -> None:
    monkeypatch.setattr(plat, "other_installation", lambda: None)
    shown: list[str] = []
    cfg = Config()
    daemon._warn_two_installations(cfg, {"vindue": shown.append})
    assert shown == [] and cfg.two_installs_shown is False


def test_message_explains_how_to_tell_them_apart() -> None:
    text = daemon.TWO_INSTALLS_MESSAGE
    assert "Microsoft Store" in text and "PowerShell" in text
    assert "Ole Frandsen" in text and "olefrandsen" in text  # udgiverne i Apps-listen
    assert max(len(line) for line in text.splitlines()) <= 72  # faste linjeskift


@pytest.mark.skipif(sys.platform != "win32", reason="kun Windows")
def test_real_windows_calls_answer() -> None:
    assert isinstance(installations.store_installed(), bool)
    folder = installations.powershell_folder()
    assert folder is None or (folder / installations.EXE_NAME).is_file()
