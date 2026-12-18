@echo off
cd /d "%~dp0"
py -3.12 app.py --demo
if errorlevel 1 (
 echo Demo requires Python 3.12 with Tk and the py launcher.
 pause
 exit /b 1
)
