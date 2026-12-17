#!/bin/bash
set -eu
export XDG_RUNTIME_DIR=$(mktemp -d)
export XDG_CONFIG_HOME="$XDG_RUNTIME_DIR/config"
export HOME="$XDG_RUNTIME_DIR"
export DBUS_SESSION_BUS_ADDRESS="unix:path=$HOME/no-session-bus"
app="$PWD/dist/frameink/frameink"
"$app" &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
for i in {1..50}; do
    [[ -S "$XDG_RUNTIME_DIR/frameink-v1.sock" ]] && break
    sleep .1
done
test -S "$XDG_RUNTIME_DIR/frameink-v1.sock"
sleep 1
if xdotool search --onlyvisible --pid "$pid"; then echo "Unexpected startup window"; exit 1; fi
"$app"
sleep .6
if xdotool search --onlyvisible --pid "$pid"; then echo "Unexpected repeat launch window"; exit 1; fi
xdotool key ctrl+shift+4
xdotool search --sync --onlyvisible --pid "$pid" >/dev/null
xdotool key Escape
sleep .4
"$app" --fullscreen
sleep 2
xdotool key ctrl+s
for i in {1..50}; do
    if find "$HOME" -name 'FrameInk-*.png' | grep -q .; then
        "$app" --quit
        wait "$pid"
        exit 0
    fi
    sleep .1
done
exit 1
