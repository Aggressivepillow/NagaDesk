NagaDesk 0.27 | Unofficial Windows hardware preview
Target: one Mouse Dock Pro (1532:00A4) paired to one Naga V2 Pro.
No Synapse dependency. No cloud account. No pairing or firmware changes.
Windows interface checked with simulated data. Tested by the author on one
Naga V2 Pro with a Mouse Dock Pro. Other units and firmware are unverified.

UNOFFICIAL SOFTWARE
NagaDesk is not affiliated with, endorsed by or supported by Razer Inc.
Razer, Synapse, Naga and HyperShift are trademarks of Razer Inc., used only
to identify compatible hardware. Use at your own risk. MIT License: see
LICENSE. The software is provided as is, without warranty.

BEFORE CONNECTING HARDWARE
See START-HERE.txt for the no-device test launcher and isolated demo.
Demo.cmd uses virtual HID reports. Run the built EXE with --demo for the
same mode. The normal app remains available via Start.cmd. Simulation
does not generate calibration data. No profile migration is required for
normal v0.8 profiles. Exit older versions before opening this one.

BACKUPS AND RECOVERY
Backups > Export saves named profiles as local JSON. It includes key
assignments, thresholds, solid colors, wheel selection, DPI and polling.
Only saved changes are included. Review the file before sharing.
Import retains existing names and adds a suffix to conflicting names.
Restore previous save swaps back to the preceding complete local set.
Game executable paths, readings and calibration are kept separate.
If profiles.json is malformed the app preserves it as profiles.damaged-
<identifier>.json, tries the previous backup and tells you what happened.
Use only trusted backup files. Import and Restore do not apply hardware
settings. Undo unsaved editor changes by loading the stored profile again.

APPLICATION CHECKS
Apply all checks the dock and requested device settings before the first
write. On failure it attempts to restore earlier verified non-lighting
changes. Device disconnects or unsupported commands may prevent recovery.
Inspect the error and verify settings again. Lighting can stay partially
changed. The profile folder may contain last-error.txt with local paths.
Review diagnostics before sharing them.

WINDOWS AUTOMATION
The optional .github/workflows/windows.yml workflow runs manually, on v-prefixed tags, or when the workflow changes on main. Place all files including the hidden .github directory at
the repository root. It tests on a Windows runner, checks Tk dialogs,
packages a portable EXE, runs a packaged simulated check, compiles Inno
Setup and collects the ZIP, setup program and SHA-256 sums as artifacts.
The workflow does not publish a release. Runner usage may be billable.
See the Actions tab for the status of any submitted builds.

DIRECT USB BUTTON TEST
Connect the mouse with a data cable. Select the correct plate and click
Test USB keys beside Keep top-row 2. Check the USB read column, active
slot and whether Windows lists a USB keyboard interface. The interface
listing alone cannot prove a key event arrived. Only the focused window
listens. Click Check focus and press Space on your physical keyboard.
Focus OK confirms that Space arrived without filling a row. Tap each thumb button in order and click Skip for a missing key.
The keyboard also counts. Do not type while testing. No assignments change.
Test buttons still checks the dock. Apply bindings still targets the dock.

GUIDED WHEEL CALIBRATION  /  VERSION 0.27
This is a read-only measurement tool for Custom wheel settings. It cannot
write custom tension, steps or curves. Only Synapse changes them during
this procedure. Use one paired Naga V2 Pro with the Mouse Dock Pro.

1. Exit earlier NagaDesk versions. In Synapse note the active mode and
   order. Screenshot your Custom tension, steps and both graphs. Exit
   Synapse. Keep these notes so you can return to the original settings.
2. Start this version. Check dock should show device matching available.
   Stop game profiles and reconnect restore. Choose Calibrate wheel.
   While this panel stays open, automatic battery polling pauses.
3. With Original highlighted, connect the mouse via a data cable.
   Click Capture via USB. NagaDesk requests all up, down and speed
   points twice and checks the replies and the mouse identity. This uses
   the curve format described in https://github.com/openrazer/openrazer/pull/2956
   The angular width determines steps per turn. Peak strength is a raw
   measurement and has no confirmed mapping to the Synapse tension slider.
   Wait for Original saved. Export the report before changing settings.
   A partial diagnostic cannot advance the session. If capture fails,
   leave settings unchanged and check the error. The latest partial
   diagnostic is in the Profile folder as NagaDesk-wheel-USB-diagnostic.json.
   Keep using USB for all seven samples. Legacy dock captures use the
   original seven-block format and cannot be mixed with counted samples.
