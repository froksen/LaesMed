# Udkast: Ret teksten (komma, nutids-r m.m.)

*Udkast december 2026. Planen er godkendt (6. december 2026). Trin 1–3 er lavet: reglerne, vinduet og knappen. Trin 4 (Ret automatisk) mangler. Ordklasser (navneord m.m.) fra Wiktionary bruges til komma i opremsninger og ledsætninger.*

LæsMed finder typiske grammatiske fejl i en tekst, fx manglende komma og fejl med
nutids-r. Man kan arbejde på tre måder, alt efter om man vil have det gjort hurtigt
eller vil arbejde i detaljen:

| Måde | Til hvem | Hvad sker der |
|---|---|---|
| **Ret automatisk** | Den, der vil have det gjort hurtigt | De sikre fejl rettes med det samme. En kort besked fortæller, hvad der blev rettet, med knappen **Fortryd** |
| **Én ad gangen** | Den, der vil arbejde i detaljen (og lære af det) | Hver fejl vises og læses op med en kort forklaring. Man vælger **Ret** eller **Lad være** |
| **Godkend alle** | Den, der vil se rettelserne, men ikke klikke på hver | En liste over alle rettelser med flueben. **Ret alle** retter dem, der har flueben |

Alt sker på computeren uden internet, med LæsMeds egne regler (ingen AI-model).

## Hvor man finder det

Rettelsen er altid en handling, man selv vælger. LæsMed retter ikke af sig selv, mens
man skriver (måske senere).

1. **En knap i knaplinjen: Ret teksten** (med en rød pen). Markér tekst i et hvilket som helst program,
   og klik. LæsMed læser den markerede tekst, finder fejlene og skriver den rettede
   tekst tilbage i stedet for den markerede. Med *Ret automatisk* sker det med det
   samme. Ellers åbner vinduet herunder først.
2. **Et vindue: Ret en tekst …** (under ⋯ i knaplinjen). Man indsætter eller skriver en
   tekst i vinduet, retter den der og trykker **Kopiér**. Det virker også i programmer,
   hvor LæsMed ikke kan læse eller skrive den markerede tekst.

### Skitser

**Vinduet, én ad gangen.** Fejlene er understreget i teksten. Den, man arbejder med, er
fremhævet. Forslaget læses op, når det vises.

```
┌ Ret teksten ──────────────────────────────────────────── 1 af 3 ┐
│                                                                  │
│  Jeg vil gerne lærer at spille guitar. Når jeg kommer hjem       │
│                ‾‾‾‾‾                                             │
│  øver jeg men min lillebror larmer altid.                        │
│                                                                  │
│ ┌──────────────────────────────────────────────────────────────┐ │
│ │ Nutids-r                                              🔊     │ │
│ │ lærer  →  lære                                               │ │
│ │ Efter "vil" skal udsagnsordet stå i navneform (uden r).      │ │
│ │                                                              │ │
│ │   [ Ret ]   [ Lad være ]                [ Ret alle 3 ]       │ │
│ └──────────────────────────────────────────────────────────────┘ │
│                                         [ Kopiér ]  [ Færdig ]   │
└──────────────────────────────────────────────────────────────────┘
```

**Vinduet, godkend alle.**

```
┌ Ret teksten ─────────────────────────────────────────────────────┐
│  ☑  lærer → lære             Nutids-r efter "vil"          🔊    │
│  ☑  hjem øver → hjem, øver   Komma efter "Når jeg kommer hjem" 🔊│
│  ☑  øver jeg men → jeg, men  Komma før "men"               🔊    │
│                                                                  │
│                              [ Ret de valgte (3) ]  [ Annullér ] │
└──────────────────────────────────────────────────────────────────┘
```

**Ret automatisk.** Ingen vindue. En besked i knaplinjen (eller ved uret):

```
┌──────────────────────────────────────────────┐
│ ✓ Rettede 3 ting: lærer → lære, 2 kommaer    │
│   [ Fortryd ]  [ Vis ]                       │
└──────────────────────────────────────────────┘
```

Usikre fejl rettes aldrig automatisk. Findes der også usikre fejl, står der fx
"… og 1 ting, du selv skal se på [Vis]".

## Hvilke fejl (første udgave)

Hver regel har en sikkerhed. Kun **sikre** regler må rette automatisk. De andre vises
kun som forslag.

| Fejl | Eksempel | Regel | Sikkerhed |
|---|---|---|---|
| Nutids-r efter mådesudsagnsord | *jeg vil **lærer*** → lære | Efter kan, vil, skal, må, bør, tør, gider står navneform | Sikker |
| Nutids-r efter "for at" / "om at" | *for at **spiser*** → spise | Efter "for at", "om at", "uden at" står navneform | Sikker |
| Manglende nutids-r | *jeg **spise** nu* → spiser | Grundled + navneform uden mådesudsagnsord foran | Forslag |
| Komma før "men" | *hjem **men** jeg* → hjem, men | Altid komma før "men" mellem to sætninger | Sikker |
| Komma efter ledsætning først | *Når jeg kommer hjem **øver** jeg* → hjem, øver | Sætningen begynder med når/hvis/fordi/selvom/da, og to udsagnsord mødes | Forslag |
| Startkomma | *Jeg tror**,** at …* | Kun hvis man har valgt at skrive med startkomma | Forslag |
| Stort bogstav | *. **jeg** kom* → Jeg | Efter punktum, spørgsmålstegn og udråbstegn | Sikker |
| Dobbelt ord | *det **det*** | To ens ord efter hinanden (undtagen fx "at at" i nogle sætninger) | Forslag |

