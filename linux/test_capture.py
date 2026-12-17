import os
import unittest
from unittest.mock import patch, AsyncMock

from PySide6.QtCore import QRect
from PySide6.QtGui import QImage
from capture import CaptureWorker, PortalUnavailable, monitor_rects, helper_env


class CaptureTests(unittest.TestCase):
    def setUp(self):
        self.image = QImage(160,100,QImage.Format.Format_RGB32)
        self.image.fill(0)
        self.worker = CaptureWorker()
        self.worker.mode = 0
        self.worker.screens = [QRect(0,0,160,100)]
        env = patch.dict(os.environ,{},clear=True)
        env.start()
        self.addCleanup(env.stop)

    def test_output_mapping(self):
        screens = [QRect(-40,0,40,50),QRect(0,0,40,50)]
        self.assertEqual(monitor_rects(self.image,screens),[QRect(0,0,80,100),QRect(80,0,80,100)])
        self.assertFalse(monitor_rects(self.image,[QRect(0,0,45,90)]))

    def test_portal_modes(self):
        for desktop in ("GNOME","KDE","Hyprland"):
            os.environ["XDG_CURRENT_DESKTOP"] = desktop
            for mode in range(5):
                self.worker.mode = mode
                with patch("capture.Portal") as portal:
                    portal.return_value.screenshot = AsyncMock(return_value=self.image)
                    image,rects = self.worker.capture()
                    self.assertEqual(image,self.image)
                    self.assertEqual(portal.return_value.interactive,mode==1)
                    self.assertEqual(rects,[] if mode==1 else self.worker.screens)
                    self.assertEqual(self.worker.backend,"portal")

    @patch("capture.grim_image")
    @patch("capture.Portal.screenshot",new_callable=AsyncMock)
    def test_no_retry_after_denial_timeout_or_cancel(self,portal,grim):
        portal.return_value = QImage()
        self.assertTrue(self.worker.capture()[0].isNull())
        for exc in (PermissionError,TimeoutError,RuntimeError):
            portal.side_effect = exc("request failed")
            with self.assertRaises(exc):
                self.worker.capture()
        grim.assert_not_called()

    @patch("capture.Portal.screenshot",side_effect=PortalUnavailable())
    def test_x11_fallback(self,portal):
        self.worker.wayland = False
        self.worker.capture()
        self.assertEqual(self.worker.backend,"x11")
        os.environ["FRAMEINK_BACKEND"]="portal"
        with self.assertRaises(PortalUnavailable):
            self.worker.capture()

    @patch("capture.shutil.which",return_value="/usr/bin/grim")
    @patch("capture.Portal.screenshot",side_effect=PortalUnavailable())
    def test_grim_fallback(self,portal,which):
        with patch("capture.grim_image",return_value=self.image):
            self.assertEqual(self.worker.capture(),(self.image,self.worker.screens))
            self.assertEqual(self.worker.backend,"grim")
            self.worker.mode = 1
            with self.assertRaises(PortalUnavailable):
                self.worker.capture()

    @patch("capture.Portal.screenshot",new_callable=AsyncMock)
    def test_monitor_mismatch_never_exports_desktop(self,portal):
        self.worker.mode = 2
        self.worker.screens = [QRect(0,0,90,90)]
        portal.return_value = self.image
        with self.assertRaises(RuntimeError):
            self.worker.capture()

    @patch("capture.sys.frozen",True,create=True)
    def test_external_helper_libraries(self):
        with patch.dict(os.environ,{"LD_LIBRARY_PATH":"bundle","LD_LIBRARY_PATH_ORIG":"host","QT_PLUGIN_PATH":"bundle"}):
            self.assertEqual(helper_env()["LD_LIBRARY_PATH"],"host")
            self.assertNotIn("QT_PLUGIN_PATH",helper_env())


if __name__=="__main__":
    unittest.main(verbosity=2)
