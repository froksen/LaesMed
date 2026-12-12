"""Baggrundstjenesten: holder stemmen indlæst og lytter efter genveje, klik og kommandoer."""

from __future__ import annotations

import logging
import os
import signal
import sys
import threading
from collections.abc import Callable

from laesmed import ipc
from laesmed.audio import start_in_background as start_sound_in_background
from laesmed.audio.player import Player
from laesmed.config import Config, data_dir, save_config, voices_dir, whisper_dir
from laesmed.i18n import tr
from laesmed.languages import Language, get_language, speech_model_for, voice_for
from laesmed.platform import (
    PlatformNotSupported,
    get_autostart,
    get_hotkey_provider,
    get_input_method,
    get_pointer_text,
    get_screen_capture,
    get_selection_provider,
    get_text_injector,
    get_typing_setup,
)
from laesmed.platform.base import HotkeyProvider, TextInjector
from laesmed.services.dictation import DictationService
from laesmed.services.language import LanguageService, ensure_usable_language
from laesmed.services.pointer_read import UNITS, PointerReadService
from laesmed.services.read_aloud import ReadAloudService
from laesmed.services.screen_read import ScreenReadService
from laesmed.services.selection_read import SelectionAutoReader
from laesmed.services.word_prediction import WordPredictionService
from laesmed.tts.lazy import LazyVoice
from laesmed.tts.piper_engine import PiperEngine, ensure_voice
from laesmed.tts.switchable import SwitchableVoice

log = logging.getLogger(__name__)

# Kommandoer og genveje til læs under musen -> hvad der skal læses
POINTER_COMMANDS = {f"laes_{unit}": unit for unit in UNITS}
ALREADY_RUNNING_MESSAGE = tr("LæsMed kører allerede. Der kan kun køre én ad gangen.")
TWO_INSTALLS_MESSAGE = tr(
    "LæsMed er installeret to gange på denne computer:\n"
    "fra Microsoft Store og med PowerShell.\n\n"
    "De to kan ikke køre på samme tid, og de har hver deres indstillinger.\n"
    "Behold kun den ene. For de fleste er udgaven fra Microsoft Store\n"
    "den bedste, fordi den opdaterer sig selv.\n\n"
    "Fjern den anden under Indstillinger → Apps → Installerede apps.\n"
    "Begge hedder LæsMed. Udgaven fra PowerShell har udgiveren\n"
    "»Ole Frandsen«, og udgaven fra Microsoft Store har »olefrandsen«."
)
# Så længe venter talegenkendelse, ordliste m.m., efter at knaplinjen er vist. Så får
# brugerfladen computeren for sig selv, mens den tegnes første gang.
LATER_DELAY = 0.5


class Later:
    """Arbejde, der kan vente, til knaplinjen er vist (fx indlæse talegenkendelsen).

    Hvert job kører i sin egen tråd. Bruges det inden (fx diktering lige efter start),
    indlæser tjenesten det selv, når der er brug for det.
    """

    def __init__(self) -> None:
        self._jobs: list[tuple[str, Callable[[], object]]] = []
        self._started = False
        self._lock = threading.Lock()

    def add(self, name: str, job: Callable[[], object]) -> None:
        with self._lock:
            if not self._started:
                self._jobs.append((name, job))
                return
        _start_job(name, job)

    def start(self, delay: float = 0.0) -> None:
        """Start jobbene (efter delay sekunder). Kun første kald tæller."""
        if delay > 0:
            timer = threading.Timer(delay, self.start)
            timer.daemon = True
            timer.start()
            return
        with self._lock:
            if self._started:
                return
            self._started = True
            jobs, self._jobs = self._jobs, []
        for name, job in jobs:
            _start_job(name, job)


def _start_job(name: str, job: Callable[[], object]) -> None:
    def run() -> None:
        try:
            job()
        except Exception:
            log.exception("Fejl i baggrundsarbejdet %s", name)

    threading.Thread(target=run, daemon=True, name=name).start()


