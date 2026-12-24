import tkinter as tk
from tkinter import ttk, messagebox, colorchooser
import os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import protocol as p
import theme, dock_alert
import profiles,simulator,apply_profile
import calibration
import automatic, plate_editor
import desktop, history, restore, sqlite3
import dialogs
import sys
from version import VERSION

CHECK="--self-check" in sys.argv and __name__=="__main__"
DEMO="--demo" in sys.argv or CHECK
if CHECK:
    import tempfile
    checkdir=tempfile.TemporaryDirectory()
    os.environ["LOCALAPPDATA"]=checkdir.name
if DEMO: p.demo=simulator.Demo()

if os.name=="nt" and __name__=="__main__" and not CHECK:
    import ctypes
    kernel=ctypes.WinDLL("kernel32",use_last_error=True)
    kernel.CreateMutexW.restype=ctypes.c_void_p
    mutex=kernel.CreateMutexW(None,False,"Local\\NagaDesk_SingleInstance")
    if ctypes.get_last_error()==183:
        messagebox.showinfo("NagaDesk","NagaDesk is already open. Check the notification area.")
        sys.exit()


ui=dialogs.AppState(globals())  # shared state for dialogs.py
root=tk.Tk()
if os.name=="nt": root.iconbitmap(default=str(Path(__file__).with_name("nagadesk.ico")))
root.title(("DEMO • " if DEMO else "")+f"NagaDesk   /   {VERSION}   /   Hardware preview")
bg,ink,accent=theme.BG,theme.TEXT,theme.LILAC
style=theme.setup(root)
pool=ThreadPoolExecutor(1)
folder=Path(os.getenv("LOCALAPPDATA",Path.home()))/("NagaDesk-Demo" if DEMO else "NagaDesk")
folder.mkdir(exist_ok=True)
path=folder/"profiles.json"
try:
    db,recovery_message=profiles.recover(path)
    if recovery_message: messagebox.showwarning("Profile recovery",recovery_message)
except Exception as e:
    messagebox.showerror("Cannot open profiles",str(e))
    raise
def line():
    frame=ttk.Frame(main)
    frame.pack(fill="x",pady=2)
    return frame
def label(frame,s,size=10,fg=ink):
    w=ttk.Label(frame,text=s,font=("Segoe UI",size),foreground=fg)
    w.pack(side="left",padx=4)
    return w
def select(frame,values,width=10,editable=False):
    w=ttk.Combobox(frame,values=list(values),width=width,state="normal" if editable else "readonly")
    w.current(0)
    w.bind("<MouseWheel>",lambda event:"break")
    w.pack(side="left",padx=4)
    return w
def button(frame,s,fn):
    w=ttk.Button(frame,text=s,command=fn,style="Primary.TButton" if s in ("Save profile","Apply all","Capture","Use in editor") else "TButton")
    w.pack(side="left",padx=4)
    return w
header=ttk.Frame(root,padding=(18,10))
header.pack(fill="x")
label(header,"NagaDesk",19,accent)
label(header,"DEMO   /   Simulated devices" if DEMO else "Naga V2 Pro   /   Mouse Dock Pro",10,theme.MUTED)
ttk.Button(header,text="Refresh",command=lambda:poll()).pack(side="right")
power=ttk.Label(header,text="Checking receiver…",font=("Segoe UI",11,"bold"),foreground=accent)
power.pack(side="right",padx=14)

body=ttk.Frame(root)
body.pack(fill="both",expand=True)
sidebar=ttk.Frame(body,style="Panel.TFrame",padding=(10,6))
sidebar.pack(side="left",fill="y")
main=ttk.Frame(body,padding=(16,2,16,6))
main.pack(side="left",fill="both",expand=True)
def group(title):
    ttk.Label(sidebar,text=title,style="Panel.TLabel",foreground=accent,
              font=("Segoe UI",9,"bold")).pack(anchor="w",padx=10,pady=(10,3))
def side(text,fn):
    w=ttk.Button(sidebar,text=text,command=fn,style="Side.TButton")
    w.pack(fill="x",pady=1)
    return w
def heading(text,hint=""):
    row=line()
    label(row,text,12,accent)
    if hint: label(row,hint,9,theme.MUTED)
