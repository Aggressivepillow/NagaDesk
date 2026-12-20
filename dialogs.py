"""Dialog windows opened from the main NagaDesk window.

Each builder takes ``ui``, an AppState view of app.py's shared state. Reading ``ui.busy`` or assigning ``ui.settings = ...`` reads and
writes the same variable that app.py's own functions use, so behavior is the
same as when these functions lived in app.py.
"""
import json
import os
import tkinter as tk
from tkinter import ttk, messagebox

import automatic
import calibration
import mouse_options
import performance
import protocol as p
import theme


class AppState:
    """Attribute access to app.py's module variables.

    app.py keeps its state (busy, settings, wheel, games...) in module
    globals. ``ui.busy = True`` here writes that same global, exactly like
    ``global busy; busy = True`` inside app.py.
    """
    __slots__ = ("_names",)

    def __init__(self, names):
        object.__setattr__(self, "_names", names)

    def __getattr__(self, name):
        try:
            return self._names[name]
        except KeyError:
            raise AttributeError(name) from None

    def __setattr__(self, name, value):
        self._names[name] = value


def calibration_window(ui):
    if ui.DEMO: return ui.report("Calibration requires real hardware. Demo readings cannot be used.")
    if ui.busy or ui.pending: return ui.report("Wait for the current mouse read to finish and try again.")
    if ui.games or ui.allow_restore or ui.recovery.target:
        return messagebox.showinfo("Wheel calibration","Stop game profiles and turn off reconnect restore before calibration.")
    try:
        session=calibration.Session(ui.folder)
    except (OSError,ValueError,KeyError,TypeError) as e:
        return messagebox.showerror("Cannot open calibration",f"Move wheel-progress.json out of the Profile folder and reopen. {e}")
    win=ui.panel("Guided HyperScroll calibration")
    ui.calibrating=True
    title=ttk.Label(win,font=("Segoe UI",14),foreground=ui.accent)
    title.pack(anchor="w")
    ttk.Label(win,text="Read only   •   Battery polling paused   •   Keep this window open",foreground=ui.accent).pack(anchor="w",pady=5)
    steps_bar=ttk.Frame(win)
    steps_bar.pack(anchor="w",pady=8)
    steps=[]
    for label_text,t,s in calibration.STEPS:
        item=ttk.Label(steps_bar,text=label_text.title()+"\n"+(f"{t} / {s}" if t else "—"),padding=5,anchor="center",justify="center")
        item.pack(side="left",padx=2)
        steps.append(item)
    details=ttk.Label(win,wraplength=520,justify="left")
    details.pack(anchor="w",pady=8)
    result=ttk.Label(win,wraplength=520,foreground=ui.accent)
    result.pack(anchor="w",pady=6)
    preview=tk.Label(win,text="",font=("Consolas",10),bg=ui.bg,fg=ui.ink,justify="left")
    actions=ttk.Frame(win)
    actions.pack(anchor="w",pady=8)
    def refresh():
        preview.pack_forget()
        n=len(session.samples)
        title.configure(text=f"Wheel calibration   /   {n} of 7 captured")
        for i,item in enumerate(steps):
            item.configure(background=ui.accent if i==n else theme.TINT if i<n else ui.bg,
                           foreground=ui.bg if i==n else ui.ink)
        details.configure(text=calibration.instruction(n))
        result.configure(text=calibration.summary(session.samples))
        capture_button.configure(state="normal" if n<7 and session.source!="USB" else "disabled")
        cable_button.configure(state="normal" if n<7 and session.source!="Dock" else "disabled")
        undo.configure(state="normal" if n else "disabled")
        export.configure(state="normal" if n else "disabled")
    def take(source="Dock"):
        if ui.busy or len(session.samples)>=7: return
        ui.busy=True
        preview.pack_forget()
        result.configure(text=source+" • Checking device identity and reading wheel data…")
        def failed(err):
            ui.busy=False
            result.configure(text=source+" • No sample saved • "+str(err))
        def done(value):
            ui.busy=False
            try:
                if isinstance(value,calibration.Partial):
                    path=value.save(ui.folder)
                    result.configure(text=f"Two matching reads • diagnostic only. Saved {path.name} in Profile folder. "
                                          "Leave settings unchanged.")
                    preview.configure(text=value.preview(),wraplength=520 if value.probe else 0)
                    preview.pack(before=sources,anchor="w",pady=3)
                    return
                session.add(value,source)
                refresh()
            except (ValueError,OSError) as err: failed(err)
        ui.submit(lambda:calibration.capture(session.identity,source,diagnostic=True,guided=True),done,failed)
    def rewind(reset=False):
        if ui.busy or not session.samples: return
        if not messagebox.askyesno("Calibration","Remove all local samples? Export first to keep a copy." if reset else "Remove the last sample and repeat that step?",parent=win): return
        try:
            if reset: session.reset()
            else: session.undo()
            refresh()
        except OSError as e: result.configure(text=str(e))
    def save_report():
        if ui.busy: return
        from tkinter.filedialog import asksaveasfilename
        filename=asksaveasfilename(parent=win,initialfile="NagaDesk-wheel-report.json",defaultextension=".json",filetypes=[("Wheel report","*.json")])
        if filename:
            try:
                session.export(filename)
                result.configure(text="Report saved locally. It contains Custom wheel bytes and requested values. Nothing was uploaded.")
            except (ValueError,OSError) as err: result.configure(text=str(err))
    def close():
        if ui.busy: return
        if 1<=len(session.samples)<7 and not messagebox.askyesno("Pause calibration","Progress is saved. Restore any changed settings in Synapse and exit it before resuming normal polling. Close calibration?",parent=win): return
        ui.calibrating=False
        win.destroy()
        ui.report("Calibration closed • polling resumes at the next interval.")
    sources=ttk.Frame(win)
    sources.pack(before=actions,anchor="w")
    capture_button=ui.button(sources,"Capture via dock",take)
    cable_button=ui.button(sources,"Capture via USB",lambda:take("USB"))
    ui.button(sources,"Profile folder",lambda:os.startfile(ui.folder))
    ttk.Label(win,text="USB requires a data cable directly to the mouse. Use one connection for all steps.",
              foreground=theme.MUTED,wraplength=520).pack(before=actions,anchor="w",pady=4)
    undo=ui.button(actions,"Undo",rewind)
    export=ui.button(actions,"Export report",save_report)
    ui.button(actions,"Reset",lambda:rewind(True))
    ui.button(actions,"Close",close)
    win.protocol("WM_DELETE_WINDOW",close)
    refresh()


