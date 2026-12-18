# NagaDesk

A Windows preview for one Naga V2 Pro paired with one Mouse Dock Pro.

[Start here](START-HERE.txt) · [Hardware and calibration guide](README.txt)

## Before connecting the mouse

Run `Self-Test.cmd` for software checks or `Demo.cmd` to explore the simulated mouse, dock, and battery alerts. Both use Python 3.12 with Tk. Demo settings are isolated from live profiles.

The live preview includes 6- and 12-button keyboard assignments, fixed colors or off, polling up to 1,000 Hz, DPI stages, enabled wheel presets, and local charge history. Custom wheel calibration is read-only. Keep Synapse available until hardware compatibility is confirmed.

## Windows builds

The Windows workflow runs on manual dispatch, version tags, or a change to the workflow file on main. It runs automated tests, checks the Tk interface with simulated inputs, checks the packaged app in simulation, and builds an unsigned per-user installer. The workflow uploads a portable ZIP, setup program and SHA-256 checksums as artifacts for seven days. It does not publish releases.

Keep device profiles, game paths, calibration reports and logs on your own computer. Review any diagnostics before posting them publicly.
