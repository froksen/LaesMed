# RPM for LæsMed. Bygges af packaging/linux/build-rpm.sh – ikke direkte.
#
# LæsMed medbringer sin egen Python 3.13 med alle Python-pakker i /opt/laesmed,
# fordi flere af dem (piper-tts, faster-whisper, onnxruntime) ikke findes i Fedora.
# Systemværktøjer hentes som almindelige Fedora-pakker (Requires nedenfor).

%global debug_package %{nil}
%global __os_install_post %{nil}
%global _build_id_links none

Name:           laesmed
Version:        %{laesmed_version}
Release:        1%{?dist}
Summary:        Dansk læse- og skrivehjælp: oplæsning, diktering og ordforslag
License:        GPL-3.0-or-later
BuildArch:      x86_64
# Den medbragte Python skal ikke give automatiske afhængigheder
AutoReqProv:    no
# Programmet hed før Ordhjælp: dnf skifter den gamle pakke ud med denne
Obsoletes:      ordhjaelp < %{version}-%{release}
Provides:       ordhjaelp = %{version}-%{release}

Requires:       wl-clipboard
Requires:       portaudio
Requires:       tesseract
Requires:       tesseract-langpack-dan
# Læs fra skærmen og søgbare PDF'er, når engelsk er valgt
Requires:       tesseract-langpack-eng
Requires:       ibus
Requires:       ibus-panel
Requires:       python3-gobject
Requires:       xdg-desktop-portal
# Læs under musen: tilgængelighedsbussen
Requires:       at-spi2-core
# Hjælp til opsætning af ordforslag på KDE: læs valgt virtuelt tastatur, åbn indstillingssiden
Recommends:     kf6-kconfig
Recommends:     kf6-kcmutils

%description
LæsMed er et gratis læse- og skriveværktøj (LST) til alle, der har
brug for hjælp til at læse og skrive på dansk, fx elever og ordblinde.
Det kører offline og kan læse markeret tekst op, skrive det, man siger
(diktering), læse tekst fra skærmen og give ordforslag – også når ord
staves lydret. Stemme og talegenkendelse hentes første gang, programmet starter.

%install
cp -a %{stage}/. %{buildroot}/

%files
/opt/laesmed
%{_bindir}/laesmed
%{_datadir}/applications/dk.laesmed.LaesMed.desktop
%{_datadir}/icons/hicolor/scalable/apps/dk.laesmed.LaesMed.svg

%post
/usr/bin/gtk-update-icon-cache -q %{_datadir}/icons/hicolor &>/dev/null || :

%postun
/usr/bin/gtk-update-icon-cache -q %{_datadir}/icons/hicolor &>/dev/null || :

%changelog
* Sat Dec 12 2026 Ole Frandsen - 0.5.2.0-1
- Ret teksten finder flere fejl: og/at, de/dem, ordstilling, ligge/lægge, hjem/hjemme
  og -ene/-ende, og den giver færre forkerte forslag
- Ret teksten kan sige til, når der måske er en fejl i en sætning (slås til i indstillingerne)
- Om LæsMed: rettede krediteringer og licenser

* Fri Dec 11 2026 Ole Frandsen - 0.5.1.0-1
- Hurtigere: knaplinjen vises hurtigere, beskeder siges med det samme, og diktering
  med gentagelser er op til 5 gange hurtigere
- Diktering: lydniveau på mikrofonknappen, stop ved stilhed (indstilling) og teksten
  skrives undervejs med "Genkend talen undervejs"
- Oplæsning: pause og fortsæt i vinduet med teksten, og nyt tempo virker med det samme
- Kun én LæsMed ad gangen

* Sun Dec 06 2026 Ole Frandsen - 0.5.0.0-1
- Ret teksten: den røde pen finder nutids-r, komma, stort bogstav, ord to gange og mellemrum
- Engelsk: læs op, diktering og ordforslag på engelsk (vælges med flaget i knaplinjen)
- Grå hjælpetekst kan læses i både lyst og mørkt tema

* Thu Dec 03 2026 Ole Frandsen - 0.4.4.0-1
- Ordforslag ser på ordet før og forstår flere lydrette stavemåder og et forkert første bogstav
- Diktering kan læse teksten op bagefter (slås til i indstillingerne)
- Talte kommandoer i diktering: ny linje, nyt afsnit og slet det sidste (slås til i indstillingerne)

* Thu Dec 03 2026 Ole Frandsen - 0.4.3-1
- Knapperne og ikonerne vises også første gang efter installation fra Microsoft Store (Windows)

* Tue Dec 01 2026 Ole Frandsen - 0.4.2-1
- Ny velkomstguide: én ting ad gangen, store valg og små animationer, der viser, hvad hvert valg gør
- Indstillingerne i samme udtryk: hver indstilling på sin egen række med en animation og Ja/Nej
- Vis teksten, mens den læses op: ordet, der læses, lyser gult
- LæsMed går ikke længere ned, når man skifter brug i indstillingerne (Windows)
- Talemodellen hentes i en kort mappe, så den også kan hentes med et langt brugernavn (Windows)

* Sun Nov 29 2026 Ole Frandsen - 0.4.1.1-1
- Ordlisten til ordforslag følger med programmet. Hunspell er ikke længere en afhængighed
- Microsoft Store: rigtig pakkeidentitet, start ved login uden pywinrt, skærmbilleder og logoer

* Sat Nov 28 2026 Ole Frandsen - 0.4.1.0-1
- Programmet hedder nu LæsMed (før Ordhjælp). Indstillinger og autostart flyttes med
- Repoet hedder nu LaesMed (links og installationsscript)
- Send en fejl eller et ønske fra menuen og "Om LæsMed"

* Sun Nov 22 2026 Ole Frandsen - 0.4.0.1-1
- Om Ordhjælp: forfattere og de frie projekter, Ordhjælp bygger på
- Repoet hedder nu OrdHjaelp (links og installationsscript)

* Sat Nov 21 2026 Ole Frandsen - 0.4.0.0-1
- Knaplinje: alle knapper samlet i en lille linje på skærmen, altid øverst
- Gør en scannet PDF søgbar, så teksten kan markeres og læses op
- Indstillingerne er delt i fire faner
- RPM-fil til Fedora bygges af GitHub Actions
- Kun Fedora KDE og Windows understøttes officielt

* Sat Nov 21 2026 Ole Frandsen - 0.3.0-1
- Windows: ordforslag og læs mens du skriver (tastaturovervågning og forslagsvindue)
- Windows: læs ved markering og læs under musen med UI Automation
- Windows: installer, zip-fil og install.ps1 uden administrator, med Hunspell og Tesseract
- Det skrevne ord bliver stående blandt ordforslagene
- Genvejene vises i menuerne, i en oversigt og i forslagsvinduet
- Velkomstvinduet: grundindstillinger første gang
- Vejledning i at vise ikonerne ved uret (Windows 11)
- Indstillinger uden afklippet tekst, også på små skærme (bidrag fra qvisty)

* Sat Nov 21 2026 Ole Frandsen - 0.2.0-1
- Hjælp til opsætning af ordforslag: vejledning og statustjek i indstillingerne
- Læs ordet/sætningen op mens du skriver virker nu også uden ordforslag
- Markeret tekst i LibreOffice Writer på Wayland læses via AT-SPI
- Læs ved markering og læs under musen (bidrag fra qvisty)
- Velkomstvindue: vælg og hent sprogmodeller; administration i indstillingerne
- Første udgave af Windows-understøttelse (bidrag fra qvisty)

* Sat Nov 21 2026 Ole Frandsen - 0.1.0-1
- Første udgave
