"""LæsMed som MSIX-pakke (Microsoft Store).

En MSIX-pakke er installeret anderledes end med Setup.exe:

* Start ved login kan ikke skrives i registreringsdatabasen (HKCU\\...\\Run): Windows
  omdirigerer pakkens skrivninger dertil. Pakken har i stedet en "StartupTask" i sit
  manifest (packaging/windows/store/AppxManifest.xml.in), som slås til og fra her.
* Windows og Microsoft Store installerer og afinstallerer, så kommandoerne
  "installer" og "afinstaller" bruges ikke.

StartupTask er en WinRT-klasse. Den kaldes direkte gennem Windows' egen combase.dll med
ctypes, ikke med pywinrt. pywinrt har en usigneret DLL (_winrt.pyd), som Smart App
Control blokerer, og så virkede start ved login ikke.

Modulet kan importeres på Linux: Windows' DLL'er indlæses først ved brug.
"""

from __future__ import annotations

import enum
import functools
import logging
import sys
import threading
import time
import uuid
from collections.abc import Callable
from typing import Any, Protocol

from laesmed.i18n import tr

log = logging.getLogger(__name__)

# Skal passe med TaskId i AppxManifest.xml.in
STARTUP_TASK_ID = "LaesMedStart"

ERROR_INSUFFICIENT_BUFFER = 122
APPMODEL_ERROR_NO_PACKAGE = 15700

BLOCKED_BY_USER = tr(
    "Start ved login er slået fra i Windows' indstillinger. Slå det til under\n"
    "Indstillinger → Apps → Start."
)
BLOCKED_BY_POLICY = tr("Start ved login er slået fra af skolens eller computerens administrator.")
UNAVAILABLE = tr(
    "LæsMed kan ikke ændre start ved login lige nu.\n"
    "Slå det til eller fra i Windows under Indstillinger → Apps → Start."
)


class StartupState(enum.IntEnum):
    """Samme tal som Windows.ApplicationModel.StartupTaskState."""

    DISABLED = 0
    DISABLED_BY_USER = 1
    ENABLED = 2
    DISABLED_BY_POLICY = 3
    ENABLED_BY_POLICY = 4


ENABLED_STATES = (StartupState.ENABLED, StartupState.ENABLED_BY_POLICY)


def is_packaged(get_full_name: Callable[[], int] | None = None) -> bool:
    """Kører LæsMed fra en MSIX-pakke (fx installeret fra Microsoft Store)?"""
    if get_full_name is None:
        if sys.platform != "win32":
            return False
        return _is_packaged_cached()
    return get_full_name() != APPMODEL_ERROR_NO_PACKAGE


@functools.cache
def _is_packaged_cached() -> bool:
    return is_packaged(_package_full_name_status)


def _package_full_name_status() -> int:
    """GetCurrentPackageFullName med en tom buffer: fejlkoden siger, om der er en pakke."""
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32")
    get_name = getattr(kernel32, "GetCurrentPackageFullName", None)
    if get_name is None:  # meget gammel Windows: ingen pakker
        return APPMODEL_ERROR_NO_PACKAGE
    length = wintypes.UINT(0)
    return int(get_name(ctypes.byref(length), None))


class StartupTasks(Protocol):
    """Den del af WinRT's StartupTask, LæsMed bruger (kan erstattes i tests)."""

    def state(self) -> StartupState: ...
    def request_enable(self) -> StartupState: ...
    def disable(self) -> None: ...


class StoreAutostart:
    """Start ved login for MSIX-pakken via dens StartupTask."""

    def __init__(self, tasks: StartupTasks | None = None) -> None:
        self._tasks = tasks or WinRTStartupTask()

    def is_enabled(self) -> bool:
        return self._ask(self._tasks.state) in ENABLED_STATES

    def set_enabled(self, enabled: bool) -> None:
        if not enabled:
            if self._ask(self._tasks.state) != StartupState.ENABLED_BY_POLICY:
                self._ask(self._tasks.disable)
            return
        state = self._ask(self._tasks.request_enable)
        if state == StartupState.DISABLED_BY_USER:
            raise OSError(BLOCKED_BY_USER)  # kun brugeren kan slå det til igen
        if state == StartupState.DISABLED_BY_POLICY:
            raise OSError(BLOCKED_BY_POLICY)

    @staticmethod
    def _ask(call: Callable[[], Any]) -> Any:
        """Kald Windows. Fejler det, skrives årsagen i loggen, og eleven får en forklaring."""
        try:
            return call()
        except OSError as exc:
            log.warning("Start ved login: %s", exc)
            raise OSError(UNAVAILABLE) from exc


