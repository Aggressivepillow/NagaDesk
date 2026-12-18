from unittest import TestCase
from unittest.mock import patch
from contextlib import nullcontext
import automatic as a

def profile(key="Keep",size=6):
    return dict(plate=str(size),keys=[["None",key] for _ in range(size)])

class Games(TestCase):
    def setUp(self):
        self.profiles={"Default":profile("A"),"WoW":profile(),"SC":profile("C")}
        self.profiles["WoW"]["keys"][1]=["Ctrl","F6"]
        self.rules=[("C:/Games/Wow.exe","WoW"),("D:/SC/Game.exe","SC")]
        self.g=a.Games(self.profiles,"Default",self.rules)

    def test_exact_path(self):
        self.assertEqual(self.g.target(r"c:\GAMES\wow.exe"),"WoW")
        for path in ["","D:/Games/Wow.exe","C:/Games/Wow.exe.bak","Wow.exe"]:
            self.assertEqual(self.g.target(path),"Default")

    def test_keep(self):
        self.assertEqual(self.g.maps["WoW"][0],("None","A"))
        self.assertEqual(self.g.maps["WoW"][1],("Ctrl","F6"))
        self.profiles["Default"]["keys"][0][1]="B"
        self.assertEqual(self.g.maps["Default"][0],("None","A"))

    def test_stable_focus(self):
        path=self.rules[0][0]
        self.g.active="Default"
        self.assertIsNone(self.g.observe(path))
        self.assertIsNone(self.g.observe(""))
        self.assertIsNone(self.g.observe(path))
        self.assertEqual(self.g.observe(path),"WoW")
        self.g.active="WoW"
        self.assertIsNone(self.g.observe(path))
        self.g.reset()
        self.assertIsNone(self.g.observe(path))
        self.assertEqual(self.g.observe(path),"WoW")

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            a.Games(self.profiles,"Default",self.rules+[("C:/Games/WOW.EXE","SC")])
    def test_different_plates(self):
        self.profiles["SC"]=profile("A",12)
        with self.assertRaises(ValueError): a.Games(self.profiles,"Default",self.rules)
    def test_missing_key(self):
        with self.assertRaises(ValueError): a.Games(self.profiles,"WoW",self.rules)
    def test_wrong_identity(self):
        with patch("protocol.connect",return_value=nullcontext(None)),patch("automatic.serial",return_value="different"),patch("protocol.apply_keys") as write:
            self.g.identity="first"
            with self.assertRaises(IOError): self.g.switch("SC")
            write.assert_not_called()
    def test_cannot_arm(self):
        with patch("protocol.connect",return_value=nullcontext(None)),patch("automatic.serial",return_value=None),patch("protocol.apply_keys") as write:
            with self.assertRaises(IOError): self.g.arm()
            write.assert_not_called()
    def test_switch_and_stop(self):
        with patch("protocol.connect",return_value=nullcontext(None)),patch("automatic.serial",return_value="ABC123"),patch("protocol.apply_keys") as write,patch("automatic.foreground",return_value=self.rules[1][0]):
            self.g.arm()
            self.assertFalse(self.g.switch("WoW"))
            self.assertTrue(self.g.switch("SC"))
            self.assertTrue(self.g.switch("Default",False))
            self.assertEqual([c.args[1] for c in write.call_args_list],[self.g.maps[x] for x in ("Default","SC","Default")])

class Guard(TestCase):
    @patch("protocol.sleep",lambda _:None)
    def test_focus_rollback(self):
        import protocol
        from test_protocol import Device
        device=Device()
        states=iter([True,False])
        with self.assertRaises(InterruptedError):
            protocol.apply_keys(device,[("None","B")]*6,guard=lambda:next(states))
        self.assertEqual(device.saved[80][6],30)
        self.assertNotIn(81,device.saved)

    @patch("protocol.sleep",lambda _:None)
    def test_identity_redacted(self):
        import protocol,types,sys
        from test_protocol import Device
        device=Device()
        device.open_path=lambda _:None
        device.close=lambda:None
        hid=types.SimpleNamespace(enumerate=lambda *_:[dict(path=b"hidden")],device=lambda:device)
        with patch.dict(sys.modules,hid=hid),patch("restore.serial",return_value="SECRET123"):
            result=protocol.diagnostics(6)
        self.assertNotIn("SECRET123",result)
        self.assertIn("Automatic device matching   •   Available",result)
