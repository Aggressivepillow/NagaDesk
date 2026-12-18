"""Run the real app callbacks with in-memory widgets and a simulated HID endpoint."""
import os,runpy,sys,tempfile,unittest
from concurrent.futures import Future
from contextlib import ExitStack
from pathlib import Path
import tkinter as tk
from tkinter import ttk
from unittest.mock import patch
import protocol
from test_profiles import Widget

class FastPool:
    def __init__(self,*args): pass
    def submit(self,job):
        f=Future()
        try: f.set_result(job())
        except Exception as err: f.set_exception(err)
        return f
    def shutdown(self): pass

class Control(Widget):
    buttons={}
    def winfo_exists(self): return True
    def __init__(self,*a,**kw):
        super().__init__(*a,**kw)
        if "command" in kw and "text" in kw: self.buttons[kw["text"]]=kw["command"]
    def insert(self,index,text): self.set(text)

class Application(unittest.TestCase):
    def setUp(self):
        stack=ExitStack()
        self.addCleanup(stack.close)
        self.folder=Path(stack.enter_context(tempfile.TemporaryDirectory()))
        stack.enter_context(patch.dict(os.environ,LOCALAPPDATA=str(self.folder)))
        stack.enter_context(patch.dict(sys.modules,hid=None,pystray=None))
        stack.enter_context(patch.object(sys,"argv",["app.py","--demo"]))
        stack.enter_context(patch.object(protocol,"demo",None))
        stack.enter_context(patch.multiple(tk,Tk=Control,Toplevel=Control,Entry=Control,Button=Control))
        stack.enter_context(patch.multiple(ttk,Style=Control,Frame=Control,Label=Control,Button=Control,Combobox=Control))
        stack.enter_context(patch("concurrent.futures.ThreadPoolExecutor",FastPool))
        stack.enter_context(patch("tkinter.messagebox.showinfo"))
        stack.enter_context(patch("tkinter.messagebox.askyesno",return_value=True))
        Control.buttons={}
        self.ui=runpy.run_path(str(Path(__file__).with_name("app.py")))["save"].__globals__
        self.click=lambda key:Control.buttons[key]()
    def test_demo_only(self):
        self.assertEqual(self.ui["reading"],(72,"On battery"))
        self.click("Low")
        self.assertEqual(self.ui["last"],"Low battery")
        self.click("Charging")
        self.assertIsNone(self.ui["last"])
        self.click("Full")
        self.assertEqual(self.ui["last"],"Fully charged")
        self.click("Offline")
        self.assertIsNone(self.ui["reading"])
        self.click("Normal")
        self.assertEqual(self.ui["reading"],(72,"On battery"))
        self.click("Check dock")
        self.assertIn("SIMULATION",(self.folder/"NagaDesk-Demo"/"dock-check.txt").read_text(encoding="utf8"))
        self.assertFalse((self.folder/"NagaDesk").exists())
        self.assertEqual(protocol.demo.writes,0)
    def test_controls(self):
        self.click("Button map")
        self.click("Use in editor")
        self.click("Wheel & onboard")
        self.click("Read device")
        self.click("Import thumb keys")
        self.click("DPI & polling")
        self.click("Set 1000 Hz only • leave DPI unchanged")
        self.assertEqual(self.ui["settings"][2],1000)
        self.click("Match mouse")
        self.click("Apply all")
        self.assertEqual(protocol.demo.rate,1)
        self.assertEqual(len(protocol.demo.lights),3)
        self.click("Save profile")
        self.click("Load")
        self.click("Backups")
        self.click("Battery history")
        self.assertFalse(self.ui["busy"])
    def test_blocked_in_demo(self):
        self.click("Calibrate wheel")
        self.assertFalse(self.ui["calibrating"])
        self.click("Start at sign-in")
        self.assertIn("disabled",self.ui["status"]["text"])
        self.click("Game profiles")
        self.assertIsNone(self.ui["games"])
    def test_failed_apply(self):
        self.click("DPI & polling")
        with patch("performance.maximum_only",side_effect=IOError("mock")):
            self.click("Set 1000 Hz only • leave DPI unchanged")
        self.assertIsNone(self.ui["settings"][2])
    def test_no_wheel_control_writes(self):
        self.click("Wheel & onboard")
        self.click("Read device")
        self.click("Import thumb keys")
        self.assertEqual(self.ui["rows"][0][1].get(),"1")
        self.assertEqual(protocol.demo.writes,0)
