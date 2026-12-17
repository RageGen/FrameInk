#!/bin/sh
set -eu
cd "$(dirname "$0")"
data="${XDG_DATA_HOME:-$HOME/.local/share}"
link="$HOME/.local/bin/frameink"
if [ "$(readlink "$link" || true)" != "$PWD/frameink" ]; then
    echo "This copy is not registered." >&2
    exit 1
fi
rm -f "$link"
icon="$data/icons/hicolor/scalable/apps/io.github.RageGen.FrameInk-launcher.svg"
desktop="$data/applications/frameink.desktop"
for file in icons/*.png; do
    size=$(basename "$file" .png)
    target="$data/icons/hicolor/${size}x${size}/apps/io.github.RageGen.FrameInk-launcher.png"
    if cmp -s "$file" "$target"; then rm -f "$target"; fi
done
if cmp -s icon.svg "$icon"; then
    rm -f "$icon"
    if command -v gtk-update-icon-cache >/dev/null; then
        gtk-update-icon-cache -f -t "$data/icons/hicolor" || true
    fi
fi
if sed "s|^Exec=frameink|Exec=\"$HOME/.local/bin/frameink\"|" frameink.desktop | cmp -s - "$desktop"; then
    rm -f "$desktop"
fi
dir=$(xdg-user-dir DESKTOP 2>/dev/null || printf '%s/Desktop' "$HOME")
if [ -n "$dir" ] && [ "$dir" != "$HOME" ] && [ -f "$dir/FrameInk.desktop" ] && [ ! -L "$dir/FrameInk.desktop" ] &&
    sed "s|^Exec=frameink|Exec=\"$HOME/.local/bin/frameink\"|;s|^Icon=io.github.RageGen.FrameInk-launcher$|Icon=$icon|" frameink.desktop | cmp -s - "$dir/FrameInk.desktop"; then
    rm -f "$dir/FrameInk.desktop"
fi