def run(cfg: Config, hotkeys: bool = True, tray: bool = True) -> None:
    # Start IPC med det samme, så en ekstra start (fx dobbeltklik i menuen) under
    # første opsætning ser, at LæsMed allerede kører.
    handler: dict[str, Callable[[ipc.Request], ipc.Response]] = {"fn": _handle_while_starting}
    server = ipc.Server(lambda req: handler["fn"](req))
    server.start()
    try:
        if not _ensure_models(cfg, ui=tray):
            log.info("Opsætningen blev afbrudt")
            return
    except BaseException:
        server.close()
        raise
    from laesmed.models.store import ModelStore
    from laesmed.ocr.tesseract import TesseractOCR

    store = ModelStore(voices_dir(), whisper_dir())
    ensure_usable_language(cfg, store)
    lang = get_language(cfg.language)
    later = Later()
    start_sound_in_background()  # PortAudio leder efter lydkort imens
    tts = _make_tts(cfg, lang)  # indlæses i baggrunden med det samme
    selection = get_selection_provider()
    service = ReadAloudService(
        tts=tts,
        player=Player(),
        selection=selection,
        use_clipboard_fallback=cfg.use_clipboard_fallback,
    )
    set_read_on_select = _make_read_on_select(selection, service)
    if cfg.read_on_select_active:
        set_read_on_select(True)
    # Handlinger som kun brugerfladen kan udføre (fx vise markeringsoverlay eller en besked)
    ui_actions: dict[str, Callable[..., None]] = {}
    tell_user = _make_tell_user(cfg, service, ui_actions)
    say_message = _make_say_message(cfg, service, tell_user)
    service.on_nothing_selected = say_message
    engine = None
    dictation = None
    if cfg.dictation_active:
        dictation, engine = _make_dictation(cfg, service, tell_user, lang, later)
    ocr = TesseractOCR(lang.ocr)
    screen = _make_screen_reader(ocr, service, say_message) if cfg.uses_reading else None
    pointer = (
        _make_pointer_reader(service, say_message, later) if cfg.read_at_pointer_active else None
    )
    languages = LanguageService(
        cfg,
        store,
        save_config,
        voice=tts if isinstance(tts, SwitchableVoice) else None,
        load_voice=lambda new: _load_voice(cfg, new),
        transcriber=engine,
        ocr=ocr,
        make_prediction=_make_prediction,
    )
    later.add("ordliste", languages.prediction)  # indlæser ordlisten i egen tråd
    if cfg.needs_voice:
        _add_message_sounds(cfg, service, tts, later)
    later.add("to-installationer", lambda: _warn_two_installations(cfg, ui_actions))
    restart_requested = threading.Event()

    def handle(req: ipc.Request) -> ipc.Response:
        cmd = req.get("cmd")
        if cmd == "ping":
            return {"ok": True}
        if cmd == "laes":
            return {"ok": True, "laeser": service.toggle()}
        if cmd == "sig":
            return {"ok": service.say(str(req.get("tekst", "")))}
        if cmd == "stop":
            service.stop()
            return {"ok": True}
        if cmd == "pause":  # genvej: kan sættes under [genveje] i indstillingsfilen
            return {"ok": True, "pause": service.toggle_pause()}
        if cmd == "forslag":
            if not cfg.prediction_active:  # IBus kører måske kun for at læse op
                return {"ok": True, "forslag": []}
            typed, previous = str(req.get("ord", "")), str(req.get("forrige") or "")
            prediction = languages.prediction()
            words = prediction.suggest(typed, previous) if prediction is not None else []
            return {"ok": True, "forslag": words}
        if cmd == "skrevet":  # fra ordforslag: et ord og/eller en sætning er skrevet færdig
            return {"ok": True, "laeser": _read_while_typing(cfg, service, req)}
        if cmd in POINTER_COMMANDS:
            if pointer is None:
                return {"ok": False, "fejl": "Læs under musen er slået fra i indstillingerne"}
            # Egen tråd: genveje kommer fra portal-tråden, som ikke må vente på AT-SPI
            threading.Thread(
                target=pointer.read, args=(POINTER_COMMANDS[cmd],), daemon=True,
                name="pointer-read",
            ).start()  # fmt: skip
            return {"ok": True}
        if cmd == "laer":
            prediction = languages.prediction()
            if prediction is not None:
                prediction.learn(str(req.get("ord", "")))
            return {"ok": True}
        if cmd == "skaerm":
            action = ui_actions.get("skaerm")
            if action is None:
                return {"ok": False, "fejl": "Læs fra skærmen kræver knaplinjen eller ikonerne"}
            action()
            return {"ok": True}
        if cmd == "skriv":  # til fejlfinding: skriv tekst ind i det aktive program
            if dictation is None:
                return {"ok": False, "fejl": "Diktering er slået fra i indstillingerne"}
            dictation.insert_text(str(req.get("tekst", "")))
            return {"ok": True}
        if cmd == "dikter":
            if dictation is None:
                return {"ok": False, "fejl": "Diktering er slået fra i indstillingerne"}
            return {"ok": True, "tilstand": dictation.toggle().value}
        if cmd == "vis":  # LæsMed er startet igen (fx fra startmenuen): vis at den kører
            show = ui_actions.get("besked")
            if show is not None:
                show(ALREADY_RUNNING_MESSAGE)
            return {"ok": True}
        if cmd == "afslut":
            # Samme vej som Ctrl+C, så både ikon- og baggrundstilstand lukker pænt
            threading.Timer(0.1, _request_shutdown).start()
            return {"ok": True}
        return {"ok": False, "fejl": f"ukendt kommando: {cmd}"}

    handler["fn"] = handle

    hk_holder: list[HotkeyProvider] = []

    def start_hotkeys() -> None:
        # Kører i egen tråd: første gang venter KDE på, at brugeren godkender.
        try:
            hk = get_hotkey_provider()
            bindings = dict(cfg.hotkeys)
            if dictation is None:
                bindings.pop("dikter", None)
            if not cfg.uses_reading:  # kun diktering: ingen genveje til at læse op
                bindings.pop("laes", None)
                bindings.pop("stop", None)
                bindings.pop("pause", None)
            if screen is None:
                bindings.pop("skaerm", None)
            if pointer is None:
                for name in POINTER_COMMANDS:
                    bindings.pop(name, None)
            hk.start(bindings, lambda action: handle({"cmd": action}))
            hk_holder.append(hk)
            log.info("Globale genveje er aktive")
        except Exception as exc:  # noqa: BLE001 - genveje er valgfrie
            log.warning(
                "Globale genveje kunne ikke aktiveres (%s). "
                "Brug knapperne, eller 'laesmed laes' som genvej.",
                exc,
            )

    if hotkeys:
        threading.Thread(target=start_hotkeys, daemon=True, name="hotkey-setup").start()

    input_method = None
    if cfg.typing_help_enabled:  # ordforslag og læs mens du skriver: IBus/tastaturovervågning
        try:
            input_method = get_input_method()
            input_method.start()  # starter også senere af sig selv, hvis IBus mangler nu
        except Exception as exc:  # noqa: BLE001 - ordforslag er valgfrit
            log.warning("Ordforslag er ikke tilgængeligt: %s", exc)
            input_method = None

    def restart() -> None:
        restart_requested.set()
        _request_shutdown()  # luk pænt – derefter startes forfra

    try:
        hooks = _settings_hooks(cfg, tts, service, restart, set_read_on_select) if tray else None
        shown_keys = cfg.hotkeys if hotkeys else None  # uden genveje vises ingen i menuerne
        grammar = _grammar_hooks(cfg, service, selection, dictation) if tray else None
        shown = tray and _run_tray(
            service,
            dictation,
            screen,
            ui_actions,
            hooks,
            shown_keys,
            languages,
            grammar,
            on_started=lambda: later.start(LATER_DELAY),
        )
        if not shown:
            later.start()
            _wait_for_signal()
    finally:
        log.info("Lukker ned")
        _wait_for_voice(tts)
        languages.save()
        if input_method:
            input_method.stop()
        service.stop()
        for hk in hk_holder:
            hk.stop()
        server.close()

    if restart_requested.is_set():
        log.info("Starter forfra med nye indstillinger")
        os.execv(sys.executable, restart_command())


