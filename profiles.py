"""Version-compatible validation and recoverable local profile storage."""
import json,os,tempfile
from pathlib import Path
import protocol as p
import performance

LIMIT=4*1024*1024

def validate(data):
    if not isinstance(data,dict) or not isinstance(data.get("profiles"),dict):
        raise ValueError("Expected a NagaDesk profiles file.")
    clean={}
    for name,item in data["profiles"].items():
        if not isinstance(name,str) or not name.strip() or not name.isprintable() or not isinstance(item,dict):
            raise ValueError("Invalid profile name or data.")
        try:
            plate=str(item["plate"])
            threshold=str(item["threshold"])
            wheel=item.get("wheel")
            keys=item["keys"]
            if plate not in ("6","12") or threshold not in {str(i) for i in range(5,55,5)}:
                raise ValueError("Invalid plate or threshold")
            if wheel is not None and (type(wheel)!=int or not 1<=wheel<=6):
                raise ValueError("Invalid wheel preset")
            if not isinstance(keys,list) or len(keys)!=12 or any(
                not isinstance(k,(list,tuple)) or len(k)!=2 or k[0] not in p.MOD or
                (k[1]!="Keep" and k[1] not in p.KEYS) for k in keys):
                raise ValueError("Invalid thumb button record")
            lights={}
            for target in ["Mouse","Dock"]:
                mode,color=item["lights"][target]
                if mode not in ("Static","Off","Breathing","Spectrum"): raise ValueError("Invalid mode")
                p.solid(color)
                lights[target]=list(p.solid("#000000" if mode=="Off" else color))
            vals,index,rate=item.get("performance",([],1,None))
            if not isinstance(vals,list) or type(index)!=int or not 1<=index<=5:
                raise ValueError("Invalid DPI stages")
            if vals: performance.stages(vals,index)
            if rate is not None and (type(rate)!=int or rate not in performance.RATES):
                raise ValueError("Invalid polling rate")
            clean[name]=dict(keys=[list(v) for v in keys],lights=lights,plate=plate,threshold=threshold,
                             wheel=wheel,performance=[vals,index,rate])
        except (ValueError,TypeError,KeyError,IndexError) as e:
            raise ValueError(f"Invalid profile {name[:60]} • {e}") from e
    last=data.get("last")
    if clean and (not isinstance(last,str) or last not in clean):
        last=next(iter(clean))
    return {"profiles":clean,**({"last":last} if clean else {})}

def read(path):
    if path.stat().st_size>LIMIT: raise ValueError("Profile file exceeds 4 MiB.")
    try:
        return validate(json.loads(path.read_text(encoding="utf-8-sig")))
    except RecursionError as err:
        raise ValueError("Profile file nested too deeply.") from err

def atomic(path,raw):
    if len(raw)>LIMIT: raise ValueError("Profile file exceeds 4 MiB.")
    tmp=None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as stream:
            tmp=Path(stream.name)
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        tmp.replace(path)
    finally:
        if tmp is not None: tmp.unlink(missing_ok=True)

def encoded(data):
    return json.dumps(validate(data),indent=2,ensure_ascii=False).encode("utf8")

def commit(path,data):
    raw=encoded(data)
    if path.exists():
        read(path)
        atomic(path.with_name("profiles.previous.json"),path.read_bytes())
    atomic(path,raw)
    return json.loads(raw)

def recover(path):
    if not path.exists(): return {"profiles":{}},None
    try: return read(path),None
    except ValueError:
        from uuid import uuid4
        saved=path.with_name("profiles.damaged-"+uuid4().hex[:10]+".json")
        backup=path.with_name("profiles.previous.json")
        try:
            recovered=read(backup)
            msg="Loaded the previous backup."
        except (ValueError,FileNotFoundError):
            recovered={"profiles":{}}
            msg="No usable backup. The editor is empty."
        path.rename(saved)
        try: atomic(path,encoded(recovered))
        except Exception:
            saved.replace(path)
            raise
        return recovered,f"Saved unreadable profiles as {saved.name}. {msg}"

def merge(current,incoming):
    result=validate(current)
    names=result["profiles"]
    for original,value in validate(incoming)["profiles"].items():
        name=original
        i=1
        while name in names:
            name=f"{original} (import {i})"
            i+=1
        names[name]=value
    return validate(result)