# -- WinRT gennem combase.dll ------------------------------------------------------------
# Grænsefladerne er læst fra Windows' metadata (Windows.ApplicationModel.winmd).
# Pladserne i vtabellen: IUnknown fylder 0-2 og IInspectable 3-5.
STARTUP_TASK_CLASS = "Windows.ApplicationModel.StartupTask"
IID_STARTUP_TASK_STATICS = "ee5b60bd-a148-41a7-b26e-e8b88a1e62f8"
IID_ASYNC_INFO = "00000036-0000-0000-c000-000000000046"

QUERY_INTERFACE = 0
RELEASE = 2
STATICS_GET_ASYNC = 7  # GetForCurrentPackageAsync er 6
TASK_REQUEST_ENABLE_ASYNC = 6
TASK_DISABLE = 7
TASK_GET_STATE = 8
ASYNC_GET_RESULTS = 8  # IAsyncOperation<T>: put_Completed 6, get_Completed 7
ASYNC_INFO_GET_STATUS = 7
ASYNC_INFO_GET_ERROR_CODE = 8

ASYNC_STARTED, ASYNC_COMPLETED, ASYNC_CANCELED, ASYNC_ERROR = 0, 1, 2, 3
RO_INIT_MULTITHREADED = 1
RPC_E_CHANGED_MODE = -2147417850  # 0x80010106: tråden har allerede en anden lejlighed
ASYNC_TIMEOUT = 30.0  # sekunder


def _run(work: Callable[[], Any]) -> Any:
    """Kør WinRT-kald i en egen tråd med sin egen COM-lejlighed (MTA).

    Qt's hovedtråd er en STA, og portalens tråd har en asyncio-løkke. En egen tråd
    påvirker ingen af dem. Alle fejl bliver til OSError.
    """
    result: dict[str, Any] = {}

    def thread_main() -> None:
        try:
            result["value"] = work()
        except BaseException as exc:  # noqa: BLE001 - sendes videre til kalderen
            result["error"] = exc

    thread = threading.Thread(target=thread_main, name="startup-task", daemon=True)
    thread.start()
    thread.join()
    if "error" in result:
        error = result["error"]
        if isinstance(error, OSError):
            raise error
        raise OSError(f"StartupTask fejlede: {error}") from error
    return result.get("value")


@functools.cache
def _combase():  # noqa: ANN202
    import ctypes
    from ctypes import wintypes

    dll = ctypes.WinDLL("combase")
    dll.RoInitialize.argtypes = [ctypes.c_int]
    dll.RoInitialize.restype = ctypes.c_long
    dll.RoUninitialize.argtypes = []
    dll.RoUninitialize.restype = None
    dll.WindowsCreateString.argtypes = [
        wintypes.LPCWSTR,
        ctypes.c_uint32,
        ctypes.POINTER(ctypes.c_void_p),
    ]
    dll.WindowsCreateString.restype = ctypes.c_long
    dll.WindowsDeleteString.argtypes = [ctypes.c_void_p]
    dll.WindowsDeleteString.restype = ctypes.c_long
    dll.RoGetActivationFactory.argtypes = [
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_void_p),
    ]
    dll.RoGetActivationFactory.restype = ctypes.c_long
    return dll


def _check(hresult: int, what: str) -> None:
    if hresult < 0:
        raise OSError(f"{what} fejlede (HRESULT 0x{hresult & 0xFFFFFFFF:08X})")


def _guid(text: str):  # noqa: ANN202
    import ctypes

    return (ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID(text).bytes_le)


def _vtable(obj: int):  # noqa: ANN202
    import ctypes

    return ctypes.cast(
        ctypes.c_void_p(obj), ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))
    ).contents


def _method(obj: int, slot: int, *argtypes: Any) -> Callable[..., int]:
    """Metode nummer slot i COM-objektets vtabel, klar til at kalde (objektet sættes først)."""
    import ctypes

    function = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *argtypes)(_vtable(obj)[slot])
    return lambda *args: function(obj, *args)


def _release(obj: int | None) -> None:
    import ctypes

    if obj:
        ctypes.WINFUNCTYPE(ctypes.c_ulong, ctypes.c_void_p)(_vtable(obj)[RELEASE])(obj)


