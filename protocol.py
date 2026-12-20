"""Naga V2 Pro via Mouse Dock Pro. Standard Windows HID feature reports."""
from functools import reduce
from operator import xor
from contextlib import contextmanager
from time import sleep
from version import VERSION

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

class ReportError(IOError):
    """Only fixed descriptions and numeric protocol metadata may enter the report."""


class ButtonTwoUnavailable(ReportError):
    """Temporary read failure before any button write was attempted."""


class ReplyIDError(ReportError):
    """The response belongs to a different transaction or command."""


def command(d,c,op,args,tx=31):
    request=packet(tx,c,op,args)
    tag=f"{c:02X}/{op:02X}"
    try:
        sent=d.send_feature_report(request)
    except (OSError,RuntimeError) as exc:
        raise ReportError(f"{tag} HID request failed") from exc
    if sent!=91:
        raise ReportError(f"{tag} short HID request")
    if demo is None: sleep(.065)
    try:
        b=bytes(d.get_feature_report(0,91))
    except (OSError,RuntimeError) as exc:
        raise ReportError(f"{tag} HID read failed") from exc
    if len(b)!=91:
        raise ReportError(f"{tag} received {len(b)}/91 bytes")
    if b[0]!=0 or b[6]>80:
        raise ReportError(f"{tag} invalid report header")
    if b[2]!=tx or b[7:9]!=request[7:9]:
        raise ReplyIDError(f"{tag} reply ID mismatch (tx {b[2]:02X}, command {b[7]:02X}/{b[8]:02X})")
    if b[89]!=reduce(xor,b[3:89]):
        raise ReportError(f"{tag} checksum mismatch")
    if b[1]!=2:
        raise ReportError(f"{tag} returned status {b[1]:02X}")
    # The list decoder validates its own variable-length payload against 05/80.
    if op>=128 and (c,op)!=(5,129) and b[6]<len(args):
        raise ReportError(f"{tag} payload {b[6]}/{len(args)} bytes")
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

class KeyEchoError(ReportError):
    """A valid packet echoed a different slot, button or layer."""
    def __init__(self,head,echo):
        self.label=(f"Layer {echo[2]} vs {head[2]}" if head[:2]==echo[:2] else "Echo mismatch")
        super().__init__(f"02/8C expected {head.hex('-')}, got {echo.hex('-')} (slot-button-layer)")


def read_key(d,button,slot=0):
    head=bytes([slot,button,0])
    r=command(d,2,140,head+bytes(7))
    if r[:3]!=head:
        raise KeyEchoError(head,r[:3])
    if r[4]>5:
        raise ReportError(f"02/8C unsupported binding length {r[4]}")
    return r[:10]

def check_button_two(d):
    args=bytes([0,0x41])+bytes(8)
    record=command(d,2,140,args)
    if record!=command(d,2,140,args): return "Readings disagree"
    if record==bytes([0,65,0,2,2,0,31,0,0,0]): return "Top-row 2"
    if record==bytes([0,65,0,2,2,0,90,0,0,0]): return "Numpad 2"
    return "Other or unsupported"


def set_button_two(d,target):
    """Only swap exact live unmodified keypad/top-row 2 on the 12-button bank."""
    records={label:bytes([0,0x41,0,2,2,0,usage,0,0,0])
             for label,usage in (("Top-row 2",0x1f),("Numpad 2",0x5a))}
    wanted=records[target]
    def read():
        try:
            return command(d,2,140,bytes([0,0x41])+bytes(8))
        except (OSError, RuntimeError) as error:
            # During verification the outer write handler converts this to a
            # permanent ReportError so an uncertain write is never repeated.
            raise ButtonTwoUnavailable(str(error)) from error
    before=read()
    if before not in records.values():
        raise ReportError("Unexpected button 2 record. Nothing written.")
    if read()!=before:
        raise ReportError("Button 2 changed between reads. Nothing written.")
    if before==wanted:
        return "Button 2 already reads as "+target+". Nothing written."
    try:
        command(d,2,12,wanted)
        if read()!=wanted or read()!=wanted:
            raise ReportError("Verification mismatch")
    except (OSError,RuntimeError) as error:
        # Never overwrite a third mapping or repeat a write on an uncertain response.
        try:
            current=read()
            if current==before:
                note="Original mapping still present."
            elif current==wanted and read()==wanted:
                note="Requested mapping now reads back. Test the physical button."
            else:
                note="State uncertain. Close Synapse and compare bindings again."
        except (OSError,RuntimeError):
            note="State uncertain. Compare bindings again before retrying."
        raise ReportError("Button 2 could not be confirmed on the first attempt. "+note) from error
    return "Verified live button 2 as "+target+". Check Windows output with Test buttons."


