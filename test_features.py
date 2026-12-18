import tempfile,unittest,csv
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch
import history,performance as perf,restore,protocol

class Settings(unittest.TestCase):
    def test_layout(self):
        data=perf.stages([400,800,1600],2)
        self.assertEqual(len(data),38)
        self.assertEqual(data[:10],bytes.fromhex("01 02 03 01 01 90 01 90 00 00"))
        self.assertEqual(perf.parse(data),([400,800,1600],2))
    def test_bad_lists(self):
        for vals,index in [([800],2),([],1),([400]*6,1),([0],1),([30500],1),([333],1)]:
            with self.assertRaises(ValueError): perf.stages(vals,index)
    def test_asymmetric(self):
        data=bytearray(perf.stages([400],1))
        data[7]=5
        with self.assertRaises(ValueError): perf.parse(data)
    def test_no_settings(self):
        with patch("protocol.command") as command:
            self.assertEqual(perf.apply(None,[],1,None),0)
            command.assert_not_called()
    def setUp(self):
        self.original={4:perf.stages([400],1),0:bytes([8])}
        self.device=self.original.copy()
    def command(self,d,c,op,data):
        if op>=128: return self.device[c]
        self.device[c]=data
    def test_verified(self):
        with patch("protocol.command",self.command):
            self.assertEqual(perf.apply(None,[800,1600],2,500),2)
            self.assertEqual(self.device[0],bytes([2]))
            self.assertEqual(perf.apply(None,[800,1600],2,500),0)
            self.assertIn("500 Hz",perf.inspect(None))
    def test_rollback(self):
        def wrong(d,c,op,data):
            if op==5 and data==bytes([1]): return
            return self.command(d,c,op,data)
        with patch("protocol.command",wrong):
            with self.assertRaisesRegex(IOError,"restored and verified"):
                perf.apply(None,[800],1,1000)
        self.assertEqual(self.device,self.original)
    def test_failed_preflight(self):
        self.device[0]=bytes([255])
        with patch("protocol.command",self.command):
            with self.assertRaises(ValueError): perf.apply(None,[800],1,1000)
        self.assertEqual(self.device[4],self.original[4])

class Recovery(unittest.TestCase):
    def test_session(self):
        r=restore.Restore()
        r.arm(None,[("None","A")]*6)
        self.assertIsNone(r.target)
        r.arm("test",[("None","Keep")]*6)
        self.assertIsNone(r.target)
        r.arm("test",[("None","A")]*6)
        self.assertIsNone(r.reconnect())
        r.gap=True
        self.assertIsNotNone(r.reconnect())
        self.assertIsNone(r.reconnect())
        r.disarm()
        self.assertIsNone(r.target)
    def test_wrong_device(self):
        with patch("protocol.connect",return_value=nullcontext(None)),patch("protocol.command",return_value=b"ABC123"),patch("protocol.apply_keys") as write:
            with self.assertRaises(IOError): restore.Restore.apply(("XYZ123",[]))
            write.assert_not_called()
    def test_same_device(self):
        keys=[("None","A")]*6
        with patch("protocol.connect",return_value=nullcontext(None)),patch("protocol.command",return_value=b"ABC123"),patch("protocol.apply_keys",return_value=4) as write:
            self.assertEqual(restore.Restore.apply(("ABC123",keys)),4)
            write.assert_called_once_with(None,keys)
    def test_invalid_identity(self):
        for value in [b"000000000",b"",b"ABC",b"\xff"]:
            with patch("protocol.command",return_value=value):
                self.assertIsNone(restore.serial(None))

class BatteryLog(unittest.TestCase):
    def test_storage(self):
        with tempfile.TemporaryDirectory() as folder, patch("history.time.time",return_value=2000000000) as clock:
            path=Path(folder)
            h=history.History(path)
            h.record(80,"On battery",3)
            h.record(79,"On battery")
            self.assertEqual(history.History(path).baseline(),[3])
            self.assertIn("79–79%",h.summary())
            clock.return_value+=60
            h.record(78,"On battery")
            h.export(path/"history.csv")
            with open(path/"history.csv") as f:
                self.assertEqual(len(list(csv.reader(f))),3)
            clock.return_value+=43200*60
            h.record(55,"Charging")
            self.assertEqual(h.baseline(),[])
            self.assertNotIn("79",h.summary())
    def test_completed_hour(self):
        w=protocol.DrainWatch()
        for minute in range(61):
            w.update(minute*60,85-minute//20,"On battery")
        self.assertEqual(w.completed,3)
        w.update(3660,82,"Charging")
        self.assertIsNone(w.completed)
