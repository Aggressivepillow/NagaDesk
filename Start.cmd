@echo off
cd /d "%~dp0"
if exist .venv\Scripts\python.exe goto deps
py -3.12 -m venv .venv || python -m venv .venv || goto failed
:deps
.venv\Scripts\python.exe -c "import hid,tkinter,pystray,PIL.Image" 2>nul || .venv\Scripts\python.exe -m pip install --require-hashes -r requirements.txt || goto failed
start "" ".venv\Scripts\pythonw.exe" "%~dp0app.py"
exit /b
:failed
echo Check Python 3.12 x64, Tk, pip, and internet connectivity.
pause
