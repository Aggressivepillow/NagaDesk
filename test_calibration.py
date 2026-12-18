from unittest import TestCase
from unittest.mock import patch
from contextlib import nullcontext
from pathlib import Path
import tempfile,json
import calibration as c
import mouse_options as m

def reply(d,group,op,args):
    assert group==21 and op in (137,131,132)
    assert len(args)==80
    return args[:-1]+b"\x10"

class Calibration(TestCase):
    def test_getters(self):
        with patch("protocol.command",side_effect=reply) as cmd:
            image=c.read_image(None)
            self.assertEqual(len(image),560)
            self.assertEqual([v.args[2] for v in cmd.call_args_list],[137,131]+[132]*5)
    def test_bad_selector(self):
        with patch("protocol.command",return_value=bytes(80)):
            with self.assertRaises(IOError): c.read_image(None)
    def test_empty(self):
        with patch("protocol.command",side_effect=lambda d,g,o,a:a):
            with self.assertRaises(IOError): c.read_image(None)
    def test_twice(self):
        with patch("protocol.connect",return_value=nullcontext(None)),patch("restore.serial",return_value="ABC123"),patch("protocol.command",side_effect=reply) as cmd:
            token,image=c.capture(None)
            self.assertEqual(cmd.call_count,14)
            self.assertEqual(len(token),64)
            self.assertEqual(len(image),560)
    def test_mismatch(self):
        with patch("protocol.connect",return_value=nullcontext(None)),patch("restore.serial",return_value="ABC123"),patch("calibration.read_image",side_effect=[bytes(560),b"x"*560]):
            with self.assertRaises(IOError): c.capture(None)
    def test_identity(self):
        with patch("protocol.connect",return_value=nullcontext(None)),patch("restore.serial",return_value="ABC123"),patch("calibration.read_image") as read:
            with self.assertRaises(IOError): c.capture("other")
            read.assert_not_called()
    def test_analysis(self):
        def sample(t,s,r=0):
            return (bytes((t,s,t+s,r))+bytes(556)).hex()
        ref=sample(20,24)
        values=[ref,ref,sample(80,24),sample(20,24,1),sample(20,48),ref,ref]
        result=c.analysis(values)
        self.assertEqual(result["possible_tension_bytes"],[0])
        self.assertEqual(result["possible_step_bytes"],[1])
        self.assertEqual(result["shared"],[2])
        self.assertEqual(result["unstable"],1)
        self.assertTrue(result["original_matches"])
        self.assertIn("Inconclusive",c.summary(values))
    def test_resume(self):
        with tempfile.TemporaryDirectory() as temp:
            sess=c.Session(temp)
            token="a"*64
            sess.add((token,b"Z"*560))
            resumed=c.Session(temp)
            self.assertEqual(sess.samples,resumed.samples)
            path=Path(temp)/"report.json"
            resumed.export(path)
            self.assertNotIn(token,path.read_text())
            self.assertEqual(json.loads(path.read_text())["samples"][0]["label"],"original")
            resumed.undo()
            self.assertFalse(resumed.file.exists())
    def test_names(self):
        with patch("protocol.command",return_value=bytes([0,2,2,130,133,0,0,0,0])):
            self.assertEqual(m.names(None,2,2),("Distinct","Free scroll"))
            self.assertEqual(m.names(None,1,2),())
    def test_unknown_names(self):
        for value in [129,137,2]:
            with patch("protocol.command",return_value=bytes([0,2,2,129,value,0,0,0,0])):
                self.assertEqual(m.names(None,2,2),())
