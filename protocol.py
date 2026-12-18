"""Naga V2 Pro via Mouse Dock Pro. Standard Windows HID feature reports."""
from functools import reduce
from operator import xor
from contextlib import contextmanager
from time import sleep

KEYS = {k:i for i,k in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ1234567890",4)}
KEYS.update({k:i for i,k in enumerate(["Enter","Esc","Backspace","Tab","Space","-","=","[","]","Backslash"],40)})
KEYS.update({f"F{i+1}":58+i for i in range(12)})
KEYS.update({f"F{i+13}":104+i for i in range(12)})
KEYS.update({k:i for i,k in enumerate(["Insert","Home","PageUp","Delete","End","PageDown","Right","Left","Down","Up"],73)})
MOD = {"None":0,"Ctrl":1,"Shift":2,"Alt":4,"Ctrl+Shift":3,"Ctrl+Alt":5,"Shift+Alt":6}
MODES = ["Off","Static"]

def solid(color):
    import re
    if not re.fullmatch(r"#[0-9a-fA-F]{6}",color):
        raise ValueError("Expected a six-digit RGB color")
    return ("Off" if color=="#000000" else "Static",color)

demo=None

def backend():
    if demo is not None: return demo
    import hid
    return hid

def packet(tx,c,op,args):
    if len(args)>80: raise ValueError("Too many report arguments")
    b=bytearray(91)
    b[2]=tx
    b[6:9]=bytes([len(args),c,op])
    b[9:9+len(args)]=bytes(args)
    b[89]=reduce(xor,b[3:89])
    return bytes(b)

def command(d,c,op,args,tx=31):
    request=packet(tx,c,op,args)
    if d.send_feature_report(request)!=91:
        raise IOError("Short HID write")
    if demo is None: sleep(.065)
    b=bytes(d.get_feature_report(0,91))
    if (len(b)!=91 or b[0]!=0 or b[2]!=tx or b[7:9]!=request[7:9]
        or b[89]!=reduce(xor,b[3:89]) or b[6]>80):
        raise IOError(f"Invalid reply to {c:02X}/{op:02X}. Exit other RGB software.")
    if b[1]!=2:
        raise IOError(f"{c:02X}/{op:02X} returned status {b[1]:02X}")
    if op>=128 and b[6]<len(args):
        raise IOError("Incomplete read")
    return b[9:9+b[6]]

@contextmanager
def connect(ring=False,probe=None):
    hid=backend()
    rows=hid.enumerate(0x1532,0xa4)
    if not rows:
        raise IOError("Mouse Dock Pro (1532:00A4) not detected")
    errors=[]
    for row in rows:
        d=hid.device()
        try:
            d.open_path(row["path"])
            if ring:
                command(d,0,129,[0,0],255)
            else:
                response=command(d,7,128,[0,0])
                if probe is not None: probe.append(response)
        except Exception as e:
            errors.append(str(e))
            d.close()
            continue
        try:
            yield d
        finally:
            d.close()
        return
    raise IOError("Dock detected, no valid response. Wake mouse and close Synapse. "+" / ".join(dict.fromkeys(errors))[:155])

def battery():
    probe=[]
    with connect(probe=probe) as d:
        level=round(probe[0][1]*100/255)
        try:
            flag=command(d,7,132,[0,0])[1]
        except IOError:
            flag=None
        return level,{0:"On battery",1:"Charging"}.get(flag,"Charging state unknown")

def alert(level,state,threshold,last):
    if level==100:
        return "Fully charged"
    if state=="Charging" or level>threshold+3:
        return None
    if level<=threshold:
        return "Low battery"
    return last if last=="Low battery" else None

def read_key(d,button,slot=0):
    head=bytes([slot,button,0])
    r=command(d,2,140,head+bytes(7))
    if r[:3]!=head or r[4]>5:
        raise IOError("Unexpected button reply")
    return r[:10]

def apply_keys(d,bindings,guard=None):
    base={12:64,6:80}[len(bindings)]
    changes=[]
    for i,(mod,key) in enumerate(bindings):
        if key=="Keep":
            continue
        before=read_key(d,base+i)
        after=bytes([0,base+i,0,2,2,MOD[mod],KEYS[key],0,0,0])
        if before!=after:
            changes.append((before,after))
    undo=[]
    try:
        for before,after in changes:
            if guard is not None and not guard():
                raise InterruptedError("Focus changed")
            undo.append(before)
            command(d,2,12,after)
            if read_key(d,after[1])!=after:
                raise IOError("Binding verification failed")
    except Exception as e:
        failed=[]
        for old in reversed(undo):
            try:
                command(d,2,12,old)
                if read_key(d,old[1])!=old:
                    failed.append(old[1])
            except Exception:
                failed.append(old[1])
        if not failed and isinstance(e,InterruptedError):
            raise
        raise IOError(f"{e}. Restore "+(f"unconfirmed for IDs {failed}" if failed else "verified")) from e
    return len(changes)

def lighting(d,ring,mode,color):
    fx=MODES.index(mode)
    solid(color)
    rgb=list(bytes.fromhex(color[1:])) if fx else []
    if ring:
        command(d,0,4,[0,0],63)
    for zone in ([0] if ring else [4,5]):
        args=[1,zone,fx,0,0,fx]+rgb
        command(d,15,2,args,255 if ring else 31)

class DrainWatch:
    """Compare non-overlapping, uninterrupted hour windows within this run."""
    def __init__(self):
        self.samples=[]
        self.start=None

    def update(self,now,level,state):
        self.completed=None
        from statistics import median
        if state!="On battery":
            self.start=None
            return
        if self.start is None or now-self.previous>150 or level>self.level:
            self.start=(now,level)
        self.previous,self.level=now,level
        elapsed=now-self.start[0]
        if elapsed<3600:
            return
        drop=self.start[1]-level
        self.completed=drop
        self.start=(now,level)
        normal=median(self.samples) if len(self.samples)>=3 else None
        self.samples=(self.samples+[drop])[-12:]
        if normal is not None and drop>=max(5,normal*2):
            return f"Fast drain: {drop} points in an hour (usual {normal:g})"

def read_plate(d,size,slot=0):
    """Translate only unambiguous, normal-layer keyboard records."""
    start={6:80,12:64}[size]
    modifiers={v:k for k,v in MOD.items()}
    keys={v:k for k,v in KEYS.items()}
    result=[]
    for button in range(start,start+size):
        r=read_key(d,button,slot)
        if r[3]==2 and r[4] in (1,2) and r[5] in modifiers and r[6] in keys and not any(r[7:]):
            result.append((modifiers[r[5]],keys[r[6]]))
        else:
            result.append(("None","Keep"))
    return result

def diagnostics(size):
    hid=backend()
    rows=hid.enumerate(0x1532,0xa4)
    lines=[("SIMULATION • " if demo else "")+"NagaDesk 0.10   •   Read-only check",f"Mouse Dock Pro 1532:00A4   •   {len(rows)} HID interfaces"]
    if not rows:
        return "\n".join(lines+["Connect the dock to a USB port and try again."])
    for ring,title in [(True,"Dock firmware query"),(False,"Mouse battery query")]:
        try:
            with connect(ring) as d:
                if ring:
                    lines.append(title+" passed")
                else:
                    from performance import rate_summary
                    try:
                        lines.append(rate_summary(d))
                    except (ValueError,IOError) as e:
                        lines.append("Polling unavailable • "+str(e))
                    from restore import serial
                    lines.append("Automatic device matching   •   "+("Available" if serial(d) else "Unavailable"))
                    level=command(d,7,128,[0,0])[1]
                    lines.append(f"{title} passed   •   {round(level*100/255)}%")
                    try:
                        flag=command(d,7,132,[0,0])[1]
                        lines.append("Charge status   •   "+{0:"On battery",1:"Charging"}.get(flag,"Unknown"))
                    except IOError:
                        lines.append("Charge status unavailable")
                    try:
                        keys=read_plate(d,size)
                        n=sum(k!="Keep" for _,k in keys)
                        lines.append(f"{size}-button bank readable   •   {n} recognized keyboard bindings")
                    except IOError as err:
                        lines.append("Button read failed   •   "+str(err))
        except Exception as err:
            lines.append(title+" failed   •   "+str(err))
    return "\n".join(lines+["No settings changed. Lighting and key output require a physical check."])
