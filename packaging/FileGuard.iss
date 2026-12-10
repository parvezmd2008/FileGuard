#define AppVersion "2.0.1"
[Setup]
#ifdef VerifyBuild
AppId={{28126166-9E4F-44A3-B297-951A2B39E87B}
#else
AppId={{D19A94BA-CFCB-44AF-9523-4874439B0B6F}
#endif
AppName=FileGuard
AppVersion={#AppVersion}
AppPublisher=FileGuard
DefaultDirName={localappdata}\Programs\FileGuard
DefaultGroupName=FileGuard
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
#ifdef VerifyBuild
OutputDir=..\build\installer-verification
OutputBaseFilename=FileGuard-Verification-Setup
#else
OutputDir=..\release
OutputBaseFilename=FileGuard-Setup-{#AppVersion}-x64
#endif
SetupIconFile=assets\FileGuard.ico
UninstallDisplayIcon={app}\FileGuard.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
SetupLogging=yes

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"; Flags: unchecked

[Files]
Source: "..\dist\FileGuard\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "tools\MicrosoftEdgeWebview2Setup.exe"; Flags: dontcopy

[Icons]
Name: "{group}\FileGuard"; Filename: "{app}\FileGuard.exe"
Name: "{group}\Uninstall FileGuard"; Filename: "{uninstallexe}"
Name: "{userdesktop}\FileGuard"; Filename: "{app}\FileGuard.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\FileGuard.exe"; Description: "Open FileGuard"; Flags: nowait postinstall skipifsilent

[Code]
function HasWebView2: Boolean;
var Version: String;
begin
  Result := (RegQueryStringValue(HKCU, 'Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', Version) and (Version <> '') and (Version <> '0.0.0.0')) or
    (RegQueryStringValue(HKLM32, 'Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}', 'pv', Version) and (Version <> '') and (Version <> '0.0.0.0'));
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var Code: Integer;
begin
  Result := '';
  if not HasWebView2 then begin
    if not WizardSilent then
      if MsgBox('FileGuard needs Microsoft WebView2 to display its interface. Setup will install it now. Internet access is required. Continue?', mbConfirmation, MB_YESNO) <> IDYES then begin
        Result := 'Microsoft WebView2 is required. Setup was cancelled.';
        Exit;
      end;
    ExtractTemporaryFile('MicrosoftEdgeWebview2Setup.exe');
    if not Exec(ExpandConstant('{tmp}\MicrosoftEdgeWebview2Setup.exe'), '/silent /install', '', SW_HIDE, ewWaitUntilTerminated, Code) then begin
      Result := 'Could not start Microsoft WebView2 setup. Check internet access and run Setup again.';
      Exit;
    end;
    if not HasWebView2 then
      Result := 'Microsoft WebView2 installation did not finish successfully. Check internet access and run Setup again.';
  end;
end;
