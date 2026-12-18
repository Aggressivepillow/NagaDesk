import unittest
from unittest.mock import patch
from plate_editor import Layout
import performance

class Plates(unittest.TestCase):
    def test_sizes(self):
        for count in (6,12):
            source=[["None","Keep"] for _ in range(count)]
            layout=Layout(source)
            layout.assign(count-1,"Ctrl","F5")
            self.assertEqual(layout.caption(count-1),"Ctrl+F5")
            self.assertEqual(source[-1],["None","Keep"])
            self.assertEqual(layout.undo(),count-1)
            self.assertEqual(layout.caption(count-1),"Keep")
            self.assertIsNone(layout.undo())
    def test_duplicate_detection(self):
        layout=Layout([("None","Keep")]*6)
        self.assertEqual(layout.duplicates(0),[])
        layout.assign(0,"Shift","A")
        layout.assign(2,"Shift","A")
        layout.assign(1,"Ctrl","A")
        self.assertEqual(layout.duplicates(0),[3])
        layout.assign(2,"Shift","Keep")
        self.assertEqual(layout.keys[2],("None","Keep"))
        self.assertEqual(layout.duplicates(0),[])
    def test_invalid(self):
        with self.assertRaises(ValueError): Layout([("None","A")]*2)
        layout=Layout([("None","Keep")]*12)
        with self.assertRaises(ValueError): layout.assign(0,"None","unsupported")
        self.assertIsNone(layout.undo())

class Polling(unittest.TestCase):
    def test_report(self):
        for div,frequency in [(8,125),(2,500),(1,1000)]:
            with patch("protocol.command",return_value=bytes([div])) as command:
                result=performance.rate_summary(None)
                self.assertIn(str(frequency)+" Hz",result)
                self.assertEqual("Maximum" in result,div==1)
                command.assert_called_once_with(None,0,133,[0])
    def test_already_max(self):
        with patch("protocol.command",return_value=bytes([1])) as cmd:
            self.assertIn("Already",performance.maximum_only(None))
            cmd.assert_called_once_with(None,0,133,[0])
    def test_only_polling(self):
        with patch("protocol.command",side_effect=[bytes([8]),b"",bytes([1])]) as cmd:
            self.assertIn("verified",performance.maximum_only(None))
            self.assertEqual([(c.args[1],c.args[2]) for c in cmd.call_args_list],[(0,133),(0,5),(0,133)])
    def test_mismatch_restore(self):
        with patch("protocol.command",side_effect=[bytes([2]),b"",bytes([8]),b"",bytes([2])]) as cmd:
            with self.assertRaisesRegex(IOError,"restored and verified"): performance.maximum_only(None)
            self.assertEqual(cmd.call_args_list[3].args,(None,0,5,bytes([2])))

class OutputTest(unittest.TestCase):
    def test_expected(self):
        from plate_editor import ButtonTest
        model=ButtonTest(12)
        for key in [*"1234567890","minus","equal"]:
            model.press(key,0)
            model.press(key,0)
            model.release()
        self.assertEqual(len(model.values),12)
        self.assertEqual([model.verdict(i) for i in range(1,13)],["Match"]*12)

    def test_wrong_keys(self):
        from plate_editor import ButtonTest
        model=ButtonTest(6)
        for key,state in [("KP_1",0),("Control_L",0),("2",4),("x",0)]:
            model.press(key,state)
            model.release()
        self.assertEqual(model.values,["Pad 1","Ctrl+2","Other"])
        self.assertEqual(model.verdict(1),"Check")

    def test_windows_lock_keys_do_not_modify_stock_keys(self):
        from plate_editor import ButtonTest
        for state in (8,10,0x18,0x1a):
            model=ButtonTest(12)
            for key in ["Num_Lock","Caps_Lock","Scroll_Lock",*"1234567890","minus","equal"]:
                model.press(key,state)
                model.release()
            self.assertEqual(model.values,list("1234567890-="))
            self.assertEqual(model.verdict(12),"Match")

    def test_actual_modifiers_still_detected(self):
        from plate_editor import output_label
        self.assertEqual(output_label("1",8|4),"Ctrl+1")
        self.assertEqual(output_label("equal",8|0x20000),"Alt+=")
        self.assertEqual(output_label("2",8|1),"Shift+2")
        self.assertEqual(output_label("2",8,windows=False),"Alt+2")
        self.assertEqual(output_label("KP_5",8),"Pad 5")

    def test_windows_digit_virtual_key(self):
        from plate_editor import output_label
        self.assertEqual(output_label("2",8,keycode=0x62),"Pad 2")
        self.assertEqual(output_label("2",8,keycode=0x32),"2")

class DirectUSB(unittest.TestCase):
    def test_wired_scan(self):
        from contextlib import nullcontext
        import plate_editor
        device=object()
        def answer(d,g,o,a):
            self.assertIs(d,device)
            if (g,o)==(5,132): return bytes([1])+bytes(5)
            self.assertEqual((g,o),(2,140))
            return a[:3]+bytes([2,2,0,30+a[1]-64,0,0,0]) if a[1]<74 else a[:3]+bytes([2,2,0,45+a[1]-74,0,0,0])
        with patch("protocol.connect",side_effect=AssertionError),patch("protocol.backend") as backend,patch("calibration.wired_mouse",return_value=nullcontext(device)),patch("protocol.command",side_effect=answer):
            backend.return_value.enumerate.return_value=[dict(usage_page=1,usage=6)]
            status=plate_editor.wired_status(12,{i:plate_editor.expected(i) for i in range(1,13)})
        self.assertIn("listed",status["info"])
        self.assertIn("slot 1",status["info"])
        self.assertEqual([status[i] for i in range(1,13)],["OK • "+k for k in "1234567890-="])

    def test_no_fallback(self):
        import plate_editor
        with patch("protocol.connect",side_effect=AssertionError),patch("protocol.backend") as backend:
            backend.return_value.enumerate.return_value=[]
            with self.assertRaisesRegex(IOError,"data cable"): plate_editor.wired_status(12,{})
