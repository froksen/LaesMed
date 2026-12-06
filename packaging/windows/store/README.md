# LæsMed i Microsoft Store

Her ligger det, der skal til for at lægge LæsMed i Microsoft Store som en
**MSIX-pakke**. Microsoft signerer MSIX-pakker gratis, så der skal ikke købes et
certifikat (det skal der til den almindelige Setup.exe).

## Det, der er klar

| Fil | Hvad |
|---|---|
| `butikstekst.md` | Teksten til butikssiden (beskrivelse, nyheder, søgeord) og hvor den skal ind i Partner Center |
| `identitet.toml` | Pakkens navn, udgiver og visningsnavn fra Partner Center |
| `AppxManifest.xml.in` | Manifestet: mikrofon, `runFullTrust`, start ved login (StartupTask) og kommandoen `laesmed` |
| `make_msix.py` | Udfylder manifestet, laver logoerne og omsætter versionen (Store kræver, at sidste tal er 0) |
| `../build-msix.ps1` | Bygger `dist\LaesMed-<version>.msix` ud fra `dist\LaesMed` |
| `/PRIVATLIV.md` | Privatlivspolitikken, som Store kræver, fordi LæsMed bruger mikrofonen |

I programmet:

- LæsMed ved, om den kører fra en MSIX-pakke (`platform/windows/store.py`).
- Start ved login bruger pakkens StartupTask i stedet for registreringsdatabasen.
- `laesmed installer` og `afinstaller` siger, at Windows klarer det.
- **Ordforslag er slået fra som standard i Store-udgaven.** Det lytter til alle tastetryk,
  så det skal være brugerens eget valg. Fluebenene forklarer, at intet sendes eller gemmes.
- Loggen gemmer ikke længere brugerens tekst (diktat, tekst fra skærmen eller under musen).

CI bygger pakken på hver ændring i `packaging/windows/`, signerer en kopi med et
testcertifikat, installerer den, kører `laesmed --help` og tjekker, at
`laesmed afinstaller` ved, at den er pakket.

## Det, du skal gøre

