"""Naga V2 Pro standard polling and symmetric DPI stage controls."""
import struct
import protocol as p

RATES={125:8,500:2,1000:1}

def stages(values,active):
    if not 1<=len(values)<=5 or not 1<=active<=len(values):
        raise ValueError("Choose 1–5 stages and an active position within the list.")
    if any(type(v)!=int or not 100<=v<=30000 or v%50 for v in values):
        raise ValueError("Use 100–30000 DPI in steps of 50.")
    data=bytes([1,active,len(values)])
    for i,v in enumerate(values,1):
        data+=struct.pack(">BHHxx",i,v,v)
    return data.ljust(38,b"\0")

def parse(data):
    if len(data)!=38 or not 1<=data[2]<=5:
        raise ValueError("Unsupported DPI stage response.")
    vals=[int.from_bytes(data[4+i*7:6+i*7],"big") for i in range(data[2])]
    if stages(vals,data[1])!=data:
        raise ValueError("Custom or asymmetric stages detected. Left unchanged.")
    return vals,data[1]

def read(d,kind):
    if kind=="dpi":
        data=p.command(d,4,134,bytes([1])+bytes(37))[:38]
        parse(data)
        return data
    data=p.command(d,0,133,[0])[:1]
    if data[0] not in RATES.values():
        raise ValueError("Unsupported polling rate. Left unchanged.")
    return data

def inspect(d):
    parts=[]
    for kind in ("dpi","rate"):
        try:
            data=read(d,kind)
            if kind=="dpi":
                vals,index=parse(data)
                parts.append(f"DPI stages {vals} • active {index}")
            else:
                parts.append(f"Polling {1000//data[0]} Hz")
        except (IOError,ValueError) as e:
            parts.append(kind.upper()+" • "+str(e))
    return "\n".join(parts)

def apply(d,values,active,rate):
    plan=[]
    if values:
        plan.append(("dpi",4,stages(values,active)))
    if rate:
        if rate not in RATES: raise ValueError("Unsupported polling rate.")
        plan.append(("rate",0,bytes([RATES[rate]])))
    original={k:read(d,k) for k,c,v in plan}
    undo=[]
    try:
        for k,c,v in plan:
            if v==original[k]: continue
            undo.append((k,c))
            p.command(d,c,6 if c else 5,v)
            if read(d,k)!=v: raise IOError(k+" verification failed")
    except Exception as exc:
        bad=[]
        for k,c in reversed(undo):
            try:
                p.command(d,c,6 if c else 5,original[k])
                if read(d,k)!=original[k]: bad.append(k)
            except Exception:
                bad.append(k)
        raise IOError(str(exc)+" • "+("Restore unconfirmed for "+", ".join(bad) if bad else "Previous settings restored and verified")) from exc
    return len(undo)

def rate_summary(d):
    divisor=read(d,"rate")[0]
    hz=1000//divisor
    return f"Configured polling   •   {hz} Hz ({divisor} ms)"+("   •   Maximum" if hz==1000 else "")

def maximum_only(d):
    changed=apply(d,[],1,1000)
    return ("Set and verified" if changed else "Already configured")+" at 1000 Hz. DPI unchanged."
