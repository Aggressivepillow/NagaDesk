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
            window.tk.call(window.protocol("WM_DELETE_WINDOW"))
            assert not app.calibrating
            assert len(app.rows)==12
            assert not errors,errors
            print("Tk window, profile, DPI dialog and battery history passed.")
        finally:
            app.pool.shutdown()
            app.root.destroy()

if __name__=="__main__":
    run()