def apply_keys(d,bindings,guard=None):
    base={12:64,6:80}[len(bindings)]
    changes=[]
    for i,(mod,key) in enumerate(bindings):
        if key=="Keep":
            continue
        before=read_key(d,base+i)
        if decode_key(before)[1]=="Keep":
            raise ReportError(f"Button {i+1} has an unknown assignment. Select Keep to leave it unchanged.")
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
        # Mouse Dock Pro 1532:00A4. See openrazer-win issue 22 and
        # OpenRazer razeraccessory_driver.c (static effect, original Dock Pro).
        command(d,0,4,[0,0],255)
        args=[1,0,fx,0,0,fx]+rgb
        command(d,15,2,args,255)
        if fx:
            command(d,15,2,[0,0,8,0,0,0],255)
            command(d,15,2,args,255)
        return
    for zone in (4,5):
        command(d,15,2,[1,zone,fx,0,0,fx]+rgb,31)


def dock_pulse(d):
    # Firmware single-color breathing. No streaming or repeated brightness writes.
    command(d,0,4,[0,0],255)
    command(d,15,2,[1,0,2,1,0,1,255,0,0],255)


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

def decode_key(r):
    """Decode a validated normal-layer response only."""
    if len(r)==10 and r[2]==0 and r[3]==2 and r[4] in (1,2) and not any(r[7:]):
        mod=next((k for k,v in MOD.items() if v==r[5]),None)
        key=next((k for k,v in KEYS.items() if v==r[6]),None)
        if mod and key: return mod,key
    return "None","Keep"


def read_plate(d,size,slot=0,*,reader=None):
    start={6:80,12:64}[size]
    return [decode_key((reader or read_key)(d,button,slot)) for button in range(start,start+size)]


def keyboard_category(r,expected):
    """Diagnostic classification only. Never treat an alternate layer as writable."""
    if r[3]!=2 or r[4] not in (1,2) or any(r[7:]):
        return f"U{r[3]:02X}/{r[4]}" + ("+" if any(r[7:]) else "")
    if r[5] not in MOD.values(): return "Mod?"
    if r[5]: return "Chord"
    if r[6]==KEYS[expected]: return "OK"
    if 0x59<=r[6]<=0x62:
        return "PadSame" if "1234567890"[r[6]-0x59]==expected else "PadDiff"
    if r[6]==0: return "Empty"
    if r[6] in KEYS.values(): return "Diff"
    if 0x53<=r[6]<=0x63: return "Keypad"
    if 0xE0<=r[6]<=0xE7: return "ModKey"
    if 0x32<=r[6]<=0x38: return "Symbol"
    return "Key?"