def restart_command(
    executable: str = sys.executable,
    argv: list[str] | None = None,
    frozen: bool = bool(getattr(sys, "frozen", False)),
) -> list[str]:
    """Kommandoen, der starter LæsMed igen med de samme valg."""
    args = sys.argv[1:] if argv is None else argv
    if frozen:  # installeret med Windows-installeren: programmet er selv en .exe
        return [executable, *args]
    # Ellers via "-m laesmed": virker både fra udviklingsmappen og fra RPM-installationen
    return [executable, "-m", "laesmed", *args]


def _make_read_on_select(selection, service: ReadAloudService) -> Callable[[bool], None]:  # noqa: ANN001
    """Læs ved markering. Platformen begynder først at lytte, når det slås til."""
    reader = SelectionAutoReader(service.read_new_selection)
    listening = False

    def set_enabled(enabled: bool) -> None:
        nonlocal listening
        if enabled and not listening:
            listening = selection.on_change(reader.selection_changed)
        reader.enabled = enabled and listening

    return set_enabled


def _settings_hooks(cfg: Config, tts, service: ReadAloudService, restart, set_read_on_select):  # noqa: ANN001, ANN202
    try:
        from laesmed.models.store import ModelStore
        from laesmed.ui.settings import SettingsHooks
    except ImportError:
        return None
    try:
        autostart = get_autostart()
    except PlatformNotSupported:
        autostart = None

    def set_speed(speed: float) -> None:
        tts.speed = speed

    def set_clipboard(enabled: bool) -> None:
        service.use_clipboard_fallback = enabled

    return SettingsHooks(
        config=cfg,
        set_speed=set_speed,
        say=service.say,
        set_clipboard_fallback=set_clipboard,
        set_icon_visible=lambda name, visible: None,  # sættes af brugerfladen
        restart=restart,
        autostart=autostart,
        models=ModelStore(voices_dir(), whisper_dir()),
        set_read_on_select=set_read_on_select,
        typing_setup=get_typing_setup(),
    )


