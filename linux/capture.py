"""Capture routing. Qt screen access stays on the GUI thread."""
import asyncio
import json
import os
import shutil
import subprocess
import sys

from PySide6.QtCore import QRect, QThread, Signal
from PySide6.QtGui import QImage

from desktop import Portal, PortalUnavailable, snapshot, windows


def x11_capture():
    image, monitors = snapshot()
    try:
        items = windows()
    except Exception:
        items = []
    return image, monitors, items


def helper_env():
    env = os.environ.copy()
    if getattr(sys,"frozen",False):
        # External desktop applications must load host libraries, not bundled Qt.
        env.pop("LD_LIBRARY_PATH",None)
        if "LD_LIBRARY_PATH_ORIG" in env:
            env["LD_LIBRARY_PATH"] = env["LD_LIBRARY_PATH_ORIG"]
        for key in ("QT_PLUGIN_PATH","QML2_IMPORT_PATH","QT_QPA_PLATFORM_PLUGIN_PATH"):
            env.pop(key,None)
    return env


def grim_image():
    result = subprocess.run(["grim","-t","png","-l","1","-"],check=True,timeout=8,
                            capture_output=True,env=helper_env())
    image = QImage.fromData(result.stdout,"PNG")
    if image.isNull():
        raise ValueError("Empty screenshot from grim")
    return image


def monitor_rects(image, screens):
    # Only use desktop coordinates when the image has one common scale.
    bounds = QRect()
    for rect in screens:
        bounds |= rect
    if bounds.isEmpty():
        return []
    sx, sy = image.width()/bounds.width(), image.height()/bounds.height()
    if abs(sx-sy) > .01:
        return []
    result = []
    for rect in screens:
        r = rect.translated(-bounds.topLeft())
        left, top = round(r.x()*sx), round(r.y()*sy)
        result.append(QRect(left,top,round((r.right()+1)*sx)-left,round((r.bottom()+1)*sy)-top))
    return result


def sway_windows(image):
    """Map visible Sway client rectangles to grim pixels, floating clients first."""
    if not os.getenv("SWAYSOCK"):
        return []
    try:
        tree = json.loads(subprocess.check_output(["swaymsg","-rt","get_tree"],
                          env=helper_env(),timeout=2,stderr=subprocess.DEVNULL))
        def rect(node):
            r = node["rect"]
            return QRect(r["x"],r["y"],r["width"],r["height"])
        def clients(node):
            if node.get("visible") and (node.get("app_id") or node.get("window")):
                yield rect(node)
            for child in reversed(node.get("floating_nodes",[])):
                yield from clients(child)
            for child in node.get("nodes",[]):
                yield from clients(child)
        bounds = rect(tree)
        if bounds.isEmpty():
            return []
        sx, sy = image.width()/bounds.width(), image.height()/bounds.height()
        items = []
        for window in clients(tree):
            r = window.translated(-bounds.topLeft())
            mapped = QRect(round(r.x()*sx),round(r.y()*sy),round(r.width()*sx),round(r.height()*sy))
            if mapped.intersects(image.rect()):
                items.append(mapped.intersected(image.rect()))
        return items
    except (OSError,subprocess.SubprocessError,ValueError,KeyError,TypeError,AttributeError):
        return []


class CaptureWorker(QThread):
    wayland = True
    parent_window = "wayland:"
    result = Signal(QImage, list, str)

    def run(self):
        try:
            image, monitors = self.capture()
            if self.isInterruptionRequested():
                self.backend = "cancelled"
                image, monitors = QImage(), []
            self.result.emit(image,monitors,"")
        except Exception as exc:
            self.result.emit(QImage(),[],str(exc) or type(exc).__name__)

    def capture(self):
        self.backend = "portal"
        self.items = []
        portal = Portal()
        portal.parent_window = self.parent_window
        sway = self.wayland and os.getenv("SWAYSOCK") and shutil.which("swaymsg")
        portal.interactive = self.wayland and self.mode==1 and not sway
        try:
            image = asyncio.run(self.wait_for_picker(portal))
        except PortalUnavailable:
            if self.isInterruptionRequested():
                return QImage(), []
            if os.getenv("FRAMEINK_BACKEND")=="portal":
                raise
            if not self.wayland:
                self.backend = "x11"
                return QImage(), []
            if portal.interactive or not shutil.which("grim"):
                raise
            self.backend = "grim"
            image = grim_image()
        if image.isNull() or portal.interactive:
            return image, []
        monitors = monitor_rects(image,self.screens)
        if sway:
            self.items = sway_windows(image)
            if self.mode==1 and not self.items:
                if self.backend=="grim":
                    raise RuntimeError("No visible Sway window")
                portal.interactive = True
                return asyncio.run(self.wait_for_picker(portal)), []
        if self.mode==2 and not monitors:
            raise RuntimeError("Cannot match screenshot to monitors")
        return image, monitors

    async def wait_for_picker(self, portal):
        request = asyncio.create_task(portal.screenshot())
        try:
            async with asyncio.timeout(15):
                while not self.isInterruptionRequested():
                    done, _ = await asyncio.wait([request],timeout=.1)
                    if done:
                        return request.result()
                return QImage()
        finally:
            if not request.done():
                request.cancel()
                await asyncio.gather(request,return_exceptions=True)
