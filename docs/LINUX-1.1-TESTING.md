# FrameInk Linux 1.1 test report

Tested 16–17 December 2026 on Fedora 45 x86-64, GNOME Shell 51.1, CPython 3.12.16, PySide6 Essentials 6.8.3 and PyInstaller 6.16.0. The upstream Linux baseline was linux-v1.0. Desktop checks used local builds. Release binaries use the Ubuntu 22.04 CI bundle.

## Coverage

Coverage is limited to the environments listed below. The previous GNOME timeout no longer reproduced during two live tests of the revised non-interactive request. A real interactive window picker still needs validation.

## Clipboard confirmation and app-grid icon

A packaged Ctrl+C test on isolated X11 verified synthetic clipboard pixels, a visible confirmation and automatic dismissal. The headless Sway run verified a 1280 × 800 clipboard PNG using wl-paste and checked the confirmation window appeared and disappeared. On GNOME Wayland the confirmation was exposed and dismissed with a simulated copy. The full X11 suite passed 38 tests.

![Copy confirmation](images/linux-clipboard.png)

GTK initially returned image-missing for the FrameInk theme name. After refreshing the cache and installing the updated desktop entry, GTK resolved the original PNG at 32, 64, 96 and 128 pixels. The final launcher supplies 13 native PNG sizes and an SVG. The GNOME Shell icon loader returned a pixel-exact 96 × 96 image. The refreshed live application grid was not visually inspected.

## Quiet launch

The installed executable started without arguments and a second launch through the desktop shortcut reused the active tray instance. Neither launch called the GNOME Screenshot portal. The packaged X11 test checked both launches for visible windows, then triggered capture with Ctrl+Shift+4 and verified a subsequent PNG export. All 36 tests passed at each of four X11 scales. GNOME Wayland passed 34 with two X11 skips.

Settings now show only Capture. An isolated GNOME test verified that updating this binding preserves window and monitor bindings. The toolbar no longer offers Invert and I leaves the current tool selected.

## Tray and desktop shortcut

GNOME AppIndicator support was enabled on the test desktop. The status notifier reported FrameInk as active with icon data and a menu. The trusted Desktop entry was verified with GIO. GNOME needs a desktop icon provider to render the Desktop folder on the wallpaper. The installer test covered a custom Desktop folder, removal and preservation of an unrelated file. The tray regression run passed 34 tests on GNOME Wayland with two X11 skips and 35 on Xvfb with one clipboard skip. Packaged hotkey capture also passed.

## Windows shortcut defaults

The installed command now uses a stable per-user path. Ctrl+Shift+4, Ctrl+Shift+5 and Ctrl+Shift+6 target region, window and monitor. A regression test covers Qt reporting Shift+4 as a dollar sign. Settings use the Windows two-column layout and limits for stroke width, blur, block size and delay. Magnification starts enabled and guides start disabled.

## Flameshot interaction pass

