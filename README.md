# NagaDesk

A Windows preview for one Naga V2 Pro paired with one Mouse Dock Pro.

[Start here](START-HERE.txt) · [Hardware and calibration guide](README.txt) · [License](LICENSE)

> **Unofficial.** NagaDesk is an independent project. It is not affiliated with, endorsed by or supported by Razer Inc. Razer, Synapse, Naga and HyperShift are trademarks of Razer Inc., used here only to identify compatible hardware. Changing device settings with third-party software is at your own risk.

## Before connecting the mouse

Run `Self-Test.cmd` for software checks or `Demo.cmd` to explore the simulated mouse, dock, and battery alerts. Both use Python 3.12 with Tk. Demo settings are isolated from live profiles.

The live preview includes 6- and 12-button keyboard assignments, fixed colors or off, polling up to 1,000 Hz, DPI stages, enabled wheel presets, and local charge history. Custom wheel calibration is read-only. Keep Synapse available until hardware compatibility is confirmed.

## Windows builds

The Windows workflow runs on manual dispatch, version tags, or changes to Python, build scripts, requirements or the workflow on main. It runs automated tests, checks the Tk interface with simulated inputs, checks the packaged app in simulation, and builds an unsigned per-user installer. The workflow uploads a portable ZIP, setup program and SHA-256 checksums as artifacts for seven days.

### Publishing a release

1. Change `VERSION` in `version.py`, then update the version shown in README.txt and START-HERE.txt. `test_version.py` fails if they disagree.
2. Merge to main, then tag that commit with `v` plus the version and push the tag, for example `git tag v0.28 && git push origin v0.28`.
3. After every check passes, the workflow publishes a GitHub release for the tag with the ZIP, the setup program and SHA256SUMS.txt. It stops if the tag does not match `version.py`.

You can also create the release on github.com instead (Releases, Draft a new release, new tag `v0.28` on main, Publish). That creates the tag, and the workflow attaches the files to that release a few minutes later.

### Dependencies

`requirements.in` and `build-requirements.in` list what NagaDesk needs. `requirements.txt` and `build-requirements.txt` pin every package, including indirect ones, with SHA-256 hashes, and every install uses `--require-hashes`, so pip refuses any file that differs from the reviewed one. After editing an `.in` file, regenerate both lock files with [uv](https://docs.astral.sh/uv/):

```
uv pip compile --universal --python-version 3.12 --generate-hashes --no-header requirements.in -o requirements.txt
uv pip compile --universal --python-version 3.12 --generate-hashes --no-header build-requirements.in -o build-requirements.txt
```

Keep device profiles, game paths, calibration reports and logs on your own computer. Review any diagnostics before posting them publicly.

### Automated demo testing

Run `python demo_checks.py` with Python 3.12 and Tk on a desktop, or use Self-Test.cmd for all checks. GitHub Actions runs the same demo test on Windows before packaging. It checks low and full popups, duplicate suppression, charging, disconnect and recovery, then saves Gaming, tests a temporary remap, applies stock bindings and verifies simulated lighting. A second process reloads the profile. Both use a temporary directory and block HID imports. No real device or existing profile is required.

### Read-only hardware check

Exit Synapse and other mouse utilities, wake the mouse and open NagaDesk. Choose the installed 6- or 12-button plate and click **Check dock**. Open **Profile folder** to find the latest dock-check.txt. Each PASS confirms a readable setting only. CHECK indicates a missing, unrecognized or unavailable response. Polling reports the configured rate. The report omits serial numbers, key values and USB paths. Demo reports are marked SIMULATION and saved separately.

### Comparing button output

Select the attached plate and choose **Test buttons**. The dock column reports whether the configuration read succeeded, independently of the keyboard output. With the window focused, tap each button in order and release it before the next. Keyboard input from other devices also counts. Click Skip for a silent button or Undo to correct the sequence. The test expects top-row digits 1–9 and equals for button 12. Buttons 10 and 11 are observational. It stores no key history on disk and never applies changes. An echo mismatch alone does not establish that HyperShift is enabled.

### Comparing live and stored keys

Choose the plate, then **Compare bindings**. NagaDesk reads the live bank twice, with one pass through each listed onboard slot between them. It never switches slots or applies settings. The comparison uses the stock number row and reports categories only in binding-check.txt. Live A and B agreement means the categories agree. It cannot establish identical raw replies or actual Windows output. L1 indicates an unexpected layer byte and does not prove that HyperShift is enabled. Set unknown assignments to Keep before applying any other changes.

For a stable, unexpected layer 1 reply on the live bank, the comparison also asks for layer 1 and compares the complete replies. Same or Other describes this comparison only. A slot match checks all binding bytes except the slot number. Neither result identifies the active profile with certainty. PadSame means the expected digit on the numeric keypad. Mod? and Key? indicate unsupported modifier or key codes. These classifications are diagnostic only. They do not enable writes.

### Correcting live button 2

With the 12-button plate installed and Synapse closed, **Compare bindings** is still read-only. Its separate **Use top-row 2** and **Use Numpad 2** actions require confirmation on live hardware. They accept only two identical reads of the exact unmodified 2 or keypad 2 record. They target live button 2 alone, with no slot selection or profile save. Verify with **Test buttons** and recheck after a reconnect. Use the other action to switch back. An ambiguous write is never automatically resent.

### Button 2 after reconnect

Use **Check button 2** with the 12-button plate. Tap thumb button 2 once while the window has focus. The app compares the Windows event with two fresh reads. If Windows says Pad 2 while the dock says Top-row 2, leave automatic correction off. The dock record alone cannot prove what a game receives.

**Keep top-row 2** is optional and off by default. Enabling it checks the current assignment and corrects plain Numpad 2 immediately. It remembers a receiver identity hash locally in button-two.sha256. While running it checks again on successful on-battery refreshes (normally every minute), including after app restart. It skips game switching, calibration, dialogs and other plates. The receiver identity cannot guarantee which mouse is paired. Use one dock and one paired mouse, with Synapse closed. It applies across hardware profiles. No onboard slots are written. Temporary connection, identity-read and binding-read failures retry on the next eligible refresh. A different receiver, unexpected or inconsistent binding, or unconfirmed write pauses correction. Close the tester and click Refresh to run a check immediately on battery. Check button 2 also shows the dock assignment without waiting for Windows input. Toggle off to remove it, then on to re-enable. Disabling does not undo an existing live change.

## License

MIT. See [LICENSE](LICENSE). The software is provided as is, without warranty.
