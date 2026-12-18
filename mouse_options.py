"""Read onboard slots and select an already enabled, volatile scroll stage."""
import protocol as p

def query(d,group,op,size):
    result=p.command(d,group,op,bytes(size))
    if len(result)<size: raise IOError("Short device response")
    return result

def stages(d):
    count=query(d,21,129,2)
    active=query(d,21,128,2)
    if count[0] or active[0] or not 1<=active[1]<=count[1]<=6:
        raise IOError("Unrecognized wheel configuration. No preset selected.")
    return active[1],count[1]

def change(d,target):
    if target is None: return False
    if type(target)!=int or not 1<=target<=6:
        raise ValueError("Invalid wheel preset.")
    old,count=stages(d)
    if target>count: raise ValueError(f"Only {count} wheel presets enabled.")
    if target==old: return False
    try:
        p.command(d,21,0,[0,target])
        if stages(d)!=(target,count): raise IOError("Wheel preset did not match.")
    except Exception as error:
        try:
            p.command(d,21,0,[0,old])
            if stages(d)!=(old,count): raise IOError("Original stage not confirmed")
        except Exception as restore_error:
            raise IOError(f"{error} Check wheel manually. Restore failed • {restore_error}") from error
        raise IOError(f"{error} Previous wheel preset restored.") from error
    return True

def inventory(d):
    capacity=query(d,5,138,1)[0]
    count=query(d,5,128,1)[0]
    if capacity!=5 or not 1<=count<=capacity:
        raise p.ReportError(f"05/8A capacity {capacity}, 05/80 count {count} (expected 5 and 1–5)")
    result=p.command(d,5,129,bytes(6))
    # Keep the original request. Require a complete counted or padded list.
    if len(result) not in (1+count,1+capacity):
        raise p.ReportError(f"05/81 got {len(result)} bytes for {count} assigned, capacity {capacity}")
    slots=tuple(result[1:1+count])
    if (result[0] not in (capacity,count) or len(set(slots))!=count or any(not 1<=n<=capacity for n in slots)
        or any(result[1+count:6])):
        raise p.ReportError(f"05/81 invalid list (header {result[0]}, count {count}, capacity {capacity})")
    return slots

def inspect(d):
    slots=inventory(d)
    text="Assigned onboard slots   •   "+", ".join(map(str,slots))
    try:
        active=query(d,5,132,6)[0]
    except IOError:
        active=None
    return slots,text+"\nActive onboard slot   •   "+(str(active) if active in slots else "Unavailable")

def load_slot(d,slot,size):
    if type(slot)!=int or slot not in inventory(d):
        raise ValueError("Slot is unavailable. Read the device again.")
    return p.read_plate(d,size,slot)

NAMES=("Standard","Distinct","Ultra-fine","Adaptive","Free scroll","Custom")

def names(d,active,count):
    try:
        data=query(d,21,135,9)
        if data[:3]!=bytes((0,active,count)) or not 1<=count<=6: return ()
        ids=data[3:3+count]
        if len(set(ids))!=count or any(not 129<=n<=134 for n in ids): return ()
        return tuple(NAMES[n-129] for n in ids)
    except IOError:
        return ()