group("DEVICE")
side("Check dock",lambda:check_dock())
side("DPI & polling",lambda:performance_window())
side("Wheel & onboard",lambda:wheel_window())
side("Calibrate wheel",lambda:calibration_window())
side("Battery history",lambda:history_window())
group("PROFILES")
game_button=side("Game profiles",lambda:game_window())
side("Backups",lambda:backup_window())
side("Profile folder",lambda:os.startfile(folder))
group("APPLICATION")
startup_button=side("Start at sign-in",lambda:toggle_start())
restore_button=side("Reconnect restore • off",lambda:toggle_restore())
side("Minimize" if DEMO else "Hide to tray",lambda:hide())
side("Exit",lambda:quit_app())
active=ttk.Label(sidebar,text="Manual profiles",style="Panel.TLabel",foreground=accent,wraplength=184)
active.pack(side="bottom",anchor="w",padx=10,pady=8)
if DEMO:
    def simulate(level,state,online=True):
        if pending or busy: return
        p.demo.level,p.demo.charging,p.demo.connected=level,state,online
        poll()
    demo_bar=line()
    for title,level,charging,online in [("Normal",72,False,True),("Low",10,False,True),("Charging",60,True,True),("Full",100,True,True),("Offline",0,False,False)]:
        button(demo_bar,title,lambda n=level,c=charging,o=online:simulate(n,c,o))
heading("Profile","Save on this PC or load an existing profile")
f=line()
name=select(f,list(db["profiles"]) or ["Default"],20,True)
button(f,"Load",lambda:load())
button(f,"Save profile",lambda:save())
label(f,"Plate",10,theme.MUTED)
plate=select(f,[12,6],4)
button(f,"Button map",lambda:button_map())
button(f,"Test buttons",lambda:test_buttons())
f=line()
label(f,"Low battery alert",10,theme.MUTED)
threshold=select(f,range(5,55,5),4)
threshold.set("20")
label(f,"%")
two=restore.ButtonTwo(folder)
button(f,"Check button 2",lambda:check_two())
two_toggle=button(f,"",lambda:toggle_two())
if not DEMO: button(f,"Test USB keys",lambda:test_buttons(wired=True))
def update_two():
    state=("Paused" if two.paused else "On") if two.token else "Off"
    two_toggle.configure(text="Keep top-row 2 • "+state)
update_two()
heading("Thumb buttons","Keep leaves the existing key unchanged on manual apply")
rows=[]
for i in range(12):
    if i%3==0:
        f=line()
    label(f,f"{i+1:02}",10,accent)
    rows.append((select(f,p.MOD,9),select(f,["Keep",*p.KEYS],10)))
def resize(*_):
    for i,pair in enumerate(rows):
        for w in pair:
            w.configure(state="readonly" if i<int(plate.get()) else "disabled")
plate.bind("<<ComboboxSelected>>",resize)
f=line()
button(f,"Apply bindings",lambda:apply("keys"))
button(f,"Fill stock digits",lambda:[(m.set("None"),k.set(v)) for (m,k),v in zip(rows,"1234567890-=")])
button(f,"Read from mouse",lambda:capture())
button(f,"Apply all",lambda:apply_all())
button(f,"Compare bindings",lambda:compare_bindings())
heading("Solid lighting","Select a swatch to change its color")
lights={}
def paint(w,c):
    fg=theme.swatch_ink(c)
    w.configure(text=c,background=c,foreground=fg,activebackground=c,activeforeground=fg)
def choose(w):
    c=colorchooser.askcolor(w["text"])[1]
    if c: paint(w,c)
for target in ["Mouse","Dock"]:
    f=line()
    label(f,target,10,theme.MUTED).configure(width=8)
    sw=tk.Button(f,text="#bea0ff",width=11,relief="flat",bd=0,pady=5,cursor="hand2")
    paint(sw,"#bea0ff")
    sw.configure(command=lambda w=sw:choose(w))
    sw.pack(side="left",padx=5)
    lights[target]=sw
    button(f,"Off",lambda w=sw:paint(w,"#000000"))
    button(f,"Apply "+target.lower()+" lighting",lambda t=target:apply(t))
button(f,"Match mouse",lambda:paint(lights["Dock"],lights["Mouse"]["text"]))
pulse=dock_alert.Alert(folder)
pulse_bar=line()
pulse_label=ttk.Label(pulse_bar,foreground=accent)
pulse_label.pack(side="left",padx=5)
button(pulse_bar,"Test red pulse",lambda:preview_pulse())
button(pulse_bar,"Toggle alert",lambda:toggle_pulse())
def pulse_status():
    pulse_label.configure(text="Dock pulse at 20% • "+pulse.status())
