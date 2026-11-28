"""Programmet hed før Ordhjælp. Flyt elevens indstillinger og autostart med til LæsMed.

Indstillinger, egne ord og hentede sprogmodeller lå i mapper med det gamle navn
(`ordhjaelp`). De flyttes én gang, første gang LæsMed starter, så eleven ikke skal
vælge alt forfra eller hente stemmen igen.
"""

from __future__ import annotations

import contextlib
import logging
import shutil
from pathlib import Path

from platformdirs import user_config_dir, user_data_dir

from laesmed.config import config_dir, data_dir

log = logging.getLogger(__name__)

OLD_APP_NAME = "ordhjaelp"


def _old_config_dir() -> Path:
    return Path(user_config_dir(OLD_APP_NAME))


def _old_data_dir() -> Path:
    return Path(user_data_dir(OLD_APP_NAME))


def move_dir(old: Path, new: Path) -> bool:
    """Flyt en gammel mappe til det nye navn, hvis den nye ikke findes endnu."""
    if not old.is_dir() or new.exists():
        return False
    new.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(old), str(new))
    # På Windows ligger mappen i %LOCALAPPDATA%\ordhjaelp\ordhjaelp: fjern den tomme yderste
    with contextlib.suppress(OSError):
        if old.parent.name == OLD_APP_NAME:
            old.parent.rmdir()
    return True


def move_old_dirs() -> list[Path]:
    """Flyt indstillinger og data fra Ordhjælp. Giver de nye mapper, der blev flyttet til."""
    moved = []
    # Samme mappe til begge på Windows: den anden flytning finder så intet at flytte
    for old, new in ((_old_config_dir(), config_dir()), (_old_data_dir(), data_dir())):
        try:
            if move_dir(old, new):
                moved.append(new)
        except OSError as exc:  # fx en fil, der er låst: prøv igen ved næste start
            log.warning("Kunne ikke flytte %s til %s: %s", old, new, exc)
    return moved


def move_old_autostart() -> None:
    """Var "Start Ordhjælp ved login" slået til, så slå det til for LæsMed i stedet."""
    from laesmed.platform import migrate_old_autostart

    try:
        migrate_old_autostart()
    except Exception as exc:  # må aldrig forhindre LæsMed i at starte
        log.warning("Kunne ikke flytte autostart fra Ordhjælp: %s", exc)
