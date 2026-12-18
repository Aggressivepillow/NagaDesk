"""Read-only Custom wheel analysis. Never replay a saved report."""
import hashlib,json,os
from pathlib import Path
import protocol as p
import restore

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

def read_image(d):
    chunks=[]
    for command,prefix in BLOCKS:
        data=p.command(d,21,command,prefix.ljust(80,b'\0'))
        if len(data)!=80 or not data.startswith(prefix):
            raise IOError(f"Unsupported Custom block {len(chunks)+1}. Check the dock and close Synapse.")
        chunks.append(data)
    image=b''.join(chunks)
    if not any(image[83:160]) or not any(image[167:240]):
        raise IOError("Empty Custom data. No sample recorded.")
    return image

def capture(expected):
    with p.connect() as d:
        def identity():
            token=restore.serial(d)
            if not token: raise IOError("Mouse identity unavailable. No sample saved.")
            return hashlib.sha256(token.encode()).hexdigest()
        current=identity()
        if expected and current!=expected:
            raise IOError("Mouse identity changed. Reconnect the original device.")
        a=read_image(d)
        b=read_image(d)
        if current!=identity() or a!=b:
            raise IOError("Readings changed. Close Synapse, wait a few seconds and retry.")
        return current,a

def analysis(samples):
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
        self.samples=[]
        if self.file.exists():
            obj=json.loads(self.file.read_text(encoding="utf8"))
            samples=obj["samples"]
            if (obj["format"]!=FORMAT or not isinstance(samples,list) or not 1<=len(samples)<=len(STEPS)
                or any(len(x)!=1120 or len(bytes.fromhex(x))!=560 for x in samples)
                or len(obj["identity"])!=64):
                raise ValueError("Unsupported session data")
            self.identity=obj["identity"]
            self.samples=samples

    def save(self,identity,samples):
        tmp=self.file.with_suffix(".tmp")
        tmp.write_text(json.dumps(dict(format=FORMAT,identity=identity,samples=samples)),encoding="utf8")
        tmp.replace(self.file)
        self.identity=identity
        self.samples=samples

    def add(self,result):
        token,data=result
        if self.identity and self.identity!=token: raise ValueError("Different device")
        if len(self.samples)>=len(STEPS) or len(data)!=560: raise ValueError("Invalid sample")
        self.save(token,self.samples+[data.hex()])

    def undo(self):
        if len(self.samples)>1: self.save(self.identity,self.samples[:-1])
        elif self.samples: self.reset()

    def reset(self):
        self.file.unlink(missing_ok=True)
        self.identity=None
        self.samples=[]

    def export(self,path):
        path=Path(path)
        if path.resolve()==self.file.resolve(): raise ValueError("Choose a separate report file.")
        report=dict(format=FORMAT,analysis=analysis(self.samples),samples=[
            dict(label=label,requested_tension=t,requested_steps=s,custom_hex=x)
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