pulse_status()
recovery=restore.Restore()
allow_restore=False
settings=([],1,None)
wheel=None
status=ttk.Label(main,text="Save stores settings on this PC. Apply writes to hardware." if not DEMO else "Simulation only. Your real mouse and dock are unchanged.",
                 wraplength=660,foreground=theme.MUTED,justify="left")
status.pack(anchor="w",pady=(8,3),padx=4)
def report(s):
    status.configure(text=s)
def save():
    key=name.get().strip()
    if not key: return report("Enter a profile name first.")
    if key in db["profiles"] and not messagebox.askyesno("Save profile","Replace "+key+"?"): return
    item=dict(wheel=wheel,performance=settings,plate=plate.get(),threshold=threshold.get(),keys=[[a.get(),b.get()] for a,b in rows],
              lights={t:list(p.solid(w["text"])) for t,w in lights.items()})
    fresh={"last":key,"profiles":{**db["profiles"],key:item}}
    try: fresh=profiles.commit(path,fresh)
    except (OSError,ValueError) as e: return report(str(e))
    db.update(fresh)
    name.configure(values=list(db["profiles"]))
    name.set(key)
    report("Saved locally • "+key)
def load():
    global settings,wheel
    item=db["profiles"].get(name.get())
    if not item: return report("Choose a saved name and press Load.")
    wheel=item.get("wheel")
    settings=tuple(item.get("performance",([],1,None)))
    plate.set(item["plate"])
    threshold.set(item["threshold"])
    for (a,b),(m,k) in zip(rows,item["keys"]):
        a.set(m)
        b.set(k)
    resize()
    for t,(m,c) in item["lights"].items():
        paint(lights[t],"#000000" if m=="Off" else c)
    report("Loaded locally • use Apply to change the hardware.")
def submit(job,done,fail):
    future=pool.submit(job)
    def check():
        if not future.done(): return root.after(100,check)
        if future.exception(): fail(str(future.exception()))
        else: done(future.result())
    check()
busy=False
def finish(s):
    global busy
    busy=False
    report(s)
def apply(target):
    global busy
    if busy: return
    if target=="keys" and games: return report("Stop game profiles before applying keys.")
    bindings=[(a.get(),b.get()) for a,b in rows[:int(plate.get())]]
    if target=="keys":
        count=sum(k!="Keep" for m,k in bindings)
        if not count: return report("Choose a key first.")
        action=f"Write {count} assignments to the {len(bindings)}-button plate"
    else:
        fx,color=p.solid(lights[target]["text"])
        action=f"Set {target} lighting to {color}"
    if target=="Dock": action+=" and remember this color for the 20% dock alert"
    if target=="keys" and allow_restore: action+=" and restore after reconnect this session"
    if not DEMO and not messagebox.askyesno("Verify hardware",action+"? Continue only with one Mouse Dock Pro paired to your Naga V2 Pro and Synapse closed."): return
    busy=True
    if target=="keys": recovery.disarm()
    report("Waiting for device…")
    def job():
        with p.connect(target=="Dock") as d:
            if target=="keys":
                n=p.apply_keys(d,bindings)
                identity=restore.serial(d) if allow_restore else None
                return n,identity
            p.lighting(d,target=="Dock",fx,color)
            return target+" acknowledged the effect. Check the LEDs."
    def done(result):
        if target=="Dock": return dock_applied(color,result)
        if target!="keys": return finish(result)
        n,identity=result
        recovery.arm(identity,bindings)
        state=" • reconnect armed" if recovery.target else (" • identity unavailable, restore skipped" if allow_restore else "")
        finish(f"{n} changes verified"+state)
    submit(job,done,lambda err:finish("Apply stopped. Check hardware. "+err))
def remember_pulse():
    pulse_status()
    try: pulse.save()
    except OSError: report("Dock settings could not be saved. Check the profile folder.")

def dock_applied(color,text):
    pulse.applied(color)
    finish(text)
    remember_pulse()
    sync_pulse()

