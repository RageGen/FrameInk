// Run from the repository root with gjs tools/render-linux-icons.js.
const Cairo = imports.cairo;
const Rsvg = imports.gi.Rsvg;
const art = Rsvg.Handle.new_from_file('linux/icon.svg');
for (const size of [16, 22, 24, 32, 36, 48, 64, 72, 96, 128, 192, 256, 512]) {
    const surface = new Cairo.ImageSurface(Cairo.Format.ARGB32, size, size);
    const viewport = new Rsvg.Rectangle({x: 0, y: 0, width: size, height: size});
    art.render_document(new Cairo.Context(surface), viewport);
    surface.writeToPNG('linux/icons/' + size + '.png');
}
