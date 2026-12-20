@echo off
cd /d "%~dp0"
set "COMPILER="
for %%I in (ISCC.exe) do set "COMPILER=%%~$PATH:I"
if not defined COMPILER if exist "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" set "COMPILER=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not defined COMPILER if exist "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" set "COMPILER=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
if not defined COMPILER (
 echo Install Inno Setup 6 first or add ISCC.exe to PATH.
 pause
 exit /b 1
)
call Build-Windows.cmd installer
if errorlevel 1 exit /b 1
set "APPVER="
for /f "usebackq delims=" %%V in (`.build\Scripts\python.exe -c "import version;print(version.VERSION)"`) do set "APPVER=%%V"
if not defined APPVER goto failed
"%COMPILER%" /DAppVer=%APPVER% NagaDesk.iss
if errorlevel 1 goto failed
echo Created installer\NagaDesk-Setup-%APPVER%.exe
pause
exit /b 0
:failed
echo Installer compilation failed.
pause
exit /b 1
