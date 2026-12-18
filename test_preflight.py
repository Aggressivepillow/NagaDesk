import unittest,tempfile,json,sys
from unittest.mock import patch
from pathlib import Path
import profiles,simulator,protocol as p,performance,mouse_options,apply_profile,restore,automatic

def sample():
    return dict(last="A",profiles={"A":dict(keys=[["None","Keep"]]*12,lights={"Mouse":["Static","#fffabc"],"Dock":["Off","#000000"]},plate="12",threshold="20")})

class Store(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"profiles.json"
    def test_old(self):
        data=sample()
        data["profiles"]["A"]["lights"]["Dock"]=["Spectrum","#abc123"]
        item=profiles.validate(data)["profiles"]["A"]
        self.assertEqual(item["lights"]["Dock"],["Static","#abc123"])
        self.assertEqual(item["performance"],[[],1,None])
        self.assertIsNone(item["wheel"])
    def test_corruption(self):
        profiles.commit(self.path,sample())
        profiles.commit(self.path,sample())
        self.path.write_bytes(b"bad")
        fresh,note=profiles.recover(self.path)
        self.assertEqual(profiles.read(self.path),fresh)
        self.assertIn("previous",note)
        self.assertEqual(next(self.path.parent.glob("profiles.damaged*")).read_bytes(),b"bad")
    def test_no_previous(self):
        self.path.write_bytes(b"[]")
        self.assertFalse(profiles.recover(self.path)[0]["profiles"])
    def test_merge(self):
        a=profiles.merge(sample(),sample())
        b=profiles.merge(a,sample())
        self.assertEqual(len(b["profiles"]),3)
        self.assertEqual(b["last"],"A")
    def test_bad(self):
        profiles.commit(self.path,sample())
        before=self.path.read_bytes()
        for key,value in [("keys",[]),("plate",1),("threshold",-1),("performance",[[1],1,1000]),("lights",{}),("wheel",True),("performance",[[],1,8000])]:
            data=sample()
            data["profiles"]["A"][key]=value
            with self.assertRaises(ValueError): profiles.commit(self.path,data)
            self.assertEqual(self.path.read_bytes(),before)
    def test_failed_replace(self):
        profiles.commit(self.path,sample())
        original=self.path.read_bytes()
        with patch("pathlib.Path.replace",side_effect=OSError("locked")):
            with self.assertRaises(OSError): profiles.commit(self.path,profiles.merge(sample(),sample()))
        self.assertEqual(self.path.read_bytes(),original)
    def test_large(self):
        self.path.write_bytes(b"x"*(profiles.LIMIT+1))
        with self.assertRaises(ValueError): profiles.read(self.path)

class SimulatedDock(unittest.TestCase):
    def setUp(self):
        self.device=simulator.Demo()
        for marker in (patch.object(p,"demo",self.device),patch.dict(sys.modules,{"hid":None})):
            marker.start()
            self.addCleanup(marker.stop)
        self.effects={"Dock":("Static","#112233"),"Mouse":("Off","#000000")}
        self.keys=[("Ctrl","F5")]*12
        self.config=([400,1600],2,1000)
    def test_diagnostic(self):
        for size in (6,12):
            result=p.diagnostics(size)
            self.assertIn("SIMULATION",result)
            self.assertIn("Available",result)
            self.assertIn("500 Hz",result)
            self.assertIn(f"{size} recognized",result)
        self.assertEqual(self.device.writes,0)
    def test_extended_report(self):
        self.device.keys[bytes([0,64,0])]=bytes([0,64,0,2,2,0,69,0,0,0])
        result=p.diagnostics(12)
        for expected in ("800 active", "Preset 2 of 6", "2 assigned", "All requested reads passed"):
            self.assertIn(expected,result)
        for private in ("DEMOMOUSE01","F12"):
            self.assertNotIn(private,result)
        self.assertEqual(self.device.writes,0)

    def test_partial_report(self):
        self.device.dpi=bytes(38)
        with patch("mouse_options.stages",side_effect=IOError("PRIVATE")):
            result=p.diagnostics(6)
        self.assertIn("CHECK   DPI",result)
        self.assertIn("CHECK   Wheel",result)
        self.assertIn("6 recognized",result)
        self.assertNotIn("PRIVATE",result)
        self.assertNotIn("All requested reads passed",result)
        self.assertEqual(self.device.writes,0)

    def test_failed_enumeration(self):
        with patch.object(self.device,"enumerate",side_effect=OSError("PRIVATE")):
            result=p.diagnostics(12)
        self.assertIn("enumeration failed",result)
        self.assertNotIn("PRIVATE",result)
        self.assertEqual(self.device.writes,0)

    def test_power(self):
        self.assertEqual(p.battery(),(72,"On battery"))
        self.device.connected=False
        with self.assertRaises(IOError): p.battery()
        self.device.connected=True
        self.device.charging=True
        self.assertEqual(p.battery(),(72,"Charging"))
    def test_apply(self):
        n,token=apply_profile.run(self.keys,self.config,5,self.effects,True)
        self.assertEqual(n,12)
        self.assertEqual(token,"DEMOMOUSE01")
        with p.connect() as d:
            self.assertEqual(p.read_plate(d,12),self.keys)
            self.assertEqual(mouse_options.stages(d),(5,6))
            self.assertIn("1000 Hz",performance.inspect(d))
            self.assertEqual(mouse_options.load_slot(d,2,6)[0],("None","F1"))
            self.assertEqual(self.device.lights[255,0][-3:],b"\x11\x22\x33")
        self.assertEqual(apply_profile.run(self.keys,self.config,5,self.effects)[0],0)
    def test_invalid_wheel(self):
        with self.assertRaises(ValueError): apply_profile.run(self.keys,self.config,8,self.effects)
        self.assertEqual(self.device.writes,0)
    def test_late_failure(self):
        old=self.device.dpi
        with p.connect() as d: keys=p.read_plate(d,12)
        original=p.lighting
        def fail(d,ring,*args):
            if ring: raise IOError("Ring failure")
            original(d,ring,*args)
        with patch("protocol.lighting",fail):
            with self.assertRaisesRegex(IOError,"reverted"): apply_profile.run(self.keys,self.config,6,self.effects)
        with p.connect() as d: self.assertEqual(keys,p.read_plate(d,12))
        self.assertEqual((old,2,2),(self.device.dpi,self.device.rate,self.device.stage))
    def test_reconnect(self):
        with p.connect() as d: token=restore.serial(d)
        self.assertEqual(restore.Restore.apply((token,self.keys)),12)
        self.device.keys.clear()
        self.assertEqual(restore.Restore.apply((token,self.keys)),12)
    def test_auto(self):
        home=sample()["profiles"]["A"]
        game=sample()["profiles"]["A"]
        home["keys"]=[["None","A"]]*12
        game["keys"]=self.keys
        games=automatic.Games({"home":home,"game":game},"home",[("C:/game.exe","game")])
        games.arm()
        with patch("automatic.foreground",return_value="C:/game.exe"):
            self.assertTrue(games.switch("game"))
        with p.connect() as d: self.assertEqual(p.read_plate(d,12),self.keys)
        self.assertTrue(games.switch("home",False))
        with p.connect() as d: self.assertEqual(p.read_plate(d,12),[("None","A")]*12)


class DockReportDetails(unittest.TestCase):
    def setUp(self):
        self.device=simulator.Demo()
        self.enterContext(patch.object(p,"demo",self.device))

    def tearDown(self):
        self.assertEqual(self.device.writes,0)

    def test_three_unknowns_remain_independent(self):
        original=self.device.process
        def reply(c,op,args,tx):
            if (c,op)==(7,132): return bytes([0,2])
            if (c,op)==(5,128): return bytes([0])
            if (c,op)==(2,140) and args[1]==66: return bytes(8)
            return original(c,op,args,tx)
        with patch.object(self.device,"process",reply):
            result=p.diagnostics(12)
        for detail in ("07/84 unknown charge flag 0x02","05/8A capacity 5, 05/80 count 0",
                       "Button 3 • 02/8C payload 8/10 bytes","PASS   Wheel","PASS   Automatic"):
            self.assertIn(detail,result)
        self.assertNotIn("All requested reads passed",result)

    def test_hid_error_redaction(self):
        original=self.device.process
        def reply(c,op,args,tx):
            if (c,op)==(2,140): raise OSError("PRIVATE USB path")
            return original(c,op,args,tx)
        with patch.object(self.device,"process",reply):
            result=p.diagnostics(6)
        self.assertIn("Button 1 • 02/8C HID request failed",result)
        self.assertNotIn("PRIVATE",result)

    def test_rejected_report(self):
        original=simulator.Endpoint.get_feature_report
        def reply(endpoint,*args):
            frame=bytearray(original(endpoint,*args))
            if frame[7:9]==bytes([7,132]): frame[1]=5
            return frame
        with patch.object(simulator.Endpoint,"get_feature_report",reply):
            result=p.diagnostics(12)
        self.assertIn("07/84 returned status 05",result)
        self.assertIn("PASS   12-button bank",result)

class CompactDockReplies(unittest.TestCase):
    def setUp(self):
        device=simulator.Demo()
        self.enterContext(patch.object(p,"demo",device))
        self.original=device.process
        self.enterContext(patch.object(device,"process",self.reply))
        self.device=device
        self.listing=bytes([3,1,3,5])
        self.stale={}
        self.reads=[]

    def reply(self,c,op,args,tx):
        if (c,op)==(5,128): return bytes([3])
        if (c,op)==(5,129): return self.listing
        data=self.original(c,op,args,tx)
        if (c,op)==(2,140):
            button=args[1]
            self.reads.append(button)
            if self.stale.get(button,0):
                self.stale[button]-=1
                return bytes([0,button-1,0])+data[3:]
        return data

    def tearDown(self):
        self.assertEqual(self.device.writes,0)

    def test_compact(self):
        for header in (3,5):
            self.listing=bytes([header,1,3,5])
            with p.connect() as d:
                self.assertEqual(mouse_options.inventory(d),(1,3,5))

    def test_inconsistent_list(self):
        for listing in ([],[3,1,2],[3,1,2,2],[3,1,2,6],[4,1,2,3],[5,1,2,3,0,4]):
            self.listing=bytes(listing)
            with p.connect() as d, self.assertRaises(p.ReportError):
                mouse_options.inventory(d)

    def test_transient_button_five(self):
        self.stale={68:1}
        result=p.diagnostics(12)
        self.assertIn("retry matched on 5",result)
        self.assertIn("3 assigned",result)
        self.assertEqual(self.reads.count(68),2)

    def test_wrong_echo_never_accepted(self):
        self.stale={68:5,70:3}
        result=p.diagnostics(12)
        self.assertIn("CHECK   12-button bank",result)
        self.assertIn("5, 7",result)
        self.assertIn("expected 00-44-00, got 00-43-00",result)
        self.assertEqual(self.reads[-1],75)
        with p.connect() as d, self.assertRaises(p.KeyEchoError):
            p.read_plate(d,12)
        with p.connect() as d, self.assertRaises(p.KeyEchoError):
            p.apply_keys(d,[("None","A")]*12)

    def inject_unrelated_replies(self,remaining):
        original=simulator.Endpoint.get_feature_report
        def reply(endpoint,*args):
            frame=bytearray(original(endpoint,*args))
            button=frame[10]
            if frame[7:9]==bytes([2,140]) and remaining.get(button,0):
                remaining[button]-=1
                frame[2]=0xEB
                frame[7:9]=bytes([15,3])
                frame[89]=p.reduce(p.xor,frame[3:89])
            return frame
        self.enterContext(patch.object(simulator.Endpoint,"get_feature_report",reply))

    def test_button_four_unrelated_frame(self):
        self.inject_unrelated_replies({67:2})
        result=p.diagnostics(12)
        self.assertIn("PASS   12-button bank",result)
        self.assertIn("retry matched on 4",result)
        self.assertEqual(self.reads.count(67),3)
        self.assertEqual(self.reads[-1],75)

    def test_persistent_collision_blocks_editor(self):
        self.inject_unrelated_replies({67:6,69:1})
        result=p.diagnostics(12)
        self.assertIn("11/12 read",result)
        self.assertIn("Button 4 • 02/8C reply ID mismatch (tx EB, command 0F/03)",result)
        self.assertIn("retry matched on 6",result)
        self.assertEqual(self.reads[-1],75)
        with p.connect() as d,self.assertRaises(p.ReportError):
            p.scan_plate(d,12)
        self.assertEqual(self.reads.count(67),6)

    def test_write_preflight_does_not_retry(self):
        self.inject_unrelated_replies({67:1})
        with p.connect() as d,self.assertRaises(p.ReplyIDError):
            p.apply_keys(d,[("None","A")]*12)
        self.assertEqual(self.reads.count(67),1)

    def test_mixed_replies_six_button_plate(self):
        self.inject_unrelated_replies({83:1})
        self.stale={83:1}
        with p.connect() as d:
            keys,note=p.scan_plate(d,6)
        self.assertEqual(keys,[("None",k) for k in "123456"])
        self.assertIn("retry matched on 4",note)
        self.assertEqual(self.reads.count(83),3)

    def test_status_does_not_export_bindings(self):
        self.stale={68:3,69:1}
        self.inject_unrelated_replies({73:3})
        status=p.plate_status(12)
        self.assertEqual(status,{i:{5:"Echo mismatch",6:"Retry OK",10:"ID mismatch"}.get(i,"OK") for i in range(1,13)})

    def test_layer_mismatch_shown_and_rejected(self):
        original=self.device.process
        def reply(c,op,args,tx):
            data=original(c,op,args,tx)
            if (c,op)==(2,140) and args[1] in (68,69,70,71,73):
                return data[:2]+bytes([1])+data[3:]
            return data
        with patch.object(self.device,"process",reply):
            status=p.plate_status(12)
            self.assertEqual([i for i,label in status.items() if label=="Layer 1 vs 0"],[5,6,7,8,10])
            with p.connect() as d,self.assertRaises(p.ReportError):
                p.scan_plate(d,12)
            with p.connect() as d,self.assertRaises(p.KeyEchoError):
                p.apply_keys(d,[("None","1")]*12)

    def test_button_two_comparison_survives_other_failures(self):
        self.stale={68:3}
        self.device.keys[bytes([0,65,0])]=bytes([0,65,0,2,2,0,69,0,0,0])
        status=p.plate_status(12,{2:"2",5:"5",12:"="})
        self.assertEqual(status[2],"Diff • F12")
        self.assertEqual(status[5],"Echo mismatch")
        self.assertEqual(status[12],"OK • =")
        self.assertNotIn("F12",p.diagnostics(12))

    def test_modified_and_unknown_button_two(self):
        for record,expected in [([2,2,1,31],"Diff • Ctrl+2"),([1,1,0,0],"Unknown binding")]:
            self.device.keys[bytes([0,65,0])]=bytes([0,65,0,*record,0,0,0])
            self.assertEqual(p.plate_status(12,{2:"2"})[2],expected)

    def test_compare_realistic_mixed_plate(self):
        original=self.device.process
        def reply(c,op,args,tx):
            self.assertGreaterEqual(op,128)
            data=original(c,op,args,tx)
            if (c,op)==(2,140) and args[0]==0:
                if args[1]==65: return args[:3]+bytes([1,1,0,0,0,0,0])
                if args[1] in (68,69,70,71,73): return data[:2]+bytes([1])+data[3:]
            return data
        with patch.object(self.device,"process",reply):
            report=p.compare_bindings(12)
        self.assertEqual(sum(line.count("L1") for line in report.splitlines()[3:15]),10)
        self.assertEqual(report.count("U01/1"),2)
        self.assertIn("Slot 5",report)
        self.assertNotIn("DEMOMOUSE",report)
        self.assertEqual(len(self.reads),65)

    def test_unknown_button_two_blocks_batch_before_first_write(self):
        self.device.keys[bytes([0,65,0])]=bytes([0,65,0,1,1,0,0,0,0,0])
        with p.connect() as d:
            with self.assertRaisesRegex(p.ReportError,"Button 2"):
                p.apply_keys(d,[("None","A")]*12)
            self.assertEqual(p.apply_keys(d,[("None","Keep")]*12),0)

    def test_unavailable_inventory_still_compares_live(self):
        self.listing=bytes(2)
        self.stale={80:1}
        result=p.compare_bindings(6)
        self.assertIn("Only live",result)
        self.assertIn("changed on 1",result)
        self.assertEqual(len(self.reads),12)

    def test_live_vs_assigned_and_alternate(self):
        original=self.device.process
        def reply(c,op,args,tx):
            self.assertGreaterEqual(op,128)
            data=original(c,op,args,tx)
            if (c,op)==(2,140) and args[0] in (0,1):
                if args[1]==65: return args[:3]+bytes([2,2,0,0x5A,0,0,0])
                if args[1] in (68,69,70,71,73):
                    return data[:2]+bytes([1])+data[3:]
            return data
        with patch.object(self.device,"process",reply):
            report=p.compare_bindings(12)
            self.assertIn("Matching records except slot ID: 1",report)
            self.assertIn("5=OK",report)
            self.assertEqual(p.plate_status(12,{2:"2"})[2],"Diff • Pad 2")
            self.assertIn("PadSame",report.splitlines()[4])
            self.assertEqual(sum(row.endswith("Same") for row in report.splitlines()[3:15]),5)
            with p.connect() as d,self.assertRaises(p.ReportError):
                p.apply_keys(d,[("None","1")]*12)

    def test_unknown_record_categories(self):
        for mask,key,expected in [(0,31,"OK"),(0,0x5A,"PadSame"),(0,0x59,"PadDiff"),
                                  (8,31,"Mod?"),(1,31,"Chord"),(0,0,"Empty"),(0,253,"Key?")]:
            data=bytes([0,65,0,2,2,mask,key,0,0,0])
            self.assertEqual(p.keyboard_category(data,"2"),expected)
            if expected not in ("OK","Chord"):
                self.assertEqual(p.decode_key(data),("None","Keep"))
