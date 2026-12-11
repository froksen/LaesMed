"""Vælger den rigtige platformsadapter for det aktuelle styresystem."""

from __future__ import annotations

import logging
import sys

from laesmed.platform.base import (
    Autostart,
    HotkeyProvider,
    InputMethod,
    PlatformNotSupported,
    PointerText,
    ScreenCapture,
    SelectionProvider,
    TextInjector,
    TypingSetup,
)

log = logging.getLogger(__name__)


def get_selection_provider() -> SelectionProvider:
    if sys.platform.startswith("linux"):
        from laesmed.platform.linux.selection import LinuxSelection

        return LinuxSelection()
    if sys.platform == "win32":
        from laesmed.platform.windows.selection import WindowsSelection

        return WindowsSelection()
    raise PlatformNotSupported(f"Markeret tekst understøttes endnu ikke på {sys.platform}")


def get_hotkey_provider() -> HotkeyProvider:
    if sys.platform.startswith("linux"):
        from laesmed.platform.linux.hotkeys import PortalHotkeys

        return PortalHotkeys()
    if sys.platform == "win32":
        from laesmed.platform.windows.hotkeys import WindowsHotkeys

        return WindowsHotkeys()
    raise PlatformNotSupported(f"Globale genveje understøttes endnu ikke på {sys.platform}")


def get_text_injector() -> TextInjector:
    if sys.platform.startswith("linux"):
        from laesmed.platform.linux.inject import PortalKeyboard

        return PortalKeyboard()
    if sys.platform == "win32":
        from laesmed.platform.windows.inject import WindowsKeyboard

        return WindowsKeyboard()
    raise PlatformNotSupported(f"Indsættelse af tekst understøttes endnu ikke på {sys.platform}")


def get_screen_capture() -> ScreenCapture:
    if sys.platform.startswith("linux"):
        from laesmed.platform.linux.screenshot import PortalScreenshot

        return PortalScreenshot()
    if sys.platform == "win32":
        from laesmed.platform.windows.screenshot import WindowsScreenshot

        return WindowsScreenshot()
    raise PlatformNotSupported(f"Skærmbilleder understøttes endnu ikke på {sys.platform}")


def get_pointer_text() -> PointerText:
    if sys.platform.startswith("linux"):
        from laesmed.platform.linux.pointer import LinuxPointerText

        return LinuxPointerText()
    if sys.platform == "win32":
        from laesmed.platform.windows.pointer import WindowsPointerText

        return WindowsPointerText()
    raise PlatformNotSupported(f"Læs under musen understøttes endnu ikke på {sys.platform}")


def is_store_app() -> bool:
    """Kører LæsMed fra en MSIX-pakke (Microsoft Store)? Altid nej uden for Windows."""
    if sys.platform != "win32":
        return False
    from laesmed.platform.windows.store import is_packaged

    return is_packaged()


def other_installation() -> str | None:
    """Er LæsMed også installeret på den anden måde? Giver hvilken, eller None.

    Kun Windows og kun de installerede udgaver (ikke når LæsMed kører fra kildekoden):
    "store" (Microsoft Store) eller "powershell" (install.ps1).
    """
    if sys.platform != "win32":
        return None
    from laesmed.platform.windows import installations

    try:
        if is_store_app():
            return "powershell" if installations.powershell_folder() is not None else None
        if getattr(sys, "frozen", False) and installations.store_installed():
            return "store"
    except OSError:
        log.exception("Kunne ikke se, om LæsMed er installeret to gange")
    return None


# Så længe efter login regnes en start for at være "ved login". Skole-pc'er kan være
# længe om at logge ind, og Windows venter med at starte programmer ved login.
LOGIN_SECONDS = 300


def started_at_login() -> bool:
    """Er LæsMed lige startet ved login (og ikke af brugeren selv)?

    Kun Windows: der kan to udgaver (Store og PowerShell) være sat til at starte ved
    login. På Linux er der kun én udgave.
    """
    if sys.platform != "win32":
        return False
    from laesmed.platform.windows.session import seconds_since_logon

    try:
        seconds = seconds_since_logon()
    except OSError:
        log.exception("Kunne ikke se, hvornår brugeren loggede ind")
        return False
    return seconds is not None and 0 <= seconds < LOGIN_SECONDS


def get_autostart() -> Autostart:
    if sys.platform.startswith("linux"):
        from laesmed.platform.linux.install import LinuxAutostart

        return LinuxAutostart()
    if sys.platform == "win32":
        if is_store_app():  # MSIX-pakken: start ved login er en StartupTask i manifestet
            from laesmed.platform.windows.store import StoreAutostart

            return StoreAutostart()
        from laesmed.platform.windows.install import WindowsAutostart

        return WindowsAutostart()
    raise PlatformNotSupported(f"Autostart understøttes endnu ikke på {sys.platform}")


def migrate_old_autostart() -> None:
    """Flyt autostart og menupunkt fra det gamle navn (Ordhjælp) til LæsMed."""
    if sys.platform.startswith("linux"):
        from laesmed.platform.linux.install import migrate_old_name

        migrate_old_name()
    elif sys.platform == "win32" and not is_store_app():
        from laesmed.platform.windows.install import migrate_old_name

        migrate_old_name()


def get_input_method() -> InputMethod:
    if sys.platform.startswith("linux"):
        from laesmed.platform.linux.ibus import IBusInputMethod

        return IBusInputMethod()
    if sys.platform == "win32":
        from laesmed.platform.windows.typing import WindowsInputMethod

        return WindowsInputMethod()
    raise PlatformNotSupported(f"Ordforslag understøttes endnu ikke på {sys.platform}")


def get_typing_setup() -> TypingSetup | None:
    """Opsætningstjek til ordforslag og læs mens du skriver (None, hvor det ikke findes)."""
    if sys.platform.startswith("linux"):
        from laesmed.platform.linux.ibus import IBusSetup

        return IBusSetup()
    if sys.platform == "win32":
        from laesmed.platform.windows.typing import WindowsTypingSetup

        return WindowsTypingSetup()
    return None


def open_tray_icon_settings() -> bool:
    """Åbn Windows' indstillinger for ikonerne ved uret. False, hvor det ikke findes."""
    if sys.platform == "win32":
        import os

        try:
            os.startfile("ms-settings:taskbar")  # type: ignore[attr-defined]  # noqa: S606
        except OSError:
            return False
        return True
    return False


def pin_window_in_corner(caption: str, margin: int) -> bool:
    """Læg vinduet nederst til højre over opgavelinjen, altid øverst og uden for opgavelinjen.

    Bruges på Wayland, hvor Qt's move(), WindowStaysOnTopHint og Tool ikke virker.
    Virker på KDE Plasma (KWin).
    Returnerer False, hvor det ikke kan lade sig gøre. Venter på
    D-Bus, så kald den ikke fra Qt's hovedtråd.
    """
    if sys.platform.startswith("linux"):
        import asyncio

        from laesmed.platform.linux.kwin_place import pin_in_corner

        try:
            return asyncio.run(pin_in_corner(caption, margin))
        except Exception as exc:  # noqa: BLE001 - placeringen er en hjælp, ikke vigtig
            logging.getLogger(__name__).debug("KWin kunne ikke flytte %s: %s", caption, exc)
            return False
    return False


__all__ = [
    "pin_window_in_corner",
    "open_tray_icon_settings",
    "get_input_method",
    "get_typing_setup",
    "get_autostart",
    "migrate_old_autostart",
    "get_hotkey_provider",
    "get_pointer_text",
    "get_screen_capture",
    "get_selection_provider",
    "get_text_injector",
    "PlatformNotSupported",
]
