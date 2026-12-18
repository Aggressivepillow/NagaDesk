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

class Wired(TestCase):
    def test_usb_reads_only(self):
        from unittest.mock import Mock
        hid=Mock()
        hid.enumerate.return_value=[dict(path=b"wired")]
        def answer(d,group,op,args):
            self.assertGreaterEqual(op,128)
            if (group,op)==(0,130): return b"DEMO123".ljust(22,b"\0")
            return reply(d,group,op,args)
        with patch("protocol.backend",return_value=hid),patch("protocol.command",side_effect=answer) as cmd,patch("protocol.connect") as dock:
            token,image=c.capture(None,"USB")
        self.assertEqual(len(image),560)
        self.assertEqual(cmd.call_count,17)
        hid.enumerate.assert_called_once_with(0x1532,0x00a7)
        hid.device.return_value.close.assert_called_once()
        dock.assert_not_called()

    def test_no_dock_fallback(self):
        with patch("protocol.backend") as backend,patch("protocol.connect") as dock:
            backend.return_value.enumerate.return_value=[]
            with self.assertRaisesRegex(IOError,"USB data cable"): c.capture(None,"USB")
            dock.assert_not_called()

    def test_empty_detail_and_close(self):
        with patch("protocol.backend") as backend,patch("restore.serial",return_value="DEMO123"),patch("protocol.command",side_effect=lambda d,g,o,a:a):
            backend.return_value.enumerate.return_value=[dict(path=b"wired")]
            with self.assertRaisesRegex(IOError,"2, 3.*0 / 0 / 0 / 0 / 0 / 0 / 0"): c.capture(None,"USB")
            backend.return_value.device.return_value.close.assert_called_once()

    def test_single_empty_block_rejected(self):
        def partial(d,g,o,a):
            return a if o==131 else reply(d,g,o,a)
        with patch("protocol.command",side_effect=partial):
            with self.assertRaisesRegex(IOError,"2.*1 / 0 / 1"): c.read_image(None)

    def test_connection_lock(self):
        with tempfile.TemporaryDirectory() as folder:
            session=c.Session(folder)
            data=("a"*64,b"X"*560)
            session.add(data,"USB")
            session=c.Session(folder)
            self.assertEqual(session.source,"USB")
            with self.assertRaises(ValueError): session.add(data,"Dock")
            self.assertEqual(len(session.samples),1)
            session.undo()
            session.add(data,"Dock")
            self.assertEqual(session.source,"Dock")

class PartialCapture(TestCase):
    def sample(self,d,group,op,args):
        self.assertEqual(group,21)
        self.assertIn(op,(137,131,132))
        n={137:26,131:12,132:0}[op]
        return args[:80-n]+bytes([24])*n

    def test_two_matching_partial_reads_are_separate(self):
        with patch("calibration.wired_mouse",return_value=nullcontext(None)),patch("restore.serial",return_value="SERIAL999"),patch("protocol.command",side_effect=self.sample) as cmd:
            result=c.capture(None,"USB",diagnostic=True)
        self.assertEqual(cmd.call_count,14)
        self.assertIsInstance(result,c.Partial)
        self.assertIn("B2",result.preview())
        with tempfile.TemporaryDirectory() as folder:
            session=c.Session(folder)
            path=result.save(folder)
            content=path.read_text()
            record=json.loads(content)
            self.assertEqual(record["nonzero_after_header"],[26,12,0,0,0,0,0])
            self.assertEqual([block["number"] for block in record["blocks"]],[1,2])
            self.assertNotIn("SERIAL999",content)
            self.assertNotIn("identity",content)
            with self.assertRaises(ValueError): session.add(result,"USB")
            self.assertFalse(session.file.exists())

    def test_unstable_partial_or_changed_identity(self):
        for after in ("ABC123","DEF456"):
            with patch("protocol.connect",return_value=nullcontext(None)),patch("restore.serial",side_effect=["ABC123",after]),patch("calibration.read_image",side_effect=[b"x"+bytes(559),(b"y" if after=="ABC123" else b"x")+bytes(559)]):
                with self.assertRaises(IOError): c.capture(None,diagnostic=True)

    def test_empty_echo_not_exportable(self):
        with patch("protocol.command",side_effect=lambda d,g,o,a:a):
            with self.assertRaises(IOError): c.read_image(None,diagnostic=True)

    def test_full_stays_supported(self):
        with patch("protocol.connect",return_value=nullcontext(None)),patch("restore.serial",return_value="ABC123"),patch("protocol.command",side_effect=reply):
            token,data=c.capture(None,diagnostic=True)
        self.assertEqual(len(data),560)

