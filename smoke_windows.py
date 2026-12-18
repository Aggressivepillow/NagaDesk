"""Exercise the actual Tk widgets without connecting to USB or the tray."""
import tempfile,os,tkinter as tk
from unittest.mock import patch

def run():
    with tempfile.TemporaryDirectory() as temp, patch.dict(os.environ,LOCALAPPDATA=temp), \
         patch("desktop.Tray"),patch("protocol.battery",return_value=(72,"On battery")), \
         patch("protocol.connect",side_effect=AssertionError("Unexpected hardware access")), \
         patch.object(tk.Tk,"mainloop"):
        import app
        try:
            errors=[]
            app.root.report_callback_exception=lambda kind,err,tb:errors.append(err)
            app.root.update()
            for state in ("readonly","disabled","focus"):
                field=app.style.lookup("TCombobox","fieldbackground",(state,))
                assert field in (app.theme.FIELD,app.theme.PANEL),field
            app.name.set("Demo")
            app.settings=([400,800,1600],2,500)
            app.save()
            app.load()
            assert app.settings==([400,800,1600],2,500)
            for fn in [app.backup_window,app.wheel_window,app.button_map,app.performance_window,app.history_window,app.game_window]:
                fn()
                app.root.update()
                dialog=app.root.grab_current()
                assert isinstance(dialog,tk.Toplevel)
                dialog.destroy()
            app.pending=False
            app.calibration_window()
            app.root.update()
            window=app.root.grab_current()
            assert app.calibrating and isinstance(window,tk.Toplevel)
            controls={w.cget("text") for row in window.winfo_children() for w in row.winfo_children()
                      if w.winfo_class()=="TButton" and w.winfo_ismapped()}
            assert {"Capture via USB","Capture via dock"} <= controls,controls
            # Reproduce the two populated blocks and five header-only replies.
            partial=app.calibration.Partial("USB",bytes(54)+bytes([20])*26+
                                            bytes(68)+bytes([24])*12+bytes(400))
            usb=next(w for row in window.winfo_children() for w in row.winfo_children()
                     if w.winfo_class()=="TButton" and w.cget("text")=="Capture via USB")
            with patch.object(app.calibration,"capture",return_value=partial) as capture:
                usb.invoke()
                app.pool.submit(lambda:None).result(timeout=5)
                app.root.tk.call("after",180,"set","captureDone",1)
                app.root.tk.call("vwait","captureDone")
                app.root.update()
                capture.assert_called_once_with(None,"USB",diagnostic=True,guided=True)
            assert (app.folder/"NagaDesk-wheel-USB-diagnostic.json").exists()
            assert not (app.folder/"wheel-progress.json").exists()
            assert any(w.winfo_class()=="Label" and "B2 " in w.cget("text") and w.winfo_ismapped()
                       for w in window.winfo_children())
            print("Partial USB wheel diagnostic displayed without advancing calibration.")
            window.tk.call(window.protocol("WM_DELETE_WINDOW"))
            assert not app.calibrating
            with patch.object(app.plate_editor,"wired_status",return_value={"info":"USB keyboard interface listed",1:"OK • 1"}) as read:
                app.test_buttons(wired=True)
                app.pool.submit(lambda:None).result(timeout=5)
                app.root.tk.call("after",180,"set","usbDone",1)
                app.root.tk.call("vwait","usbDone")
                app.root.update()
                test=app.root.grab_current()
                assert read.call_count==1
                assert any(w.winfo_class()=="TLabel" and w.cget("text")=="USB keyboard interface listed"
                           for w in test.winfo_children())
                focus=next(w for row in test.winfo_children() for w in row.winfo_children()
                           if w.winfo_class()=="TButton" and w.cget("text")=="Check focus")
                focus.invoke()
                assert any(w.winfo_class()=="TLabel" and "Press Space" in w.cget("text")
                           for w in test.winfo_children())
                test.destroy()
            print("USB button tester displayed a simulated wired result.")
            assert len(app.rows)==12
            app.root.update()
            print("Main window pixels",app.root.winfo_width(),app.root.winfo_height())
            for pair in app.rows:
                assert all(widget.winfo_ismapped() for widget in pair)
            if os.environ.get("GITHUB_ACTIONS")=="true":
                from preview_windows import render
                for (_,box),key in zip(app.rows,"1234567890-="):
                    box.set(key)
                app.power.configure(text="72%   •   On battery")
                app.report("Demo profile   •   Simulated devices")
                render(app.root)
            assert not errors,errors
            print("Tk window, profile, DPI dialog and battery history passed.")
        finally:
            app.pool.shutdown()
            app.root.destroy()

if __name__=="__main__":
    run()
