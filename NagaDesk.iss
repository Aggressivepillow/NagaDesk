#ifndef AppVer
  #error Pass the version from version.py, for example ISCC /DAppVer=0.26 NagaDesk.iss (Build-Installer.cmd does this).
#endif

[Setup]
AppName=NagaDesk
AppVersion={#AppVer}
AppId=NagaDesk.Windows
DefaultDirName={localappdata}\Programs\NagaDesk
PrivilegesRequired=lowest
OutputDir=installer
OutputBaseFilename=NagaDesk-Setup-{#AppVer}
SetupIconFile=nagadesk.ico
UninstallDisplayIcon={app}\NagaDesk.exe
Compression=lzma2
SolidCompression=yes
AppMutex=Local\NagaDesk_SingleInstance

[Files]
Source: "dist\NagaDesk\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "nagadesk.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "README.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "LICENSE"; DestDir: "{app}"; DestName: "LICENSE.txt"; Flags: ignoreversion

[Icons]
Name: "{userprograms}\NagaDesk"; Filename: "{app}\NagaDesk.exe"; WorkingDir: "{app}"; IconFilename: "{app}\nagadesk.ico"

Name: "{userprograms}\NagaDesk Demo"; Filename: "{app}\NagaDesk.exe"; Parameters: "--demo"; WorkingDir: "{app}"; IconFilename: "{app}\nagadesk.ico"

[Run]
Filename: "{app}\NagaDesk.exe"; Description: "Open NagaDesk"; Flags: postinstall nowait skipifsilent unchecked

[Code]
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Command: String;
begin
  if CurUninstallStep = usUninstall then
    if RegQueryStringValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'NagaDesk', Command) then
      if (CompareText(Command, '"' + ExpandConstant('{app}\NagaDesk.exe') + '" --tray') = 0)
         or (CompareText(Command, ExpandConstant('{app}\NagaDesk.exe') + ' --tray') = 0) then
        RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'NagaDesk');
end;
