# FrameInk release checks

Run `./scripts/Test-Cycle.ps1` in PowerShell from the project on Windows x64 with an interactive desktop. See [README.md](../README.md) for compiler requirements. Any failed stage stops the run and raises a terminating error. Check build/test-report.json for stage results. Do not distribute a failed build.

## Automated checks

- Rust unit tests cover reverse bounds, clipped solid masks, undo branches, negative stride, partial pixel blocks and blur edges.
- Tests.cs exercises WinForms with synthetic pixels, hidden windows and simulated input. It covers mode switches, keyboard focus, accessible control states, four panel widths, previous regions, overlapping targets, editing, effects, PNG round trips, dialog ownership, theme changes, cancellation and delayed capture.
- The build generates panel.png, toolbar.png, settings0.png and settings1.png in build. Review each image for contrast, active state, cut-off labels and spacing. Automated image checks verify freshness and dimensions only.
- scripts/Verify-Packages.ps1 checks the portable contents and hashes embedded binaries against the compiled release. The runner also verifies that a deliberately incorrect reference binary fails comparison.

## Manual Windows acceptance

Use a disposable Windows 11 account with non-sensitive sample windows. Record build, display arrangement, expected and observed behavior, and pass or fail per row.

| Scenario | Expected result |
|---|---|
| Fresh installation, update, uninstall | Start shortcut works, one tray icon, removal keeps preferences |
| Global shortcuts including a conflict, repeated presses, Esc | Clear conflict notice, tray fallback, no duplicate capture |
| Left secondary monitor, mixed scaling, cross-monitor crop | Pixel-accurate selection, no overlay in saved PNG |
| Narrator, keyboard, high contrast and large text | Control names and pressed states announced, visible focus, readable controls |
| Paste into Paint and chat, then exercise a busy clipboard | Matching pixels, retry preserves edits |
| Save to unwritable folder, then Save As | Recoverable error, valid replacement PNG |
| Protected surface, display disconnect, delayed capture | No crash or unintended file creation |
| Twenty large captures, blur, undo, cancel | No sustained resource growth or stuck overlay |

For each failure save a minimal reproduction with synthetic data, add a failing test where feasible, fix it, rerun the complete cycle and repeat the failed manual scenario. Archive the report and reviewed images with the release.
Language check — On Russian and English Windows, verify first launch, change the language in Settings, relaunch, then restore System default. Check that step markers display only numbers in both languages.

## Stability regression suite

The build runs a tray exit test in its own process, then tests closing Style via an outside click, cancelling a drag before button release, 120 synthetic editing sessions, 600 menu openings with mixed close reasons and 300 item clicks, and four 3840 × 2160 effect renders. Test menu changes stay in memory. The runner samples GDI and USER counts after warmup and at the end. Real desktop capture, global shortcuts, clipboard sharing and monitor changes still need the manual checks above.

## Responsiveness and shortcuts

The integration tests require a Windows desktop that permits RegisterHotKey. They briefly reserve Ctrl+Alt+Shift+F23 and release it in a finally block. The tests cover duplicate assignments, disabling multiple shortcuts, restoring defaults, cancelling key capture and detecting an unavailable shortcut. They do not write personal hotkey settings.

The 4K benchmark times how long the UI handler takes to return after requesting blur and PNG export. It does not measure total background rendering time. The tests exercise cancellation, rapid consecutive edits, applying a new mark over a completed blur, and saving a pending redaction. Use the manual acceptance checks above for physical monitors, clipboard behavior and installation.
