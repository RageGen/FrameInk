# FrameInk for Linux

Extract the x86-64 archive on a Linux desktop with glibc 2.35 or newer. Run `./frameink` inside the extracted directory. Keep the directory together. Optional `./install.sh` registers a per-user launcher and command. Keep ~/.local/bin on PATH. Run without sudo.

For source builds use Python 3.12 in a virtual environment, install with `pip install -r linux/requirements.txt`, then run `python linux/frameink.py`. Run `python linux/test_app.py` in an isolated graphical session. See the Linux workflow for native build dependencies.

## Desktop integration

* GNOME, KDE Plasma, COSMIC and Wayland compositors such as Sway and Hyprland need xdg-desktop-portal and a backend implementing Screenshot. Grant capture in the system prompt. Window and monitor choices depend on the desktop picker. Use Region for a manual crop. The portal may retain the original unedited screenshot. Use your desktop keyboard settings to assign frameink --region, --window, --monitor, --fullscreen or --last. The launcher works without a tray extension.
* On X11 including Xfce, Cinnamon, MATE, LXQt and Budgie, use the built-in shortcut recorder and window or monitor hover selection. Shortcuts require a running instance. If another app owns a combination, disable it or choose a different one.
* Use `frameink --edit file.png` to annotate an existing image. Press F1 to hide the toolbar, Esc to clear the crop and again to exit capture. M moves the crop or resizes from the bottom right. Ctrl+C copies and Ctrl+S saves. Keep FrameInk running for clipboard ownership. Only opaque redaction is intended for concealing sensitive information.

These are integration targets. The automated checks use virtual X11 and Weston sessions. They do not certify individual desktop versions, mixed-scale monitors or permission dialogs.

This Linux port uses the repository GPL-3.0 license. Qt and PySide are dynamically loaded from the bundle.