def sync_pulse():
    global busy
    if busy or calibrating: return
    target=pulse.target(reading)
    if target is None: return
    busy=True
    def done(_):
        pulse.active=target
        pulse.recheck=False
        finish("Dock • red battery pulse" if target else "Dock • normal lighting restored")
        remember_pulse()
    submit(lambda:pulse.send(target),done,lambda err:finish("Dock alert failed • "+err))

def toggle_pulse():
    if busy or calibrating: return
    pulse.enabled=not pulse.enabled
    remember_pulse()
    sync_pulse()

def preview_pulse():
    global busy
    if busy or calibrating: return
    if pulse.color is None: return report("Apply dock lighting first to set the return color.")
    if pulse.active: return report("The dock alert is already active.")
    if not DEMO and not messagebox.askyesno("Test dock","Pulse the dock red for 10 seconds, then restore the last applied dock color?"): return
    busy=True
    def started(_):
        pulse.active=True
        remember_pulse()
        report("Testing red pulse for 10 seconds…")
        root.after(10000,complete)
    def complete():
        global busy
        busy=False
        if pulse.target(reading) is False:
            sync_pulse()
        elif reading is None or reading[1] not in ("Charging","On battery"):
            submit_restore()
        else:
            report("Battery at or below 20% • red pulse remains active.")
    submit(lambda:pulse.send(True),started,lambda err:finish("Pulse test failed • "+err))

def submit_restore(exiting=False):
    global busy
    busy=True
    def done(_):
        pulse.active=False
        pulse.recheck=False
        remember_pulse()
        finish("Dock lighting restored.")
        if exiting: close_window()
    def failed(err):
        finish("Dock restore failed • "+err)
        if exiting: close_window()
    submit(lambda:pulse.send(False),done,failed)

from time import monotonic
watch=p.DrainWatch()
log=history.History(folder)
try: watch.samples=log.baseline()
except (sqlite3.Error,OSError) as err: report("History unavailable • "+str(err))
last=None
pending=False
def show_power(result):
    global pending,last,reading
    reading=result
    pending=False
    pct,state=result
    power.configure(text=f"{pct}%   •   {state}")
    tray.update(("DEMO • " if DEMO else "")+f"{pct}% • {state}")
    event=p.alert(pct,state,int(threshold.get()),last)
    warning=watch.update(monotonic(),pct,state)
    if warning or (event and event!=last):
        root.bell()
        pop=tk.Toplevel(root)
        pop.configure(bg=bg)
        pop.title("NagaDesk Demo" if DEMO else "NagaDesk")
        pop.attributes("-topmost",True)
        ttk.Label(pop,text=f"Naga V2 Pro   •   {warning or event} ({pct}%)",padding=22).pack()
        pop.after(12000,pop.destroy)
    last=event
    try: log.record(pct,state,watch.completed)
    except (sqlite3.Error,OSError) as err: report("History unavailable • "+str(err))
    if not busy and not games: resume_bindings()
    sync_pulse()
    if two.token and not two.paused and not busy and not games and not calibrating and not root.grab_current() and plate.get()=="12" and state=="On battery":
        check_auto_two()

def offline(err):
    global pending
    pending=False
    global reading
    reading=None
    if pulse.active: pulse.recheck=True
    if games: games.reset()
    recovery.gap=True
    watch.start=None
    tray.update("Battery unavailable")
    power.configure(text="Battery unavailable")
    if not busy: report(err)
def poll():
    global pending
    if calibrating: return
    if not pending and not busy:
        pending=True
        submit(p.battery,show_power,offline)
def tick():
    poll()
    root.after(60000,tick)
if db.get("last"):
    name.set(db["last"])
    load()
def check_auto_two():
    global busy
    busy=True
    def done(note):
        global busy
        busy=False
        if note and "Nothing written" not in note: report(note)
    def failed(err):
        two.paused=True
        update_two()
        finish("Button 2 paused • "+err+" Toggle off and on to resume.")
    def check():
        try:
            return two.check()
        except p.ButtonTwoUnavailable as error:
            return "Button 2 waiting for next battery refresh • "+str(error)
    submit(check,done,failed)

