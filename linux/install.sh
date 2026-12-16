#!/bin/sh
set -eu
cd "$(dirname "$0")"
test -x ./frameink
data="${XDG_DATA_HOME:-$HOME/.local/share}"
mkdir -p "$HOME/.local/bin" "$data/applications" "$data/icons/hicolor/256x256/apps"
ln -sfn "$PWD/frameink" "$HOME/.local/bin/frameink"
install -m644 icon.png "$data/icons/hicolor/256x256/apps/frameink.png"
sed "s|^Exec=frameink|Exec=\"$HOME/.local/bin/frameink\"|" frameink.desktop > "$data/applications/frameink.desktop"
