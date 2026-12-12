# LæsMed

> **In English:** LæsMed ("read along") is a free, open-source reading and writing aid
> for anyone who needs help with reading and writing in Danish, for example pupils
> with dyslexia. It runs on Windows and
> on Fedora Linux with KDE Plasma (Wayland). It reads selected text aloud with a natural Danish
> voice, turns speech into text, reads text from any part of the screen (OCR), and offers
> word suggestions while typing – including for phonetic misspellings such as
> *"sgole" → "skole"*. A flag on the toolbar switches to English: a British voice,
> English dictation and English word suggestions (the program itself stays in Danish).
> Everything runs offline on the computer, using only ready-made,
> openly licensed models and word lists. It is designed to be simple: one click per
> function, few words, and small animations in the welcome guide and the settings that
> show what each choice does. On Windows, the recommended way to install it is from the
> [Microsoft Store](https://apps.microsoft.com/detail/9P9XVQ48S5MJ).

---

LæsMed er et gratis læse- og skriveværktøj (LST) til alle, der har brug for hjælp til at
læse og skrive på dansk, fx elever og voksne med ordblindhed. Det kører på
**Windows** og **Fedora Linux med KDE Plasma**.

- **Gratis og open source** (GPL-3.0)
- **Offline:** stemme, talegenkendelse og ordforslag kører på computeren – intet sendes ud
- **Enkelt:** en lille knaplinje på skærmen (eller ikoner ved uret), ét klik pr. funktion.
  Indstillingerne er lette at læse: hver indstilling har en lille animation, der viser,
  hvad den gør
- **Windows og Linux:** de samme funktioner på begge

## Indhold

- [Funktioner](#funktioner)
  - [Knaplinjen](#knaplinjen) · [Sprog](#sprog) · [Ordforslag](#ordforslag) ·
    [Læs under musen](#læs-under-musen) · [Gør en PDF søgbar](#gør-en-pdf-søgbar) ·
    [Indstillinger](#indstillinger)
- [Installation](#installation): [Windows](#windows) · [Fedora KDE](#fedora-kde)
- [Første start](#første-start)
- [Kommandoer](#kommandoer)
- [Modeller og data](#modeller-og-data)
- [Opbygning](#opbygning)
- [Udvikling](#udvikling)
- [Status](#status)
- [Forfattere](#forfattere)
- [Privatliv / Privacy](#privatliv--privacy): [Dansk](#dansk) · [English](#english)
- [Licens](#licens)

![LæsMed på 30 sekunder: læs op, diktering, ordforslag og læs fra skærmen](docs/billeder/demo.gif)

## Funktioner

| | Funktion | Sådan |
|---|---|---|
| 🔊 | **Læs op** | Markér tekst hvor som helst, og klik på den **blå knap** (eller **Ctrl+Alt+L**). Klik igen for at stoppe |
| 🎤 | **Diktering** | Klik i et dokument, klik på den **grønne knap** (eller **Ctrl+Alt+D**), og tal. Klik igen – teksten skrives ind, hvor markøren står |
| 🔁 | **Hør det, du dikterede** | Teksten læses op, når den er skrevet, så du kan høre, om den blev rigtig. Kræver stemmen (slås til i indstillingerne) |
| 🗒️ | **Talte kommandoer** | Sig **"ny linje"**, **"nyt afsnit"** eller **"slet det sidste"**, mens du dikterer. Kommandoen bliver udført og ikke skrevet. "Slet det sidste" fjerner det, du sidst dikterede (slås til i indstillingerne) |
| ⬚ | **Læs fra skærmen** | Klik på den **lilla knap** (eller **Ctrl+Alt+B**), og træk en firkant om tekst i et billede, en PDF eller et spil |
| ✍️ | **Ordforslag** | Forslag ved markøren, mens der skrives – også ved lydret stavning |
| 🖱️ | **Læs under musen** | Peg med musen og tryk **Ctrl+Alt+1** (ordet), **Ctrl+Alt+2** (sætningen) eller **Ctrl+Alt+3** (herfra og videre). Slås til i indstillingerne |
| 👀 | **Vis teksten** | Teksten vises i et vindue, mens den læses op, og ordet, der læses, lyser gult (slås til i indstillingerne) |
| 🗣️ | **Læs mens du skriver** | Ordet læses op ved mellemrum og/eller sætningen ved punktum (slås til i indstillingerne) |
| 🖱️ | **Læs ved markering** | Dobbeltklik på et ord, og det læses op. Trippelklik læser linjen eller afsnittet (slås til i indstillingerne) |
| 📄 | **Gør en PDF søgbar** | Klik på den **orange knap**, og vælg en scannet PDF. Der kommer en kopi, hvor teksten kan markeres og læses op. Den gamle PDF bliver ikke ændret |
| ✏️ | **Ret teksten** | Markér tekst, og klik på den **røde pen**. LæsMed finder fejl som nutids-r og komma, forklarer dem og retter dem én ad gangen eller alle på én gang. Kun på dansk indtil videre. Se [Ret teksten](#ret-teksten) |
| 🇬🇧 | **Engelsk** | Klik på **flaget** forrest i knaplinjen, og vælg *Engelsk*. Så læser LæsMed op med en britisk stemme, dikterer på engelsk og giver engelske ordforslag. Se [Sprog](#sprog) |

### Knaplinjen

![Knaplinjen: sprog (flaget), læs op (blå), diktering (grøn), læs fra skærmen (lilla), gør en PDF søgbar (orange), ret teksten (rød pen), menuen ⋯ og fold ind ‹](docs/billeder/knaplinje.png)

Knapperne ligger i en lille knaplinje nederst til højre på skærmen, lige over
opgavelinjen. Træk i prikkerne (⠿) for at flytte den, og klik på **‹** for at folde den
ind til en lille fane. LæsMed husker, hvor linjen lå. På Wayland huskes pladsen ikke,
og linjen starter altid nederst til højre. Under
**⋯** ligger indstillinger, genveje og Luk. Når knaplinjen bruges, viser LæsMed intet
ved uret. Foretrækker man et ikon for hver funktion
ved uret, vælges det i indstillingerne under **Knaplinjen**.

### Sprog

LæsMed kan læse op, diktere og give ordforslag på **dansk** og **engelsk**. Selve
LæsMed (menuer, knapper og beskeder) er altid på dansk.

- Flaget forrest i knaplinjen viser sproget. Klik på det, og vælg et andet sprog. Med
  ikoner ved uret ligger det samme valg under **Sprog** i menuen
- Første gang man vælger engelsk, spørger LæsMed, om den engelske stemme og
  talegenkendelsen skal hentes (ca. 550 MB). Det sker én gang, og bagefter virker det
  uden internet. Bruger man allerede en flersproget talemodel, skal den ikke hentes igen
- **På engelsk** læser en britisk stemme op, og diktering og ordforslag er på engelsk.
  Ordforslag forstår også engelsk stavet efter lyden (*becos* → because, *frend* →
  friend, *nite* → night) og bruger britisk stavning (colour, favourite). Talte
  kommandoer hedder *"new line"*, *"new paragraph"* og *"delete that"*. Læs fra skærmen
  og søgbare PDF'er kender både engelske og danske ord
- Beskeder som "Jeg hørte ikke noget" er på dansk. Mens engelsk er valgt, vises de på
  skærmen i stedet for at blive læst op
- Sproget huskes, til man skifter igen. Velkomstguiden spørger ikke om sprog: den
  handler om at komme hurtigt i gang på dansk

Flere sprog kan tilføjes senere: se `src/laesmed/languages.py`.

### Ordforslag

Ordforslag forstår typiske fejl, fx hos ordblinde og yngre elever:

| Man skriver | Forslag |
|---|---|
| sgole | **skole** |
| vordan | **hvordan** |
| fotbol | **fodbold** |
| pluseli | **pludselig** |
| løda | **lørdag** |
| jai / majet / sjou | **jeg** / **meget** / **sjov** |
| dak / ekke | **tak** / **ikke** |
| osse / vonå | **også** / **hvornår** |
| Køben | **København** |

<img src="docs/billeder/ordforslag.png" width="205" alt="Forslagsvinduet ved markøren: F1 skole, F2 skolen, F3 skoler, F4 skov">

- **↓ / ↑** vælger et forslag – det valgte **læses op**
- **Tab** eller **mellemrum** tager det valgte forslag. **F1–F5** eller klik vælger direkte
- **Højreklik** på et forslag læser det op uden at vælge det
- Uden valg bliver det skrevne stående – forslagene ændrer aldrig noget af sig selv
- Ord, brugeren skriver, huskes lokalt og foreslås oftere (også nye ord som navne)
- På Windows virker ordforslag ikke i programmer, der kører som administrator (det
  tillader Windows ikke). Nogle programmer (fx Chrome og Word) fortæller ikke, hvor
  markøren står. Så vises forslagene ved musen i stedet

Ordmotoren kombinerer begyndelsen af ordet, en **dansk lydnøgle** (stumme bogstaver som
i *hvad/hjem/mand/dejlig*, *sg/sk*, *æ/e*, j-lyden i *jeg/meget*, *u/v*, *sj/skj/tj*,
endelser m.m.) og stavelighed. Den tåler også en forkert første lyd (*b/p*, *d/t*, *g/k*,
*i/e*, *y/ø*, *u/o*) og kender en liste med hyppige ord, der staves helt anderledes, end
de lyder ([`udtale.tsv`](src/laesmed/ordmotor/data/udtale.tsv)). Den testes mod en
samling typiske stavefejl ([`tests/ordmotor/fejlkorpus.tsv`](tests/ordmotor/fejlkorpus.tsv)).

Ordmotoren ser også på **ordet før**: efter *jeg* er *har* og *skal* gode bud. Det
bygger på en lille model over ord, der ofte kommer efter hinanden
([`naeste_ord.json.gz`](src/laesmed/ordmotor/data/naeste_ord.json.gz)). Den er lavet med
[`scripts/byg_naeste_ord.py`](scripts/byg_naeste_ord.py) ud fra danske tekster med
licensen CC-0 (Danish Dynaword: bl.a. Folketinget, TV2 Nord og danske taler). Modellen
følger med programmet, så intet sendes over nettet. Med ét skrevet bogstav rammer det
første forslag rigtigt i 31 % af tilfældene mod 18 % uden modellen
([`scripts/proev_naeste_ord.py`](scripts/proev_naeste_ord.py)).

### Læs under musen

LæsMed spørger programmet, hvilken tekst der står under musen. Det bruger
styresystemets tilgængelighed, den samme som skærmlæsere bruger: **AT-SPI** på Linux og
**UI Automation** på Windows.

- Virker i programmer med god tilgængelighed: Firefox, LibreOffice, Kate, KDE- og
  GTK-programmer på Linux, og fx Word, Edge og Notesblok på Windows
- Chrome og Electron-programmer skal måske startes med `--force-renderer-accessibility`
- Virker ikke i billeder, scannede PDF'er og spil. Brug **Læs fra skærmen** dér
- På Linux kræver det **KDE Plasma**: KWin fortæller, hvor musen er
- Genvejene registreres ved start, så LæsMed genstarter, når funktionen slås til eller fra

### Gør en PDF søgbar

En scannet PDF er bare billeder af sider. Teksten kan ikke markeres, så den kan
ikke læses op. LæsMed finder teksten med Tesseract og laver en kopi med et
usynligt tekstlag oven på siderne. Siderne ser ud som før.

- Kopien hedder fx `Opgave (søgbar).pdf` og ligger samme sted som originalen. Originalen ændres ikke
- Sider, der allerede har tekst, kopieres uændret. Kun scannede sider får tekstgenkendelse
- Det tager et par sekunder pr. side. Man kan trykke **Stop** undervejs

### Ret teksten

Den **røde pen** står i knaplinjen, og **Ret en tekst …** står under ⋯. Pennen kan
fjernes i indstillingerne på fanen **Knaplinjen**. Valgene står på fanen **Skriv**.

![Ret teksten: fejlene er understreget, og den første (nutids-r) vises med en forklaring og knapperne Ret og Lad være](docs/billeder/ret-teksten.png)

- Markér tekst i et program, og klik på den røde pen. Teksten åbner i et vindue, hvor
  fejlene er understreget: **rød** er en fejl, **orange** er et forslag, du selv bestemmer
- **Én ad gangen:** hver fejl vises med en kort forklaring, som kan læses op. Klik på
  **Ret** eller **Lad være**
- **Alle på én gang:** en liste med flueben. Klik på **Ret de valgte**
- **Kig efter:** flueben øverst i vinduet vælger, hvilke slags fejl der kigges efter
  (nutids-r, små ord, ordstilling, komma, stort bogstav, ord to gange, mellemrum og
  forvekslinger), og om du skriver med startkomma. Valgene huskes
- **Tjek ved punktum** (slå det til i indstillingerne på fanen **Skriv**): når du skriver
  i vinduet og sætter punktum, spørgsmålstegn eller udråbstegn, tjekkes sætningen. Er der
  måske en fejl, siger LæsMed det, men ikke hvilken, så du selv kan prøve at finde den.
  Klik på **Tjek teksten** for at se fejlene
- Bagefter: **Sæt ind i stedet for det markerede** eller **Kopiér**
- Er der ikke markeret noget, eller hører teksten ikke til et program, kan den skrives
  eller sættes ind i vinduet (også med **Ret en tekst …** under ⋯)
- Første gang spørger LæsMed, om du skriver **med eller uden startkomma** (begge dele er
  rigtigt dansk). Valget huskes og kan ændres i indstillingerne
- Finder bl.a. nutids-r (*jeg vil gerne **lærer*** → lære), stort bogstav efter punktum,
  ord, der står to gange, mellemrum før punktum og mange kommaer: før *men*, mellem to
  sætninger (*Jeg gik hjem, og han blev*), i opremsninger (*æbler, pærer og bananer*),
  efter en ledsætning (*Når jeg kommer hjem, øver jeg* og *Den bog jeg læste, var god*)
  og før et nyt spørgsmål (*Hej med dig, hvordan går det?*)
- Små ord og ordstilling: *Vi prøver **og** hjælpe* → at, *Jeg er ude **og** gå en tur* →
  at, *Han sidder og **læse*** → læser, *Jeg taler med **de*** → dem og
  *Jeg **ikke kan** svømme* → kan ikke
- **Forvekslinger:** *ligge/lægge* (*Jeg **ligger** mig ned* →
  lægger, *Han **lægger** og sover* → ligger), *hjem/hjemme* (*Jeg er **hjem*** → hjemme,
  *Han kommer **hjemme*** → hjem) og *-ene/-ende* (***husende*** → husene). De er altid
  forslag, som du selv bestemmer over
- LæsMed kender ordklasserne (navneord, udsagnsord, tillægsord …) fra en ordliste, der
  følger med programmet (bygget fra Wiktionary)
- Alt sker på computeren med LæsMeds egne regler. Intet sendes nogen steder hen
- Kun på dansk indtil videre. Er engelsk valgt med flaget, er pennen grå

### Indstillinger

Klik på **⋯** i knaplinjen (eller højreklik på det blå ikon ved uret, hvis du bruger ikoner)
→ **Indstillinger**. Hver indstilling står på sin egen række med en lille animation,
der viser, hvad den gør, og store knapper med *Ja* og *Nej*. Indstillingerne ligger i
fem faner:

| Fane | Indhold |
|---|---|
| **Brug** | Læse op, diktere eller begge dele, og om beskeder fra diktering læses op eller vises på skærmen |
| **Læs op** | Taletempo (med "Prøv stemmen"), vis teksten, læs ved markering, læs under musen, udklipsholderen |
| **Skriv** | Diktering og talemodel, genkend talen undervejs, læs det dikterede op, talte kommandoer, ordforslag, læs mens du skriver |
| **Knapper** | Knaplinje eller ikoner ved uret, og hvilke knapper der vises |
| **Start og genveje** | Autostart ved login og oversigt over genvejene |

<img src="docs/billeder/indstillinger.png" width="560" alt="Indstillingerne, fanen Læs op: tempo, vis teksten, læs ved markering, læs under musen og læs det kopierede, hver med en lille animation og Ja eller Nej">

Indstillingerne gemmes i `%LOCALAPPDATA%\laesmed\laesmed\config.toml` på Windows og i
`~/.config/laesmed/config.toml` på Linux. Genvejene kan ændres under `[genveje]` i den fil.

**Udklipsholderen:** Læs op henter den markerede tekst direkte fra programmet, så
udklipsholderen ikke røres. På Windows kopierer LæsMed teksten (Ctrl+C), hvis
programmet ikke kan give den, og lægger det, der lå i udklipsholderen, tilbage bagefter.
Så kan udklipsholderens historik (Win+V) vise den tekst, der er læst op.

## Installation

LæsMed findes til **Windows** og til **Fedora Linux med KDE Plasma**. Begge
udgaver har de samme funktioner.

### Windows

Der er to måder: **Microsoft Store** til de fleste og **PowerShell** til tekniske brugere.
Ingen af dem kræver administrator.

**Anbefalet: [hent LæsMed i Microsoft Store](https://apps.microsoft.com/detail/9P9XVQ48S5MJ).** Det er den nemmeste måde.
Programmet opdateres af sig selv, og Windows stoler på det, også når Smart App Control er
slået til.

**PowerShell (for tekniske brugere):** åbn PowerShell, og kopiér denne linje ind:

```powershell
irm https://github.com/froksen/LaesMed/releases/latest/download/install.ps1 | iex
```

Scriptet henter den nyeste udgave af LæsMed, installerer den for den bruger, der er logget
ind (i `%LOCALAPPDATA%\Programs\LaesMed`), lægger en genvej i startmenuen, slår autostart til
og starter LæsMed. LæsMed kan bagefter fjernes under *Indstillinger → Apps* som andre
programmer. Scriptet kan også læses igennem først:
[`packaging/windows/install.ps1`](packaging/windows/install.ps1). Valg (fx uden autostart):

```powershell
& ([scriptblock]::Create((irm https://github.com/froksen/LaesMed/releases/latest/download/install.ps1))) -IngenAutostart -Skrivebord
```

- Tesseract (læs fra skærmen) og ordlisten til ordforslag følger med. Der skal ikke
  installeres andet.
- Udgaven fra PowerShell er ikke signeret. Er Smart App Control slået til, kan Windows
  blokere den. Brug så Microsoft Store.

### Fedora KDE

Der er to måder. Begge installerer den nyeste udgave.

**Med én linje:** åbn Konsole, og kopiér denne linje ind. Den finder den nyeste RPM på
GitHub og installerer den med dnf:

```bash
sudo dnf install "$(curl -s https://api.github.com/repos/froksen/LaesMed/releases/latest | grep -o 'https://[^"]*\.x86_64\.rpm' | head -1)"
```

**Eller hent RPM'en selv:** hent `laesmed-<version>-1.fc<NN>.x86_64.rpm` under
[den nyeste udgivelse](https://github.com/froksen/LaesMed/releases/latest), og installér den:

```bash
sudo dnf install ./laesmed-*.x86_64.rpm
```

En ny udgave installeres på samme måde. LæsMed opdaterer ikke sig selv på Fedora.

RPM'en medbringer sin egen Python 3.13 og alle Python-pakker i `/opt/laesmed`, og den
trækker systemværktøjerne (Tesseract, IBus, wl-clipboard m.fl.) ind via dnf.
Start **LæsMed** fra programmenuen.

Efter velkomstguiden (se [Første start](#første-start)):

- KDE spørger om lov til **tastaturgenveje**, **tastaturadgang** (til diktering) og
  **skærmbilleder** (til læs fra skærmen) – godkend dem én gang.
- **Ordforslag** kræver, at IBus er valgt som indtastningsmetode:
  *Systemindstillinger → Tastatur → Virtuelt tastatur → **IBus Wayland***.
  LæsMed opdager det af sig selv.

## Første start

Ved første start åbner en **velkomstguide**. Den er ens på Windows og Linux. Den
er lavet, så den er let at læse: få ord, store valg og en lille animation, der viser,
hvad hvert valg gør. Der er én ting på hver side.

<img src="docs/billeder/velkomst.png" width="440" alt="Velkomstguiden: hvad skal LæsMed hjælpe med? Læse op, diktere eller begge dele">

1. **Velkommen:** en kort velkomst.
2. **Hvad skal LæsMed hjælpe med?** *Læse op*, *Diktere* eller *Begge dele* (alle
   funktioner). LæsMed viser kun de knapper, genveje og indstillinger, der hører til
   valget. Ordforslag hører til *Begge dele*.
3. **Én ting ad gangen** med *Ja* eller *Nej*: tempoet for oplæsning, læs op ved
   markering, læs ordet ved mellemrum og læs sætningen ved punktum (kun når LæsMed
   skal læse op), og om LæsMed skal starte, når man logger ind.
4. **Sprogmodeller:** kun det, valget kræver, er sat flueben ved. Med *Begge dele* er
   det den danske stemme og den hurtige danske talegenkendelse (ca. 310 MB). Med
   *Læse op* er det kun stemmen (63 MB). Med *Diktere* er det kun talegenkendelsen.
   Beskeder som "Jeg hørte ikke noget" vises så på skærmen.
5. **Nu er LæsMed klar:** en lille animation viser, hvor de andre indstillinger er:
   klik på **⋯** i knaplinjen (eller højreklik på ikonet ved uret), og vælg
   *Indstillinger*.

Resten, fx knaplinje eller ikoner ved uret, har standardværdier og ændres under
*Indstillinger*.

Modellerne hentes **én gang** med statuslinje og virker derefter uden internet. Flere
kan altid hentes, og ubrugte slettes, under *Indstillinger → Sprogmodeller …*.
Valget af brug kan ændres under *Indstillinger → Brug*. Det fravalgte bliver gemt og
kommer igen, hvis man vælger det igen. Mangler der en sprogmodel til det nye valg,
spørger LæsMed, om den skal hentes, når den starter igen.

## Kommandoer

| Kommando | Hvad den gør |
|---|---|
| `laesmed start` | Starter LæsMed med knaplinjen (`--uden-ikon` for kun genveje) |
| `laesmed afslut` | Lukker LæsMed |
| `laesmed laes` / `stop` | Læser markeret tekst op / stopper |
| `laesmed sig "tekst"` | Læser en tekst op |
| `laesmed dikter` | Starter/stopper diktering |
| `laesmed skaerm` | Læs tekst fra et udsnit af skærmen |
| `laesmed laes-ord` / `laes-saetning` / `laes-herfra` | Læs ordet, sætningen eller herfra under musen |
| `laesmed sammenlign-modeller` | Optag en sætning og se, hvad hver talemodel hører – godt til at vælge model ud fra brugerens egen stemme |
| `laesmed hent-stemme` | Henter den danske stemme (ellers sker det i velkomstguiden) |
| `laesmed status` | Viser om LæsMed kører |
| `laesmed installer [--autostart]` / `afinstaller` | Menupunkt og autostart for brugeren (ikke i Microsoft Store-udgaven, dér klarer Windows det) |

## Modeller og data

LæsMed bruger kun **færdige modeller og ordlister, som andre vedligeholder** – der
trænes eller konverteres ikke egne modeller. Vedligeholdet ligger på selve programmet.

| Til | Kilde | Licens |
|---|---|---|
| Oplæsning | [Piper](https://github.com/OHF-Voice/piper1-gpl) med stemmen `da_DK-talesyntese-medium` | GPL-3.0 (Piper) / CC0 (stemmens træningsdata) |
| Oplæsning på engelsk | Piper med den britiske stemme `en_GB-alba-medium` | CC BY 4.0 (stemmens træningsdata: [Alba speech corpus](https://datashare.ed.ac.uk/handle/10283/3270), University of Edinburgh) |
| Diktering (standard) | [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (MIT) med [`lucasw89/whisper-small-danish-ct2-int8`](https://huggingface.co/lucasw89/whisper-small-danish-ct2-int8) (dansk udgave af Whisper small, trænet af [thorhojhus](https://huggingface.co/thorhojhus/whisper-small-danish)) | MIT |
| Diktering (valgfrit) | [`q-henric/whisper-large-v3-turbo-danish-ct2`](https://huggingface.co/q-henric/whisper-large-v3-turbo-danish-ct2) (også trænet af thorhojhus), CoRal [røst-v3](https://huggingface.co/pluttodk/roest-v3-whisper-1.5b-ct2), OpenAI Whisper small/turbo | MIT / OpenRAIL |
| Diktering på engelsk | OpenAI Whisper small (flersproget), eller den flersprogede model, der allerede er valgt | MIT |
| Tekst fra skærmen og søgbare PDF'er | [Tesseract](https://github.com/tesseract-ocr/tesseract) med den danske sprogpakke | Apache-2.0 |
| Læse og samle PDF'er | [pypdfium2](https://github.com/pypdfium2-team/pypdfium2) med PDFium | Apache-2.0 / BSD-3-Clause |
| Ordforslag – hyppighed | [wordfreq](https://github.com/rspeer/wordfreq) (dansk) | Apache-2.0 (kode) / CC-BY-SA-4.0 (data) |
| Ordforslag – ordbog | Den danske Hunspell-ordbog fra [Stavekontrolden.dk](https://stavekontrolden.dk) | GPL-2.0+ / LGPL-2.1+ / MPL-1.1 |
| Ordforslag – ordet før | [Danish Dynaword](https://huggingface.co/datasets/danish-foundation-models/danish-dynaword) | CC0 |
| Ret teksten – ordklasser | [Wiktionary](https://da.wiktionary.org) via [kaikki.org](https://kaikki.org) | CC-BY-SA-4.0 |
| Ordforslag på engelsk | wordfreq (engelsk) og den britiske Hunspell-ordbog fra [LibreOffice](https://github.com/LibreOffice/dictionaries) | Apache-2.0 / CC-BY-SA-4.0 / LGPL |

Modellerne er samlet i et katalog ([`models/catalog.py`](src/laesmed/models/catalog.py))
og hentes af programmet selv – de er ikke pakket med i repoet, RPM'en eller Store-pakken.
De ligger i LæsMeds datamappe: stemmen i `stemmer/` og talemodellen i en kort mappe,
`talegenkendelse/<navn>/` (fx `talegenkendelse/dansk-hurtig/`). Den korte sti er vigtig
på Windows, som højst tillader 260 tegn i en sti, også når brugernavnet er langt.
Talemodellen kan skiftes i indstillingerne. `laesmed sammenlign-modeller` viser, hvordan
modellerne klarer sig med en rigtig optagelse.

## Opbygning

LæsMed er skrevet i **Python** med **Qt (PySide6)** til brugerfladen. Alt, der taler med
styresystemet, ligger bag små interfaces i `platform/`. Resten af koden er den samme på
Windows og Linux, og den kan senere genbruges på macOS.

```
src/laesmed/
├── services/       funktionerne: læs op, diktering, læs fra skærmen, ordforslag
├── models/       katalog over sprogmodeller + hent/slet
├── ordmotor/       ordforslag: ordlister, danske og engelske lydregler, rangering
├── tts/            oplæsning (Piper)
├── stt/            talegenkendelse (faster-whisper)
├── ocr/            tekstgenkendelse (Tesseract), søgbare PDF'er
├── audio/          afspilning, optagelse, lydsignaler
├── ui/             knaplinje, ikoner ved uret, velkomstguide, indstillinger (Qt);
│                   cards.py og scenes.py: de fælles kort, Ja/Nej og små animationer
├── platform/       ALT styresystem-specifikt
│   ├── base.py     interfaces
│   ├── linux/      Fedora KDE (Wayland): xdg-desktop-portal, KWin, IBus, wl-clipboard
│   ├── windows/    Win32 via ctypes: genveje, UI Automation, SendInput, tastaturovervågning
│   └── macos/      (senere)
├── languages.py    sprogene (dansk og engelsk): stemme, talemodel, OCR og ordforslag
├── ipc.py          lokal forbindelse mellem kommandoer, IBus og tjenesten
├── daemon.py       baggrundstjenesten
└── cli.py          kommandolinjen
```

På Linux/Wayland bruger LæsMed **xdg-desktop-portal** til genveje (GlobalShortcuts),
indsættelse af dikteret tekst (RemoteDesktop) og skærmbilleder (Screenshot), og **IBus**
til ordforslag. IBus-delen er en tynd klient, der kører med systemets Python og henter
forslagene fra LæsMed-tjenesten.

På Windows lytter LæsMed efter tastetryk med en tastaturovervågning (`WH_KEYBOARD_LL`).
Bogstaverne går direkte til programmet. Vælges et forslag, slettes det skrevne ord med
Backspace, og forslaget skrives i stedet. Kun tasterne til at vælge forslag holdes tilbage,
og kun mens forslagene vises. Logikken ligger i `platform/windows/typing_tracker.py` og
testes på alle systemer.

## Udvikling

Kør fra kildekoden på Fedora KDE:

```bash
sudo dnf install wl-clipboard portaudio tesseract tesseract-langpack-dan tesseract-langpack-eng ibus at-spi2-core
pip install --user uv
git clone https://github.com/froksen/LaesMed.git laesmed && cd laesmed
uv sync
uv run laesmed installer --autostart   # menupunkt + start ved login
uv run laesmed start
```

Eller på Windows:

```powershell
winget install astral-sh.uv
winget install UB-Mannheim.TesseractOCR   # til "læs fra skærmen" (vælg den danske sprogpakke)
git clone https://github.com/froksen/LaesMed.git laesmed; cd laesmed
uv sync
uv run laesmed installer --autostart    # start ved login
uv run laesmed start
```

Tests og kontrol:

```bash
scripts/tjek.sh                   # alt det, GitHub Actions kører på Linux (før push)
uv run pytest                     # tests
uv run ruff check . && uv run ruff format .
LAESMED_IBUS_TEST=1 uv run pytest tests/integration   # IBus-test med privat ibus-daemon
LAESMED_ATSPI_TEST=1 uv run pytest tests/integration/test_atspi.py   # læs under musen (hovedløs KWin + AT-SPI)
```

Zip-filen, som PowerShell-kommandoen henter, bygges af
GitHub Actions ved en tag (fx `v0.4.4.0`, samme version som i `pyproject.toml`) og lægges
på udgivelsen. MSIX-pakken til Microsoft Store bygges samtidig, men lægges kun som
artefakt (*LaesMed-MSIX*) på workflow-kørslen, ikke på udgivelsen. **RPM'en** bygges også af
GitHub Actions i en Fedora-container, der afprøver, at den kan installeres med dnf. Lokalt:
`packaging/linux/build-rpm.sh` (kræver `rpm-build`).

Windows lokalt (kræver MSYS2 for at få Tesseract med):

```powershell
powershell -File packaging\windows\build-installer.ps1            # dist\LaesMed\ og zip-filen i dist\
powershell -File packaging\windows\build-installer.ps1 -NoTools   # uden Tesseract
powershell -File packaging\windows\build-msix.ps1                 # MSIX til Microsoft Store
```

**Oversæt brugerfladen:** LæsMed er på dansk, men kan oversættes til andre sprog. Al tekst
i brugerfladen står i koden som `tr("…")`. Brugerfladen følger computerens sprog, og tekster,
der ikke er oversat, vises på dansk.

```bash
uv run python scripts/oversaettelser.py opdater en   # find teksterne (en = engelsk, de = tysk …)
uv run pyside6-linguist src/laesmed/oversaettelser/laesmed_en.ts   # oversæt dem
uv run python scripts/oversaettelser.py byg          # lav filen, som LæsMed læser (.qm)
LAESMED_UI_SPROG=en uv run laesmed start             # prøv den
```

Beskeder, der læses op, er ikke med. De siges af stemmen for det sprog, der er valgt med flaget.

**Skærmbillederne og demoen** i README laves med LæsMeds rigtige vinduer, uden at de
vises på skærmen. Kør scriptet igen, når brugerfladen ændres:

```bash
uv run --with pillow python scripts/readme_billeder.py   # gemmer i docs/billeder/
```

**Hjælp med ordforslag:** Den bedste måde at gøre ordforslagene bedre på er rigtige
stavefejl fra elever. Tilføj dem til [`tests/ordmotor/fejlkorpus.tsv`](tests/ordmotor/fejlkorpus.tsv)
eller den engelske [`tests/ordmotor/fejlkorpus_en.tsv`](tests/ordmotor/fejlkorpus_en.tsv)
(det skrevne, tabulator, det rigtige ord) – testen viser, hvilke der ikke bliver fanget.

## Status

LæsMed bruges og udvikles på Windows og Fedora KDE Plasma (Wayland). De to udgaver
har de samme funktioner, og testene kører automatisk på begge styresystemer ved hver
ændring.

- [x] Læs op, diktering, læs fra skærmen, gør en PDF søgbar
- [x] Ordforslag med lydret stavning, læs mens du skriver
- [x] Engelsk: oplæsning, diktering og ordforslag (skift med flaget)
- [x] Læs ved markering og læs under musen
- [x] Velkomstguide: én ting ad gangen med store valg og små animationer, og kun de
  nødvendige sprogmodeller
- [x] Indstillinger i samme udtryk, genveje og start ved login
- [x] Windows: Microsoft Store og PowerShell-installation uden administrator
- [x] Fedora: RPM-pakke, også med én linje
- [ ] Windows: signeret udgave til PowerShell-installationen
- [ ] macOS

## Forfattere

- **Ole Frandsen** ([@froksen](https://github.com/froksen)): hovedforfatter og vedligeholder
- **qvisty** ([@qvisty](https://github.com/qvisty)): bidragsyder (Windows-udgaven, læs ved
  markering, læs under musen, udviklingsnoter)

I programmet viser **Om LæsMed …** i menuen forfatterne og alle de frie projekter,
LæsMed bygger på (listen ligger i [`ui/about.py`](src/laesmed/ui/about.py)).

## Privatliv / Privacy

### Dansk

LæsMed kører på computeren og sender ingen tekst, lyd eller oplysninger om brugeren ud.
Programmet henter kun noget fra internettet, når brugeren beder om det eller første gang:

- sprogmodeller (stemme og talegenkendelse) fra [Hugging Face](https://huggingface.co)
- ved installation med PowerShell eller med én linje på Fedora: den nyeste udgave fra GitHub (`api.github.com` og `github.com`)

Der er ingen statistik, sporing eller automatisk opdatering. Indstillinger og sprogmodeller
ligger kun på computeren (`%LOCALAPPDATA%\laesmed` på Windows, `~/.config/laesmed` og
`~/.local/share/laesmed` på Linux). Loggen gemmer ikke brugerens tekst (kun med `-v` til
fejlfinding). *Send en fejl eller et ønske* åbner bare en udfyldt side på GitHub i
browseren: LæsMed sender ikke selv noget. Hele privatlivspolitikken står i
[PRIVATLIV.md](PRIVATLIV.md#dansk).

### English

LæsMed runs on the computer and sends no text, audio or information about the user
anywhere. It only downloads something from the internet the first time, or when the user
asks for it:

- language models (voice and speech recognition) from [Hugging Face](https://huggingface.co)
- when installing with PowerShell, or with the one-line command on Fedora: the latest release from GitHub (`api.github.com` and `github.com`)

There are no analytics, no tracking and no automatic updates. Settings and language
models are stored only on the computer (`%LOCALAPPDATA%\laesmed` on Windows,
`~/.config/laesmed` and `~/.local/share/laesmed` on Linux). The log does not store the
user's text (only with `-v` for troubleshooting). *Send en fejl eller et ønske* (Report
a bug or suggest a feature) only opens a filled-in page on GitHub in the browser: LæsMed
does not send anything itself. The full privacy policy is in
[PRIVATLIV.md](PRIVATLIV.md#english).

## Licens

[GPL-3.0-or-later](LICENSE).
