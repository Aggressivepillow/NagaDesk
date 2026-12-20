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
        stack.enter_context(patch.multiple(tk,Tk=Control,Toplevel=Control,Label=Control,Entry=Control,Button=Control))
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
    def test_dialog_updates_shared_settings(self):
        # performance_window lives in dialogs.py; its result must reach app.py's settings.
        self.ui["settings"]=([400,800],2,None)
        self.click("DPI & polling")
        self.click("Set 1000 Hz only • leave DPI unchanged")
        self.assertEqual(self.ui["settings"],([400,800],2,1000))
        self.assertFalse(self.ui["busy"])
        self.assertIs(self.ui["ui"].settings,self.ui["settings"])
    def test_no_wheel_control_writes(self):
        self.click("Wheel & onboard")
        self.click("Read device")
        self.click("Import thumb keys")
        self.assertEqual(self.ui["rows"][0][1].get(),"1")
        self.assertEqual(protocol.demo.writes,0)

    def test_dock_alert_threshold_and_restore(self):
        self.click("Apply dock lighting")
        self.ui["paint"](self.ui["lights"]["Dock"],"#112233")
        self.ui["simulate"](21,False)
        base=protocol.demo.writes
        self.ui["simulate"](20,False)
        self.assertEqual(protocol.demo.lights[255,0],bytes([1,0,2,1,0,1,255,0,0]))
        self.assertEqual(protocol.demo.writes,base+2)
        self.ui["simulate"](15,False)
        self.assertEqual(protocol.demo.writes,base+2)
        self.ui["simulate"](15,True)
        self.assertEqual(protocol.demo.lights[255,0][-3:],bytes.fromhex("bea0ff"))
        self.assertEqual(set(protocol.demo.lights),{(255,0)})
        self.assertFalse(protocol.demo.keys)

    def test_dock_alert_off_and_persistence(self):
        import dock_alert
        self.ui["paint"](self.ui["lights"]["Dock"],"#000000")
        self.click("Apply dock lighting")
        self.click("Low")
        saved=dock_alert.Alert(self.ui["folder"])
        self.assertTrue(saved.active)
        self.assertIsNone(saved.target((15,"Charging state unknown")))
        self.assertFalse(saved.target((21,"On battery")))
        self.click("Toggle alert")
        self.assertEqual(protocol.demo.lights[255,0],bytes([1,0,0,0,0,0]))
        self.assertFalse(dock_alert.Alert(self.ui["folder"]).enabled)
        self.click("Toggle alert")
        self.assertTrue(self.ui["pulse"].active)
        self.click("Normal")
        self.assertFalse(self.ui["pulse"].active)

    def test_dock_alert_preview(self):
        self.click("Apply dock lighting")
        with patch.object(self.ui["root"],"after") as timer:
            self.click("Test red pulse")
            self.assertTrue(self.ui["pulse"].active)
            delay,complete=timer.call_args.args
            self.assertEqual(delay,10000)
            complete()
            self.assertFalse(self.ui["pulse"].active)
            self.assertEqual(protocol.demo.lights[255,0][-3:],bytes.fromhex("bea0ff"))

    def test_dock_restore_on_exit(self):
        self.click("Apply dock lighting")
        self.click("Low")
        self.click("Exit")
        self.assertEqual(protocol.demo.lights[255,0][-3:],bytes.fromhex("bea0ff"))

    def test_isolated_button_two(self):
        self.click("Compare bindings")
        self.click("Use Numpad 2")
        self.assertEqual(protocol.demo.keys[bytes([0,65,0])][6],90)
        self.click("Compare bindings")
        self.click("Use top-row 2")
        self.assertEqual(protocol.demo.keys[bytes([0,65,0])][6],31)
        self.assertEqual(protocol.demo.writes,2)
        self.assertEqual(len(protocol.demo.keys),1)
        self.assertFalse(protocol.demo.lights)

    def test_two_short_disconnect_and_restart(self):
        import restore
        demo=protocol.demo
        pad=bytes([0,65,0,2,2,0,90,0,0,0])
        demo.keys[pad[:3]]=pad
        self.click("Refresh")
        self.assertEqual(demo.writes,0)
        self.ui["toggle_two"]()
        self.assertEqual(demo.writes,1)
        self.assertEqual(demo.keys[pad[:3]][6],31)
        self.click("Refresh")
        self.assertEqual(demo.writes,1)
        demo.keys[pad[:3]]=pad
        self.ui["two"]=restore.ButtonTwo(self.ui["folder"])
        self.click("Refresh")
        self.assertEqual(demo.writes,2)
        self.assertEqual(len(demo.keys),1)
        self.ui["toggle_two"]()
        demo.keys[pad[:3]]=pad
        self.click("Refresh")
        self.assertEqual(demo.writes,2)
        self.assertIsNone(restore.ButtonTwo(self.ui["folder"]).token)

    def test_wrong_identity_and_unexpected_key(self):
        self.ui["toggle_two"]()
        demo=protocol.demo
        demo.keys[bytes([0,65,0])]=bytes([0,65,0,2,2,0,90,0,0,0])
        with patch("restore.serial",return_value="OTHERDEVICE"):
            self.click("Refresh")
        self.assertTrue(self.ui["two"].paused)
        self.click("Refresh")
        self.assertEqual(demo.writes,0)
        self.ui["toggle_two"]()
        demo.keys.clear()
        self.ui["toggle_two"]()
        demo.keys[bytes([0,65,0])]=bytes([0,65,0,2,2,1,90,0,0,0])
        self.click("Refresh")
        self.assertTrue(self.ui["two"].paused)
        self.assertEqual(demo.writes,0)

    def test_two_retries_only_before_write_after_restart(self):
        import restore
        self.ui["toggle_two"]()
        demo=protocol.demo
        pad=bytes([0,65,0,2,2,0,90,0,0,0])
        demo.keys[pad[:3]]=pad
        self.ui["two"]=restore.ButtonTwo(self.ui["folder"])
        self.click("Charging")
        with patch("restore.serial",return_value=None):
            self.click("Normal")
        self.assertFalse(self.ui["two"].paused)
        with patch("restore.ButtonTwo.check",side_effect=protocol.ButtonTwoUnavailable("busy")):
            self.click("Refresh")
        self.assertEqual(demo.writes,0)
        self.click("Refresh")
        self.assertEqual(demo.writes,1)
        self.assertEqual(demo.keys[pad[:3]][6],31)
        demo.keys[pad[:3]]=pad
        with patch("protocol.set_button_two",side_effect=protocol.ReportError("Unconfirmed write")):
            self.click("Refresh")
        self.click("Refresh")
        self.assertTrue(self.ui["two"].paused)
        self.assertEqual(demo.writes,1)

    def test_skip_charging_and_other_plates(self):
        self.ui["toggle_two"]()
        demo=protocol.demo
        demo.keys[bytes([0,65,0])]=bytes([0,65,0,2,2,0,90,0,0,0])
        self.click("Charging")
        self.ui["plate"].set("6")
        self.click("Normal")
        self.assertEqual(demo.writes,0)
        self.ui["plate"].set("12")
        self.click("Offline")
        self.click("Normal")
        self.assertEqual(demo.writes,1)