def wheel_window(ui):
    if ui.busy: return
    win=ui.panel("HyperScroll and onboard profiles")
    ttk.Label(win,text="HyperScroll   /   Enabled wheel presets",foreground=ui.accent,font=("Segoe UI",13)).pack(anchor="w")
    ttk.Label(win,text="Numbers follow the enabled order on the mouse. Keep skips wheel changes.").pack(anchor="w")
    bar=ttk.Frame(win)
    bar.pack(anchor="w",pady=8)
    preset=ui.select(bar,["Keep"],9)
    preset.set(str(ui.wheel or "Keep"))
    wheel_info=ttk.Label(win,text="Read device before selecting a different preset.",wraplength=465)
    wheel_info.pack(anchor="w")
    ttk.Label(win,text="Onboard profiles   /   Read only",foreground=ui.accent,font=("Segoe UI",13)).pack(anchor="w",pady=(14,4))
    slot_bar=ttk.Frame(win)
    slot_bar.pack(anchor="w")
    slot=ui.select(slot_bar,["—"],9)
    slot_info=ttk.Label(win,text="Read device to list assigned slots.",wraplength=465)
    slot_info.pack(anchor="w",pady=6)
    feedback=ttk.Label(win,text="Import copies recognized keys into the editor only.",foreground=ui.accent,wraplength=460)
    feedback.pack(anchor="w",pady=5)
    def complete(msg):
        ui.busy=False
        if win.winfo_exists(): feedback.configure(text=msg)
        else: ui.report(msg)
    def read():
        if ui.busy: return
        def job():
            with p.connect() as d:
                try:
                    current,count=mouse_options.stages(d)
                    desc=f"Active wheel preset {current} of {count}"
                    labels=mouse_options.names(d,current,count)
                    if labels:
                        desc+=" • "+labels[current-1]+"\n"+"   ".join(f"{i} {v}" for i,v in enumerate(labels,1))
                except (ValueError,IOError) as err:
                    count=0
                    desc="Wheel unavailable • "+str(err)
                try: slots,summary=mouse_options.inspect(d)
                except (ValueError,IOError) as err:
                    slots,summary=(),"Onboard list unavailable • "+str(err)
                return count,desc,slots,summary
        def done(result):
            count,desc,slots,summary=result
            if win.winfo_exists():
                wheel_info.configure(text=desc)
                slot_info.configure(text=summary)
                preset.configure(values=["Keep",*range(1,count+1)])
                if preset.get()!="Keep" and int(preset.get())>count: preset.set("Keep")
                slot.configure(values=slots or ["—"])
                slot.current(0)
            complete("Read complete. No device settings changed.")
        ui.busy=True
        feedback.configure(text="Reading mouse…")
        ui.submit(job,done,complete)
    def stage(write):
        if ui.busy: return
        value=None if preset.get()=="Keep" else int(preset.get())
        if not write:
            ui.wheel=value
            win.destroy()
            return ui.report("Wheel selection staged • Save profile to keep it.")
        if value is None: return complete("Select a numbered wheel preset first.")
        if not ui.DEMO and not messagebox.askyesno("Wheel preset",f"Select temporary preset {value}? Close Synapse first.",parent=win): return
        def job():
            with p.connect() as d: return mouse_options.change(d,value)
        def done(changed):
            ui.wheel=value
            if win.winfo_exists(): wheel_info.configure(text=f"Verified wheel preset {value}")
            complete(("Changed" if changed else "Already selected")+" • Save profile to keep.")
        ui.busy=True
        ui.submit(job,done,complete)
    def capture_slot():
        if ui.busy: return
        if not slot.get().isdigit(): return complete("Read the device and choose an assigned slot first.")
        selected=int(slot.get())
        size=int(ui.plate.get())
        if not messagebox.askyesno("Import thumb buttons",f"Replace the {size} visible assignments in the editor with slot {selected}? Unrecognized assignments become Keep.",parent=win): return
        def job():
            with p.connect() as d: return mouse_options.load_slot(d,selected,size)
        def done(keys):
            if not win.winfo_exists(): return complete("Import cancelled.")
            for (a,b),(mod,key) in zip(ui.rows,keys):
                a.set(mod)
                b.set(key)
            complete(f"Imported {sum(k!='Keep' for _,k in keys)} supported keys. Save under a new profile name.")
        ui.busy=True
        ui.submit(job,done,complete)
    ui.button(bar,"Use in editor",lambda:stage(False))
    ui.button(bar,"Apply wheel now",lambda:stage(True))
    ui.button(slot_bar,"Import thumb keys",capture_slot)
    ttk.Button(win,text="Read device",command=read).pack(anchor="w",pady=6)


