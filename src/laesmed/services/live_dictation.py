"""Genkend talen i bidder, mens der optages, så teksten kommer hurtigt ved stop.

Uden: hele optagelsen genkendes, når man klikker stop. Med en præcis model på en
almindelig computer venter man så omtrent lige så længe, som man har talt.

Med: når man har talt et stykke tid og holder en lille pause, genkendes det, man har
sagt indtil da, i baggrunden. Ved stop er der kun det sidste stykke tilbage. Der
skæres kun i pauser, så ord ikke deles.

Whisper regner altid på 30 sekunder ad gangen, også når bidden er kortere. Små bidder
koster derfor næsten lige så meget som en hel optagelse, og så kan baggrunden ikke
følge med (målt december 2026: fire bidder á 4 s gjorde ventetiden med "Dansk –
præcis" dobbelt så lang). Derfor er bidderne mindst MIN_PIECE sekunder, og længere på
en langsom computer (PIECE_PER_COST). Korte dikteringer er dermed uændrede.

Målt på en hurtig pc (12 kerner) med oplæst tale i realtid, ventetid efter stop
uden/med:
  Dansk – hurtig, 17 s tale: 1,7 / 1,2 s.   34 s tale: 3,1 / 1,1 s.
  Dansk – præcis, 17 s tale: 4,9 / 4,9 s.   35 s tale: 17,8 / 9,4 s.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable

import numpy as np

log = logging.getLogger(__name__)

SAMPLE_RATE = 16000
POLL = 0.5  # sekunder mellem hvert kig på optagelsen
MIN_PIECE = 12.0  # sekunder: kortere bidder koster for meget (se øverst)
# En bid skal være mindst så mange gange længere end tiden, den forrige tog at genkende.
# Ellers når baggrunden ikke at blive færdig, før næste bid er klar.
PIECE_PER_COST = 3.0
MAX_PIECE = 25.0  # sekunder: så skæres i den længste pause (Whisper tager 30 s ad gangen)
PAUSE_MS = 500  # en pause på mindst så længe er et sted, der må skæres
MIN_TAIL = 0.4  # sekunder: et sidste stykke kortere end dette er ikke tale
# Pauser i en bid kortes ned til så mange sekunder, før den sendes til Whisper.
# faster-whispers egen stilhedsfjerner (vad_filter) fik Whisper til af og til at springe
# første sætning i en bid over (målt december 2026: 4-6 ud af 15 forsøg med "Dansk –
# hurtig"). Lange pauser fjernes alligevel, så Whisper ikke finder på tekst i stilheden.
KEEP_PAUSE = 0.6
SPEECH_PAD = 0.2  # sekunder lyd med før og efter hvert stykke tale

# Lyd fra et sted i optagelsen og frem: audio_since(prøve) -> lyd
AudioSince = Callable[[int], np.ndarray]
# Genkend lyd uden at fjerne stilhed: transcribe(lyd) -> tekst
Transcribe = Callable[[np.ndarray], str]
# Steder i lyden med tale: [(start, slut), ...] i lydprøver
FindSpeech = Callable[[np.ndarray], list[tuple[int, int]]]


def find_speech(audio: np.ndarray) -> list[tuple[int, int]]:
    """Silero-VAD fra faster-whisper (den samme, som fjerner stilhed i genkendelsen)."""
    from faster_whisper.vad import VadOptions, get_speech_timestamps

    options = VadOptions(min_silence_duration_ms=PAUSE_MS, speech_pad_ms=100)
    return [(s["start"], s["end"]) for s in get_speech_timestamps(audio, options)]


def join_pieces(texts: list[str], before: str = "") -> str:
    """Sæt bidderne sammen. Efter punktum begynder næste bid med stort bogstav.

    `before`: teksten, der allerede er skrevet ind (så første bid kan få stort bogstav).

    Whisper ved ikke, hvad der kom før bidden. Den kan få det at vide (initial_prompt),
    men med de danske modeller fik det hele sætninger til at forsvinde (december 2026).
    """
    result = ""
    for text in (t for t in texts if t):
        previous = result or before
        if previous and previous[-1] in ".!?" and text[0].islower():
            text = text[0].upper() + text[1:]
        result = f"{result} {text}" if result else text
    return result


def cut_point(
    audio: np.ndarray, speech: list[tuple[int, int]], min_piece: float = MIN_PIECE
) -> int | None:
    """Hvor der kan skæres (lydprøve), eller None, hvis der skal ventes på mere.

    Der skæres midt i den sidste pause efter min_piece sekunder. Er der ingen pause,
    og er stykket over MAX_PIECE, skæres i den længste pause. Uden tale overhovedet
    smides stilheden væk (bortset fra et lille stykke, hvor tale kan være på vej).
    """
    n = len(audio)
    min_samples = int(min_piece * SAMPLE_RATE)
    pause = int(PAUSE_MS / 1000 * SAMPLE_RATE)
    if n < min_samples:
        return None
    if not speech:
        return n - pause
    # Pauser: mellem tale og tale, og efter den sidste tale, hvis den er lang nok
    gaps = [(end, start) for (_, end), (start, _) in zip(speech, speech[1:], strict=False)]
    if n - speech[-1][1] >= pause:
        gaps.append((speech[-1][1], n))
    cuts = [(a + b) // 2 for a, b in gaps if (a + b) // 2 >= min_samples]
    if cuts:
        return cuts[-1]
    if n >= MAX_PIECE * SAMPLE_RATE and gaps:
        a, b = max(gaps, key=lambda gap: gap[1] - gap[0])
        return (a + b) // 2
    if n >= MAX_PIECE * SAMPLE_RATE:
        return n - pause  # tale uden pauser i 25 s: skær alligevel
    return None


class LiveTranscription:
    """Følger én optagelse. start() når optagelsen begynder, finish() ved stop.

    Med `on_piece` skrives hver bid ind, så snart den er genkendt, mens der stadig
    tales. finish() giver så kun det, der ikke er skrevet endnu.
    """

    def __init__(
        self,
        transcribe: Transcribe,
        audio_since: AudioSince,
        speech: FindSpeech | None = None,
        poll: float | None = None,
        on_piece: Callable[[str], None] | None = None,
    ) -> None:
        self._on_piece = on_piece
        self._delivered = ""  # det sidste, on_piece fik (til stort bogstav efter punktum)
        self._transcribe = transcribe
        self._audio_since = audio_since
        self._speech = speech or find_speech
        self._poll = POLL if poll is None else poll
        self._min_piece = MIN_PIECE
        self._clock = time.monotonic
        self._done = 0  # lydprøver, der er genkendt
        self._texts: list[str] = []
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, daemon=True, name="diktering-undervejs")
        self._thread.start()

    def finish(self, audio: np.ndarray) -> str:
        """Optagelsen er slut (hele lyden). Genkend resten og giv hele teksten."""
        self._stop.set()
        if self._thread is not None:
            self._thread.join()  # en bid, der er i gang, skal genkendes færdig
        rest = audio[self._done :]
        if len(rest) >= MIN_TAIL * SAMPLE_RATE:
            self._texts.append(self._recognise(rest))
        return join_pieces(self._texts, before=self._delivered)

    def _run(self) -> None:
        while not self._stop.wait(self._poll):
            try:
                audio = self._audio_since(self._done)
                speech = self._speech(audio)
                point = cut_point(audio, speech, self._min_piece)
                if point is None:
                    continue
                if not any(start < point for start, _ in speech):
                    text = ""  # kun stilhed
                else:
                    began = self._clock()
                    within = [(a, min(b, point)) for a, b in speech if a < point]
                    text = self._recognise(audio[:point], within)
                    cost = self._clock() - began
                    self._min_piece = max(MIN_PIECE, PIECE_PER_COST * cost)
            except Exception:  # noqa: BLE001 - finish genkender så resten på én gang
                log.exception("Kunne ikke genkende undervejs")
                return
            self._done += point
            log.debug("Genkendt undervejs: %.1f s", point / SAMPLE_RATE)
            self._deliver(text)

    def _deliver(self, text: str) -> None:
        """Skriv bidden ind med det samme (on_piece), eller gem den til finish()."""
        if self._on_piece is None or self._texts:  # ikke skrevet: resten må vente
            self._texts.append(text)
            return
        if not text:
            return
        piece = join_pieces([text], before=self._delivered)
        try:
            self._on_piece(piece)
        except Exception:  # noqa: BLE001 - så skrives den ved stop i stedet
            log.exception("Kunne ikke skrive undervejs")
            self._texts.append(text)
            return
        self._delivered = piece

    def _recognise(self, piece: np.ndarray, speech: list[tuple[int, int]] | None = None) -> str:
        """Genkend en bid med pauserne kortet ned (se KEEP_PAUSE)."""
        if speech is None:
            speech = self._speech(piece)
        if not speech:
            return ""
        return self._transcribe(squeeze_pauses(piece, speech)).strip()


def squeeze_pauses(audio: np.ndarray, speech: list[tuple[int, int]]) -> np.ndarray:
    """Talen med højst KEEP_PAUSE sekunders stilhed imellem (og SPEECH_PAD omkring)."""
    pad = int(SPEECH_PAD * SAMPLE_RATE)
    keep = int(KEEP_PAUSE * SAMPLE_RATE)
    spans: list[list[int]] = []
    for start, end in speech:
        a, b = max(0, start - pad), min(len(audio), end + pad)
        if spans and a <= spans[-1][1]:  # rører det forrige: ét stykke
            spans[-1][1] = max(spans[-1][1], b)
        else:
            spans.append([a, b])
    parts: list[np.ndarray] = []
    for i, (a, b) in enumerate(spans):
        if i:
            parts.append(np.zeros(min(a - spans[i - 1][1], keep), dtype=audio.dtype))
        parts.append(audio[a:b])
    return np.concatenate(parts)
