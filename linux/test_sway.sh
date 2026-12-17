#!/bin/bash
# Run from the repository root with sway, grim, wtype and the project Python on PATH.
set -euo pipefail
export XDG_RUNTIME_DIR=$(mktemp -d) HOME=$(mktemp -d)
export XDG_CURRENT_DESKTOP=sway XDG_SESSION_TYPE=wayland QT_QPA_PLATFORM=wayland
export WLR_BACKENDS=headless WLR_RENDERER=pixman WLR_LIBINPUT_NO_DEVICES=1
export XDG_CONFIG_HOME="$HOME/config-dir" XDG_DATA_HOME="$HOME/data"
unset DISPLAY WAYLAND_DISPLAY SWAYSOCK
printf 'xwayland disable\noutput HEADLESS-1 mode 1280x800\n' > "$HOME/config"
sway -c "$HOME/config" > "$HOME/log" 2>&1 &
server=$!
trap 'if [[ -n "${app:-}" ]]; then kill "$app" 2>/dev/null || true; fi; kill "$server" 2>/dev/null || true' EXIT
for i in {1..50}; do
    WAYLAND_DISPLAY=$(find "$XDG_RUNTIME_DIR" -name 'wayland-*' -type s -printf '%f' | head -1)
    SWAYSOCK=$(find "$XDG_RUNTIME_DIR" -name 'sway-ipc*' -type s | head -1)
    if [[ -n "$WAYLAND_DISPLAY" && -n "$SWAYSOCK" ]]; then break; fi
    sleep .1
done
test -n "$WAYLAND_DISPLAY" && test -n "$SWAYSOCK" || { tail "$HOME/log"; exit 1; }
export WAYLAND_DISPLAY SWAYSOCK FRAMEINK_PRIVATE_DISPLAY=1
export DBUS_SESSION_BUS_ADDRESS=unix:path="$HOME/no-bus"
timeout 30 python linux/test_sway.py
swaymsg "bindsym Ctrl+Shift+4 exec '$PWD/dist/frameink/frameink' gui"
dist/frameink/frameink --background &
app=$!
sleep 1
wtype -M ctrl -M shift -k 4 -m shift -m ctrl
sleep 2
wtype -M ctrl -k a -m ctrl
wtype -s 300 -M ctrl -s 100 -k s -s 200 -m ctrl -s 300
for i in {1..50}; do
    saved=$(find "$HOME" -name 'FrameInk-*.png' -print -quit)
    if [[ -n "$saved" ]]; then
        python -c 'import sys; from PIL import Image; im=Image.open(sys.argv[1]); assert im.size==(1280,800); im.verify()' "$saved"
        echo "Sway packaged PNG passed"
        break
    fi
    sleep .1
done
test -n "$saved"
if command -v wl-paste >/dev/null; then
    sleep .4
    dist/frameink/frameink --fullscreen
    sleep 1
    wtype -M ctrl -s 100 -k c -m ctrl
    sleep .5
    swaymsg -t get_tree | grep -F 'FrameInk — Clipboard' >/dev/null
    wl-paste --type image/png > "$HOME/copy.png"
    python -c 'import sys; from PIL import Image; im=Image.open(sys.argv[1]); assert im.size==(1280,800); im.verify()' "$HOME/copy.png"
    sleep 3
    tree=$(swaymsg -t get_tree)
    [[ "$tree" != *"FrameInk — Clipboard"* ]]
    echo "Sway clipboard PNG and copy confirmation passed"
fi
