"""Shared charcoal and lilac palette for the NagaDesk windows."""
from tkinter import ttk
BG="#1c1d21"
PANEL="#26272c"
FIELD="#303137"
EDGE="#555660"
TEXT="#f3f2f7"
MUTED="#c1c0cc"
LILAC="#d4b8ff"
DARK="#271b34"
TINT="#463858"
HOVER="#514460"

def luminance(color):
    def linear(n):
        x=n/255
        return x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4
    return sum(linear(v)*w for v,w in zip(bytes.fromhex(color[1:]),(.2126,.7152,.0722)))

def swatch_ink(color):
    return "#000000" if luminance(color)>.179 else "#ffffff"

def setup(root):
    root.configure(bg=BG)
    for option,value in {
        "*Font":"{Segoe UI} 10","*Toplevel.background":BG,
        "*Listbox.background":FIELD,"*Listbox.foreground":TEXT,
        "*Listbox.selectBackground":LILAC,"*Listbox.selectForeground":DARK,
        "*Listbox.highlightColor":LILAC,"*Listbox.highlightBackground":EDGE,
        "*Entry.background":FIELD,"*Entry.foreground":TEXT,"*Entry.insertBackground":LILAC,
        "*Entry.selectBackground":LILAC,"*Entry.selectForeground":DARK,
        "*Entry.highlightColor":LILAC,"*Entry.highlightBackground":EDGE,
        "*Entry.highlightThickness":1,"*Entry.relief":"flat","*Entry.borderWidth":5,
        "*Button.highlightColor":LILAC,"*Button.highlightBackground":BG
    }.items(): root.option_add(option,value)
    s=ttk.Style()
    s.theme_use("clam")
    s.configure(".",background=BG,foreground=TEXT,font=("Segoe UI",10),
                bordercolor=EDGE,lightcolor=BG,darkcolor=BG,focuscolor=LILAC,
                selectbackground=LILAC,selectforeground=DARK)
    s.configure("Panel.TFrame",background=PANEL)
    s.configure("Panel.TLabel",background=PANEL,foreground=TEXT)
    s.configure("TButton",background=FIELD,padding=(10,6),borderwidth=1,
                bordercolor=FIELD,lightcolor=FIELD,darkcolor=FIELD,focuscolor=LILAC)
    for style,base,hover,press,fg in [
            ("TButton",FIELD,HOVER,TINT,TEXT),
            ("Primary.TButton",LILAC,"#e4d1ff","#c6a4f6",DARK),
            ("Side.TButton",PANEL,HOVER,TINT,TEXT)]:
        s.configure(style,background=base,foreground=fg,lightcolor=base,darkcolor=base,bordercolor=base)
        colors=[("disabled",PANEL),("pressed",press),("active",hover),("!disabled",base)]
        s.map(style,background=colors,lightcolor=colors,darkcolor=colors,
              bordercolor=[("focus",LILAC),*colors],
              foreground=[("disabled","#95969e"),("!disabled",fg)])
    s.configure("Primary.TButton",font=("Segoe UI",10,"bold"),focuscolor=DARK)
    s.configure("Side.TButton",anchor="w",padding=(10,5))
    s.configure("TCombobox",fieldbackground=FIELD,background=FIELD,foreground=TEXT,
                arrowcolor=LILAC,arrowsize=13,padding=(5,4),insertcolor=LILAC,
                lightcolor=FIELD,darkcolor=FIELD,bordercolor=EDGE)
    s.map("TCombobox",fieldbackground=[("disabled",PANEL),("readonly",FIELD),("!disabled",FIELD)],
          background=[("disabled",PANEL),("active",HOVER),("!disabled",FIELD)],
          foreground=[("disabled","#9899a3"),("!disabled",TEXT)],
          selectbackground=[("focus",TINT),("!focus",FIELD)],
          selectforeground=[("disabled","#9899a3"),("!disabled",TEXT)],
          arrowcolor=[("disabled","#9899a3"),("!disabled",LILAC)],
          bordercolor=[("focus",LILAC),("active",LILAC),("disabled",PANEL),("!disabled",EDGE)],
          lightcolor=[("!disabled",FIELD)],darkcolor=[("!disabled",FIELD)])
    s.configure("Vertical.TScrollbar",background=EDGE,troughcolor=PANEL,arrowcolor=LILAC)
    s.map("Vertical.TScrollbar",background=[("active",HOVER)])
    return s
