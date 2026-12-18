"""Exercise Demo Mode across two fresh processes with isolated profile storage."""
import os
import subprocess
import sys
import tempfile
import time
import tkinter as tk
from tkinter import ttk
from unittest.mock import patch


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def descendants(parent):
    for child in parent.winfo_children():
        yield child
        yield from descendants(child)


def exercise(phase):
    sys.argv = [sys.argv[0], "--demo"]
    # Block hardware even if the application ever loses its demo flag.
    with patch.dict(sys.modules, {"hid": None}), patch.object(tk.Tk, "mainloop"), \
            patch.object(tk.Tk, "bell"), patch("tkinter.messagebox._show",
                                                side_effect=AssertionError("Unexpected prompt")):
        import app
        root = app.root
        errors = []
        root.report_callback_exception = lambda kind, err, tb: errors.append(err)

        def settle():
            deadline = time.monotonic() + 15
            while True:
                root.update()
                if errors:
                    raise errors[0]
                if not (app.pending or app.busy):
                    return
                require(time.monotonic() < deadline, "UI operation timed out")
                time.sleep(.01)

        def click(label):
            matches = [w for w in descendants(root) if isinstance(w, ttk.Button)
                       and w["text"] == label and w.winfo_ismapped() and w.instate(["!disabled"])]
            require(len(matches) == 1, f"Expected one active button: {label}")
            matches[0].invoke()
            settle()

        def bindings():
            return [(mod.get(), key.get()) for mod, key in app.rows]

        def battery(label, expected, notification=None):
            click(label)
            actual = " ".join(app.power["text"].split())
            require(actual == expected, f"{label}: {actual!r}, expected {expected!r}")
            popups = [w for w in root.winfo_children() if isinstance(w, tk.Toplevel)]
            messages = [w["text"] for pop in popups for w in descendants(pop)
                        if isinstance(w, ttk.Label) and w.winfo_ismapped()]
            require(len(popups) == int(bool(notification)) and
                    (not notification or any(notification in m for m in messages)),
                    f"{label}: unexpected alerts {messages}")
            for pop in popups:
                pop.destroy()
            print("PASS", label, notification or "no new popup")

        try:
            require(app.DEMO and isinstance(app.p.demo, app.simulator.Demo), "Demo required")
            settle()
            stock = [("None", k) for k in "1234567890-="]
            if phase == "save":
                battery("Low", "10% • On battery", "Low battery (10%)")
                battery("Low", "10% • On battery")
                battery("Charging", "60% • Charging")
                battery("Full", "100% • Charging", "Fully charged (100%)")
                battery("Offline", "Battery unavailable")
                battery("Normal", "72% • On battery")
                with patch("tkinter.messagebox.showinfo") as popup:
                    click("Check dock")
                    report = (app.folder / "dock-check.txt").read_text(encoding="utf8")
                    popup.assert_called_once_with("Dock check", report)
                    require("All requested reads passed." in report and not app.p.demo.writes,
                            "Read-only diagnostics failed")
                    print("PASS read-only dock report and on-screen results")
                click("Compare bindings")
                comparison=(app.folder/"binding-check.txt").read_text(encoding="utf8")
                require("Live B" in comparison and "Slot 2" in comparison and not app.p.demo.writes,
                        "Read-only comparison failed")
                click("Close")
                print("PASS read-only live and onboard comparison")
                click("Check button 2")
                require(root.grab_current().title()=="Check button 2","Button 2 dialog missing")
                click("Close")
                click("Test buttons")
                tester=root.grab_current()
                require(isinstance(tester,tk.Toplevel),"Missing button tester")
                labels=[w for w in descendants(tester) if isinstance(w,tk.Label)]
                require(all(any(w["text"]=="OK • "+k for w in labels) for k in "123456789="),
                        "Expected dock bindings missing")
                require(sum(w["text"] in ("Read 0","Read -") for w in labels)==2,"Missing observed bindings")
                click("Skip")
                require(any(w["text"]=="Skipped" for w in labels),"Skip failed")
                click("Undo")
                require(not any(w["text"]=="Skipped" for w in labels),"Undo failed")
                click("Close")
                require(not app.p.demo.writes,"Tester wrote to the simulated mouse")
                print("PASS read-only button tester, 12 dock results, skip and undo")
                click("Fill stock digits")
                require(bindings() == stock, "Stock key layout mismatch")
                app.name.set("Gaming")
                click("Save profile")
                require(app.path.is_file() and app.status["text"] == "Saved locally • Gaming",
                        "Gaming was not saved")
                # Force a real simulated change even though the device starts with stock keys.
                app.rows[0][1].set("F12")
                click("Apply bindings")
                require(app.p.demo.keys.get(bytes([0,64,0]), b"")[6:7] == bytes([69]),
                        "Simulated F12 change failed")
                click("Load")
                require(bindings() == stock, "Load did not restore stock keys")
                click("Apply all")
                require(app.status["text"].startswith("1 binding changes verified"), app.status["text"])
                require(app.p.demo.keys[bytes([0,64,0])][6] == 30, "Key 1 not restored")
                lights = app.p.demo.lights
                require(set(lights) == {(31,4), (31,5), (255,0)} and
                        all(v[6:] == bytes.fromhex("bea0ff") for v in lights.values()),
                        "Expected solid lilac on both mouse zones and dock")
                print("PASS Gaming save, simulated remap, Apply all and solid lighting")
            else:
                require(app.name.get() == "Gaming" and bindings() == stock,
                        "Gaming did not survive restart")
                app.rows[-1][1].set("Keep")
                click("Load")
                require(bindings() == stock and app.p.demo.writes == 0,
                        "Load must restore all 12 keys without applying them")
                print("PASS fresh process, Gaming reload and all 12 bindings")
        finally:
            app.pool.shutdown()
            root.destroy()


if __name__ == "__main__":
    if len(sys.argv) == 1:
        with tempfile.TemporaryDirectory() as folder:
            for phase in ("save", "reload"):
                subprocess.run([sys.executable, __file__, phase], check=True, timeout=60,
                               env=dict(os.environ, LOCALAPPDATA=folder, NAGADESK_TEST_DIR=folder))
    elif (sys.argv[1] in ("save", "reload") and os.environ.get("NAGADESK_TEST_DIR")
          and os.environ["NAGADESK_TEST_DIR"] == os.environ.get("LOCALAPPDATA")):
        exercise(sys.argv[1])
    else:
        sys.exit("Run demo_checks.py without arguments.")
