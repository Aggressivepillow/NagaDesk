"""Opt-in foreground bindings. No key hooks or input capture."""
import ntpath
import ctypes
from ctypes import wintypes as wt
import protocol as p
from restore import serial

def foreground():
    user=ctypes.WinDLL("user32",use_last_error=True)
    kernel=ctypes.WinDLL("kernel32",use_last_error=True)
    user.GetForegroundWindow.restype=wt.HWND
    user.GetWindowThreadProcessId.argtypes=[wt.HWND,ctypes.POINTER(wt.DWORD)]
    kernel.OpenProcess.argtypes=[wt.DWORD,wt.BOOL,wt.DWORD]
    kernel.OpenProcess.restype=wt.HANDLE
    kernel.QueryFullProcessImageNameW.argtypes=[wt.HANDLE,wt.DWORD,wt.LPWSTR,ctypes.POINTER(wt.DWORD)]
    kernel.CloseHandle.argtypes=[wt.HANDLE]
    hwnd=user.GetForegroundWindow()
    pid=wt.DWORD()
    if not hwnd or not user.GetWindowThreadProcessId(hwnd,ctypes.byref(pid)): return ""
    handle=kernel.OpenProcess(0x1000,False,pid.value)
    if not handle: return ""
    try:
        length=wt.DWORD(32768)
        buf=ctypes.create_unicode_buffer(length.value)
        if kernel.QueryFullProcessImageNameW(handle,0,buf,ctypes.byref(length)):
            return buf.value
        return ""
    finally:
        kernel.CloseHandle(handle)

def normalize(path):
    return ntpath.normcase(ntpath.normpath(path.strip()))

def bindings(item,size,base=None):
    if int(item["plate"])!=size or size not in (6,12) or len(item["keys"])<size:
        raise ValueError("All selected profiles must use the same 6 or 12 button plate.")
    result=[]
    for i,(mod,key) in enumerate(item["keys"][:size]):
        if key=="Keep":
            if base is None:
                raise ValueError("Assign every desktop button first. Fill stock digits is a starting point.")
            result.append(base[i])
        elif mod in p.MOD and key in p.KEYS:
            result.append((mod,key))
        else:
            raise ValueError("Unsupported assignment in saved profile.")
    return tuple(result)

class Games:
    def __init__(self,profiles,desktop,rules):
        size=int(profiles[desktop]["plate"])
        self.home=desktop
        self.maps={desktop:bindings(profiles[desktop],size)}
        self.rules={}
        for path,name in rules:
            if not path and not name: continue
            key=normalize(path)
            if not ntpath.isabs(key) or not key.endswith(".exe") or name not in profiles:
                raise ValueError("Choose an executable and saved profile for each used row.")
            if key in self.rules: raise ValueError("Duplicate executable.")
            self.rules[key]=name
            self.maps[name]=bindings(profiles[name],size,self.maps[desktop])
        if not self.rules: raise ValueError("Choose at least one game.")
        self.identity=None
        self.reset()

    def reset(self):
        self.active=self.candidate=None

    def target(self,path):
        return self.rules.get(normalize(path),self.home)

    def observe(self,path):
        target=self.target(path)
        stable=self.candidate==target
        self.candidate=target
        if stable and target!=self.active: return target

    def arm(self):
        with p.connect() as d:
            self.identity=serial(d)
            if not self.identity: raise IOError("Mouse identity unavailable, no changes made.")
            p.apply_keys(d,self.maps[self.home])
        self.active=self.home

    def switch(self,target,check_focus=True):
        with p.connect() as d:
            if not self.identity or serial(d)!=self.identity:
                raise IOError("Mouse identity unavailable or changed. Recheck the dock.")
            if check_focus and self.target(foreground())!=target: return False
            guard=(lambda:self.target(foreground())==target) if check_focus else None
            try:
                p.apply_keys(d,self.maps[target],guard=guard)
            except InterruptedError:
                return False
            return True

