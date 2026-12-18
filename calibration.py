"""Read-only Custom wheel analysis. Never replay a saved report."""
import struct,math
import hashlib,json,os
from pathlib import Path
import protocol as p
import restore
from dataclasses import dataclass
from profiles import atomic
from contextlib import contextmanager

BLOCKS=((137,b'\x01'),(131,b'\x01\x06\x01'))+tuple(
    (132,bytes((1,6,group,0,offset))) for group,offset in [(1,0),(1,8),(2,0),(2,8),(3,0)])
STEPS=(
    ("original",None,None),
    ("reference",20,24),
    ("tension",80,24),
    ("repeat",20,24),
    ("steps",20,48),
    ("confirm",20,24),
    ("restored",None,None))
FORMAT="NagaDesk-wheel-1"

@contextmanager
def wired_mouse():
    """Direct Naga V2 Pro only. Never fall back to the receiver."""
    hid=p.backend()
    rows=hid.enumerate(0x1532,0x00a7)
    if not rows:
        raise IOError("Wired Naga V2 Pro not detected. Connect the mouse directly with a USB data cable.")
    if len({r.get("serial_number") for r in rows if r.get("serial_number")})>1:
        raise IOError("Connect only one wired Naga V2 Pro.")
    for row in rows:
        device=hid.device()
        try:
            try:
                device.open_path(row["path"])
                if not restore.serial(device): continue
            except (OSError,RuntimeError,KeyError):
                continue
            yield device
            return
        finally:
            device.close()
    raise IOError("USB mouse detected but identity unavailable. Exit Synapse and wake the mouse.")


def counts_for(image):
    return [sum(bool(b) for b in image[i*80+len(prefix):(i+1)*80])
            for i,(_,prefix) in enumerate(BLOCKS)]


def curve_counts(image):
    header=image[80:160]
    if header[:4]!=bytes((1,6,1,1)): return None
    sizes=struct.unpack_from(">HHH",header,20)
    return sizes if all(2<=n<=80 for n in sizes) else None


def read_curves(d,sizes):
    """Experimental GET 15/84 with an explicit point count. Never send a SET."""
    chunks=[]
    for group,size in enumerate(sizes,1):
        for offset in range(0,size,8):
            count=min(8,size-offset)
            prefix=struct.pack(">BBBHH",1,6,group,offset,count)
            tag=f"Segment {group} at {offset}"
            try:
                data=p.command(d,21,132,prefix.ljust(80,b'\0'))
            except IOError as exc:
                raise IOError(f"{tag}: {exc}") from exc
            if len(data)!=80 or not data.startswith(prefix):
                raise IOError(f"{tag}: header {data[:7].hex()} did not match {prefix.hex()}")
            if not any(data[7:7+8*count]):
                raise IOError(f"{tag}: {count} requested, empty reply")
            chunks.append(data)
    return tuple(chunks)


def decode_curves(sizes,chunks,strict=False):
    lines=["Requested points (up / down / speed)  "+" / ".join(map(str,sizes))]
    curves=[]
    replies=iter(chunks)
    for name,size in zip(("Up","Down","Speed"),sizes):
        points=[]
        for offset in range(0,size,8):
            data=next(replies)
            if strict:
                count=min(size-offset,8)
                prefix=struct.pack(">BBBHH",1,6,len(curves)+1,offset,count)
                if len(data)!=80 or not data.startswith(prefix):
                    raise ValueError("Unexpected curve point header")
            points.extend(struct.iter_unpack("<ff",data[7:7+8*min(size-offset,8)]))
        notch=name!="Speed"
        valid=all(math.isfinite(x) and 0<=y<=(0.200001 if notch else 1) for x,y in points)
        valid=valid and all(b[0]>a[0] for a,b in zip(points,points[1:]))
        if notch: valid=valid and points[0][0]==0 and 3.75<=points[-1][0]<=45
        if not valid:
            if strict: raise ValueError(f"Invalid {name} curve. Leave settings unchanged.")
            lines.append(f"{name}  unexpected values, check report")
            continue
        curves.append(points)
        lines.append(f"{name}  x {points[0][0]:.5g} to {points[-1][0]:.5g}  peak {max(y for x,y in points):.5g}")
    if strict: return curves
    if len(curves)==3 and curves[0][-1][0]==curves[1][-1][0]:
        lines.append(f"Estimated steps per turn  {360/curves[0][-1][0]:.5g}")
    return "\n".join(lines)


