# NagaDesk

A Windows preview for one Naga V2 Pro paired with one Mouse Dock Pro.

[Start here](START-HERE.txt) · [Hardware and calibration guide](README.txt)

## Before connecting the mouse

Run `Self-Test.cmd` for software checks or `Demo.cmd` to explore the simulated mouse, dock, and battery alerts. Both use Python 3.12 with Tk. Demo settings are isolated from live profiles.

The live preview includes 6- and 12-button keyboard assignments, fixed colors or off, polling up to 1,000 Hz, DPI stages, enabled wheel presets, and local charge history. Custom wheel calibration is read-only. Keep Synapse available until hardware compatibility is confirmed.

## Windows builds

The Windows workflow runs on manual dispatch, version tags, or changes to Python, build scripts, requirements or the workflow on main. It runs automated tests, checks the Tk interface with simulated inputs, checks the packaged app in simulation, and builds an unsigned per-user installer. The workflow uploads a portable ZIP, setup program and SHA-256 checksums as artifacts for seven days. It does not publish releases.

Keep device profiles, game paths, calibration reports and logs on your own computer. Review any diagnostics before posting them publicly.

### Automated demo testing

Run `python demo_checks.py` with Python 3.12 and Tk on a desktop, or use Self-Test.cmd for all checks. GitHub Actions runs the same demo test on Windows before packaging. It checks low and full popups, duplicate suppression, charging, disconnect and recovery, then saves Gaming, tests a temporary remap, applies stock bindings and verifies simulated lighting. A second process reloads the profile. Both use a temporary directory and block HID imports. No real device or existing profile is required.

### Read-only hardware check

Exit Synapse and other mouse utilities, wake the mouse and open NagaDesk. Choose the installed 6- or 12-button plate and click **Check dock**. Open **Profile folder** to find the latest dock-check.txt. Each PASS confirms a readable setting only. CHECK indicates a missing, unrecognized or unavailable response. Polling reports the configured rate. The report omits serial numbers, key values and USB paths. Demo reports are marked SIMULATION and saved separately.
