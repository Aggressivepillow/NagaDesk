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