**Senere** (kun forslag): nogle/nogen, ligge/lægge, hjem/hjemme, de/dem og -ende/-ene
(*grinende/grinene*). De er svære at afgøre sikkert og skal testes grundigt først.

### Komma

Begge kommasystemer er rigtige på dansk: med og uden startkomma (komma før en ledsætning).
Brugeren vælger selv første gang (se Indstillinger), og valget huskes. Uden startkomma
sætter LæsMed kun de kommaer, der skal være i begge systemer (fx før "men" og efter en
ledsætning først i sætningen). Med startkomma kommer der også komma før at, fordi,
hvis, når, selvom og mens.

### Hvordan LæsMed kender ordene

LæsMed skal vide, om et ord er et udsagnsord, og hvilken form det står i (lære, lærer,
lærte). Det tages fra den danske Hunspell-ordbog, som ordforslagene allerede bruger
(Stavekontrolden.dk). Listen bygges på forhånd og følger med programmet ligesom
ordlisten. Der skal ikke hentes noget.

Nogle ord er både udsagnsord og navneord ("min **lærer**", "jeg **lærer**"). Derfor
retter reglerne kun, hvor sætningen afgør det (efter "vil", "for at" osv.).

## Indstillinger

Under fanen **Skriv**, i samme udtryk som de andre indstillinger (en lille animation og
Ja eller Nej):

- **Ret teksten**: Nej (standard) / Ja. Viser knappen i knaplinjen og menupunktet.
- **Når jeg retter**: Ret automatisk / Én ad gangen (standard) / Godkend alle.
- **Komma**: Uden startkomma / Med startkomma. Der er ingen standard: første gang man
  retter en tekst, spørger LæsMed, hvilket komma man skriver med (med et eksempel på
  hver). Valget gemmes og kan ændres her.

Velkomstguiden spørger ikke om det.

## Sprog

Første udgave er kun på dansk. Er engelsk valgt med flaget, er knappen grå med
forklaringen "Ret teksten virker kun på dansk indtil videre".

Andre sprog skal kunne komme til senere. Derfor har hvert sprog sine egne regler og sin
egen liste over ordformer (mappen `dansk/`, `verbumsformer_da.tsv`). Et nyt sprog får sit
eget modul og sin egen samling af testsætninger, uden at resten ændres.

## Sådan testes det

- En samling typiske elevsætninger med og uden fejl
  (`tests/ordmotor/grammatik/korpus_da.tsv`: sætning, tabulator, rettet sætning), ligesom
  `fejlkorpus.tsv` for ordforslag.
- To tal for hver regel: hvor mange fejl den finder, og hvor ofte den tager fejl.
- En regel må kun være **sikker** (rette automatisk), hvis den aldrig tager fejl i
  samlingen. Rigtige elevtekster gør samlingen bedre.

## Teknik (kort)

- `ordmotor/grammatik/`: `check(tekst, sprog, Options(startkomma=…))` giver rettelserne:
  (start, slut, ny tekst, forklaring, sikker/forslag). Reglerne for dansk ligger i
  mappen `dansk/`. `is_supported(sprog)` siger, om sproget kan rettes.
- Ordformer (nutid, datid og navneform) bygges på forhånd af
  `scripts/byg_verbumsformer.py` med Hunspells ordanalyse (`hunspell -m`) og ligger i
  `ordmotor/data/verbumsformer_da.tsv`.
- Samlingen af testsætninger: `tests/ordmotor/grammatik/korpus_da.tsv`.
- Den markerede tekst læses som ved *Læs op*. Den rettede tekst skrives tilbage med
  samme tekstindsætter som diktering. Den markerede tekst bliver erstattet, når der
  skrives. **Fortryd** skriver den oprindelige tekst tilbage.
- Lange tekster skrives langsomt tegn for tegn. Skal undersøges: indsæt via
  udklipsholderen, som lægges tilbage bagefter (som læs op gør på Windows).
- Vinduet bruger samme kort og knapper som indstillingerne (`ui/cards.py`).

## Trin

1. **Reglerne og testsamlingen** (ingen brugerflade). Måle, hvor godt det virker.
2. **Vinduet "Ret en tekst …"**: indsæt, ret én ad gangen eller alle, kopiér.
3. **Knappen i knaplinjen**: ret den markerede tekst og skriv den tilbage.
4. **Ret automatisk** med Fortryd.
5. Flere fejltyper (nogle/nogen, ligge/lægge …) som forslag.

Hvert trin er sin egen PR.

## Besluttet

1. Rettelsen sker kun, når man selv beder om det. Ikke automatisk ved punktum (måske
   senere).
2. Standarden er *Én ad gangen*.
3. Brugeren vælger komma første gang, og valget gemmes.
4. Knappen hedder "Ret teksten" og har en rød pen.
5. Kun dansk nu, men bygget, så andre sprog kan komme til.

## Trin 1: målt på samlingen

`uv run python scripts/maal_grammatik.py` viser tallene. 80 sætninger, 34 med fejl.
Alle 34 bliver helt rigtige. De sikre regler tager aldrig fejl. Reglen om dobbelte ord
tager fejl én gang ("Det det handler om …"), og den er derfor kun et forslag.
