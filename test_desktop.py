import sys, unittest, types
from unittest.mock import patch
from test_protocol import Device
import protocol as p
import desktop

@patch("protocol.sleep",lambda _:None)
class ReadOnly(unittest.TestCase):
    def test_bank_decode(self):
        d=Device()
        d.saved[80]=bytes([0,80,0,2,2,3,4,0,0,0])
        d.saved[81]=bytes([0,81,0,1,1,0,0,0,0,0])
        result=p.read_plate(d,6)
        self.assertEqual(result[:3],[("Ctrl+Shift","A"),("None","Keep"),("None","1")])
        self.assertEqual([r[10] for r in d.calls],list(range(80,86)))
        self.assertTrue(all(r[8]==140 for r in d.calls))

    def test_missing(self):
        with patch.dict(sys.modules,hid=types.SimpleNamespace(enumerate=lambda *_:[])):
            self.assertIn("Connect the dock",p.diagnostics(6))

    def test_no_writes_or_identifiers(self):
        d=Device()
        d.open_path=lambda path:None
        d.close=lambda:None
        hid=types.SimpleNamespace(enumerate=lambda *_:[dict(path=b"PRIVATE",serial_number="PRIVATE")],device=lambda:d)
        with patch.dict(sys.modules,hid=hid):
            report=p.diagnostics(12)
        self.assertIn("12 recognized",report)
        self.assertNotIn("PRIVATE",report)
        self.assertTrue(all(b[8]>=128 for b in d.calls))

    def test_startup_path(self):
        with patch.object(sys,"executable","C:/Users/User Name/Python/python.exe"),patch.object(sys,"frozen",False,create=True):
            command=desktop.launch_command()
            self.assertIn('pythonw.exe"',command)
            self.assertTrue(command.endswith("--tray"))

    def test_startup_toggle(self):
        data={}
        class Key:
            def __enter__(self): return self
            def __exit__(self,*args): pass
        def read(key,name):
            if name not in data: raise FileNotFoundError
            return data[name],1
        registry=types.SimpleNamespace(KEY_READ=1,KEY_SET_VALUE=2,HKEY_CURRENT_USER=1,REG_SZ=1,
            CreateKeyEx=lambda *args:Key(),QueryValueEx=read,
            SetValueEx=lambda key,name,i,t,v:data.update({name:v}),
            DeleteValue=lambda key,name:data.pop(name))
        with patch.dict(sys.modules,winreg=registry):
            self.assertFalse(desktop.startup())
            self.assertTrue(desktop.startup(True))
            self.assertTrue(desktop.startup())
            self.assertEqual(data["NagaDesk"],desktop.launch_command())
            self.assertFalse(desktop.startup(False))
            self.assertFalse(data)
