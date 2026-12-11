"""Login-tidspunktet fra Windows (platform/windows/session.py)."""

import ctypes
import sys

import pytest

if sys.platform != "win32":
    pytest.skip("kun Windows", allow_module_level=True)

from laesmed.platform.windows import session  # noqa: E402


def test_struct_has_the_size_windows_expects() -> None:
    assert ctypes.sizeof(session.WTSINFOW) == 216


def test_logged_in_some_time_ago() -> None:
    seconds = session.seconds_since_logon()
    assert seconds is not None and seconds >= 0
