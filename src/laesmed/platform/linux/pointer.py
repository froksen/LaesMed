"""Læs under musen på Linux: find musens position og teksten under den.

Kun KDE Plasma på Wayland: musens position og vinduet under den hentes fra KWin,
og teksten findes med AT-SPI i vinduets egne koordinater.
"""

from __future__ import annotations

import asyncio
import logging

from laesmed.platform.linux import atspi, kwin_pointer
from laesmed.platform.linux.selection import _session_type
from laesmed.services.pointer_read import extract

log = logging.getLogger(__name__)


class LinuxPointerText:
    def prepare(self) -> None:
        """Bed programmerne om at slå tilgængelighed til. Kaldes én gang ved start."""
        try:
            asyncio.run(atspi.enable_accessibility())
        except Exception as exc:  # noqa: BLE001
            log.warning("Kunne ikke slå tilgængelighed til: %s", exc)

    def text_at_pointer(self, unit: str) -> str | None:
        """Kaldes fra en almindelig tråd (ikke fra en kørende asyncio-løkke)."""
        return asyncio.run(self._lookup(unit))

    async def _lookup(self, unit: str) -> str | None:
        with_following = unit == "herfra"
        if _session_type() != "wayland" or not await kwin_pointer.available():
            log.warning("Læs under musen kræver KDE Plasma (KWin) på Wayland")
            return None
        bus = await atspi.connect()
        try:
            api = atspi.Atspi(bus)
            info = await kwin_pointer.locate()
            log.debug("Musen: %s", info)
            frame = await api.frame_for_window(info.pid, info.caption)
            if frame is None:
                return None
            hit = await api.text_at_point(
                frame, info.window_x, info.window_y, atspi.COORD_WINDOW, with_following
            )
        finally:
            bus.disconnect()
        if hit is None:
            return None
        text = extract(hit.text, hit.offset, unit)
        if with_following and hit.following:
            text = " ".join([text, *hit.following])
            text = extract(text, 0, unit)  # samme loft over længden
        return text or None
