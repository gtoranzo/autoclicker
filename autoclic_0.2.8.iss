[Setup]
AppName=Auto Clicker
AppVersion=0.2.8
DefaultDirName={autopf}\AutoClicker
DefaultGroupName=Auto Clicker
OutputBaseFilename=AutoClick_Setup_0.2.8
Compression=lzma2
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
ArchitecturesAllowed=x64compatible
PrivilegesRequired=admin
WizardStyle=modern

[Files]
Source: "dist\AutoClick_0.2.8.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Auto Clicker"; Filename: "{app}\AutoClick_0.2.8.exe"
Name: "{commondesktop}\Auto Clicker"; Filename: "{app}\AutoClick_0.2.8.exe"

[Run]
Filename: "{app}\AutoClick_0.2.8.exe"; Description: "Iniciar Auto Clicker"; Flags: nowait postinstall skipifsilent