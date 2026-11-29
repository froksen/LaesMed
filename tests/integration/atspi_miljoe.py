"""Fælles hjælp til AT-SPI-testene: en privat D-Bus med AT-SPI og et GTK-testvindue."""

import os
import shutil
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

import pytest

APP = Path(__file__).with_name("gtk_text_window.py")
BUS_LAUNCHER = "/usr/libexec/at-spi-bus-launcher"
REGISTRYD = "/usr/libexec/at-spi2-registryd"

# Musens placering (i vinduets koordinater) over ordet "var" i første afsnit og
# "Næste" i andet
OVER_VAR = (150, 20)
OVER_NAESTE = (40, 60)


def system_python() -> str:
    for name in ("python3", "python3.13", "python3.12", "python3.11"):
        for exe in (f"/usr/bin/{name}", shutil.which(name)):
            if exe and Path(exe).exists() and exe != sys.executable:
                ok = subprocess.run([exe, "-c", "import gi"], capture_output=True).returncode
                if ok == 0:
                    return exe
    pytest.skip("systemets python3-gobject mangler")


def private_bus(env: dict[str, str] | None = None) -> dict[str, str]:
    """Starter en privat sessions-bus og giver dens adresse og pid.

    Bruger dbus-daemon direkte og ikke dbus-launch, som hører til X11.
    """
    out = subprocess.run(
        ["dbus-daemon", "--session", "--fork", "--print-address=1", "--print-pid=1"],
        capture_output=True,
        text=True,
        env=env,
        check=True,
    ).stdout.split()
    return {"DBUS_SESSION_BUS_ADDRESS": out[0], "DBUS_SESSION_BUS_PID": out[1]}


def stop_bus(bus: dict[str, str]) -> None:
    if bus.get("DBUS_SESSION_BUS_PID"):
        subprocess.run(["kill", bus["DBUS_SESSION_BUS_PID"]], check=False)


@contextmanager
def atspi_with_window(env: dict[str, str], app_env: dict[str, str]):
    """Sætter os.environ til `env`, starter AT-SPI og GTK-vinduet og giver vinduets pid.

    `app_env` er de ekstra variabler, kun GTK-vinduet skal have (fx hvilken skærm).
    """
    old = {k: os.environ.get(k) for k in env}
    os.environ.update(env)
    procs: list[subprocess.Popen] = []
    try:
        quiet = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
        procs.append(subprocess.Popen([BUS_LAUNCHER, "--launch-immediately"], **quiet))
        time.sleep(1)
        # Start registret selv. Ellers forsøger bussen at starte det via systemd,
        # som hører til brugerens rigtige session og ikke kender den private bus.
        procs.append(subprocess.Popen([REGISTRYD], **quiet))
        time.sleep(1)
        from laesmed.platform.linux.pointer import LinuxPointerText

        LinuxPointerText().prepare()  # slå tilgængelighed til, før vinduet åbnes
        app = subprocess.Popen([system_python(), str(APP)], env={**os.environ, **app_env}, **quiet)
        procs.append(app)
        time.sleep(2)
        yield app.pid
    finally:
        for proc in reversed(procs):
            proc.terminate()
        for key, value in old.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