Reviewed Flameshot’s [capture widget](https://github.com/flameshot-org/flameshot/blob/b7919345ab5bc48651cbd5a5b6acc525f298ec5d/src/widgets/capture/capturewidget.cpp), [selection geometry](https://github.com/flameshot-org/flameshot/blob/b7919345ab5bc48651cbd5a5b6acc525f298ec5d/src/widgets/capture/selectionwidget.cpp) and [shortcut defaults](https://github.com/flameshot-org/flameshot/blob/b7919345ab5bc48651cbd5a5b6acc525f298ec5d/src/utils/confighandler.cpp). Explicit capture opens directly into selection. Its editing toolbar appears after a drag. The standalone control panel has been removed. The application stays in the background after the editor closes. Desktop commands still support window, monitor, full desktop and previous selection. GNOME Wayland and X11 provide a shortcut recorder. Other Wayland desktops show the absolute capture command.

Annotations use coordinates on the frozen image. Changing the crop preserves their position. Regression tests cover redaction after cropping, clearing and reselecting, layer deletion with undo and redo, symmetric and proportional resizing, freehand strokes and removal of the Invert shortcut. See the [current controls](../linux/README.md#capture-and-editing-controls).

FrameInk keeps its own toolbar, right-click palette menu, processing tools and save workflow. It does not reproduce Flameshot’s radial picker, pin windows or upload integrations. The desktop permission dialog remains under compositor control.

## Earlier capture changes on 17 December

Reviewed [Flameshot ScreenGrabber at b791934](https://github.com/flameshot-org/flameshot/blob/b7919345ab5bc48651cbd5a5b6acc525f298ec5d/src/utils/screengrabber.cpp). FrameInk now requests a full desktop image through the Screenshot portal with a platform-specific parent value and a 15-second timeout. The selector and annotation tools operate on that frozen image. A missing service can fall back to X11 or grim. Cancellation, denial and timeout do not start a second capture. The separate Spectacle route was removed. FrameInk does not delete files returned by the desktop portal because it cannot establish ownership.

On GNOME Wayland the live request returned 2353 × 1280 pixels. A second request through the launcher entered the editor, created a 1176 × 640 center crop with Enter and closed with two Esc presses. Neither test exported desktop content. A packaged `frameink gui` run against a mock service on private X11 produced a 720 × 450 PNG with the expected synthetic pixels. Separate tests covered portal cancellation and Close, native fallback, monitor geometry and failed requests.

## Desktop tests, 17 December

Compared Linux against Windows main at 2315d92, including Preview.cs and Shortcuts.cs. Windows was reviewed through its source and reference PNGs. No Windows binary ran in this environment.

| Environment | Latest result |
|---|---|
| Xvfb X11, 1440 × 900 | 35/35 passed separately at 100%, 125%, 150% and 200%. Native pixel dimensions checked against X root geometry. The package started with --background. Ctrl+Shift+4 opened capture, Esc dismissed it, a second capture via --fullscreen and Ctrl+S produced a PNG, and --quit stopped the process. |
| GNOME 51.1 Wayland | 33 passed with two X11 skips. Synthetic editing, inline text, menus, keyboard navigation and settings passed. Direct Qt capture returned an empty image. The earlier interactive probe timed out. Full-desktop portal capture now passes. Clipboard import was simulated. Qt occasionally logged text input focus warnings. |
| Sway 1.12, headless | With the app disconnected from D-Bus, grim and swaymsg captured a 640 × 400 region, 464 × 322 window and 1280 × 800 monitor, full desktop and previous selection. A compositor binding for Ctrl+Shift+4 ran frameink gui against the background instance. Ctrl+A and Ctrl+S produced a verified 1280 × 800 PNG. The virtual keyboard occasionally logged a focus warning. |
| Plasma and Hyprland | Portal routing tested with simulated responses. No live session on either desktop. |
| GNOME X11, Cinnamon, Xfce, MATE, LXQt, Budgie, COSMIC | No real desktop session tested. |

Seven additional routing, fallback, geometry and helper tests passed. The isolated portal test verified success, cancellation and Request.Close. X11 tests read the clipboard from a second process while FrameInk remained running. GNOME Wayland stores shortcuts in desktop settings. An isolated dconf test verified registration, duplicate prevention, conflict handling and removal while preserving unrelated shortcuts. The three Windows bindings were read back from GNOME. Running the registered region command produced a Screenshot portal call and corresponding Response. Physical key delivery on GNOME remains unverified. Other compositors may require their own window picker. Physical mixed-DPI displays, other tray providers and clipboard persistence after exit remain unverified.

## Editing and performance

The regression suite checks explicit window capture, eight resize handles, Esc handling, keyboard navigation, inline bilingual text, independent colors, style menus, shortcut recording and conflict handling, save cancellation, preview recovery and export locking. The packaged X11 editor received keyboard and pointer input on a white test image. Its exported PNG contained opaque black at the overlap of a redaction and a later highlight, yellow outside the mask, and rendered text.

The earlier synthetic 3840 × 2160 stress run completed 20 sessions of 50 rapid edits in 46.6 seconds. Peak RSS was 185232 KiB after session 1, 186436 after 10 and 188996 after 20. Pending work coalesces. This measures batch completion with synthetic input. It does not establish physical 4K capture latency.

## Reproduction

Run `python linux/test_app.py` in an isolated graphical session, `python linux/test_capture.py`, `dbus-run-session -- python linux/test_portal.py` and `QT_QPA_PLATFORM=offscreen python linux/stress.py`. Set FRAMEINK_PRIVATE_DISPLAY=1 only in a disposable X11 session to enable clipboard ownership tests. With the portable build present, run `xvfb-run -a bash linux/test_binary.sh` and `xvfb-run -a -s "-screen 0 1440x900x24" bash linux/test_markup.sh`. Sway testing uses `dbus-run-session -- bash linux/test_sway.sh` with sway, grim, wtype and the Python environment on PATH.

## Visual comparison

The dark annotation toolbar measures 1230 × 68 at 100% scale. The previous Windows comparison informed the colors and shapes. The background mode and selection flow intentionally differ from the Windows panel.

These are Qt widget captures with synthetic content. They contain no user desktop imagery.

![Annotation](images/linux-toolbar.png)

[Initial screen](images/linux-panel.png) · [Drag selection](images/linux-selection.png) · [X11 settings](images/linux-settings-x11.png) · [Wayland settings](images/linux-settings.png)

## Distribution checks

The archive was extracted into a temporary home, registered, launched and unregistered. The command, icon and desktop entry were removed. The Debian payload launched after dpkg-deb extraction on Fedora. A real apt installation and removal remain outstanding. AppImage extract-and-run passed after fixing runtime header preservation. FUSE mounting remains unverified. SHA-256 verification passed for all three final artifacts.

The local Fedora development build referenced glibc 2.44. Release packaging uses the Ubuntu CI bundle and calculates the Debian libc6 dependency from the bundled ELF files. See [installation and build instructions](../linux/README.md).
