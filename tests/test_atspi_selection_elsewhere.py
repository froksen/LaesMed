"""Ret teksten: er LæsMeds eget vindue aktivt, hentes markeringen i et andet program."""

import asyncio
import sys

import pytest

if sys.platform != "linux":
    pytest.skip("kun Linux", allow_module_level=True)

from laesmed.platform.linux import atspi  # noqa: E402

OWN, WRITER, HIDDEN = (
    atspi.Ref(":1.1", "/app"),
    atspi.Ref(":1.2", "/app"),
    atspi.Ref(":1.3", "/app"),
)


class FakeAtspi(atspi.Atspi):
    def __init__(self) -> None:  # ingen bus
        pass

    async def applications(self):
        return [OWN, HIDDEN, WRITER]

    async def pid(self, app):
        return {":1.1": 100, ":1.2": 200, ":1.3": 300}[app.bus_name]

    async def frames(self, app):
        return [app]

    async def _safe_states(self, ref):
        return [] if ref is HIDDEN else [1 << atspi.STATE_SHOWING]  # bitmaske

    async def _safe_name(self, ref):
        return {":1.1": "LæsMed", ":1.2": "Writer", ":1.3": "Skjult"}[ref.bus_name]

    async def selected_text(self, frame):
        return {":1.1": "", ":1.2": "Han vil spiser.", ":1.3": "skjult tekst"}[frame.bus_name]


def test_selection_in_another_program_is_found() -> None:
    found = asyncio.run(FakeAtspi().selection_elsewhere(own_pid=100))
    assert found == ("Han vil spiser.", "Writer")  # ikke LæsMed og ikke skjulte vinduer


def test_nothing_selected_elsewhere() -> None:
    class Nothing(FakeAtspi):
        async def selected_text(self, frame):
            return ""

    assert asyncio.run(Nothing().selection_elsewhere(own_pid=100)) is None