4. For each pair below, open Synapse, select Naga V2 Pro, Scrolling,
   Customize. Set tension and steps per revolution. Do not drag graph
   points. Save and exit Synapse fully. Wait a few seconds. Click Capture
   in NagaDesk. Never label a different setting as the requested pair.
   If a setting is unavailable, stop and export the partial report.

   Reference     20 tension    24 steps
   Tension       80 tension    24 steps
   Repeat        20 tension    24 steps
   Steps         20 tension    48 steps
   Confirm       20 tension    24 steps

5. Use your notes in Synapse to restore the original configuration and
   active mode. Save and exit Synapse. Capture Restored. The app checks
   the three measured USB curves or the seven legacy blocks. Check the mode and physical feel too.
6. Export report to NagaDesk-wheel-report.json. Review it before sharing.
   The report contains the requested settings, custom wheel bytes and
   differences. It excludes the device fingerprint, serial, keyboard
   bindings, user name and application paths. No upload happens in the app.
   An unchanged or inconclusive report is still useful. Byte differences
   do not establish a safe transfer function for writing hardware.

Each sample requires matching reads. Progress and
a hash of the device serial stay in wheel-progress.json in Profile folder.
Undo removes the most recent sample. Reset removes this progress file.
Neither action changes the mouse. If you pause, restore your settings.
The tool cannot automatically recover an earlier Synapse configuration.

CHOOSE ONE INSTALL METHOD
For a per-user Python install, exit older NagaDesk copies, disable their
sign-in launch, extract the ZIP and double-click Install.cmd. Requires
Python 3.12 x64 with the py launcher, Tk, pip and internet access.
The script installs into a new version folder under
%LOCALAPPDATA%\Programs\NagaDesk-Source and adds a Start menu shortcut.
Use the shortcut to open NagaDesk. To remove this installation, turn off
sign-in launch, exit the app, remove its Start menu shortcut and remove
the version folder printed during setup. Previous versions remain until
you remove them. Local profiles and history live in %LOCALAPPDATA%\NagaDesk.

For a portable preview, use Start.cmd as described below. To create a
standalone installer on Windows, see OPTIONAL WINDOWS BUILD. No prebuilt
Windows executable is included. These setup paths are untested on Windows.

GET STARTED
1. Extract the ZIP into a writable folder. Install 64-bit Python 3.12 from
   https://www.python.org/downloads/windows/ with Tk, pip and the py launcher.
2. Keep a copy of your existing settings. Exit Synapse and other RGB tools.
   Keep the dock connected as receiver. Wake the mouse.
3. Double-click Start.cmd. First run downloads dependencies into .venv.
   Select the plate count. Click Check dock and review each result.
   Profile folder opens the folder containing dock-check.txt. The report
   is local and overwritten at each check. Review before sharing.
   Read from mouse loads recognized keyboard assignments into the editor.
   Save a new profile before editing. Keep cannot restore an unknown
   original assignment after you explicitly overwrite that button.
   Use Exit to stop monitoring. No administrator privileges needed.
4. Check the battery before writing. If unavailable, wake the mouse, close
   conflicting tools and press Refresh. If it still fails, record the exact
   message. Do not uninstall Synapse or re-pair just to test this build.
5. Try a solid color on the dock alone, then the mouse. Acknowledgment does not
   guarantee visible light. Charging may override an effect. Hardware may
   retain lighting. A failure can leave one zone changed.
6. Choose your plate. Leave all but one key on Keep. Test a simple letter
   in Notepad using Apply bindings. Apply writes only the selected plate's
   normal layer, with read-back and attempted rollback on error. Keep skips
   a key, it does not reset it. Fill stock digits sets 1 through 0, minus
   and equals (first six for six buttons). Press Apply to write them.
7. Type a profile name and Save profile. Select an existing name and Load
   to recall it. Unsaved edits are discarded on Load. The last saved
   profile opens on startup. Saving never applies to hardware. Reapply
   after mouse reset or reconnect if needed. No permanent key slot writes,
   two-button plate, Bluetooth or macros yet.
   Back up %LOCALAPPDATA%\NagaDesk\profiles.json while the app is closed.

