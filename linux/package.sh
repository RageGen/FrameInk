#!/bin/bash
# Run from the repository root with the build virtual environment activated.
set -euo pipefail
name=FrameInk-v1.1-linux-x86_64
bundle=dist/frameink
mkdir -p build
if [[ ${1:-} == --from-bundle ]]; then
    test -x "$bundle/frameink"
    cmp "$bundle/README.md" linux/README.md
    cmp "$bundle/icon.png" linux/icon.png
else
    pyinstaller --clean --noconfirm --onedir --collect-submodules Xlib --name frameink \
        --specpath "$PWD/build" --add-data "$PWD/linux/icon.png:." "$PWD/linux/frameink.py"
    cp LICENSE linux/{frameink.desktop,install.sh,uninstall.sh,README.md} linux/icon.png linux/icon.svg "$bundle/"
    cp -R linux/icons "$bundle/"
    python - <<'PY'
import pathlib, shutil, sysconfig
root = pathlib.Path(sysconfig.get_path("purelib"))
for d in root.glob("*.dist-info"):
    shutil.copytree(d, pathlib.Path("dist/frameink/licenses")/d.name)
PY
fi
# Include requirements of bundled native libraries, not just the bootloader.
glibc=$(find "$bundle" -type f -exec readelf -V {} + 2>/dev/null |
    awk '/Name: GLIBC_[0-9]/ { for(i=1;i<=NF;i++) if ($i ~ /^GLIBC_[0-9]/) print substr($i,7) }' |
    sort -Vu | tail -1) || true
[[ "$glibc" =~ ^[0-9]+[.][0-9]+([.][0-9]+)?$ ]] || { echo "Cannot determine glibc requirement" >&2; exit 1; }
echo "Minimum glibc: $glibc"
tar -C dist -czf "dist/$name.tar.gz" frameink
stage=$(mktemp -d "$PWD/build/stage.XXXXXX")
mkdir -p "$stage"/{DEBIAN,opt,usr/bin,usr/share/applications,usr/share/icons/hicolor/scalable/apps}
chmod 755 "$stage"
cp -a "$bundle" "$stage/opt/"
ln -s ../../opt/frameink/frameink "$stage/usr/bin/frameink"
cp linux/frameink.desktop "$stage/usr/share/applications/"
cp linux/icon.svg "$stage/usr/share/icons/hicolor/scalable/apps/io.github.RageGen.FrameInk-launcher.svg"
for file in linux/icons/*.png; do
    size=$(basename "$file" .png)
    install -Dm644 "$file" "$stage/usr/share/icons/hicolor/${size}x${size}/apps/io.github.RageGen.FrameInk-launcher.png"
done
cat > "$stage/DEBIAN/control" <<DEB
Package: frameink
Version: 1.1-1
Section: graphics
Priority: optional
Architecture: amd64
Maintainer: FrameInk contributors <noreply@github.com>
Depends: libc6 (>= $glibc), libgl1, libegl1, libxkbcommon0, libxcb-cursor0, libxkbcommon-x11-0, libdbus-1-3, libfontconfig1
Recommends: xdg-desktop-portal, libnotify-bin
Description: Capture and annotate screenshots with FrameInk
DEB
dpkg-deb --root-owner-group -Zgzip -z4 --build "$stage" dist/frameink_1.1-1_amd64.deb
app=$(mktemp -d "$PWD/build/AppDir.XXXXXX")
chmod 755 "$app"
cp -a "$bundle" "$app/"
cp linux/frameink.desktop "$app/"
cp linux/icon.png "$app/io.github.RageGen.FrameInk-launcher.png"
ln -s io.github.RageGen.FrameInk-launcher.png "$app/.DirIcon"
printf '%s\n' '#!/bin/sh' 'exec "$(dirname "$0")/frameink/frameink" "$@"' > "$app/AppRun"
chmod +x "$app/AppRun"
runtime=${RUNTIME:-build/tools/runtime}
out="dist/$name.AppImage"
cp "$runtime" "$out"
mksquashfs "$app" "$out" -offset "$(stat -c%s "$runtime")" -noappend -all-root -no-progress -comp gzip
dd if="$runtime" of="$out" conv=notrunc status=none
chmod +x "$out"
(cd dist && sha256sum "$name".{tar.gz,AppImage} frameink_1.1-1_amd64.deb > SHA256SUMS)
