[Setup]
AppName=Auto Clicker
AppVersion=0.3.0
DefaultDirName={autopf}\AutoClicker
DefaultGroupName=Auto Clicker
OutputBaseFilename=AutoClick_Setup_0.3.0
Compression=lzma2
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
ArchitecturesAllowed=x64compatible
PrivilegesRequired=admin
WizardStyle=modern

[Files]
Source: "dist\AutoClick_0.3.0.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Auto Clicker"; Filename: "{app}\AutoClick_0.3.0.exe"
Name: "{commondesktop}\Auto Clicker"; Filename: "{app}\AutoClick_0.3.0.exe"

[Run]
Filename: "{app}\AutoClick_0.3.0.exe"; Description: "Iniciar Auto Clicker"; Flags: nowait postinstall skipifsilent