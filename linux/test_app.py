import os
import tempfile
import unittest
from pathlib import Path
from PySide6.QtTest import QTest
from PySide6.QtCore import QPoint, QRect, QSettings, Qt, QTimer
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QImage, QColor
from desktop import snapshot, windows, Keys
from editor import mark, TOOLS
from frameink import Launcher, validate, DEFAULTS

app = QApplication([])
app.setQuitOnLastWindowClosed(False)


def wait(condition):
    for _ in range(300):
        QTest.qWait(10)
        if condition():
            return
    raise AssertionError("timed out")


class TestApp(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        cfg = QSettings(str(self.path/"test.ini"), QSettings.Format.IniFormat)
        cfg.setValue("folder",tmp.name)
        self.host = Launcher(cfg)
        self.image = QImage(640,480,QImage.Format.Format_RGB32)
        self.image.fill(QColor("white"))

    def tearDown(self):
        if self.host.editor:
            self.host.editor.close()
            wait(lambda: not self.host.editor)
        if self.host.keys:
            self.host.keys.close()
        self.host.hide()
        self.host.deleteLater()
        QTest.qWait(10)

    def test_shortcuts(self):
        self.assertTrue(validate(DEFAULTS))
        self.assertTrue(validate(["","F8","Alt+A"]))
        self.assertFalse(validate(["A"]))
        self.assertFalse(validate(["Alt+A","Alt+A"]))

    def test_settings(self):
        self.host.cfg.setValue("language",2)
        self.assertEqual(self.host.translate("Save|Сохранить"),"Сохранить")
        QTimer.singleShot(80,lambda: QApplication.activeModalWidget().reject())
        self.host.settings()

    def test_marks(self):
        for tool in TOOLS[1:]:
            with self.subTest(tool=tool):
                image = self.image.copy()
                image.setPixelColor(51,51,QColor("black"))
                before = image.copy()
                mark(image,(tool,QPoint(20,20),QPoint(100,100),"red",8,"1"))
                self.assertNotEqual(image,before)
                if tool=="D":
                    self.assertEqual(image.pixelColor(50,50),QColor("black"))

    def test_controls(self):
        self.host.open_image(self.image,[],[],0)
        e = self.host.editor
        QTest.qWait(60)
        QTest.mousePress(e,Qt.MouseButton.LeftButton,pos=QPoint(250,160))
        QTest.mouseRelease(e,Qt.MouseButton.LeftButton,pos=QPoint(500,360))
        self.assertTrue(e.crop.isValid())
        QTest.keyClick(e,Qt.Key.Key_S)
        for i in range(5):
            QTest.mouseClick(e,Qt.MouseButton.LeftButton,pos=QPoint(320+i*20,220))
        self.assertEqual(e.history[-1][-1],"5")
        e.undo(False)
        self.assertEqual(len(e.history),4)
        e.undo(True)
        wait(lambda: not e.worker.isRunning() and not e.pending)
        QTest.keyClick(e,Qt.Key.Key_Escape)
        self.assertFalse(e.crop)
        QTest.keyClick(e,Qt.Key.Key_Escape)
        wait(lambda: self.host.editor is None)

    def test_save(self):
        self.host.open_image(self.image,[],[],3)
        e = self.host.editor
        wait(lambda: not e.preview.isNull())
        e.export("save")
        wait(lambda: self.host.editor is None)
        self.assertEqual(QImage(str(next(self.path.glob("*.png")))).size(),self.image.size())

    def test_export_latest_render(self):
        self.host.open_image(self.image,[],[],3)
        e = self.host.editor
        e.history.append(("D",QPoint(10,10),QPoint(120,120),"red",5,""))
        e.render()
        e.export("save")
        wait(lambda: self.host.editor is None)
        result = QImage(str(next(self.path.glob("*.png"))))
        self.assertEqual(result.pixelColor(50,50),QColor("black"))

    def test_close(self):
        self.host.open_image(self.image,[],[],3)
        self.host.editor.close()
        wait(lambda: self.host.editor is None)

    @unittest.skipUnless(app.platformName()=="xcb","X11 only")
    def test_x11(self):
        self.host.show()
        QTest.qWait(100)
        self.assertTrue(windows())
        image, monitors = snapshot()
        self.assertTrue(monitors and not image.isNull())
        self.assertIsNotNone(self.host.keys)
        with self.assertRaises(ValueError):
            Keys(DEFAULTS,lambda mode: None)


if __name__=="__main__":
    unittest.main(verbosity=2)
