<img align="right" width="88" src="docs/images/icon.png" alt="FrameInk icon">

# FrameInk

**Windows 11 x64 · English / Русский**

Capture a region, window or screen. Add arrows, numbered steps and redactions directly over the frozen desktop, then copy the result or save a PNG.

**[Download portable EXE](https://github.com/RageGen/FrameInk/releases/latest/download/FrameInk-Portable.exe)** · [Windows installer](https://github.com/RageGen/FrameInk/releases/latest/download/FrameInk-Setup.exe) · [Release notes](https://github.com/RageGen/FrameInk/releases/latest) · [Build from source](#build-and-test)

## First capture

![Capture toolbar with region, window, monitor, previous selection, magnifier and guides](docs/images/panel.png)

1. Run `FrameInk-Portable.exe` directly, or use the installer for a Start menu shortcut. Exit any running copy from the notification area before switching editions.
2. Drag to select an area or click a highlighted window. Press **Esc** to discard the selection and its edits. Press **Esc** again to leave capture mode.
3. Press **Ctrl+C** to copy or **Ctrl+S** to save. The first save creates `Pictures\FrameInk` unless you chose a different folder.

Left-click the tray icon for another capture. Right-click for capture modes, Settings or Exit. To uninstall the installed edition, run Setup again and choose **No** at the update prompt.

## Customize shortcuts

Open **Settings** from the tray or press **Ctrl+,** during capture. Click the current shortcut and press a new combination with Ctrl or Alt, or a function key such as F8. Esc stops recording. Delete or **Disable** turns off a shortcut while keeping the capture mode in the tray. **Restore defaults** resets all three bindings. Resolve duplicate or unavailable shortcuts before saving.

## Capture controls

| Shortcut | Action |
| --- | --- |
| **Ctrl+Shift+4** | Select a region. Press Enter for a centered selection. |
| **Ctrl+Shift+5** | Choose a visible window |
| **Ctrl+Shift+6** | Choose a monitor |
| 1 / 2 / 3 | Switch between region, window and monitor before selecting |
| Space / ~ | Select all screens / active monitor |
| L | Reuse the last selection on a fresh capture |
| 4 | **Sections** highlights panes and buttons inside a window. Click one or drag a custom rectangle to capture immediately. |
| C | Switch between Region and Sections during capture, or toggle control snapping in the editor |
| U | **Multi** keeps several rectangles for one combined screenshot |
| Z / G / F1 | Toggle magnifier / guides / panel |
| Shift + drag | Draw a square |
| Arrow keys / Shift + arrows | Move / resize a selection. Add Ctrl for ten-pixel increments. |
| Tab / Space | Focus / activate a toolbar control |

## Select several sections

For a single pane, press **4** and click it. The normal editor opens on release without confirmation.

For several panes in one screenshot, press **U** or choose **Multi**. Click panes or drag to add rectangles. To divide an existing selection, press **U** before adding annotations.

- **Shift + click** splits a rectangle vertically at the pointer. **Ctrl + click** splits it horizontally.
- Drag inside a rectangle to move it or drag its bottom-right corner to resize. Right-click a section to remove it.
- Press **Enter** or choose **Multi** again to annotate. Click with Blur or another area tool to fit that section. Press **Esc** to return to the section layout and discard edits.
- Copy or save creates one image that preserves the layout. Gaps are filled with opaque dark pixels. **L** reuses the layout on a fresh capture.

## Mark up and share

![Editor with drawing, color, step, blur, redaction, history and export controls](docs/images/toolbar.png)

| Key | Tool |
| --- | --- |
| M | Move the crop, or drag its bottom-right handle to resize |
| A / L | Arrow / line |
| R / E | Rectangle / ellipse |
| T / H | Text / highlight. Press Enter to finish text. |
| S | Place the next numbered marker, starting at 1 |
| B / P / D | Blur / pixelate / redact |
| Ctrl+Z / Ctrl+Y | Undo / redo |
| Ctrl+C / Ctrl+S / Ctrl+Shift+S | Copy / save / save as |

**Click to fit.** Select Blur, Pixelate, Highlight, Redact, Box or Ellipse. Hover to preview the target and click to apply the tool within the crop. Drag to draw your own area. Press **Ctrl+Z** to undo.

Use **Sections** during capture or **Controls** while editing to target the deepest visible native Windows control under the pointer. Press **1** during capture to restore ordinary region selection. Custom-drawn apps may expose only a single surface. In that case, use Region mode and drag.

**Ink** and **Marker** select independent colors for new strokes and highlights. **Style** changes stroke width, blur radius or pixel size. Markup moves with the crop.

> [!IMPORTANT]
> Use **Redact** for confidential details. It paints opaque black over the final output. Blur and pixelation can leave text recognizable. Check placement before sharing.

Window captures include anything covering the window. Protected content may appear blank. Captures stay in memory until exported. Windows clipboard history or synchronization may retain copies. Both editions store preferences in `HKCU\Software\FrameInk`.

## Settings and language

Press **Ctrl+,** during capture or open Settings from the tray. Choose shortcuts, a PNG folder, a capture delay, notifications and a Midnight, Light or System theme.

**Settings → Language** offers System default, English and Русский. The default follows the Windows display language at launch and falls back to English.

**Настройки → Язык** позволяет выбрать «Как в Windows», English или Русский. Нажмите «Сохранить», чтобы применить изменения.

## Build and test

Use Windows 11 x64 with an interactive desktop, PowerShell 7, and the .NET Framework 4.x compiler at `%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe`. The native build uses Rust for the `x86_64-pc-windows-gnu` host. Put `rustc.exe` on PATH or provide it at `toolchain/bin/rustc.exe`. The project uses no external crates or NuGet packages.

Run from the repository root in PowerShell.

```powershell
rustc -Vv
./scripts/Test-Cycle.ps1
```

The test cycle calls `scripts/build.ps1`, tests both editions, compares their PNG output, and verifies packages. Run `./scripts/build.ps1` alone to skip the additional package checks. See [Testing guide](docs/TESTING.md) for manual checks and `build/test-report.json` for local results after a run.

| Generated file | Purpose |
| --- | --- |
| `dist/FrameInk-Portable.exe` | Single-file portable edition |
| `dist/FrameInk-Portable.zip` | Portable EXE and license |
| `dist/FrameInk-Setup.exe` | Per-user installer for the Rust-backed edition |

## Repository layout

| Directory | Contents |
| --- | --- |
| [src/app](src/app) | Windows Forms app, capture overlay and annotation toolbar |
| [src/core](src/core) | Rust editing history, geometry and pixel effects |
| [src/portable](src/portable) | Managed implementation for the standalone executable |
| [src/shared](src/shared) | English and Russian strings and version metadata |
| [src/installer](src/installer) | Per-user installation and removal |
| [tools](tools) | Icon generator |
| [scripts](scripts) | Build, test and package verification scripts |
| [tests](tests) | Integration and stress tests |
| [docs](docs) | Test plan and manual acceptance checks |

## License

Copyright © 2026 RageGen. [GNU GPL version 3 only](LICENSE) (`GPL-3.0-only`).