def _grammar_hooks(
    cfg: Config,
    service: ReadAloudService,
    selection,  # noqa: ANN001
    dictation: DictationService | None,
):  # noqa: ANN202
    """Ret teksten: den markerede tekst ind, den rettede tekst tilbage i programmet."""
    try:
        from laesmed.ui.grammar_window import GrammarHooks
    except ImportError:
        return None
    injector: list[TextInjector] = []

    def insert(text: str) -> None:
        log.info("Ret teksten: skriver %d tegn i stedet for det markerede", len(text))
        try:
            if sys.platform == "win32":  # Ctrl+V: Notesblok ødelægger lang tastet tekst
                if not injector:
                    injector.append(get_text_injector())
                injector[0].paste(text)
                return
            if dictation is not None:  # samme adgang til tastaturet som diktering
                dictation.insert_text(text)
                return
            # Først når der skal skrives: på Linux beder det skrivebordet om lov
            if not injector:
                injector.append(get_text_injector())
            injector[0].insert(text)
        except Exception:  # noqa: BLE001 - eleven kan stadig kopiere teksten
            log.exception("Kunne ikke skrive den rettede tekst")

    return GrammarHooks(
        config=cfg,
        save_config=save_config,
        say=service.say if cfg.needs_voice else None,
        insert=lambda text: threading.Thread(target=insert, args=(text,), daemon=True).start(),
        # Linux: current_text (se platform/linux/selection.py). Windows: selected_text
        selected_text=getattr(selection, "current_text", selection.selected_text),
    )