def toggle_two():
    global busy
    if busy: return
    if two.token:
        try: two.disable()
        except OSError as err: return report("Cannot disable correction • "+str(err))
        update_two()
        return report("Automatic correction off. Current binding unchanged.")
    if games or calibrating or allow_restore or recovery.target or plate.get()!="12":
        return report("Select 12 buttons and turn off games, calibration and reconnect restore first.")
    if not DEMO and not messagebox.askyesno("Keep top-row 2",
            "Set live button 2 to top-row 2 now and correct plain Numpad 2 on battery refreshes, including after restart? "
            "Use one paired 12-button mouse and keep Synapse closed. This applies across onboard profiles on this receiver. "
            "Other assignments are protected. No onboard slots are written.",default="no"): return
    busy=True
    def job():
        with p.connect() as d: return two.enable(d)
    def done(note):
        update_two()
        finish(note)
    submit(job,done,lambda err:finish("Automatic correction unavailable • "+err))

def check_two():
    global busy
    if busy or games or calibrating or recovery.target or plate.get()!="12":
        return report("Select 12 buttons and finish other operations before checking.")
    win=panel("Check button 2")
    ttk.Label(win,text="Tap thumb button 2 once",foreground=accent,font=("Segoe UI",14,"bold")).pack(anchor="w")
    ttk.Label(win,text="Only this window listens. Keyboard presses also count. No changes are made.").pack(pady=6)
    output=ttk.Label(win,text="Waiting for input…",wraplength=510)
    output.pack(anchor="w",pady=8)
    dock=ttk.Label(win,text="Reading current dock assignment…")
    dock.pack(anchor="w")
    def job():
        with p.connect() as d: return p.check_button_two(d)
    def initial(value):
        global busy
        busy=False
        if win.winfo_exists():
            dock.configure(text="Dock before press • "+value)
    busy=True
    submit(job,initial,lambda err:initial("Unavailable"))
    locked=False
    def press(event):
        nonlocal locked
        global busy
        if event.keysym=="Escape":
            win.destroy()
            return "break"
        key=plate_editor.output_label(event.keysym,event.state,keycode=event.keycode,windows=win.tk.call("tk","windowingsystem")=="win32")
        if locked or key is None: return "break"
        locked=True
        output.configure(text=f"Windows: {key}")
        if busy: return "break"
        busy=True
        output.configure(text=f"Windows: {key} • reading the dock twice…")
        def done(value):
            finish("Button 2 check complete • no bindings changed.")
            if win.winfo_exists():
                output.configure(text=f"Windows: {key}    Dock after press: {value}")
        submit(job,done,lambda err:done("Unavailable"))
        return "break"
    win.bind("<KeyPress>",press)
    ttk.Button(win,text="Close",command=win.destroy).pack(pady=5)
    win.after_idle(win.focus_set)

def change_two(win,target):
    global busy
    if busy or calibrating or games or recovery.target or plate.get()!="12":
        return report("Select the 12-button plate and stop automatic operations before changing button 2.")
    if two.token and target=="Numpad 2":
        return messagebox.showinfo("Button 2","Turn off Keep top-row 2 first.",parent=win)
    if not DEMO and not messagebox.askyesno("Change button 2 only",
            f"Set live thumb button 2 to {target}? Use one paired Naga V2 Pro with its 12-button plate and Synapse closed. "
            "Only a verified plain Numpad 2 or top-row 2 can be changed. "
            "This does not update saved profiles. The change may reset on reconnect.",
            parent=win,default="no"): return
    win.destroy()
    busy=True
    report("Checking the live button 2 assignment…")
    def job():
        with p.connect() as d:
            return p.set_button_two(d,target)
    submit(job,finish,lambda err:finish("Button 2 • "+err))


def compare_bindings():
    global busy
    if busy or calibrating or games or recovery.target:
        return report("Finish other operations and stop automatic profiles or restore before comparing.")
    busy=True
    size=int(plate.get())
    report("Comparing live and assigned bindings • no button presses needed…")
    def done(result):
        try:
            profiles.atomic(folder/"binding-check.txt",result.encode("utf8"))
            finish("Saved binding-check.txt in Profile folder")
        except OSError:
            finish("Could not save the comparison. The results are shown here.")
        win=panel("Compare bindings")
        tk.Label(win,text=result,font=("Consolas",10),justify="left",bg=bg,fg=ink).pack()
        bar=ttk.Frame(win)
        bar.pack(pady=6)
        if size==12:
            label(bar,"Live button 2",10,accent)
            button(bar,"Use top-row 2",lambda:change_two(win,"Top-row 2"))
            button(bar,"Use Numpad 2",lambda:change_two(win,"Numpad 2"))
        button(bar,"Close",win.destroy)
    submit(lambda:p.compare_bindings(size),done,
           lambda err:finish("Binding comparison unavailable. Wake the mouse and check the dock."))


