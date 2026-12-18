from unittest import TestCase
from unittest.mock import patch
import mouse_options as m
from install_local import FILES
from pathlib import Path

class Wheel(TestCase):
    def test_keep(self):
        with patch("protocol.command") as cmd:
            self.assertFalse(m.change(None,None))
            cmd.assert_not_called()
    def test_no_redundant_write(self):
        with patch("protocol.command",side_effect=[b'\0\2',b'\0\1']) as cmd:
            self.assertFalse(m.change(None,1))
            self.assertEqual(cmd.call_count,2)
    def test_volatile(self):
        with patch("protocol.command",side_effect=[b'\0\2',b'\0\1',b'',b'\0\2',b'\0\2']) as cmd:
            self.assertTrue(m.change(None,2))
            self.assertEqual(cmd.call_args_list[2].args,(None,21,0,[0,2]))
    def test_disabled(self):
        with patch("protocol.command",side_effect=[b'\0\2',b'\0\1']) as cmd:
            with self.assertRaises(ValueError): m.change(None,3)
            self.assertTrue(all(c.args[2]>=128 for c in cmd.call_args_list))
    def test_invalid(self):
        for response in [b'\0\7',b'\0\0',b'\1\1',b'\0']:
            with patch("protocol.command",return_value=response):
                with self.assertRaises(IOError): m.change(None,2)
    def test_revert(self):
        state=[b'\0\2',b'\0\1']
        with patch("protocol.command",side_effect=state+[b'']+state+[b'']+state) as cmd:
            with self.assertRaisesRegex(IOError,"restored"): m.change(None,2)
            self.assertEqual(cmd.call_args_list[5].args,(None,21,0,[0,1]))
    def test_unconfirmed(self):
        with patch("protocol.command",side_effect=[b'\0\2',b'\0\1',IOError(),IOError()]):
            with self.assertRaisesRegex(IOError,"Restore failed"): m.change(None,2)

class Slots(TestCase):
    def test_inventory(self):
        with patch("protocol.command",side_effect=[bytes([5]),bytes([2]),bytes([5,1,3,0,0,0]),bytes([3])+bytes(5)]) as cmd:
            slots,summary=m.inspect(None)
            self.assertEqual(slots,(1,3))
            self.assertTrue(summary.endswith("3"))
            self.assertTrue(all(c.args[2]>=128 for c in cmd.call_args_list))
    def test_bad_inventory(self):
        for ids in [(1,1),(2,6),(0,2)]:
            with patch("protocol.command",side_effect=[bytes([5]),bytes([2]),bytes([5,*ids,0,0,0])]):
                with self.assertRaises(IOError): m.inventory(None)
    def test_unassigned(self):
        with patch("mouse_options.inventory",return_value=(1,)):
            with self.assertRaises(ValueError): m.load_slot(None,2,12)
    def test_read_keys(self):
        def get(d,c,op,args):
            self.assertEqual((c,op,args[0]),(2,140,3))
            return args[:3]+bytes([2,2,0,4,0,0,0])
        with patch("mouse_options.inventory",return_value=(1,3)),patch("protocol.command",get):
            self.assertEqual(m.load_slot(None,3,6),[("None","A")]*6)
    def test_install_sources(self):
        for name in FILES:
            self.assertTrue(Path(__file__).with_name(name).is_file(),name)
