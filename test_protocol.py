import unittest
from unittest.mock import patch
import protocol as p

class Device:
    def __init__(self):
        self.saved={}
        self.calls=[]
        self.reject=False
    def send_feature_report(self,b):
        self.calls.append(b)
        self.reply=bytearray(b)
        self.reply[1]=2
        if b[7:9]==bytes([2,12]):
            if self.reject and b[10]==65 and b[15]==5:
                self.reply[1]=3
            else:
                self.saved[b[10]]=b[9:19]
        if b[7:9]==bytes([2,140]):
            self.reply[9:19]=self.saved.get(b[10],bytes([0,b[10],0,2,1,0,30,0,0,0]))
            self.reply[89]=p.reduce(p.xor,self.reply[3:89])
        return len(b)
    def get_feature_report(self,*args):
        return self.reply

@patch("protocol.sleep",lambda t:None)
class Tests(unittest.TestCase):
    def test_frame(self):
        b=p.packet(31,7,128,[0,0])
        self.assertEqual((len(b),b[89],b[:9]),(91,133,bytes([0,0,31,0,0,0,2,7,128])))
    def test_corrupt(self):
        d=Device()
        d.get_feature_report=lambda *a:bytes(91)
        with self.assertRaises(IOError): p.command(d,7,128,[0,0])
    def test_plates(self):
        for size,base in [(6,80),(12,64)]:
            d=Device()
            self.assertEqual(p.apply_keys(d,[("Ctrl","A")]+[("None","Keep")]*(size-1)),1)
            self.assertEqual(d.saved,{base:bytes([0,base,0,2,2,1,4,0,0,0])})
    def test_restore(self):
        d=Device()
        d.reject=True
        with self.assertRaisesRegex(IOError,"Restore verified"):
            p.apply_keys(d,[("None","B")]*12)
        self.assertEqual(d.saved[64][6],30)
    def test_lights(self):
        for fx in p.MODES:
            d=Device()
            p.lighting(d,True,fx,"#abcdef")
            p.lighting(d,False,fx,"#abcdef")
            self.assertEqual([b[2] for b in d.calls],[255]*(2 if fx=="Off" else 4)+[31,31])
            self.assertEqual([b[10] for b in d.calls],[0]*(2 if fx=="Off" else 4)+[4,5])
    def test_alerts(self):
        self.assertIsNone(p.alert(12,"Charging",20,None))
        self.assertEqual(p.alert(20,"On battery",20,None),"Low battery")
        self.assertEqual(p.alert(100,"Charging",20,None),"Fully charged")
    def test_trend(self):
        w=p.DrainWatch()
        for i in range(241):
            result=w.update(i*60,90-i//60-(6 if i==240 else 0),"On battery")
        self.assertIn("Fast drain",result)
        self.assertIsNone(w.update(20000,10,"On battery"))
if __name__=="__main__":
    unittest.main()

class FixedColors(unittest.TestCase):
    def test_off(self):
        self.assertEqual(p.solid("#000000"),("Off","#000000"))
    def test_animated_rejected(self):
        d=Device()
        for fx in ["Spectrum","Breathing"]:
            with self.assertRaises(ValueError): p.lighting(d,True,fx,"#abcdef")
        self.assertFalse(d.calls)
    @patch("protocol.sleep",lambda _:None)
    def test_exact_color(self):
        d=Device()
        p.lighting(d,True,*p.solid("#2244FF"))
        self.assertEqual(d.calls[-1][9:18],bytes([1,0,1,0,0,1,34,68,255]))

class DockColor(unittest.TestCase):
    def test_full_static_sequence(self):
        with patch("protocol.command") as send:
            p.lighting(None,True,"Static","#112233")
            rgb=[1,0,1,0,0,1,17,34,51]
            self.assertEqual([call.args[1:] for call in send.call_args_list],[
                (0,4,[0,0],255),(15,2,rgb,255),(15,2,[0,0,8,0,0,0],255),(15,2,rgb,255)])
    def test_stop_on_failure(self):
        with patch("protocol.command",side_effect=[None,None,IOError("failed")]) as send:
            with self.assertRaises(IOError): p.lighting(None,True,"Static","#112233")
            self.assertEqual(send.call_count,3)

@patch("protocol.sleep",lambda _:None)
class ButtonTwo(unittest.TestCase):
    pad=bytes([0,65,0,2,2,0,90,0,0,0])
    top=bytes([0,65,0,2,2,0,31,0,0,0])

    def test_swap_and_restore(self):
        d=Device()
        d.saved={65:self.pad,68:bytes([0,68,1,2,2,0,34,0,0,0])}
        before=d.saved.copy()
        p.set_button_two(d,"Top-row 2")
        self.assertEqual(d.saved[65],self.top)
        p.set_button_two(d,"Top-row 2")
        p.set_button_two(d,"Numpad 2")
        self.assertEqual(d.saved,before)
        self.assertEqual([b[9:19] for b in d.calls if b[8]<128],[self.top,self.pad])

    def test_reject_unexpected_mapping(self):
        for index,value in enumerate((1,66,1,1,1,1,32,1,1,1)):
            d=Device()
            record=bytearray(self.pad)
            record[index]=value
            d.saved[65]=bytes(record)
            with self.assertRaises(p.ReportError): p.set_button_two(d,"Top-row 2")
            self.assertTrue(all(b[8]==140 for b in d.calls))

    def test_unstable_read(self):
        with patch("protocol.command",side_effect=[self.pad,self.top]) as cmd:
            with self.assertRaises(p.ReportError): p.set_button_two(None,"Top-row 2")
            self.assertTrue(all(call.args[2]==140 for call in cmd.call_args_list))

    def test_ambiguous_write_no_resend(self):
        with patch("protocol.command",side_effect=[self.pad,self.pad,IOError(),self.top,self.top]) as cmd:
            with self.assertRaisesRegex(p.ReportError,"reads back"): p.set_button_two(None,"Top-row 2")
            self.assertEqual([call.args[2] for call in cmd.call_args_list],[140,140,12,140,140])

    def test_transient_only_before_write(self):
        for replies in ([IOError()], [self.pad,IOError()]):
            with patch("protocol.command",side_effect=replies):
                with self.assertRaises(p.ButtonTwoUnavailable): p.set_button_two(None,"Top-row 2")
        with patch("protocol.command",side_effect=[self.pad,self.pad,b"",IOError(),self.pad]):
            with self.assertRaises(p.ReportError) as caught: p.set_button_two(None,"Top-row 2")
            self.assertNotIsInstance(caught.exception,p.ButtonTwoUnavailable)

    def test_fresh_button_two_reads(self):
        for first,second,result in [(self.top,self.top,"Top-row 2"),(self.pad,self.pad,"Numpad 2"),
                                    (self.top,self.pad,"Readings disagree")]:
            with patch("protocol.command",side_effect=[first,second]) as cmd:
                self.assertEqual(p.check_button_two(None),result)
                self.assertEqual([call.args[2] for call in cmd.call_args_list],[140,140])
