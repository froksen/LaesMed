"""Lyd: afspilning, optagelse og korte lydsignaler.

`sounddevice` importeres først, når der skal bruges lyd. Importen starter PortAudio,
som leder efter lydkort, og det tog 0,3 s af opstarten på Windows (december 2026),
før knaplinjen kunne vises. `start_in_background` gør det i en egen tråd i stedet,
så lyden er klar, når eleven klikker første gang.
"""

from __future__ import annotations

import logging
import threading

log = logging.getLogger(__name__)


def _load() -> None:
    try:
        import sounddevice  # noqa: F401 - starter PortAudio
    except Exception:  # noqa: BLE001 - fejlen kommer igen (og logges), når lyden bruges
        log.warning("Lyden kunne ikke startes", exc_info=True)


def start_in_background() -> threading.Thread:
    thread = threading.Thread(target=_load, daemon=True, name="lyd")
    thread.start()
    return thread
