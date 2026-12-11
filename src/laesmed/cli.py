"""Kommandolinje: laesmed start | laes | stop | sig TEKST | hent-stemme"""

from __future__ import annotations

import argparse
import logging
import sys

from laesmed import ipc
from laesmed.config import config_path, load_config, voices_dir

STORE_INSTALL_HELP = (
    "LæsMed er installeret fra Microsoft Store. Start ved login slås til i LæsMeds\n"
    "indstillinger, og LæsMed afinstalleres under Indstillinger → Apps i Windows."
)
ALREADY_RUNNING = "LæsMed kører allerede."
OTHER_RUNNING = (
    "En anden udgave af LæsMed kører allerede.\n"
    "Der kan kun køre én ad gangen.\n\n"
    'Luk den først: åbn LæsMeds menu, og vælg "Luk LæsMed".\n'
    "Start så LæsMed igen."
)


def _already_running(state: str) -> int:
    """LæsMed er startet igen, fx fra startmenuen. Der må kun køre én.

    Den, der kører, viser en kort besked, så man kan se, at den er der. Er det en
    anden udgave (som ikke kan styres herfra), forklares det i et vindue.

    Ved login stoppes stille: er to udgaver sat til at starte ved login, kom der
    ellers en besked eller et vindue ved hvert login.
    """
    log = logging.getLogger(__name__)
    from laesmed.platform import started_at_login

    if started_at_login():
        log.info("Startet ved login, men LæsMed kører allerede (%s): stopper stille", state)
        return 0
    if state == ipc.RUNNING:
        try:
            shown = ipc.send({"cmd": "vis"}).get("ok", False)
        except ipc.CONNECT_ERRORS:
            shown = False
        if shown:
            log.info("LæsMed kører allerede: viser den, der kører")
            print(ALREADY_RUNNING)
            return 0
    log.warning("En anden LæsMed kører allerede (%s)", state)
    print(OTHER_RUNNING, file=sys.stderr)
    if sys.stderr is None or not sys.stderr.isatty():  # startet uden konsol, fx fra menuen
        _show_error(OTHER_RUNNING)
    return 1