def performance_window(ui):
    if ui.busy: return
    win=ui.panel("DPI & polling")
    values,active,hz=ui.settings
    ttk.Label(win,text="DPI stages   /   1–5 values separated by commas").pack(anchor="w")
    entry=tk.Entry(win,width=46)
    entry.insert(0,", ".join(map(str,values)))
    entry.pack(fill="x",pady=5)
    ttk.Label(win,text="Example  400, 800, 1600   •   Blank leaves DPI unchanged").pack(anchor="w")
    bar=ttk.Frame(win)
    bar.pack(pady=10)
    ui.label(bar,"Active stage")
    pos=ui.select(bar,range(1,6),4)
    pos.set(str(active))
    ui.label(bar,"Polling Hz (max 1000)")
    rate=ui.select(bar,["Keep",*performance.RATES],7)
    rate.set(str(hz or "Keep"))
    info=ttk.Label(win,text="Use in editor, then Save profile to keep these values.",wraplength=415,foreground=ui.accent)
    info.pack(pady=8)
    def update(text):
        ui.busy=False
        if win.winfo_exists(): info.configure(text=text)
        else: ui.report(text)
    def action(kind):
        if ui.busy: return
        if kind!="read":
            try:
                vals=[int(v) for v in entry.get().split(",")] if entry.get().strip() else []
                index=int(pos.get())
                if vals: performance.stages(vals,index)
                choice=(vals,index,None if rate.get()=="Keep" else int(rate.get()))
            except ValueError as err: return update(str(err))
            if kind=="edit":
                ui.settings=choice
                win.destroy()
                return ui.report("Performance staged • Save profile to keep, or Apply all to write.")
            if not vals and not choice[2]: return update("No changes selected.")
            if not ui.DEMO and not messagebox.askyesno("Write performance settings",
                "Apply displayed settings to your Naga V2 Pro? DPI stages can persist. Close Synapse first. This does not save your profile.",parent=win): return
        def job():
            with p.connect() as d:
                if kind=="read": return performance.inspect(d)
                return f"{performance.apply(d,*choice)} settings changed and verified. Save profile to keep."
        ui.busy=True
        info.configure(text="Waiting for mouse…")
        def verified(text):
            if kind=="apply": ui.settings=choice
            update(text)
        ui.submit(job,verified,update)
    def maximum():
        if ui.busy: return
        if not ui.DEMO and not messagebox.askyesno("Maximum polling","Set only the polling rate to 1000 Hz? This leaves DPI unchanged. Close Synapse first.",parent=win): return
        def job():
            with p.connect() as d: return performance.maximum_only(d)
        def done(text):
            ui.settings=(ui.settings[0],ui.settings[1],1000)
            if win.winfo_exists(): rate.set("1000")
            update(text+" Save profile to keep the selection.")
        ui.busy=True
        info.configure(text="Checking polling rate…")
        ui.submit(job,done,update)
    ttk.Button(win,text="Set 1000 Hz only • leave DPI unchanged",command=maximum).pack()
    actions=ttk.Frame(win)
    actions.pack(pady=8)
    ui.button(actions,"Read device",lambda:action("read"))
    ui.button(actions,"Use in editor",lambda:action("edit"))
    ui.button(actions,"Apply now",lambda:action("apply"))


