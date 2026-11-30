"""Lokal kommunikation mellem kommandolinjen/brugerfladen og tjenesten.

Bygger på multiprocessing.connection, som bruger en Unix-socket på Linux/macOS
og en named pipe på Windows – uden ekstra afhængigheder.
"""

from __future__ import annotations

import contextlib
import getpass
import logging
import os
import sys
import tempfile
import threading
import time
from collections.abc import Callable
from multiprocessing import AuthenticationError
from multiprocessing.connection import Client, Listener
from pathlib import Path
from typing import Any

from laesmed.config import config_dir

log = logging.getLogger(__name__)

Request = dict[str, Any]
Response = dict[str, Any]

# Fejl der betyder "kunne ikke få kontakt til tjenesten"
CONNECT_ERRORS = (OSError, EOFError, TimeoutError, AuthenticationError)

# Så længe venter en ny LæsMed på, at den gamle har lukket sin named pipe (Windows).
# Ved genstart efter nye indstillinger kører den gamle proces et øjeblik endnu.
PIPE_WAIT_SECONDS = 5.0


def address() -> str:
    if sys.platform == "win32":
        return rf"\\.\pipe\laesmed-{getpass.getuser()}"
    runtime = os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir()
    return str(Path(runtime) / "laesmed.sock")


def _authkey() -> bytes:
    """Hemmelig nøgle, så kun brugerens egne processer kan styre tjenesten."""
    path = config_dir() / "ipc.key"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as fh:
            fh.write(os.urandom(32))
    return path.read_bytes()


class Server:
    def __init__(self, handler: Callable[[Request], Response]) -> None:
        self._handler = handler
        addr = address()
        if sys.platform != "win32" and os.path.exists(addr):
            if is_running():
                raise RuntimeError("LæsMed kører allerede")
            os.unlink(addr)  # efterladt fra et nedbrud
        self._listener = _listen(addr)
        self._closed = False
        self._thread = threading.Thread(target=self._serve, daemon=True, name="ipc")

    def start(self) -> None:
        self._thread.start()

    def close(self) -> None:
        self._closed = True
        self._listener.close()
        if sys.platform == "win32" and self._thread.is_alive():
            # På Windows vækker close() ikke tråden i accept(). Den holder så pipen åben,
            # til processen er helt væk, og en ny LæsMed får "Adgang nægtet". En kort
            # forbindelse vækker tråden, som derefter lukker pipen.
            with contextlib.suppress(*CONNECT_ERRORS):
                Client(address(), authkey=_authkey()).close()
            self._thread.join(timeout=2)

    def _serve(self) -> None:
        while True:
            try:
                conn = self._listener.accept()
            except AuthenticationError:
                log.warning("Afviste forbindelse med forkert nøgle")
                continue
            except OSError:
                return  # lukket
            except Exception:
                log.exception("Fejl ved ny forbindelse")
                continue
            if self._closed:  # vækket af close(): svar ikke, men luk
                conn.close()
                return
            with conn:
                try:
                    request = conn.recv()
                    conn.send(self._handler(request))
                except Exception as exc:
                    log.exception("Fejl i IPC-kald")
                    with contextlib.suppress(OSError):
                        conn.send({"ok": False, "fejl": str(exc)})


def _listen(addr: str) -> Listener:
    """Åbn adressen. På Windows ventes kort, hvis en LæsMed, der lukker, stadig har den."""
    deadline = time.monotonic() + PIPE_WAIT_SECONDS
    while True:
        try:
            return Listener(addr, authkey=_authkey())
        except PermissionError:
            if sys.platform != "win32":
                raise
            if is_running():
                raise RuntimeError("LæsMed kører allerede") from None
            if time.monotonic() >= deadline:
                raise RuntimeError("LæsMed kører allerede eller lukker stadig ned") from None
            time.sleep(0.1)


def send(request: Request, timeout: float = 5.0) -> Response:
    with Client(address(), authkey=_authkey()) as conn:
        conn.send(request)
        if not conn.poll(timeout):
            raise TimeoutError("LæsMed svarede ikke")
        return conn.recv()


def is_running() -> bool:
    try:
        return send({"cmd": "ping"}, timeout=1).get("ok", False)
    except CONNECT_ERRORS:
        return False