def check_dock():
    global busy
    if busy: return
    if games or recovery.target or calibrating:
        return report("Stop game profiles, armed reconnect restore and calibration before checking.")
    busy=True
    size=int(plate.get())
    report("Checking dock, power, DPI, polling, buttons and wheel…")
    def done(result):
        dest=folder/"dock-check.txt"
        try:
            dest.write_text(result,encoding="utf8")
            finish("Check complete • dock-check.txt in Profile folder")
        except OSError as e:
            finish("Could not save report • "+str(e))
        messagebox.showinfo("Dock check",result)
    submit(lambda:p.diagnostics(size),done,finish)

def capture():
    global busy
    if busy: return
    size=int(plate.get())
    original=[(a.get(),b.get()) for a,b in rows]
    if not messagebox.askyesno("Read bindings",f"Replace the {size} visible assignments in the editor? Saved profiles and the mouse stay unchanged."): return
    busy=True
    report("Reading button assignments…")
    def job():
        with p.connect() as d: return p.scan_plate(d,size)[0]
    def done(values):
        if int(plate.get())!=size or original!=[(a.get(),b.get()) for a,b in rows]:
            return finish("Editor changed during read. Try again.")
        for (a,b),(mod,key) in zip(rows,values):
            a.set(mod)
            b.set(key)
        skipped=sum(key=="Keep" for mod,key in values)
        finish(f"Read {size} buttons • {skipped} unrecognized left on Keep. Save under a new name to back up.")
    submit(job,done,finish)

def apply_all():
    global busy
    if busy: return
    if games: return report("Stop game profiles before Apply all.")
    keys=[(a.get(),b.get()) for a,b in rows[:int(plate.get())]]
    selected=settings
    chosen_wheel=wheel
    effects={t:p.solid(w["text"]) for t,w in lights.items()}
    if not DEMO and not messagebox.askyesno("Apply editor settings",
            f"Apply {len(keys)}-button layout, mouse and dock lights? Keep skips a key. "
            f"DPI {selected[0] or 'unchanged'}, active {selected[1]}, Hz {selected[2] or 'unchanged'}. "
            f"Wheel preset {chosen_wheel or 'unchanged'}. "
            f"Reconnect binding restore {'enabled' if allow_restore else 'off'}. "
            "Use only with one dock paired to a Naga V2 Pro and Synapse closed. "
            "Lighting may partially change on failure. Other changes have best-effort rollback."): return
    def job():
        return apply_profile.run(keys,selected,chosen_wheel,effects,allow_restore)
    def done(result):
        n,identity=result
        recovery.arm(identity,keys)
        note=" • restore armed" if recovery.target else (" • restore unavailable" if allow_restore else "")
        dock_applied(effects["Dock"][1],f"{n} binding changes verified • check both lights"+note)
    recovery.disarm()
    busy=True
    report("Applying editor settings…")
    submit(job,done,finish)

def show():
    root.deiconify()
    root.lift()
def hide():
    if busy: return report("Wait for the current operation to finish.")
    if tray.ready: root.withdraw()
    else: root.iconify()
def quit_app():
    if calibrating:
        show()
        report("Close wheel calibration first.")
        return False
    if busy:
        show()
        report("Wait for the current operation to finish, then exit.")
        return False
    if games:
        stop_games(True)
        return False
    if pulse.active:
        submit_restore(exiting=True)
        return False
    close_window()
    return True

def close_window():
    tray.stop()
    root.destroy()
def toggle_start():
    if DEMO: return report("Sign-in changes are disabled in demo mode.")
    try:
        enabled=desktop.startup()
        action="Disable" if enabled else "Enable"
        if not messagebox.askyesno("Sign-in",action+" NagaDesk in your Windows sign-in apps?"): return
        enabled=desktop.startup(not enabled)
        startup_button.configure(text="Disable sign-in start" if enabled else "Start at sign-in")
        report("Sign-in start enabled • keep this folder in place." if enabled else "Sign-in start disabled.")
    except OSError as e: report(str(e))
if os.name=="nt" and __name__=="__main__" and not DEMO:
    try:
        if desktop.startup(): startup_button.configure(text="Disable sign-in start")
    except OSError as e: report(str(e))