def describe_curves(sizes,chunks):
    return decode_curves(sizes,chunks)

def curve_probe(d,image):
    sizes=curve_counts(image)
    try:
        replies=read_curves(d,sizes)
        if replies!=read_curves(d,sizes):
            return dict(summary="Point reads differed. No curve data saved.")
        return dict(summary=describe_curves(sizes,replies),replies=[x.hex() for x in replies])
    except IOError as exc:
        return dict(summary=f"Point read failed. {exc}")


@dataclass(frozen=True)
class Partial:
    """A stable diagnostic only, never a calibration sample."""
    source: str
    image: bytes
    probe: dict = None

    def save(self,folder):
        path=Path(folder)/f"NagaDesk-wheel-{self.source}-diagnostic.json"
        counts=counts_for(self.image)
        report=dict(format="NagaDesk-wheel-diagnostic-1",source=self.source,
                    calibration_sample=False,identical_reads=2,nonzero_after_header=counts,
                    blocks=[dict(number=i+1,command=f"15/{op:02X}",selector=prefix.hex(),
                                 payload_hex=self.image[i*80+len(prefix):(i+1)*80].hex())
                            for i,(op,prefix) in enumerate(BLOCKS) if counts[i]])
        if self.probe: report["curve_probe"]=self.probe
        atomic(path,json.dumps(report,indent=2).encode("utf8"))
        return path

    def preview(self):
        if self.probe: return self.probe["summary"]
        lines=[]
        for index,count in enumerate(counts_for(self.image)):
            if not count: continue
            prefix=BLOCKS[index][1]
            payload=self.image[index*80+len(prefix):(index+1)*80]
            pairs=[f"{i:02}:{v:02X}" for i,v in enumerate(payload,len(prefix)) if v]
            for pos in range(0,len(pairs),9):
                lines.append(f"B{index+1}  "+" ".join(pairs[pos:pos+9]))
        return "\n".join(lines[:6]+(["See file for remaining bytes"] if len(lines)>6 else []))


def read_image(d,*,diagnostic=False):
    chunks=[]
    for command,prefix in BLOCKS:
        try:
            data=p.command(d,21,command,prefix.ljust(80,b'\0'))
        except p.ReportError as err:
            raise IOError(f"Block {len(chunks)+1} • {err}") from err
        if len(data)!=80 or not data.startswith(prefix):
            raise IOError(f"Unsupported Custom block {len(chunks)+1}. Check the dock and close Synapse.")
        chunks.append(data)
    image=b''.join(chunks)
    counts=counts_for(image)
    if diagnostic and any(counts): return image
    if not counts[1] or not counts[2]:
        missing=", ".join(str(i+1) for i in (1,2) if not counts[i])
        raise IOError(f"Empty required block(s): {missing}. Nonzero bytes after headers (1–7): "
                      + " / ".join(map(str,counts))+". Leave Synapse settings unchanged.")
    return image

def capture(expected,source="Dock",*,diagnostic=False,guided=False):
    if source not in ("Dock","USB"): raise ValueError("Unknown wheel connection")
    with (wired_mouse() if source=="USB" else p.connect()) as d:
        def identity():
            token=restore.serial(d)
            if not token: raise IOError("Mouse identity unavailable. No sample saved.")
            return hashlib.sha256(token.encode()).hexdigest()
        current=identity()
        if expected and current!=expected:
            raise IOError("Mouse identity changed. Reconnect the original device.")
        a=read_image(d,diagnostic=diagnostic)
        b=read_image(d,diagnostic=diagnostic)
        if current!=identity() or a!=b:
            raise IOError("Readings changed. Close Synapse, wait a few seconds and retry.")
        partial=not all(counts_for(a)[1:3])
        if diagnostic and source=="USB" and (partial or guided):
            if not curve_counts(a): return Partial(source,a)
            probe=curve_probe(d,a)
            if current!=identity():
                raise IOError("Mouse changed during curve read.")
            if guided and "replies" in probe:
                sample=dict(image=a.hex(),points=probe["replies"])
                try:
                    measured(sample)
                except ValueError as exc:
                    probe["summary"]=str(exc)
                else:
                    return current,sample
            return Partial(source,a,probe)
        if diagnostic and partial: return Partial(source,a)
        return current,a