BATTERY
Leave the app running in the tray or open. It polls once a minute. A popup and bell
signal low and full readings. Fast drain compares a whole hour on battery
to the median of 3-12 previous hours from the last 30 days. It requires at least a
5-point drop and twice the normal drop. Gaps over 150 seconds, charging,
unknown charging state and rising readings restart the current hour.
Lighting and gameplay can increase consumption. This is a runtime warning,
not a measurement of remaining cell capacity, cycles or battery wear.
No notification while Windows or the app is offline.

WHEEL & ONBOARD
Select your 6 or 12 button plate first. Open Wheel & onboard, then Read
device. The two checks run independently. Unsupported responses may leave
one section unavailable. No settings change during a read.

Wheel presets are positions in the enabled list. The physical feel of
a position depends on your existing mouse configuration. Note the current
number before testing. Apply wheel now selects a temporary preset and
checks the response. Use in editor stages a position for Save profile
and Apply all. Keep leaves the wheel alone. Existing profiles default to
Keep. If your enabled order changes, check the position again. This build
does not edit resistance curves, individual steps or the enabled list.

Onboard import reads the selected assigned slot and normal thumb keys
only. It does not switch the active slot or write to permanent storage.
Unrecognized assignments become Keep. Save to a new local profile to
retain the editor copy. No macro, lighting, DPI or other slot data is
imported. A temporary read failure or unfamiliar format can prevent import.

GAME PROFILES
Use Check dock first. Automatic device matching must be available. This
checks for a usable serial response, without printing or saving it. Use
one dock with one mouse. Matching does not prove which model is paired.
1. Save a Desktop profile with every key assigned on your selected plate.
   For a first test use Fill stock digits. Save a second profile with
   one different letter. The two profiles must use the same plate.
2. Select Game profiles. Choose Desktop as the fallback. Use a row button
   to browse to the actual game EXE, then select its saved profile. The
   labels are suggestions. Any of the four rows can match any program.
   Test first with a text editor, then try the game. Choose the running
   game executable instead of a launcher that closes before gameplay.
3. Save rules and enable applies Desktop. Wait for two foreground samples
   about 1.1 seconds apart, plus USB verification. Avoid pressing thumb
   buttons during a switch. Unknown/inaccessible apps use Desktop. If
   focus changes during writes, the app tries to undo partial changes.
4. Switching only controls normal thumb key assignments. Keep in a game
   inherits that button from Desktop. Editor settings, DPI, RGB and alert
   threshold stay separate. Stop and re-enable after changing profiles.
   Rules are saved in games.json in Profile folder. Only configured EXE
   paths and profile names are stored. No activity log is collected.
5. Game mode takes over reconnect handling from manual restore. After a
   missed battery reading it checks current focus again on recovery.
   Stop game profiles or Exit attempts to restore Desktop. A crash, failed
   USB write or disconnect may leave game keys active. Check assignments
   and reapply Desktop manually if needed. Enabling lasts one session.

BUTTON MAP
Choose the 6 or 12 button plate. Open Button map and select a numbered
tile. The diagram groups buttons by number. Match the printed number on
the plate. Select a key first to enable modifiers. Dots mark changes.
Duplicate assignments are allowed. Undo reverses a single edit. Cancel
discards the map edits. Use in editor copies the assignments to the main
window without writing hardware. Save profile stores them on this PC.
Apply bindings writes the selected plate's normal thumb assignments.

SOLID LIGHTING
Choose one fixed color per device. Match mouse copies the mouse color
to the dock editor. Black turns the LEDs off. Apply each device separately
to leave key assignments untouched. Save profile to keep the colors.
Apply dock lighting once to activate the 20% red pulse. Toggle alert
switches it off or on independently of the notification threshold.
Test red pulse previews the firmware breathing effect for 10 seconds.
While NagaDesk runs, a confirmed on-battery reading at or below 20%
starts the pulse. Charging or a reading above 20% restores the last
applied dock color or Off. The app also attempts restoration on exit.
The last dock color and alert state persist locally in dock-alert.json.
A lost connection, abrupt shutdown or firmware charging override may
leave a different effect visible. Reapply dock lighting to reset it.
The firmware controls pulse speed. Allow one minute for status changes
or use Refresh. No continuous lighting updates are sent.

MAXIMUM POLLING
Check dock reports the configured polling rate when the query succeeds.
This is a device setting, not a live measurement of USB packet timing.
Use DPI & polling > Set 1000 Hz only to leave DPI untouched. The control
checks the existing value, skips redundant writes and verifies changes.
Save profile to retain the selected rate in your local configuration.
Use Keep to skip polling changes when applying a profile. Razer lists 1000 Hz for the Naga V2 Pro on this dock.
https://mysupport.razer.com/app/answers/detail/a_id/6228

