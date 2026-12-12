# LæsMed: noter til udvikling

Dansk læse og skriveværktøj (LST) i Python og Qt. Kører på **Fedora Linux med KDE Plasma
(Wayland)** og **Windows**. GNOME og andre Linux-distributioner understøttes ikke og skal
ikke tænkes ind. En Mac-version kan komme senere. Alt styresystemspecifikt ligger i
`src/laesmed/platform/`.
- Windows installeres fra Microsoft Store (anbefalet, til almindelige brugere) eller med
  PowerShell-kommandoen (`install.ps1`, som henter zip-filen, til tekniske brugere).
  Brugerne vejledes ikke til andre måder (Setup.exe, winget). Fedora med RPM'en.

## Arbejdsgang

- Al tekst i kode, kommentarer, commits og brugerflade er på dansk.
- Hver funktion i sin egen branch ud fra `main`, så den kan blive en selvstændig PR.
- Nye funktioner er slået fra som standard og slås til i indstillingerne.
- **Før push:** kør `scripts/tjek.sh` fra repoet (ikke en kopi andetsteds: scriptet
  skifter til mappen over sin egen placering). Push aldrig, når den fejler.
- **Efter push:** vent på hele CI-resultatet (Linux og Windows), og ret alle fejl i én
  push. Push ikke én rettelse ad gangen.
- **PR-tekster skrives til mennesker,** også til folk, der ikke programmerer:
  - Start med et kort afsnit i almindeligt dansk: hvad ændrer sig for brugeren, og
    hvorfor. Målgruppen er alle, der har brug for læse- og skrivehjælp, ikke kun elever.
    Elever må gerne nævnes som eksempel.
  - Brug korte sætninger og få fagord. Forklar et fagord, hvis det ikke kan undgås.
  - Tekniske detaljer (filnavne, funktioner, årsager i koden) kommer til sidst under
    "Teknisk".
  - Skriv ærligt, hvad der ikke er afprøvet.
- Spring aldrig en test over for at få grønt. En test, der tester Linux-kode, må springe
  sig selv over uden for Linux (og omvendt), ikke af andre grunde.

## Kendte faldgruber og løsningerne

### Linux og Windows i samme kode
- **`dbus-fast` findes kun på Linux** (`sys_platform == 'linux'` i `pyproject.toml`).
  Den kan ikke importeres på Windows (`socket.CMSG_LEN` mangler).
  Importér aldrig `laesmed.platform.linux.*` øverst i kode uden for `platform/linux`.
  Brug lazy import inde i `platform/__init__.py`.
- **Testfiler til Linux-kode** skal starte med:
  ```python
  if sys.platform != "linux":
      pytest.skip("kun Linux", allow_module_level=True)
  ```
  `tests/test_platform_imports.py` er en vagt, der fanger det på Linux, før Windows-jobbet
  fejler. Den accepterer `pytest.skip.Exception` (det er sådan, Linux-tests opfører sig på
  Windows).
- **Lad ikke som om, du er Windows** ved at sætte `sys.platform = "win32"`. Så går
  standardbiblioteket i stykker (`_winapi` mangler).
- **ctypes-strukturer:** `wintypes.LONG` er 8 bytes på Linux og 4 på Windows. Test
  størrelser (fx `sizeof(INPUT) == 40`) kun på Windows. Indlæs DLL'er lazy (`functools.cache`),
  så modulerne kan importeres og testes på Linux.

### Windows
- **Registreringsdatabasen:** brug `winreg.CreateKeyEx`, ikke `OpenKey`. `...\Run` findes
  ikke hos en helt ny bruger.
- **Underprocesser** (hunspell, tesseract) skal have
  `creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)`, ellers blinker et sort
  konsolvindue, når LæsMed kører med `pythonw`.
- **Nedlukning:** `os.kill(pid, SIGTERM)` lukker brat på Windows. Brug
  `signal.raise_signal(signal.SIGTERM)`. `Event.wait()` uden tidsgrænse afbrydes ikke af
  signaler på Windows, så vent i en løkke med `wait(0.5)`.
- **Ctrl+C eller SendInput, mens eleven holder genvejen nede**, bliver til fx Ctrl+Alt+C.
  Kald `win32.wait_for_modifiers_released()` først.
