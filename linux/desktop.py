"""Desktop integration for FrameInk."""
import asyncio
import uuid
from urllib.parse import urlsplit, unquote
from PySide6.QtCore import QSocketNotifier, QRect
from PySide6.QtGui import QImage, QPainter, QGuiApplication


def snapshot():
    # X11 window rectangles and exported files use native pixels. Qt screen
    # sizes are logical, while X11 screen origins remain in desktop pixels.
    bounds = QRect()
    captures = []
    for screen in QGuiApplication.screens():
        grab = screen.grabWindow(0)
        if grab.isNull():
            raise RuntimeError("X11 capture failed")
        grab.setDevicePixelRatio(1)
        rect = QRect(screen.geometry().topLeft(),grab.size())
        captures.append((rect,grab))
        bounds |= rect
    image = QImage(bounds.size(), QImage.Format.Format_RGB32)
    image.fill(0)
    monitors = []
    with QPainter(image) as painter:
        for rect,grab in captures:
            target = rect.translated(-bounds.topLeft())
            monitors.append(target)
            painter.drawPixmap(target.topLeft(),grab)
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


class PortalUnavailable(RuntimeError):
    """No usable screenshot service. Permission decisions are never retried."""


class Portal:
    parent_window = "wayland:"
    interactive = False

    async def screenshot(self):
        from dbus_next import Message, MessageType, Variant
        from dbus_next.aio import MessageBus
        from dbus_next.errors import InvalidAddressError
        try:
            bus = await MessageBus().connect()
        except (OSError,InvalidAddressError,EOFError) as error:
            raise PortalUnavailable("Session bus unavailable") from error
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
                interface="org.freedesktop.portal.Screenshot", member="Screenshot", signature="sa{sv}",
                body=[self.parent_window, {"handle_token": Variant("s", token), "interactive": Variant("b", self.interactive)}]))
            if reply.message_type == MessageType.ERROR:
                if reply.error_name in {
                    "org.freedesktop.DBus.Error."+name for name in
                    ("ServiceUnknown","NameHasNoOwner","UnknownInterface","UnknownMethod","UnknownObject")
                } or reply.error_name=="org.freedesktop.portal.Error.NotSupported":
                    raise PortalUnavailable(str(reply.body))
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
        except asyncio.CancelledError:
            # Withdraw a pending picker when the caller times out.
            from dbus_next import MessageFlag
            await bus.send(Message(destination=destination, path=expected,
                interface="org.freedesktop.portal.Request",member="Close",
                flags=MessageFlag.NO_REPLY_EXPECTED))
            raise
        finally:
            bus.disconnect()