UPGRADING
Existing profiles default to keeping all performance settings unchanged.
Extract to a fresh folder. Exit the older tray app first. If sign-in launch
was enabled, disable it in the old copy and enable it in the new copy.

DPI AND POLLING
Open DPI & polling and choose Read device first. Photograph or note your
previous stages and rate. The read shows device values without editing.
Enter 1 to 5 comma-separated stages such as 400, 800, 1600. Active stage 2
selects 800. Use multiples of 50 between 100 and 30000. Leave blank to skip.
Polling options are Keep, 125, 500 and 1000 Hz. Use in editor stages your
choices. Save profile stores them locally. Apply now writes performance
only. Apply all also writes bindings and both lights. DPI may persist.
The app requires readable standard settings before changing them. It refuses
asymmetric and unfamiliar stage layouts. On verification failure it tries
to restore performance values. Check the result before retrying. These
commands are experimental through the dock. Do not force rejected writes.

BATTERY HISTORY
Battery history shows ranges over 1, 7 and 30 days and can export UTC CSV.
Local battery.sqlite keeps one sample per minute for a rolling 30 days,
pruned on new readings. Remove it with NagaDesk closed to clear history.
The last 12 complete hours of discharge can inform future warnings.
Interrupted hours do not carry across restarts. No battery wear figure is
available. Only use the log with one mouse to avoid mixing samples.

RECONNECT RESTORE
Off at startup. Enable, then Apply bindings or Apply all. Look for the
armed message. After a failed battery poll followed by success the app
checks the mouse serial response in memory, then reapplies changed keys
from that last successful manual apply. A read error can trigger recovery.
It cannot detect a disconnect between successful polls. No automatic RGB,
DPI or polling writes. Keep is skipped. Loading a different profile does
not change the recovery snapshot until you apply it. Disable to clear.
A missing identity, mismatch or restore failure prevents further automatic
writes until manually rearmed. Only use with one paired dock and mouse.

WINDOWS CONTROLS
Closing with X hides the window when the tray is ready. Double-click
the mouse icon to reopen or right-click for Refresh and Exit. If the tray
is unavailable X exits. Hover over the icon to see the battery reading.
Start at sign-in is optional and uses the current user's Windows Run key.
Disable it before moving the folder or uninstalling. No settings are sent
to the device on startup. Use one running instance.
Load a saved profile, review the editor, then use Apply all to set bindings
and both lights together. See APPLICATION CHECKS for rollback limits.
Saving makes one rolling backup named profiles.previous.json. To restore,
exit NagaDesk, preserve a copy of profiles.json, then copy the backup over it.

OPTIONAL WINDOWS BUILD
For a standalone setup program install Python 3.12 x64 and Inno Setup 6
on a Windows build PC. Run Build-Installer.cmd. It runs Build-Windows.cmd
first and then compiles NagaDesk.iss. On success the output is
installer\NagaDesk-Setup-0.27.exe. This per-user installer includes the
Python runtime. Exit NagaDesk before updating. The installer is unsigned.

Build-Windows.cmd uses the Python 3.12 launcher to install build dependencies
in .build, run tests, check the Tk windows without USB access and build dist\NagaDesk\NagaDesk.exe. Keep the entire
dist\NagaDesk folder together. The script needs internet access. The ZIP
contains source code and build scripts. No prebuilt or signed EXE is included.
If Start.cmd closes unexpectedly, open a terminal in the extracted folder
and run .\.venv\Scripts\python.exe app.py to see any error messages.

DEVELOPMENT
Run python -m unittest -v in this directory. Tests simulate hardware and
widgets. No device needed. The HID layer uses 91-byte Windows reports.
Community protocol references for independent implementation:
https://github.com/OpenMouse-Project/mouse-protocol/blob/main/docs/razer-testing.md
https://github.com/worflor/neuron/blob/main/crates/neuron-core/protocol/ledger.toml
https://github.com/openrazer/openrazer/blob/master/driver/razeraccessory_driver.c
https://github.com/CheekyEntity/WebSynapse

Wheel research references
https://mysupport.razer.com/app/answers/detail/a_id/9757
https://github.com/TimurSl/openrazer-nagav2pro
https://github.com/TimurSl/razer-naga-v2-pro-wireshark-scrollprofiles-dumps
