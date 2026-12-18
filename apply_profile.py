"""Coordinated Apply all. Lighting has no trustworthy inverse on this pairing."""
import protocol as p
import restore,performance,mouse_options

def run(keys,settings,wheel,effects,reconnect=False):
    vals,index,rate=settings
    if vals: performance.stages(vals,index)
    if rate is not None and rate not in performance.RATES: raise ValueError("Invalid polling rate.")
    for target in ("Mouse","Dock"):
        mode,color=effects[target]
        if p.solid(color)!=(mode,color): raise ValueError("Invalid solid color.")
    with p.connect(True): pass
    base={6:80,12:64}[len(keys)]
    with p.connect() as d:
        identity=restore.serial(d) if reconnect else None
        oldkeys={}
        for i,(mod,key) in enumerate(keys):
            if key=="Keep": continue
            if key not in p.KEYS or mod not in p.MOD: raise ValueError("Invalid binding.")
            oldkeys[base+i]=p.read_key(d,base+i)
        oldvals,oldindex=performance.parse(performance.read(d,"dpi")) if vals else ([],1)
        oldrate=1000//performance.read(d,"rate")[0] if rate else None
        if wheel is not None:
            oldwheel,count=mouse_options.stages(d)
            if type(wheel)!=int or not 1<=wheel<=count: raise ValueError("Wheel preset unavailable. No settings changed.")
        undo=[]
        stage="Bindings"
        def revert_keys():
            failures=[]
            for button,before in oldkeys.items():
                try:
                    if p.read_key(d,button)!=before:
                        p.command(d,2,12,before)
                        if p.read_key(d,button)!=before: failures.append(button)
                except Exception: failures.append(button)
            if failures: raise IOError("Unconfirmed buttons "+str(failures))
        try:
            n=p.apply_keys(d,keys)
            if n: undo.append(("bindings",revert_keys))
            stage="Performance"
            if performance.apply(d,vals,index,rate):
                undo.append(("performance",lambda:performance.apply(d,oldvals,oldindex,oldrate)))
            stage="Wheel"
            if mouse_options.change(d,wheel):
                undo.append(("wheel",lambda:mouse_options.change(d,oldwheel)))
            stage="Mouse lighting"
            p.lighting(d,False,*effects["Mouse"])
            stage="Dock lighting"
            with p.connect(True) as dock: p.lighting(dock,True,*effects["Dock"])
        except Exception as error:
            failed=[]
            for section,action in reversed(undo):
                try: action()
                except Exception: failed.append(section)
            note=" Restore unconfirmed for "+", ".join(failed)+"." if failed else ""
            if undo and not failed: note=" Earlier verified non-lighting changes reverted."
            if "lighting" in stage: note+=" Check both lights for partial changes."
            raise IOError(f"{stage} stopped • {error}.{note}") from error
        return n,identity
