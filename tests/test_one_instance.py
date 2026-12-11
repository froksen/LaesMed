"""Der må kun køre én LæsMed. En ny start viser den, der kører, i stedet for at gå ned."""

import pytest

from laesmed import cli, ipc


@pytest.fixture
def no_window(monkeypatch):
    shown: list[str] = []
    monkeypatch.setattr(cli, "_show_error", shown.append)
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
