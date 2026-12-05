"""Tekstgenkendelse (OCR) med Tesseract og de færdige sprogmodeller (dansk og engelsk).

Kalder tesseract-programmet direkte (ingen ekstra Python-pakker).
Linux:   sudo dnf install tesseract tesseract-langpack-dan tesseract-langpack-eng
Windows: følger med LæsMed (ellers: winget install UB-Mannheim.TesseractOCR).
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

from laesmed.services.screen_read import OcrUnavailable

_LINE_NOISE = re.compile(r"^[\W_]{1,3}$")  # linjer med kun et par tegn/streger


class TesseractOCR:
    def __init__(self, language: str = "dan") -> None:
        """:param language: Tesseracts sprog, fx "dan" eller "dan+eng". Kan skiftes."""
        self.language = language

    @staticmethod
    def available() -> bool:
        return find_tesseract() is not None

    def recognize(self, png: bytes) -> str:
        exe = find_tesseract()
        if exe is None:
            raise OcrUnavailable("Tesseract er ikke installeret")
        result = subprocess.run(
            # --psm 6: én blok tekst – passer godt til et udsnit, eleven har markeret
            [exe, *_tessdata_args(exe), "stdin", "stdout", "-l", self.language, "--psm", "6"],
            input=png,
            capture_output=True,
            timeout=60,
            check=False,
            # Intet sort konsolvindue på Windows, når LæsMed kører uden konsol
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        if result.returncode != 0:
            err = result.stderr.decode("utf-8", errors="replace").strip()
            if "Failed loading language" in err:
                raise OcrUnavailable(f"Sprogpakken '{self.language}' til Tesseract mangler")
            raise RuntimeError(f"Tesseract fejlede: {err}")
        return clean_ocr_text(result.stdout.decode("utf-8", errors="replace"))


def find_tesseract() -> str | None:
    """Tesseract-programmet. På Windows lægger installeren det sjældent i PATH."""
    from laesmed import bundled

    if (exe := bundled.tool("tesseract")) is not None:  # følger med LæsMeds installer
        return str(exe)
    found = shutil.which("tesseract")
    if found or sys.platform != "win32":
        return found
    for base in (
        os.environ.get("PROGRAMFILES"),
        os.environ.get("PROGRAMFILES(X86)"),
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs"),
    ):
        if base:
            candidate = Path(base) / "Tesseract-OCR" / "tesseract.exe"
            if candidate.exists():
                return str(candidate)
    return None


def _tessdata_args(exe: str) -> list[str]:
    """Sprogmodellerne til Tesseract fra LæsMeds installer ligger ved siden af programmet."""
    tessdata = Path(exe).parent / "tessdata"
    from laesmed import bundled

    if bundled.tools_dir() is not None and tessdata.is_dir():
        return ["--tessdata-dir", str(tessdata)]
    return []


def clean_ocr_text(text: str) -> str:
    """Fjern støj-linjer, som OCR ofte finder i kanter og ikoner."""
    lines = [line.strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line and not _LINE_NOISE.match(line))
