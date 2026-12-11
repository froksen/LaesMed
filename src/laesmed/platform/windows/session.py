"""Hvornår brugeren loggede ind (Windows' sessionsoplysninger, WTS).

Bruges til at se, om LæsMed er startet ved login. Startes en ekstra LæsMed ved login
(fx når både Store-udgaven og udgaven fra PowerShell er sat til at starte ved
login), skal den stoppe stille. Ellers kom der et vindue ved hvert login.

Store-udgaven startes ved login af Windows (StartupTask) uden argumenter, så den
kan ikke selv se, hvorfor den er startet. Derfor kigges der på login-tidspunktet.
"""

from __future__ import annotations

import ctypes
import functools
from ctypes import wintypes

WTS_CURRENT_SERVER_HANDLE = 0
WTS_CURRENT_SESSION = 0xFFFFFFFF
WTS_SESSION_INFO = 24  # WTSSessionInfo i WTS_INFO_CLASS
FILETIME_PER_SECOND = 10_000_000  # FILETIME tæller i 100 nanosekunder


class WTSINFOW(ctypes.Structure):
    _fields_ = [
        ("State", ctypes.c_int),
        ("SessionId", wintypes.DWORD),
        ("IncomingBytes", wintypes.DWORD),
        ("OutgoingBytes", wintypes.DWORD),
        ("IncomingFrames", wintypes.DWORD),
        ("OutgoingFrames", wintypes.DWORD),
        ("IncomingCompressedBytes", wintypes.DWORD),
        ("OutgoingCompressedBytes", wintypes.DWORD),
        ("WinStationName", wintypes.WCHAR * 32),
        ("Domain", wintypes.WCHAR * 17),
        ("UserName", wintypes.WCHAR * 21),
        ("ConnectTime", ctypes.c_longlong),
        ("DisconnectTime", ctypes.c_longlong),
        ("LastInputTime", ctypes.c_longlong),
        ("LogonTime", ctypes.c_longlong),
        ("CurrentTime", ctypes.c_longlong),
    ]


@functools.cache
def _wtsapi32():  # noqa: ANN202
    dll = ctypes.WinDLL("wtsapi32", use_last_error=True)
    dll.WTSQuerySessionInformationW.argtypes = [
        wintypes.HANDLE,
        wintypes.DWORD,
        ctypes.c_int,
        ctypes.POINTER(ctypes.c_void_p),
        ctypes.POINTER(wintypes.DWORD),
    ]
    dll.WTSQuerySessionInformationW.restype = wintypes.BOOL
    dll.WTSFreeMemory.argtypes = [ctypes.c_void_p]
    return dll


def seconds_since_logon() -> float | None:
    """Sekunder siden brugeren loggede ind, eller None, hvis Windows ikke kan sige det."""
    dll = _wtsapi32()
    buffer = ctypes.c_void_p()
    size = wintypes.DWORD()
    if not dll.WTSQuerySessionInformationW(
        WTS_CURRENT_SERVER_HANDLE,
        WTS_CURRENT_SESSION,
        WTS_SESSION_INFO,
        ctypes.byref(buffer),
        ctypes.byref(size),
    ):
        return None
    try:
        if size.value < ctypes.sizeof(WTSINFOW):
            return None
        info = WTSINFOW.from_address(buffer.value)
        if not info.LogonTime or not info.CurrentTime:
            return None
        return (info.CurrentTime - info.LogonTime) / FILETIME_PER_SECOND
    finally:
        dll.WTSFreeMemory(buffer)