class CountedProbe(TestCase):
    def answer(self,d,g,op,args):
        assert g==21 and op in (137,131,132)
        if op==137: return args[:1]+b'\x28'+bytes(78)
        if op==131:
            return bytes.fromhex("01060101 00000000 e273c740 00000000 e273c740 003000300003").ljust(80,b'\0')
        if not args[6]: return args
        size=48 if args[2]<3 else 3
        points=b''.join(c.struct.pack('<ff',15*i/(size-1),.1) for i in range(args[4],args[4]+args[6]))
        return (args[:7]+points).ljust(80,b'\0')

    def test_full_probe(self):
        with patch("calibration.wired_mouse",return_value=nullcontext(None)),patch("restore.serial",return_value="serial"),patch("protocol.command",side_effect=self.answer) as cmd:
            result=c.capture(None,"USB",diagnostic=True)
        self.assertEqual(cmd.call_count,40)
        self.assertEqual(len(result.probe["replies"]),13)
        self.assertIn("48 / 48 / 3",result.preview())
        self.assertIn("steps per turn  24",result.preview())
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(json.loads(result.save(folder).read_text())["curve_probe"],result.probe)
            with self.assertRaises(ValueError): c.Session(folder).add(result,"USB")

    def test_empty_and_mismatch(self):
        for response in (lambda d,g,o,a:a,lambda d,g,o,a:bytes(80)):
            with patch("protocol.command",side_effect=response) as cmd:
                with self.assertRaises(IOError): c.read_curves(None,(48,48,3))
                self.assertEqual(cmd.call_count,1)

    def test_unstable_and_invalid(self):
        image=bytes(80)+self.answer(None,21,131,None)+bytes(400)
        with patch("calibration.read_curves",side_effect=[(b"a",),(b"b",)]):
            self.assertNotIn("replies",c.curve_probe(None,image))
        self.assertIsNone(c.curve_counts(image[:100]+b'\xff'+image[101:]))
        self.assertNotIn("Estimated",c.describe_curves((2,2,2),[bytes(80)]*3))

class GuidedCurves(TestCase):
    def sample(self,steps=30,peak=.1199):
        def answer(d,g,op,args):
            raw=CountedProbe().answer(d,g,op,args)
            if op!=132 or not args[6] or args[2]==3: return raw
            return (args[:7]+b"".join(c.struct.pack("<ff",360*i/(steps*47),peak)
                    for i in range(args[4],args[4]+args[6]))).ljust(80,b"\0")
        with patch("calibration.wired_mouse",return_value=nullcontext(None)),patch("restore.serial",return_value="serial"),patch("protocol.command",side_effect=answer):
            return c.capture(None,"USB",diagnostic=True,guided=True)

    def test_guided_round_trip(self):
        with tempfile.TemporaryDirectory() as folder:
            original=self.sample()
            ref=self.sample(24,.04)
            for entry in (original,ref,self.sample(24,.16),ref,self.sample(48,.04),ref,original):
                session=c.Session(folder)
                session.add(entry,"USB")
            session=c.Session(folder)
            self.assertEqual(len(session.samples),7)
            self.assertIn("original curves match",c.summary(session.samples))
            path=Path(folder)/"output.json"
            session.export(path)
            data=json.loads(path.read_text())
            self.assertNotIn(session.identity,path.read_text())
            self.assertTrue(data["analysis"]["both_peaks_increased"])
            self.assertTrue(data["analysis"]["steps_doubled"])
            self.assertEqual(data["analysis"]["measurements"][0]["steps_per_turn"],30)
            session.undo()
            session.add(self.sample(30,.08),"USB")
            self.assertFalse(c.analysis(session.samples)["original_curves_match"])

    def test_wrong_target_and_no_change(self):
        with tempfile.TemporaryDirectory() as folder:
            session=c.Session(folder)
            session.add(self.sample(),"USB")
            with self.assertRaisesRegex(ValueError,"Expected 24"): session.add(self.sample(),"USB")
            session.add(self.sample(24,.04),"USB")
            with self.assertRaisesRegex(ValueError,"unchanged"): session.add(self.sample(24,.04),"USB")
            self.assertEqual(len(c.Session(folder).samples),2)

    def test_incomplete_or_bad_points(self):
        token,sample=self.sample()
        with self.assertRaises(ValueError): c.measured(dict(sample,points=sample["points"][:-1]))
        sample["points"][0]=bytes(80).hex()
        with self.assertRaises(ValueError): c.measured(sample)
