import os
import subprocess
import sys
import uuid

import pytest

from laesmed import ipc

# En gammel LæsMed i sin egen proces: åbner IPC, lukker den pænt og lever så lidt endnu
OLD_INSTANCE = """
import os, pathlib, time
from laesmed import ipc
ipc.address = lambda: os.environ["TEST_ADRESSE"]
ipc.config_dir = lambda: pathlib.Path(os.environ["TEST_CFG"])
server = ipc.Server(lambda req: {"ok": True, "hvem": "gammel"})
server.start()
time.sleep(0.2)
server.close()
print("lukket", flush=True)
time.sleep(1)
"""


@pytest.fixture
def isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(tmp_path))
    monkeypatch.setattr(ipc, "config_dir", lambda: tmp_path / "cfg")
    if sys.platform == "win32":  # egen named pipe, så en kørende LæsMed ikke forstyrrer
        pipe = rf"\\.\pipe\laesmed-test-{uuid.uuid4().hex}"
        monkeypatch.setattr(ipc, "address", lambda: pipe)
    return tmp_path


@pytest.mark.skipif(sys.platform == "win32", reason="Unix-socket-sti")
def test_roundtrip(isolated) -> None:
    calls = []

    def handler(req):
        calls.append(req)
        return {"ok": True, "ekko": req.get("tekst")}

    assert not ipc.is_running()
    server = ipc.Server(handler)
    server.start()
    try:
        assert ipc.is_running()
        assert ipc.send({"cmd": "sig", "tekst": "hej"}) == {"ok": True, "ekko": "hej"}
        with pytest.raises(RuntimeError):
            ipc.Server(handler)  # kun én instans ad gangen
    finally:
        server.close()
    assert (isolated / "cfg" / "ipc.key").stat().st_mode & 0o777 == 0o600


def test_wrong_key_rejected(isolated) -> None:
    server = ipc.Server(lambda req: {"ok": True})
    server.start()
    try:
        (isolated / "cfg" / "ipc.key").write_bytes(b"forkert")
        assert not ipc.is_running()
    finally:
        server.close()


def test_restart_can_open_address_again(isolated) -> None:
    """Genstart efter nye indstillinger: den nye LæsMed skal kunne åbne adressen.

    Den gamle er en rigtig proces, der lukker IPC pænt, men lever lidt endnu, ligesom
    LæsMed gør, mens Qt og modellerne lukkes. På Windows holder den pipen, til processen
    er væk, og før fik den nye LæsMed så "Adgang nægtet" (WinError 5).
    """
    env = {**os.environ, "TEST_ADRESSE": ipc.address(), "TEST_CFG": str(isolated / "cfg")}
    old = subprocess.Popen(
        [sys.executable, "-c", OLD_INSTANCE], env=env, stdout=subprocess.PIPE, text=True
    )
    try:
        assert old.stdout.readline().strip() == "lukket"
        assert not ipc.is_running()  # den lukkede svarer ikke, selvom processen lever

        new = ipc.Server(lambda req: {"ok": True, "hvem": "ny"})
    finally:
        old.wait(timeout=30)
    new.start()
    try:
        assert ipc.send({"cmd": "ping"})["hvem"] == "ny"
    finally:
        new.close()


@pytest.mark.skipif(sys.platform != "win32", reason="kun Windows (named pipe)")
def test_waits_while_old_instance_shuts_down(isolated, monkeypatch) -> None:
    """Har den gamle LæsMed stadig pipen et øjeblik, venter den nye og prøver igen."""
    real_listener = ipc.Listener
    attempts = []

    def busy_twice(addr, authkey):
        attempts.append(addr)
        if len(attempts) <= 2:
            raise PermissionError(13, "Adgang nægtet")
        return real_listener(addr, authkey=authkey)

    monkeypatch.setattr(ipc, "Listener", busy_twice)
    server = ipc.Server(lambda req: {"ok": True})
    server.start()
    try:
        assert len(attempts) == 3
        assert ipc.is_running()
    finally:
        server.close()


@pytest.mark.skipif(sys.platform != "win32", reason="kun Windows (named pipe)")
def test_running_instance_is_reported(isolated) -> None:
    server = ipc.Server(lambda req: {"ok": True})
    server.start()
    try:
        with pytest.raises(RuntimeError, match="kører allerede"):
            ipc.Server(lambda req: {"ok": True})
    finally:
        server.close()


def test_other_installation_counts_as_running(isolated) -> None:
    """En anden udgave (fx fra Microsoft Store) har sin egen nøgle, men kører stadig.

    Før blev den regnet for "kører ikke". Så prøvede den nye LæsMed at starte og gik
    ned med "Unhandled exception" efter 10 sekunder.
    """
    server = ipc.Server(lambda req: {"ok": True})
    server.start()
    try:
        (isolated / "cfg" / "ipc.key").write_bytes(b"en anden udgave")
        assert ipc.running_state() == ipc.OTHER
        assert not ipc.is_running()  # kan ikke styres herfra
        with pytest.raises(ipc.AlreadyRunning):
            ipc.Server(lambda req: {"ok": True})
    finally:
        server.close()


def test_already_running_is_a_runtime_error() -> None:
    assert issubclass(ipc.AlreadyRunning, RuntimeError)  # gammel kode fanger RuntimeError
