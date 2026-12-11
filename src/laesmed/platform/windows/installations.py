"""Er LæsMed installeret to gange (fra Microsoft Store og med PowerShell)?

De to udgaver kan ikke køre på samme tid, og de har hver deres indstillinger (Store-
udgavens filer ligger et andet sted, se config.py). Er begge sat til at starte ved
login, starter kun den ene. Så får brugeren én gang at vide, at den ene bør fjernes.

* Udgaven fra PowerShell (packaging/windows/install.ps1) skriver sig ind under
  HKCU\\...\\Uninstall\\LaesMed med programmappen i InstallLocation.
* Udgaven fra Store findes med GetPackagesByPackageFamily og pakkens familienavn.

Modulet kan importeres på Linux: Windows' DLL'er indlæses først ved brug.
"""

from __future__ import annotations

import functools
import hashlib
import logging
from pathlib import Path

log = logging.getLogger(__name__)

# Skal passe med packaging/windows/store/identitet.toml (tjekkes af en test)
STORE_NAME = "olefrandsen.LsMed"
STORE_PUBLISHER = "CN=A2BDF8BB-F362-429D-8E38-9399D77988A2"
UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\LaesMed"
EXE_NAME = "LaesMed.exe"
ERROR_INSUFFICIENT_BUFFER = 122  # svaret, når der findes mindst én pakke

_BASE32 = "0123456789abcdefghjkmnpqrstvwxyz"  # Crockfords, som Windows bruger her


def publisher_hash(publisher: str) -> str:
    """Den del af familienavnet, Windows regner ud fra udgiveren (13 tegn)."""
    digest = hashlib.sha256(publisher.encode("utf-16-le")).digest()[:8]
    bits = "".join(f"{byte:08b}" for byte in digest) + "0"  # 64 bit -> 13 x 5
    return "".join(_BASE32[int(bits[i : i + 5], 2)] for i in range(0, 65, 5))


STORE_FAMILY = f"{STORE_NAME}_{publisher_hash(STORE_PUBLISHER)}"


@functools.cache
def _get_packages():  # noqa: ANN202
    import ctypes
    from ctypes import wintypes

    func = ctypes.WinDLL("kernel32").GetPackagesByPackageFamily
    func.argtypes = [
        wintypes.LPCWSTR,
        ctypes.POINTER(wintypes.UINT),
        ctypes.c_void_p,
        ctypes.POINTER(wintypes.UINT),
        ctypes.c_void_p,
    ]
    func.restype = wintypes.LONG
    return func


def store_installed() -> bool:
    """Er udgaven fra Microsoft Store installeret for denne bruger?"""
    import ctypes
    from ctypes import wintypes

    count, length = wintypes.UINT(0), wintypes.UINT(0)
    result = _get_packages()(STORE_FAMILY, ctypes.byref(count), None, ctypes.byref(length), None)
    return result in (0, ERROR_INSUFFICIENT_BUFFER) and count.value > 0


def powershell_folder() -> Path | None:
    """Mappen med udgaven fra PowerShell, hvis den er installeret."""
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as key:
            folder, _ = winreg.QueryValueEx(key, "InstallLocation")
    except OSError:
        return None
    path = Path(str(folder))
    return path if (path / EXE_NAME).is_file() else None
