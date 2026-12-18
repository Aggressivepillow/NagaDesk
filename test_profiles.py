"""Headless profile smoke test with in-memory widget substitutes."""
import unittest, tempfile, os, importlib
from unittest.mock import patch
import tkinter as tk
from tkinter import ttk
class Widget(dict):
    def __init__(self,*args,**kw):
        super().__init__(kw)
    def __getattr__(self,name):
        return lambda *a,**k:None
    def current(self,i):
        self.set(self["values"][i])
    def set(self,v):
        self["value"]=str(v)
    def get(self):
        return self["value"]
    def configure(self,*args,**kw):
        self.update(kw)
class Profiles(unittest.TestCase):
    def test_roundtrip(self):
        with patch("desktop.Tray"), tempfile.TemporaryDirectory() as home, patch.dict(os.environ,LOCALAPPDATA=home), patch.multiple(tk,Tk=Widget,Button=Widget), patch.multiple(ttk,Style=Widget,Frame=Widget,Label=Widget,Button=Widget,Combobox=Widget), patch("protocol.battery",return_value=(65,"On battery")):
            import app
            app.name.set("Example")
            app.wheel=2
            app.settings=([400,800],2,500)
            app.rows[0][1].set("F8")
            app.plate.set("6")
            app.threshold.set("15")
            app.paint(app.lights["Dock"],"#123456")
            app.save()
            app.pool.shutdown()
            importlib.reload(app)
            app.pool.shutdown()
            self.assertEqual(app.name.get(),"Example")
            self.assertEqual(app.wheel,2)
            self.assertEqual(app.settings,([400,800],2,500))
            self.assertEqual(app.rows[0][1].get(),"F8")
            self.assertEqual(app.threshold.get(),"15")
            self.assertEqual(app.lights["Dock"]["text"],"#123456")
            app.db["profiles"]["Example"]["lights"]["Dock"]=["Spectrum","#789abc"]
            app.db["profiles"]["Example"]["lights"]["Mouse"]=["Off","#ff0000"]
            app.load()
            self.assertEqual(app.lights["Dock"]["text"],"#789abc")
            self.assertEqual(app.lights["Mouse"]["text"],"#000000")
            self.assertEqual(app.plate.get(),"6")
            app.name.set("Second")
            app.save()
            import json
            backup=json.loads((app.folder/"profiles.previous.json").read_text())
            self.assertEqual(list(backup["profiles"]),["Example"])