1. **Opret en konto** i [Partner Center](https://partner.microsoft.com/dashboard) som
   privat udvikler (gratis via Microsoft Stores side for udviklere).
2. **Reservér et navn** (Apps og spil → Ny app). Er "LæsMed" taget, vælg et andet.
3. **Skriv identiteten ind** i `identitet.toml`. Værdierne står under
   *Produktstyring → Produktidentitet*: `Package/Identity/Name`,
   `Package/Identity/Publisher` og `PublisherDisplayName`. Ret `visningsnavn`, hvis
   navnet er et andet end LæsMed.
4. **Byg pakken** (eller hent den fra CI: artefaktet *LaesMed-MSIX*):
   ```powershell
   powershell -File packaging\windows\build-installer.ps1
   powershell -File packaging\windows\build-msix.ps1
   ```
5. **Opret indsendelsen**: upload `.msix`-filen. Udfyld:
   - **Privatlivspolitik:** link til `PRIVATLIV.md` på GitHub.
   - **Aldersvurdering:** spørgeskemaet (ingen køb, ingen chat, intet indhold fra andre).
   - **Skærmbilleder:** de seks billeder i `skaermbilleder/` (1720x960, Store kræver
     mindst 1366x768). Lav dem igen med `uv run python scripts/readme_billeder.py --store`
     på Windows, når brugerfladen ændres.
   - **Store logos** (valgfrit): plakaten og boksen i `butikslogoer/`. Lav dem igen med
     `uv run python packaging/windows/store/make_butikslogoer.py`, når ikonet ændres.
     De mindre *Store display images* kan springes over: så bruges pakkens logoer.
   - **Begrundelse for `runFullTrust`** og **noter til kontrollanterne**: se nedenfor.
   - **Synlighed** (under *Priser og tilgængelighed*): vælg den første gang, at appen
     **ikke kan findes ved søgning**, men kun med et direkte link. Så kan Store-udgaven
     afprøves, før andre finder den.
6. **Afprøv Store-udgaven**, når Microsoft har godkendt den: installér den fra det
   direkte link på en pc med *Smart App Control* slået til, og afprøv læs op, diktering,
   ordforslag, læs fra skærmen og start ved login. Se i Windows Sikkerhed, om noget
   blev blokeret (afsnittet om Smart App Control nedenfor). Fjern testcertifikater og
   testudgaven først, så det er Store-udgaven, der afprøves.
7. **Gør appen synlig**, når alt virker: ret synligheden, og send en ny indsendelse.

## Begrundelse for runFullTrust (engelsk, til Partner Center)

> LæsMed is a desktop application built with Python and Qt (not a UWP app). It needs
> full trust to read selected text (UI Automation), insert dictated text into the active
> application (SendInput), register global hotkeys, show a toolbar on top of other
> windows and run the bundled Tesseract tool.

## Noter til kontrollanterne (engelsk, til Partner Center)

> LæsMed is an assistive tool for students with dyslexia and other reading and
> writing difficulties. It reads selected text aloud, transcribes dictation, offers
> word suggestions while typing and helps correct common grammar mistakes (Danish). It
> works in Danish and English. Everything runs locally; no data is collected or sent.
>
> **Keyboard observation.** The optional features *word suggestions* and *read while
> typing* use a low-level keyboard hook (WH_KEYBOARD_LL) to see the word currently being
> typed, so suggestions can be shown and words read aloud. Both are **off by default** in
> this version and are turned on by the user in Settings, next to an explanation. Key
> presses are only kept in memory for the current word; nothing is logged or sent.
> Words the user writes are remembered in a local word list to improve suggestions.
>
> **Clipboard (Correct the text).** The red pen reads the selected text with UI
> Automation, or by copying it (Ctrl+C) if that fails, and checks it with LæsMed's own
> built-in rules (no AI, no internet). If the user clicks "insert", the corrected text
> is pasted back with Ctrl+V. In both cases the user's previous clipboard content is
> restored right after. Nothing is stored or sent.
>
> **Microphone.** Used only while the user has started dictation. Speech is transcribed
> locally with Whisper (faster-whisper).
>
> **Downloads.** On first start the app downloads language models (voice and speech
> recognition data, not code) from Hugging Face. The user chooses which ones. If the
> user switches to English with the flag on the toolbar, LæsMed asks before downloading
> the English voice.
>
> **How to test.** Start LæsMed, choose "Begge dele" in the welcome guide, and let it
> download the models. Select text in any application and click the blue button (or
> press Ctrl+Alt+L) to hear it read aloud. Click the microphone (Ctrl+Alt+D), speak
> Danish, and click again to insert the text. To test grammar correction, select
> "Jeg vil gerne lærer at spille." and click the red pen: it suggests "lære". The
> interface is in Danish.

## Afprøv pakken på din egen computer

**Nemmest:** Hent artefaktet **LaesMed-MSIX-test** fra en kørsel af
"Windows-installer" i GitHub Actions. Det indeholder en signeret testudgave, dens
testcertifikat og en vejledning (`LAES-MIG.txt`, samme som `LAES-MIG-test.txt` her).
Stol på certifikatet, og dobbeltklik på pakken.

Selv, med Windows SDK (i PowerShell som administrator, fra repoets rod):

```powershell
$udgiver = uv run python packaging\windows\store\make_msix.py --vis udgiver
$cert = New-SelfSignedCertificate -Type Custom -Subject $udgiver -KeyUsage DigitalSignature `
  -CertStoreLocation Cert:\CurrentUser\My -TextExtension @("2.5.29.37={text}1.3.6.1.5.5.7.3.3", "2.5.29.19={text}")
Export-Certificate -Cert $cert -FilePath test.cer
Import-Certificate -FilePath test.cer -CertStoreLocation Cert:\LocalMachine\TrustedPeople
$pfx = Export-PfxCertificate -Cert $cert -FilePath test.pfx -Password (ConvertTo-SecureString test -AsPlainText -Force)
signtool sign /fd SHA256 /f test.pfx /p test dist\LaesMed-<version>.msix
Add-AppxPackage dist\LaesMed-<version>.msix
```

## Afprøvet på en rigtig computer (Windows 11, november 2026)

Testudgaven fra CI (v0.4.1.0) på en pc med *Smart App Control* slået til:

- Diktering: Windows spørger om lov til mikrofonen, og teksten skrives ind.
- Indstillinger, ordlister og sprogmodeller gemmes i pakkens egen mappe
  (`%LOCALAPPDATA%\Packages\LaesMedTest_…\LocalCache\Local\laesmed`). Har computeren
  haft Ordhjælp, flyttes de gamle filer til LæsMeds navn i den rigtige AppData-mappe
  (`%LOCALAPPDATA%\laesmed`), og pakken læser dem derfra.
- Afinstallation sletter pakkens mappe, også sprogmodellerne.
- Velkomstguiden fra en ny installation virker og slår start ved login til.
- `laesmed afinstaller` siger, at Windows klarer det.
- **Start ved login virkede ikke.** Smart App Control blokerede `_winrt.pyd` fra pywinrt,
  fordi filen ikke er signeret. Start ved login kalder nu Windows direkte gennem
  `combase.dll` (Microsofts egen, signerede fil), og pywinrt er fjernet fra pakken.
  Med den nye kode virker det: Windows viser start ved login som slået til.
  Kan LæsMed alligevel ikke spørge Windows, er fluebenet gråt med en forklaring.
- **Ordforslag og læs fra skærmen er ramt af Smart App Control.** `hunspell.exe` blev
  blokeret (ordlisten filtreres ikke), og Tesseract blev blokeret (via `liblz4.dll`), så
  tekstgenkendelse fra skærmen fejlede. Begge kommer fra MSYS2 og er ikke signeret.

**Smart App Control:** testcertifikatet kender Windows ikke, så hver fil i pakken
vurderes for sig. Usignerede filer, som Windows ikke kender i forvejen, blokeres. Det
gælder i alt 113 filer i pakken (LaesMed.exe, Hunspell, Tesseract og en del Python-filer);
de fleste kender Windows og lader køre. Med Microsoft Stores signatur er det
sandsynligvis anderledes, men det er ikke afprøvet. Gør appen *skjult* i Partner Center
først, og afprøv Store-udgaven på en pc med Smart App Control, før den bliver offentlig.
Bliver Tesseract stadig blokeret, skal den signeres eller erstattes.

**Hunspell følger ikke længere med.** Ordlisten til ordforslag bygges, når LæsMed
udgives (`scripts/byg_ordliste.py`), og ligger i pakken. Så filtreres den altid, også
når Smart App Control er slået til.

## Ikke afprøvet endnu

- At LæsMed starter, når man logger ud og ind igen.
- At genstart (når indstillingerne ændres) starter pakken igen korrekt.
- Alt med Microsoft Stores egen signatur.