def toggle_restore():
    global allow_restore
    if busy: return
    if two.token: return report("Turn off Keep top-row 2 before enabling full reconnect restore.")
    if games: return report("Game profiles already handle reconnects.")
    if not allow_restore and not messagebox.askyesno("Reconnect restore",
        "After your next manual Apply bindings or Apply all, restore those keys when battery readings resume after an interruption? A temporary read error can also trigger this. Use only with one dock and the same mouse. Ends on exit."): return
    recovery.disarm()
    allow_restore=not allow_restore
    restore_button.configure(text="Reconnect restore • enabled" if allow_restore else "Reconnect restore • off")
    report("Apply bindings to arm recovery for this session." if allow_restore else "Automatic restore disabled.")

def resume_bindings():
    global busy
    snapshot=recovery.reconnect()
    if not snapshot: return
    busy=True
    report("Checking identity and bindings after reconnect…")
    def failed(err):
        recovery.disarm()
        finish("Restore disarmed • "+err)
    submit(lambda:restore.Restore.apply(snapshot),lambda n:finish(f"Reconnect • {n} bindings restored and verified"),failed)

def panel(title):
    win=tk.Toplevel(root)
    win.title(title)
    win.configure(bg=bg,padx=20,pady=16)
    win.transient(root)
    win.grab_set()
    return win

def backup_window():
    if busy: return
    from tkinter.filedialog import askopenfilename, asksaveasfilename
    win=panel("Profile backups")
    ttk.Label(win,text=f"{len(db['profiles'])} saved profiles   /   Local settings only",foreground=accent).pack(anchor="w")
    ttk.Label(win,text="Includes bindings, solid colors, alert threshold, DPI, polling and wheel selection.\nExcludes app paths, history, device identity and calibration readings.").pack(anchor="w",pady=8)
    def export():
        out=asksaveasfilename(parent=win,initialfile="NagaDesk-profiles.json",defaultextension=".json",filetypes=[("Profiles","*.json")])
        if not out: return
        try:
            dest=Path(out)
            if dest.resolve().parent==folder.resolve() and dest.name.lower() in {"profiles.json","profiles.previous.json","games.json","wheel-progress.json","battery.sqlite"}:
                raise ValueError("Choose a separate backup file.")
            profiles.atomic(dest,profiles.encoded(db))
        except (OSError,ValueError) as err: return messagebox.showerror("Export failed",str(err),parent=win)
        win.destroy()
        report("Exported saved profiles • "+out)
    def import_file(previous):
        global db
        if games or recovery.target: return messagebox.showinfo("Profiles","Stop game profiles and reconnect recovery before importing.",parent=win)
        src=folder/"profiles.previous.json" if previous else askopenfilename(parent=win,filetypes=[("Profiles","*.json")])
        if not src: return
        try:
            incoming=profiles.read(Path(src))
            if not incoming["profiles"]: raise ValueError("This file has no saved profiles.")
            question=("Restore the previous set and replace current profiles?" if previous else
                      "Import these profiles? Duplicate names get a numbered suffix.")
            if not messagebox.askyesno("Profile backup",question+f"\n{len(incoming['profiles'])} profiles. Unsaved editor changes will be discarded. No hardware writes.",parent=win): return
            result=incoming if previous else profiles.merge(db,incoming)
            db=profiles.commit(path,result)
        except (OSError,ValueError) as err: return messagebox.showerror("Import failed",str(err),parent=win)
        win.destroy()
        name.configure(values=list(db["profiles"]))
        name.set(db["last"])
        load()
        report(f"{len(db['profiles'])} profiles available • hardware unchanged.")
    ttk.Button(win,text="Export saved profiles",command=export).pack(fill="x",pady=3)
    ttk.Button(win,text="Import and keep current profiles",command=lambda:import_file(False)).pack(fill="x",pady=3)
    ttk.Button(win,text="Restore previous save",command=lambda:import_file(True)).pack(fill="x",pady=3)


