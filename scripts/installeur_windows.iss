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
; Coché : demande l'administrateur une fois pour retirer le filtre d'Apple de l'iPod.
Name: "sansitunes"; Description: "{cm:SansITunes}"; Flags: unchecked

[CustomMessages]
fr.SansITunes=Utiliser iPod Sync sans iTunes (droits administrateur ; iTunes ne verra plus cet iPod). Branchez l'iPod avant de continuer.
en.SansITunes=Use iPod Sync without iTunes (administrator rights; iTunes will no longer see this iPod). Plug in the iPod first.
fr.PiloteEchec=Le réglage du pilote a échoué. Branchez l'iPod puis relancez l'installateur.
en.PiloteEchec=The driver setting failed. Plug in the iPod, then run the installer again.
fr.RemiseEchec=Le filtre d'Apple n'a pas été remis. Réinstallez « Appareils Apple » ou iTunes pour le rétablir.
en.RemiseEchec=The Apple filter was not restored. Reinstall Apple Devices or iTunes to restore it.

[Files]
Source: "..\dist\iPod Sync\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
Source: "pilote_windows.ps1"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\iPod Sync"; Filename: "{app}\iPod Sync.exe"
Name: "{autodesktop}\iPod Sync"; Filename: "{app}\iPod Sync.exe"; Tasks: desktopicon

[InstallDelete]
; Raccourci d'essai des premières constructions.
Type: files; Name: "{autoprograms}\iPod Sync (essai USB).lnk"

[Run]
Filename: "{app}\iPod Sync.exe"; Description: "{cm:LaunchProgram,iPod Sync}"; Flags: nowait postinstall skipifsilent

[Code]
function Pilote(Action: String): Boolean;
var
  Code: Integer;
begin
  Result := ShellExec('runas', ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'),
    '-NoProfile -ExecutionPolicy Bypass -File "' + ExpandConstant('{app}\pilote_windows.ps1') + '" ' + Action,
    '', SW_HIDE, ewWaitUntilTerminated, Code) and (Code = 0);
end;

// Le fichier témoin dit à la désinstallation qu'il faut remettre le filtre.
procedure CurStepChanged(CurStep: TSetupStep);
begin
  if (CurStep = ssPostInstall) and WizardIsTaskSelected('sansitunes') then
  begin
    if Pilote('-Retirer') then
      SaveStringToFile(ExpandConstant('{app}\pilote.actif'), '', False)
    else
      SuppressibleMsgBox(CustomMessage('PiloteEchec'), mbError, MB_OK, IDOK);
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if (CurUninstallStep = usUninstall) and FileExists(ExpandConstant('{app}\pilote.actif')) then
  begin
    if Pilote('-Remettre') then
      DeleteFile(ExpandConstant('{app}\pilote.actif'))
    else
      SuppressibleMsgBox(CustomMessage('RemiseEchec'), mbError, MB_OK, IDOK);
  end;
end;