- **Stier:** `platformdirs` giver `%LOCALAPPDATA%\laesmed\laesmed\` på Windows.
- **Tesseract** ligger sjældent i PATH. `find_tesseract()` kigger i Program Files.

### Ordforslag
- Navne med stort (København) kræver programmet **`hunspell`** med dansk ordbog, ikke kun
  ordbogsfilerne. Linux: `hunspell hunspell-da`. Windows CI: MSYS2
  (`mingw-w64-x86_64-hunspell`) og `da_DK.aff/.dic` fra LibreOffice med `DICPATH`.

### Grammatikregler (ret teksten)
- Reglerne ligger i `ordmotor/grammatik/dansk/` med et modul for hver slags fejl.
  `dansk/__init__.py` beskriver, hvordan en ny regel tilføjes.
- **Prøv altid en regel på mange rigtige sætninger**, også projektets egne tekster (README).
  Det er falske alarmer, der gør skade: "Hvis jeg ikke kommer" blev engang "rettet" til
  "Hvis jeg kommer ikke". Læg sætningerne i `tests/ordmotor/grammatik/korpus_da.tsv`.
- Udsagnsordslisten har sjældne former, der ligner navneord ("bussen", "klokken"). Brug
  `is_finite()` fra `helpers.py`, som også spørger ordklasselisten.

### D-Bus og AT-SPI (læs under musen)
- Moduler med `dbus_fast.service.ServiceInterface` må **ikke** have
  `from __future__ import annotations`. dbus-fast læser D-Bus-typerne (`"s"`) fra
  annotationerne.
- Genveje fra portalen kaldes i portal-trådens asyncio-løkke. Arbejde, der venter
  (AT-SPI, Ctrl+C), skal i en egen tråd, ellers fejler `asyncio.run`.
- AT-SPI-integrationstesten (`tests/integration/test_atspi.py`) kører på Wayland med en
  hovedløs KWin (`kwin_wayland --virtual`) og kræver systemets Python med `gi` (ikke
  venv'ens), dbus-daemon og at-spi2-core. Brug ikke Xorg (Xvfb, xdotool, dbus-launch) i
  test. Kør med `LAESMED_ATSPI_TEST=1`.
- På en privat D-Bus skal testen selv starte `at-spi2-registryd`. Ellers forsøger bussen
  at starte den via systemd, som hører til brugerens rigtige session, og det fejler.
- Testen skal have sin egen `XDG_RUNTIME_DIR`. AT-SPI-bussen lægger sin sokkel i
  `$XDG_RUNTIME_DIR/at-spi/bus_0` og overskriver ellers brugerens rigtige. Så holder
  læs under musen op med at virke i brugerens session, indtil AT-SPI genstartes.

### Brugerflade (Qt)
- **Brug aldrig `QLabel.setWordWrap(True)`** i indstillingsvinduet. Qt gætter så vinduets
  bredde ud fra højden og gør det smallere end minimumsbredden. Med en bred skrifttype
  (DejaVu, Noto Sans på KDE) forsvandt "Talegenkendelse:", og tekst blev klippet. Brug
  faste linjeskift (`\n`). `test_no_label_is_clipped` fanger det.
- **Test med en bred skrifttype.** Fejlen sås ikke med Inter, men kun med DejaVu (som
  GitHubs Ubuntu bruger). Kør med en fontconfig, der kun kender DejaVu:
  `FONTCONFIG_FILE=<fil med <dir>…/DejaVuSans.ttf</dir>> QT_QPA_PLATFORM=offscreen ...`
- **Små skærme:** skole-pc'er har ofte 1366x768 med 125 %, altså cirka 614 punkter i
  højden. Indstillingerne ligger derfor i et rulleområde. Afprøv med
  `QT_QPA_PLATFORM="offscreen:configfile=skaerm.json"` med en skærm på 1093x614.
- **Tag skærmbilleder** af vinduer, der ændres, og se på dem. Rendér med
  `widget.render(QImage)` med `setDevicePixelRatio(2)`. Brug ikke `QT_SCALE_FACTOR=2`, for
  det halverer den virtuelle skærm og klemmer vinduet.
- **Skærmbilleder på Windows:** med `QT_QPA_PLATFORM=offscreen` finder Qt ingen
  skrifttyper, og al tekst bliver til firkanter. Sæt `QT_QPA_FONTDIR=C:/Windows/Fonts`,
  eller lad være med at bruge offscreen (det gør `scripts/readme_billeder.py` ikke).
- **Tekst i brugerfladen** skrives som `tr("fast tekst")` fra `laesmed.i18n`, aldrig som
  f-streng: `tr("Side {done}").format(done=done)`. Kør
  `uv run python scripts/oversaettelser.py opdater` bagefter (en test fejler ellers).
  Brug ikke en oversat tekst som nøgle. Logbeskeder og tekst, der læses op, skal ikke i `tr()`.

### Hastighedsmålinger
- **Mål med tekst, der ikke gentager sig.** Oplæst tale med den samme sætning flere gange
  får Whisper til at tro, at den hallucinerer (høj kompressionsrate). Så prøver den igen
  op til seks gange med højere temperatur, og genkendelsen tager 5-10 gange længere.
- **Læs filer med `encoding="utf-8"`** i målescripts på Windows. Ellers bliver "å" til
  vrøvl, og Whisper hører noget andet end det, der blev sagt.
- Standarden for tråde i faster-whisper (`cpu_threads=0`, altså 4) var hurtigst på en
  pc med 12 tråde (december 2026). Flere tråde gjorde det langsommere.

### Testmiljø (Linux-container)
- Qt-testene kræver `libegl1 libgl1 libxkbcommon0 libfontconfig1`, og lydtestene
  `libportaudio2`. Kør Qt med `QT_QPA_PLATFORM=offscreen`.

### PR'er og fletning
- PR'er, der rører de samme steder (`config.py`, `ui/settings.py`, README, tests), får
  konflikter efter hinanden. Behold begge sider. Kør `scripts/tjek.sh` efter fletningen.
- Workflowen stopper gamle kørsler ved en ny push (`concurrency`), så en rettet fejl ikke
  meldes igen. En mail om en fejlet kørsel kan derfor være fra en forældet commit:
  tjek commit-id'et.
