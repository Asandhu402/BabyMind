#define MyAppName "BabyMind"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "BabyMind"
#define MyAppExeName "BabyMind.exe"

[Setup]
AppId={{B2D26F2E-AD9E-45B8-A8CE-2D8E2CDAA0D7}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\BabyMind
DefaultGroupName=BabyMind
OutputDir=installer
OutputBaseFilename=BabyMind-Setup
Compression=lzma2
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64
PrivilegesRequired=admin
WizardStyle=modern
UninstallDisplayIcon={app}\BabyMind.exe

[Files]
Source: "dist\BabyMind\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\BabyMind"; Filename: "{app}\BabyMind.exe"
Name: "{autodesktop}\BabyMind"; Filename: "{app}\BabyMind.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"

[Run]
Filename: "{app}\BabyMind.exe"; Description: "Launch BabyMind"; Flags: nowait postinstall skipifsilent