def _show_error(text: str) -> None:
    """Et lille vindue med teksten (når der ingen konsol er at skrive i)."""
    try:
        from PySide6.QtWidgets import QApplication, QMessageBox
    except ImportError:
        return
    app = QApplication.instance() or QApplication([])  # noqa: F841 - skal leve
    QMessageBox.warning(None, "LæsMed", text)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="laesmed", description="Dansk læse- og skrivehjælp")
    parser.add_argument("-v", "--verbose", action="store_true", help="vis flere detaljer")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_start = sub.add_parser("start", help="start baggrundstjenesten")
    p_start.add_argument(
        "--uden-genveje", action="store_true", help="registrér ikke globale genveje"
    )
    p_start.add_argument(
        "--uden-ikon",
        action="store_true",
        help="vis hverken knaplinjen eller ikoner ved uret (kun genveje)",
    )
    sub.add_parser("laes", help="læs markeret tekst op (eller stop, hvis der læses)")
    sub.add_parser("stop", help="stop oplæsning")
    sub.add_parser("afslut", help="luk LæsMed helt")
    sub.add_parser("dikter", help="start/stop diktering")
    sub.add_parser("skaerm", help="læs tekst fra et udsnit af skærmen")
    sub.add_parser("laes-ord", help="læs ordet under musen")
    sub.add_parser("laes-saetning", help="læs sætningen under musen")
    sub.add_parser("laes-herfra", help="læs fra musen og videre")
    p_cmp = sub.add_parser("sammenlign-modeller", help="test talegenkendelse med din egen stemme")
    p_cmp.add_argument("--fil", help="brug en gemt optagelse i stedet for mikrofonen")
    p_cmp.add_argument("modeller", nargs="*", help="modeller (standard: alle)")
    p_sig = sub.add_parser("sig", help="læs en tekst op")
    p_sig.add_argument("tekst", nargs="+")
    sub.add_parser("hent-stemme", help="hent den valgte stemme")
    sub.add_parser("status", help="vis om tjenesten kører")
    p_inst = sub.add_parser("installer", help="tilføj LæsMed til programmenuen")
    p_inst.add_argument("--autostart", action="store_true", help="start automatisk ved login")
    sub.add_parser("afinstaller", help="fjern LæsMed fra programmenu og autostart")

    args = parser.parse_args(argv)
    # Før logningen: logfilen ligger i datamappen, som måske skal flyttes fra Ordhjælp
    from laesmed import navneskift

    moved = navneskift.move_old_dirs()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        **_log_target(),
    )
    for noisy in ("httpx", "httpx2", "huggingface_hub", "faster_whisper"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    for path in moved:
        logging.getLogger(__name__).info("Flyttede indstillinger fra Ordhjælp til %s", path)
    cfg = load_config()

    if args.cmd == "start":
        state = ipc.running_state()
        if state != ipc.NOT_RUNNING:
            return _already_running(state)
        from laesmed import daemon

        navneskift.move_old_autostart()
        try:
            daemon.run(cfg, hotkeys=not args.uden_genveje, tray=not args.uden_ikon)
        except ipc.AlreadyRunning:  # to starter på samme tid: den anden kom ikke først
            return _already_running(ipc.running_state())
        return 0

    if args.cmd == "hent-stemme":
        from laesmed.tts.piper_engine import ensure_voice

        print(ensure_voice(cfg.voice, voices_dir()))
        return 0

    if args.cmd in ("installer", "afinstaller"):
        from laesmed.platform import is_store_app

        if is_store_app():  # Windows og Microsoft Store installerer og afinstallerer
            print(STORE_INSTALL_HELP, file=sys.stderr)
            return 1

    if args.cmd in ("installer", "afinstaller") and sys.platform == "win32":
        from laesmed.platform.windows.install import WindowsAutostart

        autostart = WindowsAutostart()
        autostart.set_enabled(args.cmd == "installer" and args.autostart)
        print("Autostart ved login:", "til" if autostart.is_enabled() else "fra")
        return 0

    if args.cmd in ("installer", "afinstaller"):
        if not sys.platform.startswith("linux"):
            print("Kun understøttet på Linux og Windows indtil videre", file=sys.stderr)
            return 1
        from laesmed.platform.linux import install

        paths = install.install(args.autostart) if args.cmd == "installer" else install.uninstall()
        for path in paths:
            print(("Installeret: " if args.cmd == "installer" else "Fjernet: ") + str(path))
        return 0

    if args.cmd == "sammenlign-modeller":
        from pathlib import Path

        from laesmed.config import data_dir, whisper_dir
        from laesmed.models.store import move_old_speech_models
        from laesmed.stt import compare

        move_old_speech_models(whisper_dir())

        if args.fil:
            audio = compare.load_wav(Path(args.fil))
        else:
            audio = compare.record_interactively()
            saved = data_dir() / "sammenlign.wav"
            compare.save_wav(audio, saved)
            print(f"Optagelsen er gemt i {saved}")
        compare.compare(audio, args.modeller or compare.DEFAULT_MODELS, whisper_dir())
        return 0

    if args.cmd == "status":
        state = ipc.running_state()
        text = {ipc.RUNNING: "Kører", ipc.OTHER: "En anden udgave af LæsMed kører"}
        print(text.get(state, "Kører ikke"), f"(indstillinger: {config_path()})")
        return 0 if state == ipc.RUNNING else 1

    request: ipc.Request = {"cmd": args.cmd.replace("-", "_")}
    if args.cmd == "sig":
        request["tekst"] = " ".join(args.tekst)
    try:
        reply = ipc.send(request)
    except ipc.CONNECT_ERRORS:
        print("LæsMed kører ikke. Start den med: laesmed start", file=sys.stderr)
        return 1
    if not reply.get("ok"):
        print(reply.get("fejl", "Kunne ikke udføre kommandoen"), file=sys.stderr)
        return 1
    return 0


def _log_target() -> dict:
    """Uden konsol (fx LaesMed.exe fra installeren) skrives loggen i en fil."""
    if sys.stderr is not None:
        return {}
    from logging.handlers import RotatingFileHandler

    from laesmed.config import data_dir

    path = data_dir() / "laesmed.log"
    path.parent.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(path, maxBytes=1_000_000, backupCount=1, encoding="utf-8")
    return {"handlers": [handler]}


if __name__ == "__main__":
    sys.exit(main())