def _wait(operation: int, what: str) -> None:
    """Vent på en IAsyncOperation ved at spørge dens IAsyncInfo om status."""
    import ctypes

    info = ctypes.c_void_p()
    query = _method(operation, QUERY_INTERFACE, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p))
    _check(query(ctypes.byref(_guid(IID_ASYNC_INFO)), ctypes.byref(info)), f"{what} (IAsyncInfo)")
    try:
        status = ctypes.c_int(ASYNC_STARTED)
        get_status = _method(info.value, ASYNC_INFO_GET_STATUS, ctypes.POINTER(ctypes.c_int))
        deadline = time.monotonic() + ASYNC_TIMEOUT
        while True:
            _check(get_status(ctypes.byref(status)), what)
            if status.value != ASYNC_STARTED:
                break
            if time.monotonic() > deadline:
                raise OSError(f"{what} svarede ikke inden for {ASYNC_TIMEOUT:.0f} sekunder")
            time.sleep(0.01)
        if status.value == ASYNC_ERROR:
            code = ctypes.c_long()
            _method(info.value, ASYNC_INFO_GET_ERROR_CODE, ctypes.POINTER(ctypes.c_long))(
                ctypes.byref(code)
            )
            _check(code.value if code.value < 0 else -1, what)
        if status.value == ASYNC_CANCELED:
            raise OSError(f"{what} blev afbrudt")
    finally:
        _release(info.value)


class _Apartment:
    """RoInitialize og RoUninitialize for den aktuelle tråd."""

    def __enter__(self) -> None:
        hresult = _combase().RoInitialize(RO_INIT_MULTITHREADED)
        self._owns = hresult >= 0  # S_OK eller S_FALSE: så skal vi også afslutte
        if hresult < 0 and hresult != RPC_E_CHANGED_MODE:
            _check(hresult, "RoInitialize")

    def __exit__(self, *exc: object) -> None:
        if self._owns:
            _combase().RoUninitialize()


def _hstring(text: str):  # noqa: ANN202
    import ctypes

    handle = ctypes.c_void_p()
    _check(
        _combase().WindowsCreateString(text, len(text), ctypes.byref(handle)), "WindowsCreateString"
    )
    return handle


def _startup_task() -> int:
    """StartupTask.GetAsync(STARTUP_TASK_ID): et IStartupTask-objekt, som skal frigives."""
    import ctypes

    combase = _combase()
    statics = ctypes.c_void_p()
    name = _hstring(STARTUP_TASK_CLASS)
    try:
        iid = _guid(IID_STARTUP_TASK_STATICS)
        hresult = combase.RoGetActivationFactory(name, ctypes.byref(iid), ctypes.byref(statics))
        _check(hresult, "RoGetActivationFactory(StartupTask)")
    finally:
        combase.WindowsDeleteString(name)

    operation = ctypes.c_void_p()
    task_id = _hstring(STARTUP_TASK_ID)
    try:
        get_async = _method(
            statics.value, STATICS_GET_ASYNC, ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)
        )
        _check(get_async(task_id, ctypes.byref(operation)), "StartupTask.GetAsync")
        _wait(operation.value, "StartupTask.GetAsync")
        task = ctypes.c_void_p()
        get_results = _method(operation.value, ASYNC_GET_RESULTS, ctypes.POINTER(ctypes.c_void_p))
        _check(get_results(ctypes.byref(task)), "StartupTask.GetAsync")
        if not task.value:
            raise OSError(f"Pakken har ingen StartupTask med id {STARTUP_TASK_ID}")
        return task.value
    finally:
        combase.WindowsDeleteString(task_id)
        _release(operation.value)
        _release(statics.value)


def _with_task(action: Callable[[int], Any]) -> Any:
    """Hent pakkens StartupTask i en egen tråd og kør action med den."""

    def work() -> Any:
        with _Apartment():
            task = _startup_task()
            try:
                return action(task)
            finally:
                _release(task)

    return _run(work)


class WinRTStartupTask:
    """Windows.ApplicationModel.StartupTask (virker kun inde fra MSIX-pakken)."""

    def state(self) -> StartupState:
        import ctypes

        def get(task: int) -> int:
            value = ctypes.c_int()
            get_state = _method(task, TASK_GET_STATE, ctypes.POINTER(ctypes.c_int))
            _check(get_state(ctypes.byref(value)), "StartupTask.State")
            return value.value

        return StartupState(_with_task(get))

    def request_enable(self) -> StartupState:
        import ctypes

        def enable(task: int) -> int:
            what = "StartupTask.RequestEnableAsync"
            operation = ctypes.c_void_p()
            request = _method(task, TASK_REQUEST_ENABLE_ASYNC, ctypes.POINTER(ctypes.c_void_p))
            _check(request(ctypes.byref(operation)), what)
            try:
                _wait(operation.value, what)
                value = ctypes.c_int()
                get_results = _method(
                    operation.value, ASYNC_GET_RESULTS, ctypes.POINTER(ctypes.c_int)
                )
                _check(get_results(ctypes.byref(value)), what)
                return value.value
            finally:
                _release(operation.value)

        return StartupState(_with_task(enable))

    def disable(self) -> None:
        _with_task(lambda task: _check(_method(task, TASK_DISABLE)(), "StartupTask.Disable"))
