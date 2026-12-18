@echo off
cd /d "%~dp0"
py -3.12 install_local.py
if errorlevel 1 goto failed
echo NagaDesk is installed. Open it from the Start menu.
pause
exit /b 0
:failed
echo Installation stopped. Check the messages above and confirm Python 3.12 x64 is installed.
pause
exit /b 1
