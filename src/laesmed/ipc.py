"""Lokal kommunikation mellem kommandolinjen/brugerfladen og tjenesten.

Bygger på multiprocessing.connection, som bruger en Unix-socket på Linux/macOS
og en named pipe på Windows – uden ekstra afhængigheder.
"""

from __future__ import annotations

import contextlib
import errno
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
# Ved genstart efter nye indstillinger kører den gamle proces et øjeblik endnu, og
# pipen forsvinder først, når processen er helt væk.
PIPE_WAIT_SECONDS = 10.0

# Svar fra running_state()
RUNNING = "kører"  # LæsMed svarer
OTHER = "anden udgave"  # en LæsMed svarer, men med en anden nøgle (se running_state)
NOT_RUNNING = "kører ikke"


class AlreadyRunning(RuntimeError):
    """En anden LæsMed har allerede adressen. Der må kun køre én ad gangen."""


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
            if running_state() != NOT_RUNNING:
                raise AlreadyRunning("LæsMed kører allerede")
            os.unlink(addr)  # efterladt fra et nedbrud
        self._listener = _listen(addr)
        self._closed = False
        self._thread = threading.Thread(target=self._serve, daemon=True, name="ipc")

    def start(self) -> None:
        self._thread.start()

    def close(self) -> None:
        # På Windows vækker close() ikke tråden i accept(). Den holder pipen åben, til
        # processen er helt væk. En ny LæsMed venter derfor i _listen(). Indtil da
        # svarer den lukkede server ikke (se _serve), så den ikke ser ud til at køre.
        self._closed = True
        self._listener.close()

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
            if self._closed:  # lukket: svar ikke, så en ny LæsMed ikke tror, vi kører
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
            if running_state() != NOT_RUNNING:
                raise AlreadyRunning("LæsMed kører allerede") from None
            if time.monotonic() >= deadline:
                raise AlreadyRunning("LæsMed kører allerede eller lukker stadig ned") from None
            time.sleep(0.1)
        except OSError as exc:
            # Linux: to starter på samme tid. Den anden når at se, at soklen ikke
            # findes, men den første opretter den, før den anden gør.
            if exc.errno == errno.EADDRINUSE:
                raise AlreadyRunning("LæsMed kører allerede") from None
            raise


def send(request: Request, timeout: float = 5.0) -> Response:
    with Client(address(), authkey=_authkey()) as conn:
        conn.send(request)
        if not conn.poll(timeout):
            raise TimeoutError("LæsMed svarede ikke")
        return conn.recv()


def is_running() -> bool:
    """Svarer LæsMed (med den samme nøgle, så den kan styres herfra)?"""
    return running_state() == RUNNING


def running_state() -> str:
    """RUNNING, OTHER eller NOT_RUNNING.

    OTHER: en LæsMed lytter på adressen, men har en anden nøgle. Det sker, når to
    udgaver er installeret, fx fra Microsoft Store og med PowerShell. Store-udgaven
    gemmer sine filer (også nøglen) i sin egen mappe. Den kan ikke styres herfra, men
    den kører, og så må der ikke startes en til.
    """
    try:
        reply = send({"cmd": "ping"}, timeout=1)
    except AuthenticationError:
        return OTHER
    except CONNECT_ERRORS:
        return NOT_RUNNING
    return RUNNING if reply.get("ok", False) else NOT_RUNNING
