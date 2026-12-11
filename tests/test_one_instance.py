"""Der må kun køre én LæsMed. En ny start viser den, der kører, i stedet for at gå ned."""

import pytest

from laesmed import cli, ipc


@pytest.fixture
def no_window(monkeypatch):
    shown: list[str] = []
    monkeypatch.setattr(cli, "_show_error", shown.append)
    monkeypatch.setattr("laesmed.platform.started_at_login", lambda: False)
    return shown


def test_second_start_asks_the_running_one_to_show_itself(monkeypatch, no_window) -> None:
    sent = []
    monkeypatch.setattr(ipc, "running_state", lambda: ipc.RUNNING)
    monkeypatch.setattr(ipc, "send", lambda req, timeout=5.0: sent.append(req) or {"ok": True})
    monkeypatch.setattr("laesmed.daemon.run", lambda *a, **k: pytest.fail("startede igen"))
    assert cli.main(["start"]) == 0
    assert sent == [{"cmd": "vis"}]
    assert no_window == []


def test_other_installation_is_explained(monkeypatch, no_window) -> None:
    monkeypatch.setattr(ipc, "running_state", lambda: ipc.OTHER)
    monkeypatch.setattr("laesmed.daemon.run", lambda *a, **k: pytest.fail("startede igen"))
    assert cli.main(["start"]) == 1
    assert no_window == [cli.OTHER_RUNNING]  # testens stderr er ikke en konsol


def test_two_starts_at_once_does_not_crash(monkeypatch, no_window) -> None:
    """Den anden når forbi tjekket, men taber kampen om adressen."""
    states = iter([ipc.NOT_RUNNING, ipc.RUNNING])
    monkeypatch.setattr(ipc, "running_state", lambda: next(states))
    monkeypatch.setattr(ipc, "send", lambda req, timeout=5.0: {"ok": True})

    def lose(*_a, **_k):
        raise ipc.AlreadyRunning("LæsMed kører allerede")

    monkeypatch.setattr("laesmed.daemon.run", lose)
    monkeypatch.setattr("laesmed.navneskift.move_old_autostart", lambda: None)
    assert cli.main(["start"]) == 0


def test_running_instance_shows_a_message() -> None:
    from laesmed import daemon

    assert daemon._handle_while_starting({"cmd": "vis"}) == {"ok": True}
    assert "kører allerede" in daemon.ALREADY_RUNNING_MESSAGE


@pytest.mark.parametrize("state", [ipc.RUNNING, ipc.OTHER])
def test_extra_start_at_login_stops_quietly(monkeypatch, no_window, state) -> None:
    """To udgaver sat til at starte ved login: ingen besked eller vindue ved hvert login."""
    sent = []
    monkeypatch.setattr("laesmed.platform.started_at_login", lambda: True)
    monkeypatch.setattr(ipc, "running_state", lambda: state)
    monkeypatch.setattr(ipc, "send", lambda req, timeout=5.0: sent.append(req) or {"ok": True})
    monkeypatch.setattr("laesmed.daemon.run", lambda *a, **k: pytest.fail("startede igen"))
    assert cli.main(["start"]) == 0
    assert sent == [] and no_window == []


def test_started_at_login_only_shortly_after_logon(monkeypatch) -> None:
    import sys

    from laesmed import platform

    if sys.platform != "win32":
        assert not platform.started_at_login()  # kun Windows har to udgaver
        return
    from laesmed.platform.windows import session

    for seconds, expected in ((30.0, True), (299.0, True), (301.0, False), (None, False)):
        monkeypatch.setattr(session, "seconds_since_logon", lambda s=seconds: s)
        assert platform.started_at_login() is expected