CURVE_FORMAT="NagaDesk-wheel-2"

def measured(sample):
    image=bytes.fromhex(sample["image"])
    if len(image)!=560 or any(not image[80*i:].startswith(prefix)
                              for i,(_,prefix) in enumerate(BLOCKS)):
        raise ValueError("Invalid wheel image")
    sizes=curve_counts(image)
    if not sizes or not isinstance(sample["points"],list) or len(sample["points"])!=sum((n+7)//8 for n in sizes):
        raise ValueError("Incomplete point set")
    chunks=[bytes.fromhex(x) for x in sample["points"]]
    curves=decode_curves(sizes,chunks,strict=True)
    width=curves[0][-1][0]
    if width!=curves[1][-1][0]:
        raise ValueError("Up and down notch widths differ. Check Synapse.")
    return dict(steps_per_turn=360/width,up_peak=max(y for x,y in curves[0]),
                down_peak=max(y for x,y in curves[1]),counts=sizes,curves=curves)


def curve_analysis(samples):
    readings=[measured(x) for x in samples]
    result=dict(measurements=[{k:v for k,v in row.items() if k!="curves"} for row in readings])
    if len(samples)>=6:
        ref,high,repeat,steps,confirm=readings[1:6]
        result["reference_repeated"]=ref==repeat==confirm
        result["both_peaks_increased"]=all(high[key]>ref[key] for key in ("up_peak","down_peak"))
        result["steps_doubled"]=math.isclose(steps["steps_per_turn"],2*ref["steps_per_turn"],abs_tol=.05)
    if len(samples)==7:
        result["original_curves_match"]=readings[0]==readings[6]
    return result


def curve_summary(samples):
    result=curve_analysis(samples)
    last=result["measurements"][-1]
    text=(f"{STEPS[len(samples)-1][0].title()} saved  •  {last['steps_per_turn']:.5g} steps/turn"
          f"  •  Up / down peaks {last['up_peak']:.5g} / {last['down_peak']:.5g}")
    if len(samples)>=6:
        ok=all(result[key] for key in ("reference_repeated","both_peaks_increased","steps_doubled"))
        text+="\n"+("Reference repeated. Both peaks increased and steps doubled." if ok else
                    "Inconclusive comparison. Restore settings and review the report.")
    if len(samples)==7:
        text+="\n"+("All three original curves match." if result["original_curves_match"] else
                    "Curves differ from Original. Check Synapse before continuing.")
    return text


def analysis(samples):
    if samples and isinstance(samples[0],dict): return curve_analysis(samples)
    if len(samples)<6: return {}
    original,ref,tension,repeat,steps,confirm=map(bytes.fromhex,samples[:6])
    if not all(len(x)==560 for x in (original,ref,tension,repeat,steps,confirm)):
        raise ValueError("Incorrect Custom data length")
    stable={i for i in range(560) if ref[i]==repeat[i]==confirm[i]}
    t={i for i in stable if ref[i]!=tension[i]}
    s={i for i in stable if ref[i]!=steps[i]}
    result=dict(unstable=560-len(stable),tension_only=sorted(t-s),steps_only=sorted(s-t),
                shared=sorted(t&s),reference_repeated=len(stable)==560,
                possible_tension_bytes=sorted(i for i in t-s if (ref[i],tension[i])==(20,80)),
                possible_step_bytes=sorted(i for i in s-t if (ref[i],steps[i])==(24,48)))
    if len(samples)==7: result["original_matches"]=samples[0]==samples[6]
    return result

def summary(samples):
    if samples and isinstance(samples[0],dict): return curve_summary(samples)
    r=analysis(samples)
    if not r: return "Two identical reads required per sample. No settings written."
    msg=f"Tension-only bytes {len(r['tension_only'])}   •   Steps-only bytes {len(r['steps_only'])}   •   Unstable bytes {r['unstable']}"
    if not r["reference_repeated"] or not r["steps_only"] or not r["tension_only"]:
        msg+="\nInconclusive. Review your settings or share the report for analysis."
    else:
        msg+="\nDifferences detected. Mapping still requires validation."
    if "original_matches" in r:
        msg+="\n"+("Original Custom data matches." if r["original_matches"] else "Original Custom data differs. Recheck your Synapse settings.")
    return msg

class Session:
    def __init__(self,folder):
        self.file=Path(folder)/"wheel-progress.json"
        self.identity=None
        self.source=None
        self.samples=[]
        if self.file.exists():
            obj=json.loads(self.file.read_text(encoding="utf8"))
            samples=obj["samples"]
            if (obj["format"] not in (FORMAT,CURVE_FORMAT) or not isinstance(samples,list) or not 1<=len(samples)<=len(STEPS)
                or len(obj["identity"])!=64):
                raise ValueError("Unsupported session data")
            self.source=obj.get("source","Dock")
            if self.source not in ("Dock","USB"): raise ValueError("Invalid wheel connection")
            if obj["format"]==CURVE_FORMAT:
                if self.source!="USB": raise ValueError("Expected USB curves")
                for sample in samples: measured(sample)
            elif any(len(x)!=1120 or len(bytes.fromhex(x))!=560 for x in samples):
                raise ValueError("Invalid legacy data")
            self.identity=obj["identity"]
            self.samples=samples

    def save(self,identity,samples,source):
        tmp=self.file.with_suffix(".tmp")
        tmp.write_text(json.dumps(dict(format=CURVE_FORMAT if isinstance(samples[0],dict) else FORMAT,identity=identity,source=source,samples=samples)),encoding="utf8")
        tmp.replace(self.file)
        self.identity=identity
        self.source=source
        self.samples=samples

    def add(self,result,source="Dock"):
        if isinstance(result,Partial): raise ValueError("Diagnostic data cannot be used for calibration.")
        if source not in ("Dock","USB") or (self.source and source!=self.source):
            raise ValueError("Continue with the original wheel connection.")
        token,data=result
        if self.identity and self.identity!=token: raise ValueError("Different device")
        n=len(self.samples)
        if n>=len(STEPS): raise ValueError("Calibration complete")
        counted=isinstance(data,dict)
        if n and counted!=isinstance(self.samples[0],dict):
            raise ValueError("Capture format changed. Export the old session and reset before starting over.")
        if counted:
            if source!="USB": raise ValueError("USB curves required")
            reading=measured(data)
            target=STEPS[n][2]
            actual=reading["steps_per_turn"]
            if target and abs(target-actual)>.05:
                raise ValueError(f"Expected {target} steps per turn, read {actual:.5g}. Check Synapse and retry.")
            if n in (2,3) and reading["curves"][:2]==measured(self.samples[-1])["curves"][:2]:
                raise ValueError("Both tension curves are unchanged. Check the tension in Synapse and retry.")
        else:
            if len(data)!=560: raise ValueError("Invalid sample")
            data=data.hex()
        self.save(token,self.samples+[data],source)

    def undo(self):
        if len(self.samples)>1: self.save(self.identity,self.samples[:-1],self.source)
        elif self.samples: self.reset()

    def reset(self):
        self.file.unlink(missing_ok=True)
        self.identity=None
        self.source=None
        self.samples=[]

    def export(self,path):
        path=Path(path)
        if path.resolve()==self.file.resolve(): raise ValueError("Choose a separate report file.")
        counted=bool(self.samples and isinstance(self.samples[0],dict))
        report=dict(format=CURVE_FORMAT if counted else FORMAT,source=self.source,analysis=analysis(self.samples),samples=[
            dict(label=label,requested_tension=t,requested_steps=s,**({"custom_curves":x} if counted else {"custom_hex":x}))
            for (label,t,s),x in zip(STEPS,self.samples)])
        path.write_text(json.dumps(report,indent=2),encoding="utf8")

def instruction(index):
    if index==0:
        return ("Before changing anything, note your current mode, stage order, Custom tension, steps and both curves. "
                "Take screenshots for restoration. Exit Synapse, wake the mouse and capture the original. This tool cannot restore it for you.")
    if index==len(STEPS):
        return "Finished. Export the report for review. Confirm the original scrolling feel and active mode in Synapse."
    if index==6:
        return ("In Synapse, restore your original settings and active mode using your notes. Save, exit Synapse, then capture to compare the Custom data.")
    label,t,s=STEPS[index]
    return (f"Open Synapse → Naga V2 Pro → Scrolling → Customize. Set tension to {t} and steps per revolution to {s}. "
            "Leave both curves and all other settings alone. Save in Synapse, exit it fully, wait a few seconds, then capture.")