def compare_bindings(size):
    """Classify readings without exposing assigned keys or changing profiles."""
    import mouse_options
    start={6:80,12:64}[size]
    stock="1234567890-="[:size]

    def sample(d,slot,i,layer=0):
        button=start+i
        try:
            r=command(d,2,140,bytes([slot,button,layer])+bytes(7))
        except ReplyIDError:
            return "ID"
        except (OSError,RuntimeError):
            return "Error"
        return r if r[:2]==bytes([slot,button]) else "Echo"

    def describe(r,i):
        if isinstance(r,str): return r
        if r[2]: return f"L{r[2]}"
        return keyboard_category(r,stock[i])

    with connect() as d:
        try:
            slots=mouse_options.inventory(d)
        except (OSError,RuntimeError,ValueError):
            slots=()
        banks=[[sample(d,slot,i) for i in range(size)] for slot in (0,*slots,0)]
        comparisons=[]
        for i,(first,last) in enumerate(zip(banks[0],banks[-1])):
            if not isinstance(last,bytes) or last[2]!=1:
                comparisons.append("-")
            elif first!=last:
                comparisons.append("Changed")
            else:
                alt=sample(d,0,i,1)
                if isinstance(alt,str): comparisons.append(alt)
                elif alt[2]!=1: comparisons.append("Layer?")
                else: comparisons.append("Same" if alt==last else "Other")
    readings=[[describe(r,i) for i,r in enumerate(bank)] for bank in banks]
    names=["Live A",*[f"Slot {n}" for n in slots],"Live B","Alt"]
    lines=[("SIMULATION • " if demo else "")+"Read-only binding comparison",
           f"{size} buttons • compared with stock keys in button order",
           "Button"+"".join(f"{n:>9}" for n in names)]
    for i,row in enumerate(zip(*readings,comparisons),1):
        lines.append(f"{i:>6}"+"".join(f"{v:>9}" for v in row))
    if not slots: lines.append("Onboard list unavailable. Only live reads shown.")
    changed=[str(i+1) for i,(a,b) in enumerate(zip(readings[0],readings[-1])) if a!=b]
    lines.append("Live classifications changed on "+", ".join(changed) if changed else "Live classifications agreed on both passes.")
    if all(isinstance(r,bytes) for r in banks[0]) and banks[0]==banks[-1]:
        matches=[str(slot) for slot,bank in zip(slots,banks[1:-1])
                 if all(isinstance(r,bytes) and r[1:]==v[1:] for r,v in zip(bank,banks[0]))]
        if matches: lines.append("Matching records except slot ID: "+", ".join(matches))
    unusual=[f"{i+1}={keyboard_category(r,stock[i])}" for i,r in enumerate(banks[-1])
             if isinstance(r,bytes) and r[2]==1]
    if unusual: lines.append("Unexpected layer data: "+", ".join(unusual))
    lines.extend(["OK = stock. PadSame = same digit on keypad. Chord = modified key.",
                  "L1 = unexpected layer. Alt compares a separate layer 1 read.",
                  "Same = identical replies. Other = different. Neither proves the live key.",
                  "Unknown or mismatched records remain protected. No settings changed."])
    return "\n".join(lines)


def scan_plate(d,size,*,observations=None,targets=None):
    """Read-only UI scan. A partial result must never populate the editor."""
    recovered=[]
    failures=[]
    details={}
    base={6:80,12:64}[size]

    def read_button(device,button,slot):
        index=button-base+1
        for attempt,delay in enumerate((0,.12,.27)):
            if delay and demo is None:
                sleep(delay)
            try:
                data=read_key(device,button,slot)
            except (ReplyIDError,KeyEchoError) as error:
                if attempt<2:
                    continue
                if observations is not None:
                    observations[index]=("ID mismatch" if isinstance(error,ReplyIDError) else error.label)
                failures.append((index,str(error)))
            except ReportError as error:
                if observations is not None: observations[index]="Read error"
                failures.append((index,str(error)))
            else:
                if observations is not None:
                    observations[index]="Retry OK" if attempt else "OK"
                    if targets and targets.get(index):
                        details[index]=keyboard_category(data,targets[index])
                if attempt:
                    recovered.append(str(index))
                return data
            # Placeholder for this scan only. Any failure blocks return below.
            return bytes(10)

    keys=read_plate(d,size,reader=read_button)
    if targets and observations is not None:
        for index,(modifier,key) in enumerate(keys,1):
            status=observations[index]
            if status not in ("OK","Retry OK"): continue
            target=targets.get(index)
            if key=="Keep":
                category=details.get(index)
                if category=="PadSame": observations[index]="Diff • Pad "+target
                elif category in ("Mod?","Key?","ModKey","Symbol","Empty","Keypad","PadDiff"):
                    observations[index]="Protected • "+category
                else: observations[index]="Unknown binding"
            else:
                binding=key if modifier=="None" else modifier+"+"+key
                if target is None:
                    observations[index]="Read "+binding
                elif modifier=="None" and key==target:
                    observations[index]=status+" • "+key
                else:
                    observations[index]="Diff • "+binding
    note=" • retry matched on "+", ".join(recovered) if recovered else ""
    if failures:
        failed=", ".join(str(i) for i,_ in failures)
        first,reason=failures[0]
        raise ReportError(f"{size-len(failures)}/{size} read • failed {failed} • Button {first} • {reason}"+note)
    return keys,note


