"""Per-user Windows source installation. Does not change profiles or startup."""
import os,sys,subprocess,shutil,uuid
from pathlib import Path
from version import VERSION

FILES="dock_alert.py theme.py apply_profile.py profiles.py simulator.py calibration.py app.py automatic.py desktop.py history.py mouse_options.py performance.py plate_editor.py protocol.py restore.py dialogs.py version.py requirements.txt README.txt LICENSE nagadesk.ico".split()
SHORTCUT=r"""
$ErrorActionPreference = 'Stop'
$menu = [Environment]::GetFolderPath('Programs')
$link = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $menu 'NagaDesk.lnk'))
$link.TargetPath = $env:NAGADESK_PY
$link.Arguments = '"' + (Join-Path $env:NAGADESK_APP 'app.py') + '"'
$link.WorkingDirectory = $env:NAGADESK_APP
$link.IconLocation = (Join-Path $env:NAGADESK_APP 'nagadesk.ico')
$link.Save()
"""

def install():
    if sys.platform!="win32" or sys.version_info[:2]!=(3,12):
        raise SystemExit("Run Install.cmd on Windows with Python 3.12.")
    from ctypes import WinDLL
    kernel=WinDLL("kernel32",use_last_error=True)
    if kernel.OpenMutexW(0x100000,False,"Local\\NagaDesk_SingleInstance"):
        raise SystemExit("Exit NagaDesk from the tray before installing.")
    src=Path(__file__).resolve().parent
    base=Path(os.environ["LOCALAPPDATA"])/"Programs"/"NagaDesk-Source"
    base.mkdir(parents=True,exist_ok=True)
    dest=base/(VERSION+"-"+uuid.uuid4().hex[:8])
    dest.mkdir()
    for filename in FILES:
        shutil.copyfile(src/filename,dest/filename)
    env=dest/"venv"
    subprocess.run([sys.executable,"-m","venv",env],check=True)
    python=env/"Scripts"/"python.exe"
    subprocess.run([python,"-m","pip","install","--require-hashes","-r",dest/"requirements.txt"],check=True)
    subprocess.run([python,"-c","import theme,apply_profile,profiles,simulator,calibration,tkinter,hid,pystray,PIL.Image,mouse_options,automatic,performance,history,restore,desktop,plate_editor,dialogs,version"],cwd=dest,check=True)
    powershell=Path(os.environ["SystemRoot"])/"System32"/"WindowsPowerShell"/"v1.0"/"powershell.exe"
    subprocess.run([powershell,"-NoProfile","-NonInteractive","-Command",SHORTCUT],
                   env=dict(os.environ,NAGADESK_PY=str(python.with_name("pythonw.exe")),NAGADESK_APP=str(dest)),check=True)
    print("Installed in",dest)

if __name__=="__main__":
    install()