def _handle_while_starting(req: ipc.Request) -> ipc.Response:
    # "vis": startet igen under første opsætning. Opsætningens vindue er allerede fremme.
    if req.get("cmd") in ("ping", "vis"):
        return {"ok": True}
    return {"ok": False, "fejl": "LæsMed gør sig klar – prøv igen om lidt"}


def _ensure_models(cfg: Config, ui: bool) -> bool:
    """Sørg for at de valgte sprogmodeller er hentet. False = brugeren afbrød."""
    from laesmed.models.store import ModelStore, move_old_speech_models

    move_old_speech_models(whisper_dir())  # før tjekket: de gamle mapper tæller ikke
    store = ModelStore(voices_dir(), whisper_dir())
    if ui:
        try:
            from PySide6.QtWidgets import QApplication, QDialog

            from laesmed.ui.model_manager import needs_first_run
            from laesmed.ui.welcome import FirstRunDialog
        except ImportError:
            ui = False
    if not ui:
        return True  # uden brugerflade hentes modellerne automatisk, når de bruges
    if cfg.welcome_done and not needs_first_run(store, cfg):
        return True
    QApplication.instance() or QApplication([])
    try:
        autostart = get_autostart()
    except PlatformNotSupported:
        autostart = None
    dialog = FirstRunDialog(store, cfg, autostart, models_only=cfg.welcome_done)
    return dialog.exec() == QDialog.DialogCode.Accepted


def _read_while_typing(cfg: Config, service: ReadAloudService, req: ipc.Request) -> bool:
    """Læs det netop skrevne op – hvis det er slået til i indstillingerne."""
    sentence = str(req.get("saetning") or "")
    word = str(req.get("ord") or "")
    if sentence and cfg.read_sentence_active:
        return service.say(sentence)
    if word and cfg.read_word_active:
        return service.say(word)
    return False


def _make_tts(cfg: Config, lang: Language):  # noqa: ANN202
    """Stemmen til sproget, eller en stum stemme, hvis den ikke skal bruges."""
    if not cfg.needs_voice:
        from laesmed.tts.silent import SilentTTS

        log.info("Kun diktering med beskeder på skærmen: stemmen indlæses ikke")
        return SilentTTS(cfg.speed)
    return SwitchableVoice(LazyVoice(lambda: _load_voice(cfg, lang), cfg.speed))


def _wait_for_voice(tts) -> None:  # noqa: ANN001
    """Lad stemmen indlæse færdig før nedlukning: ellers kan onnxruntime gå ned."""
    voice = getattr(tts, "voice", None)
    if isinstance(voice, LazyVoice):
        voice.wait(10)


def _load_voice(cfg: Config, lang: Language) -> PiperEngine:
    """Indlæs sprogets stemme (og hent den, hvis den mangler)."""
    voice = voice_for(lang, cfg.voice)
    model = ensure_voice(voice, voices_dir())
    log.info("Indlæser stemmen %s", voice)
    return PiperEngine(model, speed=cfg.speed, word_timing=cfg.show_text_active)


def _make_prediction(code: str) -> WordPredictionService:
    """Ordforslag på sproget: egen ordliste og egne ord i LæsMeds datamappe."""
    from laesmed.ordmotor.languages import word_language

    lang = word_language(code)
    return WordPredictionService(
        data_dir() / lang.lexicon_file, data_dir() / lang.learned_file, language=lang
    )


def _make_tell_user(
    cfg: Config, service: ReadAloudService, ui_actions: dict[str, Callable[..., None]]
) -> Callable[[str], None]:
    """Giv eleven en besked: læst op eller på skærmen, som valgt i indstillingerne."""

    def tell(message: str) -> None:
        show = ui_actions.get("besked")  # sættes af knaplinjen/ikonerne
        # Beskederne er på dansk: på et andet sprog vises de, så stemmen ikke læser dansk
        if show is not None and (not cfg.speaks_messages or not _danish(cfg)):
            show(message)
        elif cfg.needs_voice and _danish(cfg):
            service.say(message)
        elif show is not None:
            show(message)
        else:
            log.info("Besked til eleven: %s", message)

    return tell


