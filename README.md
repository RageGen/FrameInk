# FrameInk for Windows 11 x64

FrameInk is a Windows screenshot tool with an on-screen editor. Capture a rectangle, window, monitor or full desktop, then annotate, redact, copy or save a PNG. The interface supports English and Russian.

**[Download portable EXE](https://github.com/RageGen/FrameInk/releases/latest/download/FrameInk-Portable.exe)** · [Installer](https://github.com/RageGen/FrameInk/releases/latest/download/FrameInk-Setup.exe) · [All downloads](https://github.com/RageGen/FrameInk/releases/latest)

## Run

Build from source using the instructions below or use a compiled release. Run `FrameInk-Portable.exe` by itself on Windows 11 x64. It uses Windows .NET Framework and stores settings in the same user registry key as the installed edition. No Ink.dll is extracted or needed. Alternatively, run FrameInk-Setup.exe for a per-user Start menu shortcut. Run setup again and choose No to uninstall. Exit from the tray before updating or uninstalling.

Launch starts a region capture. Esc clears the selection and its edits, returning to the selection toolbar on the same frozen screen. Esc from the toolbar closes the overlay and leaves FrameInk in the notification area. Left-click the tray icon for another region. Right-click for all modes, shortcut and PNG folder settings, or Exit.

| Shortcut | Action |
| --- | --- |
| Ctrl+Shift+4 | Hover and click a window, drag a custom region, or press Enter for a centered selection |
| Ctrl+Shift+5 | Click a visible window |
| Ctrl+Shift+6 | Click a monitor |
| Arrows / Shift+arrows | Move / resize from the bottom right. Add Ctrl for 10 pixels. Select Move first if a button has focus. |
| Tab / Space | Focus / activate toolbar buttons |
| Ctrl+Z / Ctrl+Y | Undo / redo markup |
| Ctrl+C | Copy and close |
| Ctrl+S / Ctrl+Shift+S | Save timestamped PNG to Pictures\FrameInk (created on first save) or configured folder / Save As |

Drag with Move to reposition the crop or drag the blue bottom-right handle to resize. Markup stays relative to the crop. Click with Text, type, and press Enter to finish or Escape to discard the entire selection. Redact paints opaque black over all other edits on export. Check the final placement before sharing. The toolbar is excluded from output.

Captures stay in memory until exported. Windows clipboard history or synchronization may retain copied content. Preferences are stored under HKCU\Software\FrameInk. Window capture crops the visible desktop, including any overlapping content. Protected surfaces may appear blank. No background recording, upload or capture history.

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

## Editor

Open Settings from the toolbar or tray, or press Ctrl+, during capture. Theme changes preview immediately. Save changes applies them and Cancel restores the previous theme. Choose Midnight, Light or System for the theme. Choose a capture delay of 0 to 10 seconds, configure notifications, or change drawing and effect defaults. The Ink and Marker swatches on the edit toolbar set independent colors for shapes and highlights. Changes affect new marks only. The Style button appears for shapes, Blur and Pixelate. Changes apply to future marks.

| Key | Tool |
| --- | --- |
| M | Move |
| A / L | Arrow / Line |
| R / E | Rectangle / Ellipse |
| T / H | Text / Highlight |
| S | Click to place 1, 2, 3 and so on using the Ink color. Each capture starts at 1. |
| B / P | Blur / Pixelate |
| D | Solid redaction |

Drag over the image and release to apply an effect. Use Ctrl+Z to undo. Blur and Pixelate can leave details recognizable. Use Redact to cover sensitive information. On smaller screens, hover over an icon for its tool name.

Exit any older version in the notification area before opening the updated app. Only the installer edition requires FrameInk.exe and Ink.dll together.

## Selection panel

Before selecting, switch between Region (1), Window (2), and Monitor (3). Press Space for all screens, tilde for the active monitor, or L to select the previous rectangle on a fresh capture. Last region remembers only coordinates while FrameInk is running.

Toggle the magnifier with Z, crosshair guides with G and the panel with F1. Hold Shift while dragging for a square. The panel hides when drawing starts. Review and annotate after selection, then copy or save as usual.

## Language / Язык

Settings → Language → System default, English or Русский. Save changes to apply. System default follows the Windows display language at launch and uses English when Russian is not selected in Windows. Windows dialogs follow Windows language settings.

Настройки → Язык → Как в Windows, English или Русский. Нажмите «Сохранить». По умолчанию при запуске используется язык интерфейса Windows. Если Windows использует другой язык, кроме русского и английского, приложение откроется на английском.

## License

Copyright © 2026 RageGen. FrameInk is distributed under the [GNU General Public License version 3.0 only](LICENSE) (SPDX identifier `GPL-3.0-only`).
