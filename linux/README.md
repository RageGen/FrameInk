# FrameInk for Linux

Opening FrameInk starts it quietly in the background. Use the tray’s Capture action, Ctrl+Shift+4 or `frameink gui` to take a screenshot. The desktop may request permission first. The editing toolbar appears after selection. Closing or saving returns FrameInk to the background. New profiles use Midnight colors with the magnifier on and guides off.

Extract the x86-64 archive on a Linux desktop with compatible system libraries. Run `./frameink` inside the extracted directory. Keep the directory together. Optional `./install.sh` registers a per-user launcher and command. Use `./install.sh --desktop` to add a desktop shortcut too. Keep ~/.local/bin on PATH. Run without sudo.

For source builds use Python 3.12 in a virtual environment, install with `pip install -r linux/requirements.txt`, then run `python linux/frameink.py`. Run `python linux/test_app.py` in an isolated graphical session. See the Linux workflow for native build dependencies.

## Tray and desktop icons

FrameInk stays in the tray while running. Copying shows a brief on-screen confirmation. Save confirmations use the desktop notification service through `notify-send` (libnotify on Fedora, libnotify-bin on Debian). A tray message or tooltip is used when the service is unavailable. Disable confirmations in Settings. Open its menu for Capture, Paste, Settings and Quit. On GNOME enable AppIndicator and KStatusNotifierItem Support to see the tray icon. The application grid uses PNGs rendered directly from the SVG at 13 sizes, including 96 and 192 pixels. The desktop shortcut uses the SVG. To regenerate the PNGs, run `gjs tools/render-linux-icons.js` from the repository root. The application and AppImage use a 1024 × 1024 PNG rendered from the same vector source. The Desktop folder shortcut requires a desktop icon provider such as Desktop Icons NG to appear on the wallpaper. The application menu and keyboard shortcuts work independently.

## Capture by hotkey

On GNOME Wayland, open `frameink config`, choose **Restore defaults** and **Save changes**. FrameInk registers Ctrl+Shift+4 for capture. Saving this setting leaves existing window and monitor bindings unchanged. On other Wayland desktops assign the full path to the executable followed by `--region`, `--window` or `--monitor` in the desktop keyboard settings.

On X11 the default shortcut is Ctrl+Shift+4 while FrameInk is running. To have it ready at login, add `frameink --background` to your desktop’s startup applications. This command opens no windows. Use the installed desktop icon’s context menu or `frameink config` for settings and `frameink --quit` to exit when idle.

## Desktop integration

* FrameInk requests one desktop image from xdg-desktop-portal, then runs its own selection and annotation tools. Use a Screenshot backend for your desktop. Plasma no longer needs Spectacle. On one monitor, Monitor opens the whole screen directly. On several monitors, select one in the frozen desktop. If FrameInk cannot identify individual windows, Window opens the desktop picker.
* When the portal is unavailable, FrameInk can grab X11 directly or use `grim` on supported Wayland compositors. On Sway, install `swaymsg` for native window targeting. FrameInk never retries a rejected or cancelled portal request with another backend. A desktop portal may retain an unedited screenshot.
* Use `FRAMEINK_BACKEND=x11 frameink` to start a fresh instance in direct X11 mode or `FRAMEINK_BACKEND=portal frameink` to disable fallback. On Wayland, an X11 override cannot capture the native desktop.
* Run `frameink --cancel` to withdraw a pending request. Portal requests time out after 15 seconds. Use `frameink --paste` to edit the clipboard image. `frameink config` opens settings.
* Assign `frameink --region`, `--window`, `--monitor`, `--fullscreen` or `--last` in Wayland desktop keyboard settings. A tray extension is optional.
* On X11 including Xfce, Cinnamon, MATE, LXQt and Budgie, use the built-in shortcut recorder and window or monitor hover selection. Shortcuts require a running instance. If another app owns a combination, disable it or choose a different one.
* Use `frameink --edit file.png` to annotate an existing image. Press F1 to hide the toolbar. Ctrl+Backspace clears the selection. Ctrl+C copies and Ctrl+S saves. Keep FrameInk running for clipboard ownership. Only opaque redaction is intended for concealing sensitive information.

These are integration targets. The automated checks use virtual X11 and Weston sessions. They do not certify individual desktop versions, mixed-scale monitors or permission dialogs.

This Linux port uses the repository GPL-3.0 license. Qt and PySide are dynamically loaded from the bundle.

## Capture and editing controls

Drag to select an area. The toolbar appears after release. Ctrl+A selects the entire desktop. Ctrl+C or Ctrl+S without a selection exports the full image. Ctrl+Backspace clears the crop and keeps drawings in place. Esc leaves the active tool, object or panel before closing. Ctrl+Q closes directly.

Press S to select and move objects or drag empty space to move the crop. Ctrl+M moves the crop even over a drawing. Drag a handle with Shift for symmetric resizing or Ctrl to preserve proportions. Arrow keys move the selection. Shift+arrows resize it and Ctrl+Shift+arrows resize symmetrically.

Use P for pencil, A for arrow, L for line, R for rectangle, C for ellipse, M for highlighter, N for numbered markers, B for pixelation, Shift+B for blur and Shift+D for opaque redaction. T adds multiline text. Ctrl+Enter finishes it. Double-click existing text to edit it.

Right-click for colors, use G to sample a pixel and scroll to change size. Space shows the object list. Delete removes the selected object. Ctrl+Z undoes and Ctrl+Shift+Z or Ctrl+Y redoes. Z toggles magnification and Shift+G toggles guides. Ctrl+, opens settings. On X11 click a shortcut to record, press Esc to stop recording or Delete to disable it.

## Linux 1.1 downloads

Download the [Linux v1.1 release](https://github.com/RageGen/FrameInk/releases/tag/linux-v1.1) for x86-64. The release bundle is built on Ubuntu 22.04. Use the source installation on older systems. Exit the previous version before switching builds.

* For the portable archive run `tar xf FrameInk-v1.1-linux-x86_64.tar.gz`, then `cd frameink` and `./frameink`. Run `./uninstall.sh` from the same directory to unregister this copy before moving or deleting it. Settings and screenshots are retained.
* For the AppImage run `chmod +x FrameInk-v1.1-linux-x86_64.AppImage`, then `./FrameInk-v1.1-linux-x86_64.AppImage`. If FUSE is unavailable, append `--appimage-extract-and-run`. Delete the AppImage to remove it.
* On a compatible Debian-based desktop run `sudo apt install ./frameink_1.1-1_amd64.deb`. Remove with `sudo apt remove frameink`. The Debian package was tested after extraction. A full apt installation remains unverified.
* Compare downloads with `sha256sum -c SHA256SUMS --ignore-missing` from the directory containing the checksums.

Choose Move (Ctrl+M) to drag any of eight handles. Right-click Save or press Ctrl+Shift+S for Save As. The Style button adjusts the active stroke, blur radius or pixel size. A pending delayed capture can be cancelled. Cancel save discards the temporary file if requested before the final commit.

To rebuild all formats, install the Python requirements and PyInstaller 6.16.0 in a Python 3.12 environment. Install binutils, dpkg-deb and mksquashfs, set RUNTIME to a verified AppImage type2 runtime for x86-64, and run `bash linux/package.sh` at the repository root. Outputs are in `dist/`. To package a tested CI bundle, extract it to `dist/frameink` and run `bash linux/package.sh --from-bundle`.
