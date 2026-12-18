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
            window.tk.call(window.protocol("WM_DELETE_WINDOW"))
            assert not app.calibrating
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