def _add_message_sounds(cfg: Config, service: ReadAloudService, tts, later: Later) -> None:  # noqa: ANN001
    """De faste beskeder som færdig lyd, så de siges med det samme (message_sounds.py)."""
    from laesmed.services.message_sounds import MessageSounds, common_messages, known_messages

    sounds = MessageSounds(
        tts.synthesize,
        signature=lambda: (getattr(tts, "voice", tts), tts.speed),  # ny stemme eller tempo
        messages=known_messages(),
    )
    service.message_sounds = sounds
    # Beskederne er på dansk og læses kun op med den danske stemme
    later.add("beskeder", lambda: sounds.prepare(common_messages()) if _danish(cfg) else None)


def _danish(cfg: Config) -> bool:
    return get_language(cfg.language).code == "da"


def _make_say_message(
    cfg: Config, service: ReadAloudService, tell_user: Callable[[str], None]
) -> Callable[[str], None]:
    """Læs en kort besked op (fx "Markér noget tekst først").

    Beskederne er på dansk. Er et andet sprog valgt, vises de på skærmen i stedet, så
    den engelske stemme ikke skal læse dansk.
    """

    def say(message: str) -> None:
        if _danish(cfg):
            service.say(message)
        else:
            tell_user(message)

    return say


def _make_dictation(
    cfg: Config,
    service: ReadAloudService,
    tell_user: Callable[[str], None],
    lang: Language,
    later: Later,
):  # noqa: ANN202
    """Diktering og talegenkendelsen bag den, eller (None, None), hvis det ikke virker."""
    try:
        from laesmed.audio.cues import Cues
        from laesmed.audio.recorder import Recorder
        from laesmed.services.speed_hint import SpeedWatch
        from laesmed.stt.whisper_engine import WhisperEngine

        model = speech_model_for(lang, cfg.dictation_model)
        engine = WhisperEngine(model, whisper_dir(), language=lang.code)
        dictation = DictationService(
            recorder=Recorder(),
            transcriber=SpeedWatch(
                engine,
                tell_user,
                already_shown=lambda: cfg.speed_hint_shown,
                mark_shown=lambda: _mark_speed_hint_shown(cfg),
            ),
            injector=get_text_injector(),
            cues=Cues(),
            before_recording=service.stop,
            tell_user=tell_user,
            use_commands=lambda: cfg.voice_commands_active,  # virker uden genstart
            read_back=_make_read_back(cfg, service),
            language=lambda: get_language(cfg.language).code,  # følger sprogskift
            live=lambda: cfg.live_dictation_active,  # virker uden genstart
            stop_on_silence=lambda: cfg.stop_on_silence_active,  # virker uden genstart
        )
    except Exception as exc:  # noqa: BLE001 - oplæsning skal virke, selv hvis diktering ikke gør
        log.warning("Diktering er ikke tilgængelig: %s", exc)
        return None, None
    # Indlæs modellen i baggrunden, så første diktering går hurtigt
    later.add("whisper-load", lambda: _preload(engine))
    return dictation, engine


def _warn_two_installations(cfg: Config, ui_actions: dict[str, Callable[..., None]]) -> None:
    """Sig én gang, hvis LæsMed er installeret både fra Store og med PowerShell."""
    if cfg.two_installs_shown:
        return
    from laesmed.platform import other_installation

    other = other_installation()
    show = ui_actions.get("vindue")  # sættes af knaplinjen/ikonerne
    if other is None or show is None:
        return
    log.warning("LæsMed er også installeret på en anden måde (%s)", other)
    show(TWO_INSTALLS_MESSAGE)
    cfg.two_installs_shown = True
    try:
        save_config(cfg)
    except OSError:
        log.exception("Kunne ikke gemme indstillingerne")


def _mark_speed_hint_shown(cfg: Config) -> None:
    cfg.speed_hint_shown = True
    try:
        save_config(cfg)
    except OSError:
        log.exception("Kunne ikke gemme indstillingerne")


