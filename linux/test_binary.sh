#!/bin/bash
set -eu
export XDG_RUNTIME_DIR=$(mktemp -d)
export XDG_CONFIG_HOME="$XDG_RUNTIME_DIR/config"
export HOME="$XDG_RUNTIME_DIR"
app="$PWD/dist/frameink/frameink"
"$app" &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
xdotool search --sync --onlyvisible --name '^FrameInk$' >/dev/null
"$app" --fullscreen
sleep 2
xdotool key ctrl+s
for i in {1..50}; do
    if find "$HOME" -name 'FrameInk-*.png' | grep -q .; then
        exit 0
    fi
    sleep .1
done
exit 1
