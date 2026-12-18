@echo off
cd /d "%~dp0"
py -3.12 -m unittest -v > "%TEMP%\NagaDesk-self-test.txt" 2>&1
if errorlevel 1 goto failed
py -3.12 smoke_windows.py >> "%TEMP%\NagaDesk-self-test.txt" 2>&1
if errorlevel 1 goto failed
py -3.12 demo_checks.py >> "%TEMP%\NagaDesk-self-test.txt" 2>&1
if errorlevel 1 goto failed
echo Software checks passed. No mouse was accessed.
echo Report in "%TEMP%\NagaDesk-self-test.txt"
pause
exit /b 0
:failed
type "%TEMP%\NagaDesk-self-test.txt"
echo Self-test failed. Check Windows Python 3.12 and Tk.
pause
exit /b 1
