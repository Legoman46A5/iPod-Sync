; Installateur Windows (Inno Setup 6). La version est passée par /DVersion=x.y.z
#ifndef Version
  #define Version "0.0.0"
#endif

[Setup]
AppId={{7C1E5B0A-3D4F-4E8B-9A57-2B6D9C40F1A3}
AppName=iPod Sync
AppVersion={#Version}
; Installation pour l'utilisateur seul : aucun mot de passe administrateur.
PrivilegesRequired=lowest
DefaultDirName={autopf}\iPod Sync
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
OutputDir=..\dist
OutputBaseFilename=iPod-Sync-Windows-Setup
UninstallDisplayIcon={app}\iPod Sync.exe

[Languages]
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; Flags: unchecked

[Files]
Source: "..\dist\iPod Sync\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\iPod Sync"; Filename: "{app}\iPod Sync.exe"
Name: "{autodesktop}\iPod Sync"; Filename: "{app}\iPod Sync.exe"; Tasks: desktopicon
Name: "{autoprograms}\iPod Sync (essai USB)"; Filename: "{app}\iPod Sync.exe"; Parameters: "--essai-usb"

[Run]
Filename: "{app}\iPod Sync.exe"; Description: "{cm:LaunchProgram,iPod Sync}"; Flags: nowait postinstall skipifsilent
