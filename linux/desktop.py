"""Desktop integration for FrameInk."""
import asyncio
import uuid
from urllib.parse import urlsplit, unquote
from PySide6.QtCore import QSocketNotifier, QThread, Signal, QRect
from PySide6.QtGui import QImage, QPainter, QGuiApplication


def snapshot():
    screens = QGuiApplication.screens()
    bounds = QRect()
    for screen in screens:
        bounds |= screen.geometry()
    image = QImage(bounds.size(), QImage.Format.Format_RGB32)
    image.fill(0)
    monitors = []
    with QPainter(image) as painter:
        for screen in screens:
            rect = screen.geometry().translated(-bounds.topLeft())
            monitors.append(rect)
            grab = screen.grabWindow(0)
            if grab.isNull():
                raise RuntimeError("X11 capture failed")
            painter.drawPixmap(rect, grab)
    return image, monitors


def windows():
    from Xlib import display, X
    connection = display.Display()
    try:
        root = connection.screen().root
        prop = root.get_full_property(connection.intern_atom("_NET_CLIENT_LIST_STACKING"), X.AnyPropertyType)
        items = ([connection.create_resource_object("window", int(i)) for i in prop.value]
                 if prop else root.query_tree().children)
        result = []
        for win in reversed(items):
            try:
                if win.get_attributes().map_state == X.IsViewable:
                    geo = win.get_geometry()
                    p = root.translate_coords(win, 0, 0)
                    result.append(QRect(p.x, p.y, geo.width, geo.height))
            except Exception:
                continue  # Window closed during enumeration.
        return result
    finally:
        connection.close()


class Keys:
    def __init__(self, sequences, callback):
        from Xlib import display, X, XK
        self.conn = display.Display()
        self.bindings = {}
        self.callback = callback
        self.notifier = QSocketNotifier(self.conn.fileno(), QSocketNotifier.Type.Read)
        self.notifier.activated.connect(self.receive)
        root = self.conn.screen().root
        errors = []
        try:
            for mode, sequence in enumerate(sequences):
                if not sequence:
                    continue
                *mods, key = sequence.split("+")
                mask = sum({"Ctrl": 4, "Shift": 1, "Alt": 8, "Meta": 64}[m] for m in mods)
                code = self.conn.keysym_to_keycode(XK.string_to_keysym(key.lower() if len(key)==1 else key))
                if not code or (code, mask) in self.bindings:
                    raise ValueError(sequence)
                self.bindings[code, mask] = mode
                for lock in (0, 2, 16, 18):
                    root.grab_key(code, mask | lock, False, X.GrabModeAsync, X.GrabModeAsync,
                                  onerror=lambda *args: errors.append(True) or True)
                self.conn.sync()
                if errors:
                    raise ValueError(sequence)
        except Exception:
            self.close()
            raise

    def receive(self, *_):
        from Xlib import X
        while self.conn.pending_events():
            event = self.conn.next_event()
            if event.type == X.KeyPress:
                mode = self.bindings.get((event.detail, event.state & ~18))
                if mode is not None:
                    self.callback(mode)

    def close(self):
        self.notifier.setEnabled(False)
        self.conn.close()


class Portal(QThread):
    result = Signal(QImage, str)

    async def screenshot(self):
        from dbus_next import Message, MessageType, Variant
        from dbus_next.aio import MessageBus
        bus = await MessageBus().connect()
        token = "frameink" + uuid.uuid4().hex
        destination = "org.freedesktop.portal.Desktop"
        path = "/org/freedesktop/portal/desktop"
        expected = path + "/request/" + bus.unique_name[1:].replace(".", "_") + "/" + token
        future = asyncio.get_running_loop().create_future()

        def response(msg):
            if (msg.message_type == MessageType.SIGNAL and msg.path == expected and
                    msg.interface == "org.freedesktop.portal.Request" and msg.member == "Response"
                    and not future.done()):
                future.set_result(msg.body)
        try:
            bus.add_message_handler(response)
            reply = await bus.call(Message(destination="org.freedesktop.DBus", path="/org/freedesktop/DBus",
                interface="org.freedesktop.DBus", member="AddMatch", signature="s",
                body=["type='signal',sender='org.freedesktop.portal.Desktop',interface='org.freedesktop.portal.Request',member='Response'"]))
            if reply.message_type == MessageType.ERROR:
                raise RuntimeError(str(reply.body))
            reply = await bus.call(Message(destination=destination, path=path,
                interface=destination + ".Screenshot", member="Screenshot", signature="sa{sv}",
                body=["", {"handle_token": Variant("s", token), "interactive": Variant("b", self.interactive)}]))
            if reply.message_type == MessageType.ERROR:
                raise RuntimeError(str(reply.body))
            expected = reply.body[0]
            status, data = await future
            if status == 1:
                return QImage()
            if status:
                raise RuntimeError("Screenshot portal denied capture")
            uri = urlsplit(data["uri"].value)
            if uri.scheme != "file" or uri.netloc not in ("", "localhost"):
                raise RuntimeError("Expected a local screenshot")
            image = QImage(unquote(uri.path))
            if image.isNull():
                raise RuntimeError("Cannot open portal screenshot")
            return image
        finally:
            bus.disconnect()

    def run(self):
        try:
            self.result.emit(asyncio.run(asyncio.wait_for(self.screenshot(), 120)), "")
        except Exception as exc:
            self.result.emit(QImage(), str(exc) or type(exc).__name__)
