"""Local side plate editor. Changes are staged until the user accepts them."""
import tkinter as tk
from tkinter import ttk
import theme
import protocol as p

class Layout:
    def __init__(self,pairs):
        if len(pairs) not in (6,12):
            raise ValueError("Choose the six or twelve button plate.")
        self.original=tuple(tuple(pair) for pair in pairs)
        self.keys=list(self.original)
        self.undo_stack=[]

    def assign(self,index,modifier,key):
        if modifier not in p.MOD or (key!="Keep" and key not in p.KEYS):
            raise ValueError("Unrecognized key")
        pair=("None" if key=="Keep" else modifier,key)
        if pair!=self.keys[index]:
            self.undo_stack.append((index,self.keys[index]))
            self.keys[index]=pair

    def undo(self):
        if self.undo_stack:
            index,old=self.undo_stack.pop()
            self.keys[index]=old
            return index

    def caption(self,index):
        modifier,key=self.keys[index]
        return key if key=="Keep" or modifier=="None" else modifier+"+"+key

    def duplicates(self,index):
        if self.keys[index][1]=="Keep": return []
        return [i+1 for i,v in enumerate(self.keys) if i!=index and v==self.keys[index]]

def render(win,pairs,accept):
    layout=Layout(pairs)
    ttk.Label(win,text=f"{len(pairs)}-button plate   /   Select a numbered button",font=("Segoe UI",13),foreground=theme.LILAC).pack(anchor="w")
    field=ttk.Frame(win)
    field.pack(pady=10)
    tiles=[]
    selected=0
    for i in range(len(pairs)):
        tile=tk.Button(field,width=17,height=3,relief="flat",bd=0,activebackground=theme.LILAC,
                       activeforeground=theme.DARK,command=lambda n=i:select(n))
        tile.grid(row=i//3,column=i%3,padx=3,pady=3)
        tiles.append(tile)
    controls=ttk.Frame(win)
    controls.pack(fill="x")
    title=ttk.Label(controls,width=11)
    title.pack(side="left")
    mod=ttk.Combobox(controls,state="readonly",values=list(p.MOD),width=12)
    key=ttk.Combobox(controls,state="readonly",values=["Keep",*p.KEYS],width=14)
    for box in (mod,key):
        box.pack(side="left",padx=4)
        box.bind("<MouseWheel>",lambda e:"break")
    note=ttk.Label(win,wraplength=480,foreground=theme.MUTED)
    note.pack(anchor="w",pady=8)
    def redraw():
        for i,tile in enumerate(tiles):
            changed=layout.original[i]!=layout.keys[i]
            tile.configure(text=f"{i+1:02}"+("   •" if changed else "")+"\n"+layout.caption(i),
                           bg=theme.LILAC if i==selected else theme.FIELD,
                           fg=theme.DARK if i==selected else theme.TEXT)
        others=layout.duplicates(selected)
        note.configure(text=("Also assigned to button "+", ".join(map(str,others))+". Duplicates are allowed."
                            if others else "A dot marks a change. Keep skips this button on manual apply."))
    def select(i):
        nonlocal selected
        selected=i
        title.configure(text=f"Button {i+1}")
        m,k=layout.keys[i]
        mod.set(m)
        key.set(k)
        mod.configure(state="disabled" if k=="Keep" else "readonly")
        redraw()
    def change(_):
        layout.assign(selected,mod.get(),key.get())
        select(selected)
    mod.bind("<<ComboboxSelected>>",change)
    key.bind("<<ComboboxSelected>>",change)
    def undo():
        i=layout.undo()
        if i is not None: select(i)
    def use():
        accept(layout.keys)
        win.destroy()
    actions=ttk.Frame(win)
    actions.pack(fill="x")
    for text,action in [("Undo",undo),("Cancel",win.destroy),("Use in editor",use)]:
        ttk.Button(actions,text=text,command=action).pack(side="left",padx=4)
    select(0)


def expected(index):
    if 1<=index<=12: return "1234567890-="[index-1]
    return None


def output_label(keysym,state,*,windows=True,keycode=None):
    # Only classify the few keys relevant to this test. Never retain arbitrary text.
    if keysym in ("Shift_L","Shift_R","Control_L","Control_R","Alt_L","Alt_R",
                  "Caps_Lock","Scroll_Lock","Num_Lock","ISO_Level3_Shift"):
        return None
    # Tk on Windows assigns 0x08 to Num Lock. X11 commonly uses it for Alt.
    modifiers=[name for mask,name in ((4,"Ctrl"),(1,"Shift"),(0x20000 if windows else 8,"Alt"))
               if state & mask]
    if windows and keycode is not None and 0x60<=keycode<=0x69:
        key=f"Pad {keycode-0x60}"
    elif keysym.startswith("KP_"):
        key="Pad "+keysym[-1] if keysym in {f"KP_{i}" for i in range(10)} else "Keypad"
    elif keysym in {f"F{i}" for i in range(1,25)}:
        key=keysym
    elif keysym in tuple("0123456789"):
        key=keysym
    else:
        key={"equal":"=","minus":"-"}.get(keysym,"Other")
    return "+".join(modifiers+[key])


class ButtonTest:
    def __init__(self,count):
        self.count=count
        self.values=[]
        self.held=False

    def press(self,keysym,state,*,windows=True,keycode=None):
        value=output_label(keysym,state,windows=windows,keycode=keycode)
        if self.held or value is None or len(self.values)>=self.count: return
        self.held=True
        self.values.append(value)

    def release(self):
        self.held=False

    def verdict(self,index):
        if index>len(self.values): return "—"
        value=self.values[index-1]
        if value=="Skipped": return "Skipped"
        if expected(index) is None: return "Observed"
        return "Match" if value==expected(index) else "Check"


def wired_status(count,targets):
    import calibration, mouse_options, protocol
    from contextlib import nullcontext
    rows=protocol.backend().enumerate(0x1532,0x00a7)
    keyboard=any(r.get("usage_page")==1 and r.get("usage")==6 for r in rows)
    info="USB keyboard interface "+("listed" if keyboard else "not listed")
    with calibration.wired_mouse() as device:
        try:
            slot=mouse_options.query(device,5,132,6)[0]
        except IOError:
            slot=0
        info+="  •  Active slot "+(str(slot) if 1<=slot<=5 else "unknown")
        results=protocol.plate_status(count,targets,connection=nullcontext(device))
    return {**results,"info":info}


def tester(win,count,demo,rescan,*,wired=False):
    windows=win.tk.call("tk","windowingsystem")=="win32"
    model=ButtonTest(count)
    prompt=ttk.Label(win,font=("Segoe UI",14,"bold"),foreground=theme.LILAC)
    prompt.pack(anchor="w")
    ttk.Label(win,text="Tap and release each thumb button in order. Use Skip if nothing appears.").pack(anchor="w")
    ttk.Label(win,text="Only this window listens. Keyboard input also counts. No keys are saved.",
              foreground=theme.MUTED).pack(anchor="w",pady=(0,10))
    info=ttk.Label(win,text="Reading wired mouse…" if wired else "Dock read shows the current binding. Diff means it differs from Expected.",foreground=theme.MUTED,wraplength=570)
    info.pack(anchor="w")
    grid=ttk.Frame(win)
    grid.pack(fill="x")
    rows=[]
    for col,(title,width) in enumerate(zip(("Button","Expected","Windows","Result","USB read" if wired else "Demo dock" if demo else "Dock read"),(8,11,23,10,24))):
        ttk.Label(grid,text=title,width=width,foreground=theme.LILAC).grid(row=0,column=col,sticky="ew")
    for i in range(1,count+1):
        cells=[]
        for col,value in enumerate((str(i),expected(i) or "Any","—","—","Reading…")):
            cell=tk.Label(grid,text=value,anchor="w",fg=theme.TEXT,pady=3)
            cell.grid(row=i,column=col,sticky="ew")
            cells.append(cell)
        rows.append(cells)

    complete=False
    checking=False
    def check_focus():
        nonlocal checking
        checking=True
        model.release()
        win.focus_set()
        prompt.configure(text="Press Space on your keyboard to check focus")

    def refresh():
        nonlocal complete
        n=len(model.values)
        was_complete=complete
        complete=n==count
        if complete and not was_complete:
            for cells in rows: cells[4].configure(text="Rechecking…")
            rescan()
        prompt.configure(text=f"Press button {n+1} of {count}" if n<count else "Complete • review Windows output and device reads")
        for i,cells in enumerate(rows,1):
            for cell in cells: cell.configure(bg=theme.TINT if i==n+1 else theme.PANEL if i%2 else theme.BG)
            cells[2].configure(text=model.values[i-1] if i<=n else "—")
            cells[3].configure(text=model.verdict(i),fg=theme.LILAC if model.verdict(i)=="Match" else theme.TEXT)

    def edit(action):
        nonlocal checking
        checking=False
        model.release()
        if action=="Undo" and model.values: model.values.pop()
        if action=="Restart": model.values.clear()
        if action=="Skip" and len(model.values)<count: model.values.append("Skipped")
        win.focus_set()
        refresh()

    def press(event):
        nonlocal checking
        if event.keysym=="Escape":
            win.destroy()
        elif checking:
            if event.keysym=="space":
                checking=False
                model.held=True
                refresh()
                focus_test.configure(text="Focus OK")
        else:
            model.press(event.keysym,event.state,windows=windows,keycode=event.keycode)
            refresh()
        return "break"

    def update(results):
        if wired: info.configure(text=results.get("info","Wired mouse unavailable"))
        for i,cells in enumerate(rows,1):
            cells[4].configure(text=results.get(i,"Unavailable"))

    bar=ttk.Frame(win)
    bar.pack(pady=(12,0))
    if wired:
        focus_test=ttk.Button(bar,text="Check focus",command=check_focus,takefocus=False)
        focus_test.pack(side="left",padx=3)
    for action in ("Skip","Undo","Restart"):
        ttk.Button(bar,text=action,command=lambda a=action:edit(a)).pack(side="left",padx=3)
    ttk.Button(bar,text="Close",command=win.destroy).pack(side="left",padx=3)
    win.bind("<KeyPress>",press)
    win.bind("<KeyRelease>",lambda e:model.release())
    def lost_focus(event):
        model.release()
        if wired: focus_test.configure(text="Check focus")
    win.bind("<FocusOut>",lost_focus)
    win.after_idle(win.focus_set)
    refresh()
    return update
