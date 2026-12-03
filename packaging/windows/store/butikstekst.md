# Butikstekst til Microsoft Store (dansk)

Passer til **version 0.4.3** (MSIX-version 0.4.300.0).

## Sådan opdaterer du Store-udgaven

Det hele ligger på GitHub, så det kan gøres fra en hvilken som helst pc:

1. **Hent pakken:** `LaesMed-0.4.3.msix` ligger på udgivelseskladden *v0.4.3* under
   [Releases](https://github.com/froksen/LaesMed/releases) (kun synlig for ejeren,
   indtil den udgives). Den er også artefaktet *LaesMed-MSIX* fra workflowen
   *Windows-installer*.
2. **Partner Center:** åbn LæsMed, og klik på **Opdater** (en ny indsendelse).
3. **Packages:** upload `.msix`-filen. Fjern den gamle pakke fra listen, hvis Partner
   Center ikke selv gør det.
4. **Store listings → Dansk (Danmark):** kopiér felterne nedenfor ind. Grænserne for
   længde står i parentes. Det vigtigste at skifte er *Nyheder i denne version*.
5. **Skærmbilleder:** erstat dem med de seks billeder i
   [`skaermbilleder/`](skaermbilleder) (1720x960) i samme rækkefølge. Billede 5 og 6
   viser den nye velkomst og de nye indstillinger.
6. **Send til certificering.** Noterne til kontrollanterne står i [README](README.md).

LæsMed skal kunne findes ved søgning i Store, ikke kun via et link. Det vælges under
**Pricing and availability → Visibility → Discoverability**: *"Make this product
available and discoverable in the Store"*. Der kan gå et par dage, før søgningen finder
den.

## Beskrivelse (højst 10.000 tegn)

LæsMed er et gratis program, der hjælper dig med at læse og skrive på dansk. Det er til alle, der har brug for hjælp: elever, studerende og voksne med ordblindhed eller andre læse- og skrivevanskeligheder.

LæsMed ligger som en lille knaplinje nederst på skærmen. Hver funktion er ét klik.

LÆS OP
Markér tekst i et hvilket som helst program, og klik på den blå knap. LæsMed læser teksten op med en naturlig dansk stemme. Du kan også få teksten vist i et vindue, hvor det ord, der læses, lyser gult.

DIKTÉR
Klik på den grønne knap, og tal. Det, du siger, bliver skrevet ind der, hvor du skriver.

LÆS FRA SKÆRMEN
Klik på den lilla knap, og træk en firkant om tekst i et billede, en scannet PDF eller et spil. LæsMed finder teksten og læser den op.

ORDFORSLAG
Mens du skriver, foreslår LæsMed ord. Den forstår lydret stavning, så "sgole" giver "skole", og "vordan" giver "hvordan". Forslaget læses op, før du vælger det. LæsMed ændrer aldrig noget af sig selv.

GØR EN PDF SØGBAR
Vælg en scannet PDF, så laver LæsMed en kopi, hvor teksten kan markeres og læses op. Den gamle PDF bliver ikke ændret.

FLERE MÅDER AT FÅ LÆST OP
Du kan også få læst et ord op ved at dobbeltklikke på det, få hvert ord læst op, mens du skriver, eller pege med musen og trykke på en genvej.

LET AT SÆTTE OP
Første gang viser LæsMed en kort velkomst med én ting ad gangen. Store knapper og små animationer viser, hvad hvert valg gør, så der ikke er meget at læse. Indstillingerne ser ud på samme måde: hver indstilling har sin egen række med en lille animation og Ja eller Nej.

DINE DATA BLIVER PÅ COMPUTEREN
Stemmen, talegenkendelsen og ordforslagene kører på din egen computer. LæsMed sender ingen tekst, lyd eller oplysninger om dig nogen steder hen. Der er ingen konto, ingen reklamer og ingen sporing.

Første gang henter LæsMed den danske stemme og talegenkendelsen (ca. 300 MB). Bagefter virker LæsMed uden internet.

LæsMed er gratis og open source. Kildekoden ligger på GitHub: https://github.com/froksen/LaesMed

## Kort beskrivelse (højst 1.000 tegn)

Gratis dansk læse- og skrivehjælp. LæsMed læser tekst op, skriver det, du siger, læser tekst fra skærmen og giver ordforslag, også ved lydret stavning. Alt kører på din computer, uden konto og uden at sende noget ud.

## Nyheder i denne version (højst 1.500 tegn)

- Knapperne og ikonerne vises nu også første gang, LæsMed starter efter installationen. Før skulle LæsMed genstartes.
- Ny velkomst: én ting ad gangen, store knapper og små animationer, der viser, hvad hvert valg gør.
- Indstillingerne er lettere at læse: hver indstilling har sin egen række med en animation og Ja eller Nej.
- Vis teksten, mens den læses op: ordet, der læses, lyser gult. Slås til i indstillingerne.
- Læsevinduet har én knap, "Stop og luk", og du kan vælge, om det lukker, når oplæsningen er færdig.
- LæsMed går ikke længere ned, når man skifter mellem læse op og diktere i indstillingerne.
- Talegenkendelsen kan nu hentes, også når brugernavnet på computeren er langt.

## Produktfunktioner (højst 20, hver højst 200 tegn)

1. Læser markeret tekst op med en naturlig dansk stemme
2. Diktering: tal, og teksten skrives, hvor du skriver
3. Læser tekst fra billeder, scannede PDF'er og spil
4. Ordforslag, der forstår lydret stavning
5. Viser teksten, mens den læses op, og fremhæver ordet, der læses
6. Gør scannede PDF'er søgbare, så teksten kan læses op
7. Én lille knaplinje med ét klik pr. funktion
8. Enkel velkomst og indstillinger med små animationer, der viser, hvad hvert valg gør
9. Kører uden internet, når stemmen er hentet
10. Ingen konto, ingen reklamer, ingen sporing
11. Gratis og open source

## Søgeord (højst 7)

- ordblind
- oplæsning
- læse op
- diktering
- ordforslag
- LST
- dansk tale

## Yderligere systemkrav

- Mikrofon (til diktering)
- Højttaler eller hovedtelefoner
- Ca. 300 MB fri plads til den danske stemme og talegenkendelsen, som hentes første gang

## Copyright og varemærke

© 2026 Ole Holm Frandsen. Udgivet under GPL-3.0.
