; Inno Setup script for the Kosh Windows installer.
; Per-user install: no admin rights needed. Installs to %LOCALAPPDATA%\Programs\Kosh;
; the app keeps its data in %LOCALAPPDATA%\Kosh, which uninstalling leaves alone.
;
; Build after PyInstaller has made dist\Kosh (see .github/workflows/release.yml):
;     iscc /DAppVersion=0.1.0 packaging\windows\kosh.iss
; Output: dist\Kosh-Setup-<version>.exe

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif

[Setup]
AppId={{6F3A2C1E-8B4D-4E7A-9C2F-1D5B7A3E9F40}
AppName=Kosh
AppVersion={#AppVersion}
AppVerName=Kosh {#AppVersion}
AppPublisher=Kosh
AppPublisherURL=https://github.com/DevankNassa/kosh
AppSupportURL=https://github.com/DevankNassa/kosh/issues
VersionInfoVersion={#AppVersion}
PrivilegesRequired=lowest
DefaultDirName={autopf}\Kosh
DisableDirPage=auto
DefaultGroupName=Kosh
DisableProgramGroupPage=yes
OutputDir=..\..\dist
OutputBaseFilename=Kosh-Setup-{#AppVersion}
SetupIconFile=..\icons\kosh.ico
UninstallDisplayIcon={app}\Kosh.exe
UninstallDisplayName=Kosh
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
; an update closes a running Kosh first
CloseApplications=force

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "..\..\dist\Kosh\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
; files from an older version
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{autoprograms}\Kosh"; Filename: "{app}\Kosh.exe"; Comment: "Start Kosh and open it in your browser"
Name: "{autodesktop}\Kosh"; Filename: "{app}\Kosh.exe"; Comment: "Start Kosh and open it in your browser"; Tasks: desktopicon

[Run]
Filename: "{app}\Kosh.exe"; Description: "Start Kosh now"; Flags: nowait postinstall skipifsilent

[UninstallRun]
; stop Kosh if it is running so its files can be removed
Filename: "{sys}\taskkill.exe"; Parameters: "/f /im Kosh.exe"; Flags: runhidden; RunOnceId: "StopKosh"

[UninstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  DataDir: String;
begin
  DataDir := ExpandConstant('{localappdata}\Kosh');
  if (CurUninstallStep = usPostUninstall) and DirExists(DataDir) and not UninstallSilent then
    MsgBox('Kosh has been removed. Your clients and market data were kept in' + #13#10 + DataDir + #13#10#13#10 +
           'Delete that folder if you no longer need them.', mbInformation, MB_OK);
end;
