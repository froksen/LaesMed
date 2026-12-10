# Privatlivspolitik for LæsMed / Privacy policy for LæsMed

**[Dansk](#dansk)** · **[English](#english)**

*Senest ændret / Last updated: 10. december 2026 / 10 December 2026*

---

## Dansk

LæsMed er en dansk læse- og skrivehjælp til alle, der har brug for den, fx elever.
Programmet kører på brugerens egen
computer. **LæsMed indsamler ingen oplysninger og sender ingen tekst, lyd eller
oplysninger om brugeren nogen steder hen.** Der er ingen konto, ingen statistik, ingen
reklamer og ingen sporing.

### Det, LæsMed bruger på computeren

| Hvad | Hvorfor | Gemmes? |
|---|---|---|
| **Markeret tekst og tekst på skærmen** | For at læse den op, når brugeren beder om det | Nej |
| **Mikrofonen** | Diktering: kun mens brugeren har trykket på mikrofonen. Talen bliver til tekst på computeren | Nej. Lyden slettes, så snart den er skrevet |
| **Tastaturet** (kun når *ordforslag* eller *læs mens du skriver* er slået til) | For at se det ord, der skrives, og vise forslag eller læse det op. Fra Microsoft Store er ordforslag slået fra, til brugeren selv slår det til | Kun ord, brugeren skriver, huskes i en ordliste på computeren (`egne_ord.json`), så de foreslås oftere. Tastetryk gemmes eller sendes aldrig |
| **Indstillinger** | Brugerens valg | Ja, i en fil på computeren (`config.toml`) |
| **Logfil** | Til fejlfinding. Den indeholder ikke brugerens tekst | Ja, på computeren (`laesmed.log`, højst ca. 2 MB) |

Alt ligger i LæsMeds egen mappe på computeren (på Windows under `%LOCALAPPDATA%`). Det
slettes, når LæsMed afinstalleres fra Microsoft Store. Ordlisten med brugerens ord kan
også slettes ved at slette filen `egne_ord.json`.

### Det, LæsMed henter fra internettet

LæsMed går kun på internettet for at hente sprogmodeller (stemmen og
talegenkendelsen). Det sker første gang, eller når brugeren henter flere under
*Indstillinger → Sprogmodeller*. De hentes fra [Hugging Face](https://huggingface.co).
Hugging Face kan se computerens IP-adresse, som ved alle andre downloads, men LæsMed
sender ingen oplysninger om brugeren med. Bagefter virker LæsMed uden internet.

LæsMed går ikke på internettet, når det starter, eller mens det bruges. Ældre udgaver
kunne ved hver start spørge Hugging Face, om der var en nyere udgave af
talegenkendelsen. Det skete, hvis talegenkendelsen var hentet med en udgave fra før
december 2026. Nu flyttes en sådan talegenkendelse til LæsMeds egen mappe første gang,
LæsMed starter, og derefter spørges der ikke mere.

### Send en fejl eller et ønske

Vælger man *Send en fejl eller et ønske* i menuen, åbner LæsMed en side på GitHub i
browseren. Siden er udfyldt med tekniske oplysninger: LæsMeds version, styresystem,
skærm, valgt stemme og talegenkendelse, og hvilke funktioner der er slået til. Der er
ingen navne, stier eller tekst, som brugeren har læst eller skrevet. **LæsMed sender ikke selv noget.** Man ser det hele i
browseren, kan rette det og vælger selv, om det skal sendes. Det kræver en konto på
GitHub, og så gælder [GitHubs privatlivspolitik](https://docs.github.com/site-policy/privacy-policies/github-general-privacy-statement).

### Børn

Mange af LæsMeds brugere er børn, fx elever i skolen. Da LæsMed ikke indsamler eller deler
oplysninger, gælder det samme for børn som for voksne.

### Kontakt

Spørgsmål om privatliv kan stilles på
[github.com/froksen/LaesMed/issues](https://github.com/froksen/LaesMed/issues).

---

## English

LæsMed is a Danish reading and writing aid for anyone who needs it, for example pupils.
It runs on the user's own
computer. **LæsMed does not collect any data and does not send any text, audio or
information about the user anywhere.** There is no account, no analytics, no ads and no
tracking.

### What LæsMed uses on the computer

| What | Why | Stored? |
|---|---|---|
| **Selected text and text on the screen** | To read it aloud when the user asks | No |
| **The microphone** | Dictation: only while the user has pressed the microphone. Speech is turned into text on the computer | No. The audio is deleted as soon as it has been transcribed |
| **The keyboard** (only when *word suggestions* or *read while typing* is turned on) | To see the word being typed and show suggestions or read it aloud. In the Microsoft Store version, word suggestions are off until the user turns them on | Only words the user types are remembered in a word list on the computer (`egne_ord.json`), so they are suggested more often. Keystrokes are never stored or sent |
| **Settings** | The user's choices | Yes, in a file on the computer (`config.toml`) |
| **Log file** | For troubleshooting. It does not contain the user's text | Yes, on the computer (`laesmed.log`, at most about 2 MB) |

Everything is kept in LæsMed's own folder on the computer (on Windows under
`%LOCALAPPDATA%`). It is deleted when LæsMed is uninstalled from the Microsoft Store.
The list of the user's words can also be removed by deleting the file
`egne_ord.json`.

### What LæsMed downloads from the internet

LæsMed only goes online to download language models (the voice and speech
recognition). This happens the first time, or when the user downloads more under
*Indstillinger → Sprogmodeller* (Settings → Language models). They are downloaded from
[Hugging Face](https://huggingface.co). Hugging Face can see the computer's IP address,
as with any other download, but LæsMed sends no information about the user. After
that, LæsMed works without the internet.

LæsMed does not go online when it starts or while it is being used. Older versions
could ask Hugging Face at every start whether there was a newer version of the speech
recognition model. This happened if the model had been downloaded with a version from
before December 2026. Such a model is now moved into LæsMed's own folder the first time
LæsMed starts, and after that no more questions are asked.

### Report a bug or suggest a feature

Choosing *Send en fejl eller et ønske* (Report a bug or suggest a feature) in the menu
opens a page on GitHub in the browser. The page is filled in with technical details:
LæsMed's version, the operating system, the screen, the chosen voice and speech
recognition model, and which features are turned on.
It contains no names, file paths or text the user has read or written. **LæsMed does
not send anything itself.** You see everything in the browser, can edit it, and decide
yourself whether to submit it. This requires a GitHub account, and
[GitHub's privacy statement](https://docs.github.com/site-policy/privacy-policies/github-general-privacy-statement)
then applies.

### Children

Many of LæsMed's users are children, for example pupils at school. Since LæsMed does not collect or
share any information, the same applies to children as to adults.

### Contact

Questions about privacy can be asked at
[github.com/froksen/LaesMed/issues](https://github.com/froksen/LaesMed/issues).
