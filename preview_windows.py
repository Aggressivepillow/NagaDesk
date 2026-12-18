"""Check visible client layout. Capture a preview only on a private virtual display."""
import os

def render(root):
    root.update()
    width,height=root.winfo_width(),root.winfo_height()
    for frame in root.winfo_children():
        if frame.winfo_class()!="TFrame": continue
        assert frame.winfo_x()+frame.winfo_width()<=width
        assert frame.winfo_y()+frame.winfo_height()<=height
    if os.environ.get("NAGADESK_XVFB")!="1" or not os.environ.get("DISPLAY"):
        return
    from PIL import ImageGrab
    x,y=root.winfo_rootx(),root.winfo_rooty()
    image=ImageGrab.grab(bbox=(x,y,x+width,y+height),xdisplay=os.environ["DISPLAY"])
    colors=image.getcolors(width*height)
    assert colors and max(n for n,rgb in colors if rgb==(28,29,33))>width*height*.15
    assert any(n>200 and rgb==(212,184,255) for n,rgb in colors)
    image.save("NagaDesk-preview.png")
