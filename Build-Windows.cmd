@echo off
cd /d "%~dp0"
if not exist .build\Scripts\python.exe py -3.12 -m venv .build
if not exist .build\Scripts\python.exe goto failed
set "PY=.build\Scripts\python.exe"
"%PY%" -m pip install --require-hashes -r build-requirements.txt || goto failed
"%PY%" -m unittest -v || goto failed
"%PY%" smoke_windows.py || goto failed
"%PY%" -m PyInstaller --noconfirm --clean --windowed --onedir --name NagaDesk --icon nagadesk.ico --add-data "nagadesk.ico;." --hidden-import pystray._win32 --hidden-import hid app.py || goto failed
copy /y LICENSE "dist\NagaDesk\LICENSE.txt" >nul || goto failed
start "" /wait "dist\NagaDesk\NagaDesk.exe" --self-check
if errorlevel 1 goto failed
echo Launch dist\NagaDesk\NagaDesk.exe. Keep its entire folder together.
if /I "%~1"=="installer" exit /b 0
pause
exit /b 0
:failed
echo Build failed. Review the output above.
pause
exit /b 1
