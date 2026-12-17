"""Exercise the actual D-Bus request protocol against an isolated mock portal."""
import asyncio
import tempfile
from pathlib import Path
from dbus_next import Message, MessageType, Variant
from dbus_next.aio import MessageBus
from PySide6.QtGui import QImage
from desktop import Portal


async def test():
    service = await MessageBus().connect()
    await service.request_name("org.freedesktop.portal.Desktop")
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder)/"test image.png"
        image = QImage(80,60,QImage.Format.Format_RGB32)
        image.fill(0)
        assert image.save(str(path))

        held = asyncio.Event()
        closed = asyncio.Event()
        def respond(msg):
            if msg.member=="Close" and msg.interface=="org.freedesktop.portal.Request":
                closed.set()
                return True
            if msg.message_type!=MessageType.METHOD_CALL or msg.member!="Screenshot":
                return
            assert msg.interface == "org.freedesktop.portal.Screenshot"
            assert msg.path == "/org/freedesktop/portal/desktop"
            assert msg.body[0] == "wayland:"
            options = msg.body[1]
            token = options["handle_token"].value
            sender = msg.sender[1:].replace(".","_")
            handle = f"/org/freedesktop/portal/desktop/request/{sender}/{token}"
            if hold:
                held.set()
                return Message.new_method_return(msg,"o",[handle])
            cancelled = options["interactive"].value
            signal = Message.new_signal(handle,"org.freedesktop.portal.Request","Response","ua{sv}",
                [1,{}] if cancelled else [0,{"uri":Variant("s",path.as_uri())}])
            asyncio.get_running_loop().call_soon(service.send,signal)
            return Message.new_method_return(msg,"o",[handle])

        service.add_message_handler(respond)
        hold = False
        client = Portal()
        client.interactive = False
        assert (await client.screenshot()).size()==image.size()
        client.interactive = True
        assert (await client.screenshot()).isNull()
        hold = True
        request = asyncio.create_task(client.screenshot())
        await held.wait()
        request.cancel()
        await asyncio.gather(request,return_exceptions=True)
        await asyncio.wait_for(closed.wait(),2)
    service.disconnect()


if __name__=="__main__":
    asyncio.run(asyncio.wait_for(test(),10))
