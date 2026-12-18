"""Render only the synthetic NagaDesk test window on the Windows runner."""
import ctypes as c
from ctypes import wintypes as w
import struct

def render(root):
    from PIL import Image
    root.update()
    user=c.WinDLL("user32")
    gdi=c.WinDLL("gdi32")
    def bind(lib,name,result,*args):
        f=getattr(lib,name)
        f.restype=result
        f.argtypes=list(args)
        return f
    hwnd=root.winfo_id()
    width,height=root.winfo_width(),root.winfo_height()
    dc=bind(user,"GetDC",w.HDC,w.HWND)(hwnd)
    mem=bind(gdi,"CreateCompatibleDC",w.HDC,w.HDC)(dc)
    bmp=bind(gdi,"CreateCompatibleBitmap",w.HANDLE,w.HDC,c.c_int,c.c_int)(dc,width,height)
    select=bind(gdi,"SelectObject",w.HANDLE,w.HDC,w.HANDLE)
    previous=select(mem,bmp)
    try:
        rendered=bind(user,"PrintWindow",w.BOOL,w.HWND,w.HDC,w.UINT)(hwnd,mem,1)
        select(mem,previous)
        if not rendered: return
        bitmap=c.create_string_buffer(struct.pack("<IiiHH6I",40,width,-height,1,32,*([0]*6)))
        pixels=c.create_string_buffer(4*width*height)
        rows=bind(gdi,"GetDIBits",c.c_int,w.HDC,w.HANDLE,w.UINT,w.UINT,c.c_void_p,c.c_void_p,w.UINT)(mem,bmp,0,height,pixels,bitmap,0)
        if rows==height:
            image=Image.frombytes("RGB",(width,height),pixels.raw,"raw","BGRX")
            if len(set(image.getdata()))>32: image.save("NagaDesk-preview.png")
    finally:
        bind(gdi,"DeleteObject",w.BOOL,w.HANDLE)(bmp)
        bind(gdi,"DeleteDC",w.BOOL,w.HDC)(mem)
        bind(user,"ReleaseDC",c.c_int,w.HWND,w.HDC)(hwnd,dc)
