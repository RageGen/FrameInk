<img align="right" width="88" src="linux/icon.png" alt="FrameInk">

# FrameInk for Linux

Capture and annotate screenshots on X11 and Wayland. FrameInk runs in the background until you start a capture. Drag to select an area, draw on the frozen image, then copy it or save a PNG. The interface is available in English and Russian.

**[Download Linux v1.1](https://github.com/RageGen/FrameInk/releases/tag/linux-v1.1)** · [Installation and shortcuts](linux/README.md) · [Compatibility and test results](docs/LINUX-1.1-TESTING.md) · [Windows edition](https://github.com/RageGen/FrameInk/tree/main)

![FrameInk annotation toolbar](docs/images/linux-toolbar.png)

## First capture

Extract the portable x86-64 archive, then run the following commands in the extracted folder.

```sh
cd frameink
./frameink gui
```

1. Allow desktop capture if your compositor asks. Drag to select an area or press **Ctrl+A** for the full desktop.
2. Add arrows, shapes, text, highlights or numbered steps. Use **Shift+D** for opaque redaction. Blur and pixelation can leave sensitive information readable.
3. Press **Ctrl+C** to copy, **Ctrl+S** to save in Pictures/FrameInk or **Ctrl+Shift+S** to choose a file.

Running `./frameink` without arguments starts quietly. Use the tray menu or `./frameink config` to open settings. Run `./install.sh` to register the app for your account. Add `--desktop` for a desktop shortcut.

## Capture by keyboard

| Desktop | Setup |
| --- | --- |
| GNOME Wayland | In Settings, save the Capture shortcut to register **Ctrl+Shift+4** with GNOME. |
| Other Wayland desktops | Bind the full path to the executable followed by `gui` in desktop keyboard settings. |
| X11 | Press **Ctrl+Shift+4** while FrameInk is running. Change the binding in Settings. |

A tray extension is optional. Window selection and individual monitor capture depend on the desktop. See the [Linux guide](linux/README.md) for portal setup, capture commands and uninstall instructions.

## Editing

Press **P** for pencil, **A** for arrow, **T** for text or **N** for numbered steps. Right-click to choose a color. Scroll to change size. **Space** opens the object list. **Ctrl+Z** undoes a change and **Ctrl+Shift+Z** redoes it.

**Ctrl+Backspace** clears the selection while keeping annotations anchored to the image. **Esc** leaves the active tool or closes capture.

[Settings screenshot](docs/images/linux-settings.png) · [Selection screenshot](docs/images/linux-selection.png) · [Build from source](linux/README.md) · [GPL-3.0 license](LICENSE)