def game_window(ui):
    if ui.busy: return
    if ui.DEMO: return ui.report("Live application tracking is disabled in demo mode.")
    if ui.games: return ui.stop_games()
    names=list(ui.db["profiles"])
    if not names:
        return messagebox.showinfo("Game profiles","Save a desktop profile with every button assigned and a game profile first.")
    from tkinter.filedialog import askopenfilename
    try:
        config=json.loads(ui.rules_path.read_text("utf8"))
        if not isinstance(config,dict) or not isinstance(config.get("rules"),list): config={}
    except (OSError,ValueError): config={}
    win=ui.panel("Game profiles • bindings only")
    ttk.Label(win,text="Desktop profile • every button must be assigned",foreground=ui.accent).pack(anchor="w")
    home=ttk.Combobox(win,values=names,state="readonly",width=32)
    home.set(config.get("home") if config.get("home") in names else names[0])
    home.pack(anchor="w",pady=6)
    ttk.Label(win,text="Match the game executable, including its folder. Keep inherits the desktop key.").pack(anchor="w")
    inputs=[]
    def browse(field):
        path=askopenfilename(parent=win,title="Select game executable",filetypes=[("Windows program","*.exe")])
        if path:
            field.delete(0,"end")
            field.insert(0,path)
            field.xview_moveto(1)
    for i,title in enumerate(("WoW","Star Citizen","Other","Other")):
        bar=ttk.Frame(win)
        bar.pack(fill="x",pady=4)
        ui.button(bar,title,lambda i=i:browse(inputs[i][0]))
        field=tk.Entry(bar,width=38)
        field.pack(side="left",padx=3)
        profile=ui.select(bar,["",*names],16)
        inputs.append((field,profile))
        entries=config.get("rules",[])
        if i<len(entries) and isinstance(entries[i],list) and len(entries[i])==2:
            path,key=entries[i]
            field.insert(0,path)
            if key in names: profile.set(key)
        def clear(f=field,c=profile):
            f.delete(0,"end")
            c.set("")
        ui.button(bar,"Clear",clear)
    hint=ttk.Label(win,text="Rules stay on this PC. Switching ends on exit. Close Synapse first.",wraplength=550)
    hint.pack(pady=6)
    def start():
        if ui.busy: return
        if ui.reading is None: return hint.configure(text="Refresh battery before enabling.")
        rules=[[field.get().strip(),box.get()] for field,box in inputs]
        try:
            session=automatic.Games(ui.db["profiles"],home.get(),rules)
        except (ValueError,KeyError,TypeError) as e:
            return hint.configure(text=str(e))
        if not messagebox.askyesno("Enable game bindings",
            "Apply the desktop buttons now and switch thumb keys with the foreground app? This replaces manual reconnect recovery for this session. Use one paired Naga and dock.",parent=win): return
        try:
            tmp=ui.rules_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(dict(home=home.get(),rules=rules)),encoding="utf8")
            tmp.replace(ui.rules_path)
        except OSError as err: return hint.configure(text=str(err))
        win.destroy()
        ui.busy=True
        ui.allow_restore=False
        ui.recovery.disarm()
        ui.restore_button.configure(text="Reconnect restore • off")
        def done(_):
            ui.games=session
            ui.auto_status()
            ui.finish("Game bindings enabled. Stop and enable again after editing saved profiles.")
        ui.submit(session.arm,done,ui.finish)
    ttk.Button(win,text="Save rules and enable",command=start).pack()

