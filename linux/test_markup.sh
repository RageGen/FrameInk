#!/bin/bash
# Run on a dedicated 1440 by 900 Xvfb display only.
export HOME=$(mktemp -d) XDG_RUNTIME_DIR=$(mktemp -d) QT_QPA_PLATFORM=xcb
unset WAYLAND_DISPLAY
set -eu
export XDG_CONFIG_HOME="$HOME/config"
python -c 'import os;from PIL import Image;Image.new("RGB",(1440,900),"white").save(os.environ["HOME"]+"/input.png")'
dist/frameink/frameink --edit "$HOME/input.png" >"$HOME/app.log" 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
sleep 1
xdotool key shift+d mousemove 300 300 mousedown 1 mousemove 500 440 mouseup 1
sleep .3
xdotool key h mousemove 220 240 mousedown 1 mousemove 650 550 mouseup 1
sleep .3
xdotool key t mousemove 700 300 click 1
sleep .25
xdotool type 'FrameInk'
xdotool key ctrl+Return
sleep .2
xdotool key ctrl+s
sleep 1
cat "$HOME/app.log"
python - <<'PY'
from PIL import Image
from pathlib import Path
img=Image.open(next(Path.home().rglob("FrameInk-*.png"))).convert("RGB")
print(img.size,img.getpixel((400,350)),img.getpixel((550,400)))
assert img.size==(1440,900)
assert img.getpixel((400,350))==(0,0,0)
assert img.getpixel((550,400))!=(255,255,255)
assert len(img.crop((690,290,870,360)).getcolors(10000))>1
print("Redaction, highlight and text pixels verified")
PY
