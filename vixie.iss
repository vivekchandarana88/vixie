; Built by build.ps1, which passes the version: ISCC /DAppVer=1.6.0 vixie.iss
#ifndef AppVer
  #error Run build.ps1
#endif

[Setup]
AppId=vixie
AppName=vixie
AppVersion={#AppVer}
AppPublisher=Vivek Chandarana
AppPublisherURL=https://github.com/vivekchandarana88/vixie
AppSupportURL=https://github.com/vivekchandarana88/vixie/issues
VersionInfoVersion={#AppVer}
VersionInfoProductName=vixie
VersionInfoProductVersion={#AppVer}
VersionInfoProductTextVersion={#AppVer}
VersionInfoDescription=vixie installer
VersionInfoCompany=Vivek Chandarana
InfoBeforeFile=PRIVACY.md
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
// A running vixie would keep its files locked and block the new one from starting. The mutex says whether
// one is still open, whatever its program is called.
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code, Tries: Integer;
begin
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM vixie.exe', '', SW_HIDE, ewWaitUntilTerminated, Code);
  Result := '';
  Tries := 0;
  while CheckForMutexes('Local\vixie_single_instance_mutex') do
  begin
    Tries := Tries + 1;
    if Tries > 100 then
    begin
      Result := 'vixie is still open. Please quit it and start the installation again.';
      Exit;
    end;
    Sleep(200);
  end;
end;

procedure CurUninstallStepChanged(Step: TUninstallStep);
var
  Code: Integer;
begin
  if Step = usUninstall then
    Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM vixie.exe', '', SW_HIDE, ewWaitUntilTerminated, Code);
  if (Step = usPostUninstall) and not UninstallSilent and DirExists(ExpandConstant('{userappdata}\vixie')) then
    if MsgBox('Delete your vixie settings and Gemini key as well?', mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      DelTree(ExpandConstant('{userappdata}\vixie'), True, True, True);
end;
