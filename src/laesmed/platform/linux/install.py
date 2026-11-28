"""Installér .desktop-fil (menu + evt. autostart) for den aktuelle bruger."""

from __future__ import annotations

import shlex
import shutil
import sys
from importlib.resources import files
from pathlib import Path

from platformdirs import user_config_dir, user_data_dir

from laesmed.config import APP_ID

DESKTOP_NAME = f"{APP_ID}.desktop"
# Programmet hed før Ordhjælp
OLD_APP_ID = "dk.ordhjaelp.Ordhjaelp"
OLD_DESKTOP_NAME = f"{OLD_APP_ID}.desktop"


def _exec_command() -> str:
    exe = shutil.which("laesmed")
    if exe:
        return shlex.quote(exe)
    return f"{shlex.quote(sys.executable)} -m laesmed"


def render_desktop_file(exec_cmd: str) -> str:
    template = files("laesmed.platform.linux").joinpath("data", DESKTOP_NAME).read_text("utf-8")
    return template.replace("@EXEC@", exec_cmd)


def install(autostart: bool) -> list[Path]:
    content = render_desktop_file(_exec_command())
    targets = [Path(user_data_dir("applications", appauthor=False, roaming=False)) / DESKTOP_NAME]
    if autostart:
        targets.append(Path(user_config_dir("autostart")) / DESKTOP_NAME)
    for target in targets:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    icon = _icon_path()
    icon.parent.mkdir(parents=True, exist_ok=True)
    icon.write_bytes(files("laesmed.ui").joinpath("icons", "laesmed.svg").read_bytes())
    return [*targets, icon]


def _icon_path() -> Path:
    return (
        Path(user_data_dir("icons", appauthor=False, roaming=False))
        / "hicolor/scalable/apps"
        / f"{APP_ID}.svg"
    )


def uninstall() -> list[Path]:
    removed = []
    for target in (
        Path(user_data_dir("applications", appauthor=False, roaming=False)) / DESKTOP_NAME,
        Path(user_config_dir("autostart")) / DESKTOP_NAME,
        _icon_path(),
    ):
        if target.exists():
            target.unlink()
            removed.append(target)
    return removed


def _autostart_path() -> Path:
    return Path(user_config_dir("autostart")) / DESKTOP_NAME


class LinuxAutostart:
    def is_enabled(self) -> bool:
        return _autostart_path().exists()

    def set_enabled(self, enabled: bool) -> None:
        path = _autostart_path()
        if enabled:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(render_desktop_file(_exec_command()), encoding="utf-8")
        elif path.exists():
            path.unlink()


def migrate_old_name() -> None:
    """Fjern Ordhjælps menupunkt, autostart og ikon, og lav dem igen under LæsMed.

    De gamle filer starter kommandoen `ordhjaelp`, som ikke findes mere.
    """
    menu = Path(user_data_dir("applications", appauthor=False, roaming=False))
    old_menu = menu / OLD_DESKTOP_NAME
    old_autostart = Path(user_config_dir("autostart")) / OLD_DESKTOP_NAME
    old_icon = _icon_path().with_name(f"{OLD_APP_ID}.svg")
    had_menu, had_autostart = old_menu.exists(), old_autostart.exists()
    for path in (old_menu, old_autostart, old_icon):
        path.unlink(missing_ok=True)
    if had_menu and not (menu / DESKTOP_NAME).exists():
        install(autostart=had_autostart)
    elif had_autostart:
        LinuxAutostart().set_enabled(True)