def history_window():
    try: summary=log.summary()
    except (OSError,sqlite3.Error) as err: return report(str(err))
    win=panel("Battery history")
    ttk.Label(win,text=summary,foreground=accent,justify="left").pack(anchor="w",pady=8)
    ttk.Label(win,text="Observed charge range and drain. Cell wear is unknown.").pack(pady=6)
    def export():
        from tkinter.filedialog import asksaveasfilename
        path=asksaveasfilename(parent=win,initialfile="battery.csv",defaultextension=".csv")
        if not path: return
        try: log.export(path)
        except (OSError,sqlite3.Error) as err: return messagebox.showerror("Export",str(err),parent=win)
        win.destroy()
        report("Saved battery history • "+path)
    ttk.Button(win,text="Export CSV",command=export).pack(pady=6)

def test_buttons(wired=False):
    global busy
    if busy or games or recovery.target or calibrating:
        return report("Finish other operations and stop automatic profiles or restore before testing.")
    count=int(plate.get())
    win=panel("Wired USB • Thumb button test" if wired else "Thumb button test")
    again=False
    def scan():
        nonlocal again
        global busy
        if busy:
            again=True
            return
        busy=True
        reader=plate_editor.wired_status if wired else p.plate_status
        submit(lambda:reader(count,targets),done,lambda error:done({"info":error}))
    update=plate_editor.tester(win,count,DEMO,scan,wired=wired)
    def done(results):
        nonlocal again
        finish("Button test • saved profiles and bindings unchanged.")
        if win.winfo_exists():
            if again:
                again=False
                scan()
            else: update(results)
    targets={i:plate_editor.expected(i) for i in range(1,count+1)}
    scan()


def button_map():
    if busy: return
    count=int(plate.get())
    pairs=[(m.get(),k.get()) for m,k in rows[:count]]
    def accept(values):
        for (m,k),(modifier,key) in zip(rows,values):
            m.set(modifier)
            k.set(key)
        report("Button map copied to the editor. Save profile or Apply bindings when ready.")
    plate_editor.render(panel("Thumb button map"),pairs,accept)

calibrating=False

def calibration_window():
    return dialogs.calibration_window(ui)


def wheel_window():
    return dialogs.wheel_window(ui)

def performance_window():
    return dialogs.performance_window(ui)

games=None
reading=None
rules_path=folder/"games.json"
def auto_status():
    game_button.configure(text="Stop game profiles" if games else "Game profiles")
    active.configure(text="Bindings • "+(games.active or "waiting") if games else "Manual profiles")

def stop_games(exit_after=False):
    global games,busy
    if busy or not games: return
    current=games
    games=None
    auto_status()
    busy=True
    def done(_):
        finish("Desktop bindings restored. Game profiles off.")
        if exit_after: quit_app()
    def failed(err):
        show()
        finish("Game profiles off. Check desktop bindings • "+err)
        messagebox.showwarning("Desktop restore unavailable",err+"\nManually apply your desktop profile when connected.")
    submit(lambda:current.switch(current.home,False),done,failed)

def game_window():
    return dialogs.game_window(ui)

def watch_game():
    global busy
    root.after(1100 if games else 4000,watch_game)
    if not games or busy or pending or reading is None or root.grab_current(): return
    try: target=games.observe(automatic.foreground())
    except OSError: target=games.observe("")
    if not target: return
    current=games
    busy=True
    def done(changed):
        global busy
        busy=False
        if changed:
            current.active=target
            auto_status()
            report("Verified thumb buttons • "+target)
    def fail(err):
        global games
        games=None
        auto_status()
        finish("Game switching stopped. Check bindings • "+err)
        show()
    submit(lambda:current.switch(target),done,fail)

if CHECK:
    import hid,pystray
    from PIL import Image
    root.withdraw()
    root.update_idletasks()
    if p.battery()!=(72,"On battery") or "SIMULATION" not in p.diagnostics(12) or p.demo.writes:
        raise RuntimeError("Packaged self-check failed.")
    pool.shutdown()
    root.destroy()
    checkdir.cleanup()
    sys.exit(0)

tray=desktop.Tray(root,show,quit_app,poll,report,disabled=DEMO)
def callback_error(kind,err,tb):
    import traceback
    try:
        (folder/"last-error.txt").write_text("".join(traceback.format_exception(kind,err,tb)),encoding="utf8")
    except OSError: pass
    show()
    report("Unexpected error • check last-error.txt in Profile folder before continuing.")
root.report_callback_exception=callback_error
root.protocol("WM_DELETE_WINDOW",lambda:hide() if tray.ready else quit_app())
tick()
watch_game()
root.mainloop()
