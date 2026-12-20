[Setup]
AppName=NagaDesk
AppVersion=0.26
AppId=NagaDesk.Windows
DefaultDirName={localappdata}\Programs\NagaDesk
PrivilegesRequired=lowest
OutputDir=installer
OutputBaseFilename=NagaDesk-Setup-0.26
UninstallDisplayIcon={app}\NagaDesk.exe
Compression=lzma2
SolidCompression=yes
AppMutex=Local\NagaDesk_SingleInstance

[Files]
Source: "dist\NagaDesk\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "README.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "LICENSE"; DestDir: "{app}"; DestName: "LICENSE.txt"; Flags: ignoreversion

[Icons]
Name: "{userprograms}\NagaDesk"; Filename: "{app}\NagaDesk.exe"; WorkingDir: "{app}"

Name: "{userprograms}\NagaDesk Demo"; Filename: "{app}\NagaDesk.exe"; Parameters: "--demo"; WorkingDir: "{app}"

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