def plate_status(size,targets=None,*,connection=None):
    """Optionally compare decoded, validated keys for the local tester only."""
    results={}
    with (connection if connection is not None else connect()) as d:
        try:
            scan_plate(d,size,observations=results,targets=targets)
        except ReportError:
            if len(results)!=size: raise
    return results


def diagnostics(size):
    """Independent read probes. Never include raw USB errors, paths or key values."""
    import performance, mouse_options, restore
    from datetime import datetime
    if size not in (6,12):
        raise ValueError("Select the 6 or 12 button plate.")
    lines=[("SIMULATION • " if demo else "")+f"NagaDesk {VERSION}   •   Read-only check",
           datetime.now().astimezone().isoformat(timespec="seconds")]
    issues=[]

    def check(label, read):
        reason="Unavailable or unsupported"
        try:
            detail=read()
        except ReportError as error:
            detail=None
            reason=str(error)
        except (OSError, ValueError, IndexError, RuntimeError):
            detail=None
        if detail is None:
            issues.append(label)
            lines.append("CHECK   "+label+"   •   "+reason)
        else:
            lines.append("PASS   "+label+"   •   "+detail)

    def dpi():
        values,active=performance.parse(performance.read(d,"dpi"))
        return f"{values[active-1]} active, stages {values}"

    def wheel():
        active,count=mouse_options.stages(d)
        return f"Preset {active} of {count} enabled"

    def charge():
        flag=command(d,7,132,[0,0])[1]
        if flag not in (0,1):
            raise ReportError(f"07/84 unknown charge flag 0x{flag:02X}")
        return ("On battery","Charging")[flag]

    def buttons():
        keys,note=scan_plate(d,size)
        n=sum(k!="Keep" for _,k in keys)
        return f"{n} recognized keyboard bindings, {size-n} other or unknown"+note

    def dock():
        with connect(True):
            return "Firmware query answered"

    try:
        rows=backend().enumerate(0x1532,0xa4)
    except (OSError, RuntimeError, ImportError):
        rows=None
    if not rows:
        lines.append("CHECK   Connect the dock to a USB port and try again." if rows==[] else
                     "CHECK   USB enumeration failed. Close other device software and retry.")
    else:
        lines.append(f"Mouse Dock Pro 1532:00A4   •   {len(rows)} HID interfaces")
        check("Dock",dock)
        probe=[]
        try:
            with connect(probe=probe) as d:
                level=round(probe[0][1]*100/255)
                lines.append(f"PASS   Battery   •   {level}%")
                check("Charge status",charge)
                check("Polling",lambda:performance.rate_summary(d))
                check("DPI",dpi)
                check("Wheel",wheel)
                check("Onboard profiles",lambda:f"{len(mouse_options.inventory(d))} assigned")
                check(f"{size}-button bank",buttons)
                check("Automatic device matching",lambda:"Available" if restore.serial(d) else None)
        except (OSError, RuntimeError, ValueError):
            issues.append("Mouse")
            lines.append("CHECK   Mouse connection failed. Wake the mouse and exit Synapse.")
        lines.append("Review CHECK items before applying settings." if issues else "All requested reads passed.")
    lines.append("No settings changed. Verify lighting, key output and wheel feel by hand.")
    return "\n".join(lines)