def _make_read_back(cfg: Config, service: ReadAloudService) -> Callable[[str], bool]:
    """Læs den dikterede tekst op, hvis det er slået til (virker uden genstart)."""

    def read_back(text: str) -> bool:
        return cfg.read_back_dictation_active and service.say(text)

    return read_back


def _preload(engine) -> None:  # noqa: ANN001
    try:
        engine.preload()
    except Exception:
        log.exception("Kunne ikke indlæse talegenkendelse")


def _make_pointer_reader(
    service: ReadAloudService, say_message: Callable[[str], None], later: Later
) -> PointerReadService | None:
    try:
        provider = get_pointer_text()
    except PlatformNotSupported as exc:
        log.warning("Læs under musen er ikke tilgængelig: %s", exc)
        return None
    later.add("pointer-prepare", provider.prepare)
    return PointerReadService(provider, say=say_message, read=service.read_text)


def _make_screen_reader(
    ocr,
    service: ReadAloudService,
    say_message: Callable[[str], None],  # noqa: ANN001
) -> ScreenReadService | None:
    """Læs fra skærmen med tekstgenkendelsen ocr (dens sprog følger det valgte)."""
    if not ocr.available():
        how = (
            "winget install UB-Mannheim.TesseractOCR"
            if sys.platform == "win32"
            else "sudo dnf install tesseract tesseract-langpack-dan tesseract-langpack-eng"
        )
        log.warning("Læs fra skærmen kræver Tesseract: %s", how)
    try:
        capture = get_screen_capture()
    except Exception as exc:  # noqa: BLE001
        log.warning("Læs fra skærmen er ikke tilgængelig: %s", exc)
        return None
    return ScreenReadService(
        capture, ocr, say=say_message, stop_reading=service.stop, read=service.read_text
    )


def _run_tray(
    service: ReadAloudService,
    dictation: DictationService | None,
    screen: ScreenReadService | None,
    ui_actions: dict[str, Callable[..., None]],
    hooks=None,  # noqa: ANN001
    hotkeys: dict[str, str] | None = None,
    languages: LanguageService | None = None,
    grammar=None,  # noqa: ANN001 - GrammarHooks
    on_started: Callable[[], None] | None = None,
) -> bool:
    """Vis knaplinjen eller ikonerne ved uret. False, hvis det ikke kan lade sig gøre."""
    try:
        from laesmed.ui.tray import TrayApp
    except ImportError as exc:
        log.warning("Knapperne er ikke tilgængelige (%s)", exc)
        return False
    from laesmed.config import VIEW_TOOLBAR, VIEW_TRAY

    wants_tray = hooks is not None and hooks.config.view == VIEW_TRAY
    if wants_tray and not TrayApp.available():  # knaplinjen har ikke brug for uret
        log.warning("Skrivebordet har ikke noget område til ikoner ved uret: bruger knaplinjen")
        hooks.config.view = VIEW_TOOLBAR
        wants_tray = False
    where = "ikonet ved uret" if wants_tray else "den blå knap i knaplinjen"
    log.info("LæsMed kører. Markér tekst og klik på %s.", where)
    app = TrayApp(service, dictation, screen, ui_actions, hooks, hotkeys, languages, grammar)
    app.run(on_started=on_started)
    return True


def _request_shutdown() -> None:
    """Luk pænt via SIGTERM-håndteringen (samme vej som Ctrl+C)."""
    if sys.platform == "win32":
        # os.kill på Windows lukker processen brat uden oprydning. raise_signal kalder
        # vores egen håndtering, ligesom SIGTERM gør på Linux.
        signal.raise_signal(signal.SIGTERM)
    else:
        os.kill(os.getpid(), signal.SIGTERM)


def _wait_for_signal() -> None:
    log.info("LæsMed kører uden knapper. Markér tekst og brug genvejen.")
    done = threading.Event()
    signal.signal(signal.SIGINT, lambda *_: done.set())
    signal.signal(signal.SIGTERM, lambda *_: done.set())
    while not done.wait(0.5):  # med tidsgrænse: på Windows afbryder signaler ikke wait()
        pass
