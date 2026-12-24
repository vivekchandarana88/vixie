; Built by build.ps1, which passes the version: ISCC /DAppVer=1.6.0 vixie.iss
#ifndef AppVer
  #error Run build.ps1
#endif

[Setup]
AppId=vixie
AppName=vixie
AppVersion={#AppVer}
DefaultDirName={autopf}\vixie
DefaultGroupName=vixie
OutputDir=installer
OutputBaseFilename=vixie_Setup_{#AppVer}
SetupIconFile=vixie_icon.ico
Compression=lzma2
SolidCompression=yes
PrivilegesRequired=lowest
UninstallDisplayIcon={app}\_internal\vixie_icon.ico
ChangesAssociations=yes

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Tasks]
Name: "desktopicon"; Description: "Create a Desktop shortcut"; GroupDescription: "Additional options:"
Name: "startup"; Description: "Start automatically with Windows (recommended)"; GroupDescription: "Additional options:"

[Files]
Source: "release\vixie\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\vixie"; Filename: "{app}\vixie.exe"; IconFilename: "{app}\_internal\vixie_icon.ico"; AppUserModelID: "vixie.dictation"
Name: "{autodesktop}\vixie"; Filename: "{app}\vixie.exe"; IconFilename: "{app}\_internal\vixie_icon.ico"; AppUserModelID: "vixie.dictation"; Tasks: desktopicon
Name: "{userstartup}\vixie"; Filename: "{app}\vixie.exe"; IconFilename: "{app}\_internal\vixie_icon.ico"; AppUserModelID: "vixie.dictation"; Tasks: startup

[Run]
; Windows remembers old icons; ask it to look again
Filename: "{sys}\ie4uinit.exe"; Parameters: "-show"; Flags: runhidden skipifdoesntexist
Filename: "{app}\vixie.exe"; Description: "Launch vixie now"; Flags: nowait postinstall skipifsilent
; After an update from inside vixie: open it again
Filename: "{app}\vixie.exe"; Flags: nowait; Check: WizardSilent

[Code]
// A running vixie would keep its files locked and block the new one from starting
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
begin
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM vixie.exe', '', SW_HIDE, ewWaitUntilTerminated, Code);
  Result := '';
end;
