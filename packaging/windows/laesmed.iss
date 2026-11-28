; Inno Setup: installer til LæsMed på Windows.
; Bygges af build-installer.ps1, som giver versionen med: ISCC /DAppVersion=0.3.0 laesmed.iss
;
; Installeres for den aktuelle bruger (kræver ikke administrator), ligesom LæsMeds
; autostart, indstillinger og sprogmodeller også er pr. bruger.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{6E0C5B7A-3F0D-4C55-9C1B-0D5A2F7E9B41}
AppName=LæsMed
AppVersion={#AppVersion}
AppVerName=LæsMed {#AppVersion}
AppPublisher=Ole Frandsen
AppPublisherURL=https://github.com/froksen/OrdHjaelp
AppSupportURL=https://github.com/froksen/OrdHjaelp/issues
DefaultDirName={autopf}\LaesMed
DefaultGroupName=LæsMed
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
LicenseFile=..\..\LICENSE
OutputDir=..\..\dist
OutputBaseFilename=LaesMed-{#AppVersion}-Setup
SetupIconFile=build\laesmed.ico
UninstallDisplayIcon={app}\LaesMed.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "danish"; MessagesFile: "compiler:Languages\Danish.isl"

[Tasks]
Name: "autostart"; Description: "Start LæsMed automatisk, når der logges ind"
Name: "desktopicon"; Description: "Genvej på skrivebordet"; Flags: unchecked

[InstallDelete]
; Programmet hed før Ordhjælp. Samme AppId, så den gamle udgave opdateres i sin mappe,
; men den gamle .exe og de gamle genveje skal væk.
Type: files; Name: "{app}\Ordhjaelp.exe"
Type: filesandordirs; Name: "{app}\_internal\ordhjaelp"
Type: files; Name: "{autoprograms}\Ordhjælp.lnk"
Type: files; Name: "{autodesktop}\Ordhjælp.lnk"

[Files]
Source: "..\..\dist\LaesMed\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\LæsMed"; Filename: "{app}\LaesMed.exe"; Comment: "Dansk læse- og skrivehjælp"
Name: "{autodesktop}\LæsMed"; Filename: "{app}\LaesMed.exe"; Tasks: desktopicon

[Registry]
; Samme værdi som LæsMeds egen indstilling "Start LæsMed automatisk", så de følges ad
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; \
  ValueName: "LaesMed"; ValueData: """{app}\LaesMed.exe"" start"; \
  Flags: uninsdeletevalue; Tasks: autostart

[Run]
Filename: "{app}\LaesMed.exe"; Description: "Start LæsMed nu"; \
  Flags: nowait postinstall skipifsilent

[UninstallRun]
; Luk LæsMed pænt, før filerne fjernes
Filename: "{app}\LaesMed.exe"; Parameters: "afslut"; Flags: runhidden waituntilterminated; \
  RunOnceId: "LukLaesMed"

[Code]
// Ordhjælps gamle autostart peger på Ordhjaelp.exe, som ikke findes mere
procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssInstall then
    RegDeleteValue(HKEY_CURRENT_USER, 'Software\Microsoft\Windows\CurrentVersion\Run', 'Ordhjaelp');
end;

// Autostart-værdien fjernes også, hvis den blev slået til inde i LæsMed
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
    RegDeleteValue(HKEY_CURRENT_USER, 'Software\Microsoft\Windows\CurrentVersion\Run', 'LaesMed');
end;
