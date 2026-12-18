"""Windows tray and optional per-user sign-in launch."""
import os,sys,subprocess
from pathlib import Path
from threading import Thread
from queue import SimpleQueue,Empty

RUN=r"Software\Microsoft\Windows\CurrentVersion\Run"

def launch_command():
    if getattr(sys,"frozen",False):
        parts=[sys.executable]
    else:
        parts=[str(Path(sys.executable).with_name("pythonw.exe")),str(Path(__file__).with_name("app.py").absolute())]
    return subprocess.list2cmdline(parts+["--tray"])

def startup(enable=None):
    import winreg
    flags=winreg.KEY_READ | (winreg.KEY_SET_VALUE if enable is not None else 0)
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER,RUN,0,flags) as key:
        try:
            old=winreg.QueryValueEx(key,"NagaDesk")[0]
        except FileNotFoundError:
            old=None
        if enable is True:
            winreg.SetValueEx(key,"NagaDesk",0,winreg.REG_SZ,launch_command())
            return True
        if enable is False and old is not None:
            winreg.DeleteValue(key,"NagaDesk")
            return False
        return old is not None

class Tray:
    def __init__(self,root,show,quit_app,refresh,error,disabled=False):
        self.ready=False
        self.icon=None
        self.caption="NagaDesk • Waiting for mouse"
        self.queue=SimpleQueue()
        if disabled or os.name!="nt": return
        def drain():
            try:
                while True:
                    fn=self.queue.get_nowait()
                    completed=fn()
                    if fn is quit_app and completed: return
            except Empty:
                root.after(200,drain)
        def ready():
            self.ready=True
            if "--tray" in sys.argv: root.withdraw()
        def worker():
            try:
                import pystray
                from PIL import Image,ImageDraw
                img=Image.new("RGBA",(64,64),(0,0,0,0))
                pen=ImageDraw.Draw(img)
                pen.rounded_rectangle((9,2,55,62),radius=21,fill="#252131",outline="#ceb5ff",width=5)
                pen.rounded_rectangle((28,12,36,29),radius=4,fill="#ceb5ff")
                def item(label,action,default=False):
                    def clicked(icon,menu_item): self.queue.put(action)
                    return pystray.MenuItem(label,clicked,default=default)
                menu=pystray.Menu(item("Open NagaDesk",show,True),item("Refresh battery",refresh),item("Exit",quit_app))
                self.icon=pystray.Icon("NagaDesk",img,self.caption,menu)
                def setup(icon):
                    icon.visible=True
                    self.queue.put(ready)
                self.icon.run(setup)
            except Exception as exc:
                self.queue.put(lambda msg=str(exc):error("Tray unavailable • "+msg))
            finally:
                self.ready=False
                self.queue.put(show)
        Thread(target=worker,daemon=True).start()
        drain()

    def update(self,caption):
        self.caption="NagaDesk • "+caption
        if self.ready: self.icon.title=self.caption

    def stop(self):
        if self.ready: self.icon.stop()
