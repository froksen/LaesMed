"""Ret teksten (pennen) får markeringen, selv når "læs ved markering" har set den."""

import sys

import pytest

if sys.platform != "linux":
    pytest.skip("kun Linux", allow_module_level=True)

from laesmed.platform.linux import selection as sel  # noqa: E402


@pytest.fixture
def linux(monkeypatch):
    monkeypatch.setattr(sel, "_session_type", lambda: "x11")  # ingen wl-paste-overvågning
    monkeypatch.setattr(sel, "_enable_accessibility", lambda: None)
    return sel.LinuxSelection()


def test_selection_seen_by_read_on_select_is_still_given_to_the_pen(linux, monkeypatch) -> None:
    monkeypatch.setattr(sel, "_run", lambda cmds: "En lang tekst")
    monkeypatch.setattr(sel, "_atspi_selection", lambda: None)
    assert linux.selected_text() == "En lang tekst"  # læs ved markering ser den
    assert linux.selected_text() is None  # nu regnet for brugt
    assert linux.current_text() is None  # og uden AT-SPI kan pennen ikke vide mere
    monkeypatch.setattr(sel, "_atspi_selection", lambda: "En lang tekst")
    assert linux.current_text() == "En lang tekst"  # AT-SPI: markeret lige nu


def test_the_pen_does_not_use_up_the_selection(linux, monkeypatch) -> None:
    monkeypatch.setattr(sel, "_run", lambda cmds: "Han vil spiser.")
    monkeypatch.setattr(sel, "_atspi_selection", lambda: None)
    assert linux.current_text() == "Han vil spiser."
    assert linux.selected_text() == "Han vil spiser."  # læs op virker bagefter
