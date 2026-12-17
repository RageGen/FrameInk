#!/bin/sh
set -eu
cd "$(dirname "$0")"
test -x ./frameink
data="${XDG_DATA_HOME:-$HOME/.local/share}"
mkdir -p "$HOME/.local/bin" "$data/applications" "$data/icons/hicolor/scalable/apps"
ln -sfn "$PWD/frameink" "$HOME/.local/bin/frameink"
icon="$data/icons/hicolor/scalable/apps/io.github.RageGen.FrameInk-launcher.svg"
install -m644 icon.svg "$icon"
for file in icons/*.png; do
    size=$(basename "$file" .png)
    install -Dm644 "$file" "$data/icons/hicolor/${size}x${size}/apps/io.github.RageGen.FrameInk-launcher.png"
done
if command -v gtk-update-icon-cache >/dev/null; then
    gtk-update-icon-cache -f -t "$data/icons/hicolor" || true
fi
entry=$(mktemp "$data/applications/.frameink.XXXXXX")
sed "s|^Exec=frameink|Exec=\"$HOME/.local/bin/frameink\"|" frameink.desktop > "$entry"
chmod 644 "$entry"
mv -f "$entry" "$data/applications/frameink.desktop"
if [ "${1:-}" = --desktop ]; then
    dir=$(xdg-user-dir DESKTOP 2>/dev/null || printf '%s/Desktop' "$HOME")
    [ -n "$dir" ] && [ "$dir" != "$HOME" ] || { echo "Desktop folder disabled" >&2; exit 1; }
    mkdir -p "$dir"
    target="$dir/FrameInk.desktop"
    # Recognize earlier FrameInk launchers without overwriting customized files.
    matches_launcher() {
        sed "s|^Icon=.*|Icon=$1|" "$data/applications/frameink.desktop" | cmp -s - "$target"
    }
    if [ -L "$target" ] || { [ -e "$target" ] &&
        ! matches_launcher "$data/icons/hicolor/scalable/apps/io.github.RageGen.FrameInk.svg" &&
        ! matches_launcher "io.github.RageGen.FrameInk" &&
        ! matches_launcher "$icon" && ! matches_launcher "frameink" &&
        ! matches_launcher "$data/icons/hicolor/128x128/apps/frameink.png" &&
        ! cmp -s "$data/applications/frameink.desktop" "$target"; }; then
        echo "Existing shortcut left unchanged: $target" >&2
        exit 1
    fi
    sed "s|^Icon=io.github.RageGen.FrameInk-launcher$|Icon=$icon|" "$data/applications/frameink.desktop" > "$target"
    chmod 755 "$target"
    gio set "$target" metadata::custom-icon "file://$icon" 2>/dev/null || true
    gio set "$target" metadata::trusted true 2>/dev/null || echo "Allow launching from the desktop shortcut menu."
fi
