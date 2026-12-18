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
