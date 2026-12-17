import os
import tempfile
import time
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
        # Give Python worker threads time to run between Qt events.
        app.processEvents()
        time.sleep(.01)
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

    def test_tray_registration(self):
        self.assertTrue(self.host.tray.isVisible())
        self.assertIn("FrameInk",self.host.tray.toolTip())
        self.assertIs(self.host.tray.contextMenu(),self.host.menu)
        self.assertEqual(len(self.host.menu.actions()),4)

    def test_capture_without_panel(self):
        from panel import Tool
        self.assertFalse(self.host.findChildren(Tool))
        self.assertFalse(self.host.isVisible())
        self.host.open_image(self.image,[],[],0)
        e = self.host.editor
        self.assertTrue(e.scroll.isHidden())
        self.assertIsNone(e.bar)
        QTest.keyClick(e,Qt.Key.Key_A,Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(e.crop,self.image.rect())
        self.assertTrue(e.scroll.isVisible())

    def test_paste_screenshot(self):
        from unittest.mock import patch
        with patch("frameink.QApplication.clipboard") as clipboard:
            clipboard.return_value.image.return_value = self.image
            self.host.dispatch("--paste")
        self.assertEqual(self.host.editor.source,self.image)
        self.assertEqual(self.host.editor.crop,self.image.rect())

    def test_cancel_before_backend(self):
        self.host.capture(0)
        self.host.cancel_capture()
        self.assertFalse(self.host.isVisible())
        self.assertFalse(self.host.hide_timer.isActive())
        self.assertFalse(self.host.busy)

    def test_delay_cancel(self):
        self.host.cfg.setValue("delay",10)
        self.host.capture(0)
        self.host.capture(3)
        self.assertEqual(self.host.mode,0)
        self.host.cancel.click()
        self.assertFalse(self.host.busy or self.host.delay_timer.isActive())

    def test_previous_and_handles(self):
        rect = QRect(100,100,320,200)
        self.host.cfg.setValue("last",rect)
        self.host.open_image(self.image,[],[],4)
        e = self.host.editor
        wait(lambda: not e.rendering)
        self.assertEqual(e.crop,rect)
        e.select("M")
        for name, point in e.handles().items():
            self.assertEqual(e.handle_at(point),name)
        self.assertEqual(len(e.handles()),8)
        QTest.keyClick(e,Qt.Key.Key_Left)
        self.assertEqual(e.crop.left(),99)

    def test_hover_and_modes(self):
        window = QRect(80,60,450,360)
        self.host.open_image(self.image,[self.image.rect()],[window],0)
        e = self.host.editor
        QTest.qWait(50)
        for mode,expected in [(1,window),(2,self.image.rect())]:
            e.mode = mode
            QTest.mouseClick(e,Qt.MouseButton.LeftButton,pos=e.rect().center())
            self.assertEqual(e.crop,expected)
            QTest.keyClick(e,Qt.Key.Key_Backspace,Qt.KeyboardModifier.ControlModifier)

    def test_undo_after_incremental_render(self):
        self.host.open_image(self.image,[],[],3)
        e = self.host.editor
        wait(lambda: not e.rendering)
        for x in (10,100):
            e.history.append(("D",QPoint(x,10),QPoint(x+30,40),"red",4,""))
            e.render()
            wait(lambda: not e.rendering)
        e.undo(False)
        wait(lambda: not e.rendering)
        self.assertEqual(e.preview.pixelColor(110,20),QColor("white"))
        self.assertEqual(e.preview.pixelColor(20,20),QColor("black"))

    def test_cancel_queued_export(self):
        self.host.open_image(self.image,[],[],3)
        e = self.host.editor
        e.export("save")
        QTest.keyClick(e,Qt.Key.Key_Escape)
        e.commit(QRect(10,10,200,100))
        wait(lambda: not e.rendering)
        self.assertFalse(self.host.writer.isRunning())
        self.assertFalse(list(self.path.glob("*.png")))

    def test_theme_and_toolbar(self):
        from panel import Tool
        self.host.open_image(self.image,[],[],0)
        e = self.host.editor
        for theme,language in [(1,1),(2,2),(0,1)]:
            self.host.cfg.setValue("theme",theme)
            self.host.cfg.setValue("language",language)
            self.host.refresh()
            e.toolbar()
            self.assertTrue(e.scroll.isHidden())
            e.commit(self.image.rect())
            self.assertEqual(e.tool,"M")
            self.assertEqual(len(e.bar.findChildren(Tool)),20)
            e.select("A")
            self.assertEqual(len(e.bar.findChildren(Tool)),21)
            for button in e.bar.findChildren(Tool):
                self.assertTrue(button.toolTip())
                if button.compact:
                    self.assertGreaterEqual(button.width(),32)
                    self.assertIn(button.text(),button.toolTip())
                else:
                    self.assertGreaterEqual(button.width(),button.fontMetrics().horizontalAdvance(button.text()))
            self.assertLessEqual(e.bar.width(),e.width())
            QTest.keyClick(e,Qt.Key.Key_Backspace,Qt.KeyboardModifier.ControlModifier)

    @unittest.skipUnless(app.platformName()=="xcb" and os.getenv("FRAMEINK_PRIVATE_DISPLAY"),
                         "requires isolated X11 clipboard")
    def test_clipboard_owner(self):
        from PySide6.QtCore import QProcess
        import sys
        self.host.open_image(self.image,[],[],3)
        e = self.host.editor
        wait(lambda: not e.rendering)
        e.export("copy")
        wait(lambda: self.host.editor is None)
        reader = QProcess()
        reader.start(sys.executable,["-c",
            "from PySide6.QtWidgets import QApplication; a=QApplication([]); "
            "i=a.clipboard().image(); assert (i.width(),i.height())==(640,480)"])
        wait(lambda: reader.state()==QProcess.ProcessState.NotRunning)
        self.assertEqual(reader.exitCode(),0,bytes(reader.readAllStandardError()))

    def test_copy_notification(self):
        from unittest.mock import patch
        self.host.cfg.setValue("language",1)
        self.host.open_image(self.image,[],[],3)
        wait(lambda: not self.host.editor.rendering)
        with patch("frameink.QApplication.clipboard") as clipboard:
            self.host.editor.export("copy")
            clipboard.return_value.setImage.assert_called_once()
        wait(lambda: self.host.toast.isVisible())
        self.assertIn("copied to clipboard",self.host.toast.text())
        self.assertTrue(self.host.toast.windowFlags() & Qt.WindowType.WindowDoesNotAcceptFocus)
        self.host.capture(0)
        self.assertFalse(self.host.toast.isVisible())
        self.host.cancel_capture()

    def test_notifications_disabled(self):
        from unittest.mock import patch
        self.host.cfg.setValue("feedback",False)
        with patch("frameink.QProcess") as process:
            self.host.notify("test")
            process.assert_not_called()
        self.host.show_copy_notice()
        self.assertFalse(self.host.toast.isVisible())

    def test_save_cancel(self):
        from frameink import Writer
        from threading import Event
        started, resume = Event(), Event()
        image = self.image

        class PausedImage:
            def save(self, out, fmt):
                started.set()
                return resume.wait(3) and image.save(out,fmt)

        writer = Writer()
        writer.path = self.path/"original.png"
        writer.path.write_bytes(b"original")
        writer.image = PausedImage()
        writer.start()
        self.assertTrue(started.wait(2))
        writer.requestInterruption()
        resume.set()
        self.assertTrue(writer.wait(3000))
        self.assertTrue(writer.cancelled)
        self.assertEqual(writer.path.read_bytes(),b"original")

    def test_write_error(self):
        from frameink import Writer
        writer = Writer()
        writer.image = self.image
        writer.path = self.path/"file"/"out.png"
        writer.path.parent.write_text("occupied")
        writer.run()
        self.assertTrue(writer.error)
        self.assertFalse(writer.path.exists())

    def test_save_as_cancel(self):
        from unittest.mock import patch
        self.host.open_image(self.image,[],[],3)
        e = self.host.editor
        wait(lambda: not e.rendering)
        with patch("frameink.QFileDialog.getSaveFileName",return_value=("","")):
            e.export("as")
        self.assertIs(self.host.editor,e)
        self.assertFalse(self.host.writer.isRunning())

    def test_seal_overlapping_redactions(self):
        self.host.open_image(self.image,[],[],3)
        e = self.host.editor
        wait(lambda: not e.rendering)
        for tool in "DHBP":
            e.history.append((tool,QPoint(15,15) if tool=="D" else QPoint(0,0),
                              QPoint(70,70) if tool=="D" else QPoint(120,120),"yellow",12,""))
            e.render()
            wait(lambda: not e.rendering)
            self.assertEqual(e.preview.pixelColor(16,16),QColor("black"))
        e.undo(False)
        wait(lambda: not e.rendering)
        self.assertEqual(e.preview.pixelColor(16,16),QColor("black"))
        e.export("save")
        wait(lambda: self.host.editor is None)
        output = QImage(str(next(self.path.glob("*.png"))))
        self.assertEqual(output.pixelColor(16,16),QColor("black"))

    def test_text_field(self):
        self.host.open_image(self.image,[],[],3)
        e = self.host.editor
        wait(lambda: not e.rendering)
        e.select("T")
        QTest.mouseClick(e,Qt.MouseButton.LeftButton,pos=e.rect().center())
        self.assertTrue(e.field.isVisible())
        e.field.setPlainText("FrameInk • Тест")
        QTest.keyClick(e.field,Qt.Key.Key_Return,Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(len(e.history),1)
        self.assertEqual(e.history[0][-1],"FrameInk • Тест")
        wait(lambda: not e.rendering)
        self.assertNotEqual(e.preview,self.image)
        e.undo(False)
        wait(lambda: not e.rendering)
        self.assertEqual(e.preview,self.image)

    def test_drag_only_and_monitor_keys(self):
        window = QRect(200,80,250,275)
        monitors = [QRect(0,0,320,480),QRect(320,0,320,480)]
        self.host.open_image(self.image,monitors,[window],0)
        e = self.host.editor
        QTest.qWait(60)
        QTest.mouseClick(e,Qt.MouseButton.LeftButton,pos=e.rect().center())
        self.assertFalse(e.crop)
        e.pos = QPoint(400,100)
        QTest.keyClick(e,Qt.Key.Key_QuoteLeft)
        self.assertEqual(e.crop,monitors[1])
        QTest.keyClick(e,Qt.Key.Key_Backspace,Qt.KeyboardModifier.ControlModifier)
        QTest.keyClick(e,Qt.Key.Key_Return)
        self.assertEqual(e.crop,QRect(400,120,160,240))

    def test_shortcut_recorder(self):
        from shortcuts import Recorder
        field = Recorder("Region","F7",self.host.translate)
        field.show()
        field.click()
        QTest.keyClick(field,Qt.Key.Key_Escape)
        self.assertEqual(field.value,"F7")
        field.click()
        QTest.keyClick(field,Qt.Key.Key_Delete)
        self.assertEqual(field.value,"")
        field.click()
        QTest.keyClick(field,Qt.Key.Key_Print)
        self.assertEqual(field.value,"Print")
        field.click()
        QTest.keyClick(field,Qt.Key.Key_A)
        self.assertTrue(field.isChecked())
        QTest.keyClick(field,Qt.Key.Key_A,Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(field.value,"Ctrl+A")
        field.click()
        QTest.keyClick(field,Qt.Key.Key_Dollar,Qt.KeyboardModifier.ControlModifier|Qt.KeyboardModifier.ShiftModifier)
        self.assertEqual(field.value,"Ctrl+Shift+4")
        field.close()

    def test_toolbar_keyboard(self):
        from panel import Tool
        self.host.open_image(self.image,[],[],0)
        e = self.host.editor
        QTest.qWait(40)
        e.commit(self.image.rect())
        e.setFocus()
        QTest.keyClick(e,Qt.Key.Key_Tab)
        self.assertIsInstance(e.focusWidget(),Tool)
        button = next(b for b in e.bar.findChildren(Tool) if b.key=="P")
        button.setFocus()
        QTest.keyClick(button,Qt.Key.Key_Space)
        self.assertEqual(e.tool,"F")

    def test_export_lock(self):
        self.host.open_image(self.image,[],[],3)
        e = self.host.editor
        e.export("save")
        QTest.mouseClick(e,Qt.MouseButton.LeftButton,pos=e.rect().center())
        self.assertEqual(e.queued_export,"save")
        self.assertFalse(e.scroll.isEnabled())
        QTest.keyClick(e,Qt.Key.Key_Escape)
        self.assertTrue(e.scroll.isEnabled())
        self.assertFalse(e.crop)

    def test_style_and_independent_colors(self):
        from panel import Tool
        self.host.open_image(self.image,[],[],3)
        e = self.host.editor
        wait(lambda: not e.rendering)
        e.select("B")
        def choose(button,index):
            def activate():
                menu = QApplication.activePopupWidget()
                menu.setActiveAction(menu.actions()[index])
                QTest.keyClick(menu,Qt.Key.Key_Return)
            QTimer.singleShot(60,activate)
            button.click()
        choose(next(b for b in e.bar.findChildren(Tool) if b.symbol=="style"),3)
        self.assertEqual(e.widths["B"],16)
        choose(next(b for b in e.bar.findChildren(Tool) if b.swatch),3)
        self.assertEqual(e.colors,["#8a2be2","#ffdd00"])
        choose([b for b in e.bar.findChildren(Tool) if b.swatch][1],1)
        self.assertEqual(e.colors,["#8a2be2","#4169e1"])

    def test_failed_render_retry(self):
        from unittest.mock import patch
        self.host.open_image(self.image,[],[],3)
        e = self.host.editor
        wait(lambda: not e.rendering)
        errors = []
        self.host.warn = errors.append
        e.history.append(("D",QPoint(10,10),QPoint(120,120),"red",5,""))
        with patch("editor.mark",side_effect=RuntimeError("test failure")):
            e.render()
            e.export("save")
            wait(lambda: e.failed)
        self.assertTrue(e.preview.isNull())
        self.assertEqual(errors,["test failure"])
        self.assertIsNone(e.queued_export)
        self.assertFalse(list(self.path.glob("*.png")))
        e.export("save")
        wait(lambda: self.host.editor is None)
        self.assertEqual(QImage(str(next(self.path.glob("*.png")))).pixelColor(20,20),QColor("black"))

    def test_shortcut_dialog_disable_reset(self):
        from shortcuts import Recorder
        from PySide6.QtWidgets import QPushButton
        self.host.wayland = False
        self.host.cfg.setValue("language",1)
        results = []
        def exercise():
            d = QApplication.activeModalWidget()
            try:
                inputs = d.findChildren(Recorder)
                save = d.findChild(QPushButton,"apply")
                results.append(len(inputs)==1 and inputs[0].label=="Capture")
                inputs[0].assign(DEFAULTS[1])
                results.append(not save.isEnabled())
                inputs[0].assign("")
                results.append(save.isEnabled())
                next(b for b in d.findChildren(QPushButton) if b.text()=="Restore defaults").click()
                results.append([f.value for f in inputs]==DEFAULTS[:1])
            finally:
                d.reject()
        QTimer.singleShot(100,exercise)
        self.host.settings()
        self.assertEqual(results,[True,True,True,True])
        if app.platformName()=="xcb":
            self.assertIsNotNone(self.host.keys)

    def test_shortcuts(self):
        self.assertTrue(validate(DEFAULTS))
        self.assertTrue(validate(["","F8","Alt+A"]))
        self.assertFalse(validate(["A"]))
        self.assertFalse(validate(["Alt+A","Alt+A"]))

    def test_windows_defaults_gnome(self):
        from unittest.mock import patch
        from shortcuts import Recorder
        from PySide6.QtWidgets import QSpinBox
        self.host.wayland = True
        self.assertTrue(self.host.zoom)
        values = []
        def inspect():
            d = app.activeModalWidget()
            values.extend(f.value for f in d.findChildren(Recorder))
            values.extend((s.minimum(),s.maximum(),s.value()) for s in d.findChildren(QSpinBox))
            d.reject()
        with patch.dict(os.environ, XDG_CURRENT_DESKTOP="GNOME"):
            QTimer.singleShot(80,inspect)
            self.host.settings()
        self.assertEqual(values,DEFAULTS[:1]+[(0,10,0),(1,12,4),(1,40,10),(2,64,16)])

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
        center = e.view().center()
        QTest.mousePress(e,Qt.MouseButton.LeftButton,pos=center-QPoint(110,90))
        QTest.mouseRelease(e,Qt.MouseButton.LeftButton,pos=center+QPoint(110,90))
        self.assertTrue(e.crop.isValid())
        QTest.keyClick(e,Qt.Key.Key_N)
        for i in range(5):
            QTest.mouseClick(e,Qt.MouseButton.LeftButton,pos=center+QPoint(i*20,0))
        self.assertEqual(e.history[-1][-1],"5")
        e.undo(False)
        self.assertEqual(len(e.history),4)
        e.undo(True)
        wait(lambda: not e.worker.isRunning() and not e.pending)
        QTest.keyClick(e,Qt.Key.Key_Escape)
        self.assertEqual(e.tool,"M")
        self.assertTrue(e.crop)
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

    def test_frozen_annotations(self):
        self.host.open_image(self.image,[],[],0)
        e = self.host.editor
        e.commit(QRect(100,100,240,200))
        e.change(("D",QPoint(120,130),QPoint(170,170),"black",4,""))
        wait(lambda: not e.rendering)
        self.assertEqual(e.preview.pixelColor(25,35),QColor("black"))
        e.commit(QRect(110,120,240,200))
        wait(lambda: not e.rendering)
        self.assertEqual(e.preview.pixelColor(15,15),QColor("black"))
        self.assertEqual(e.preview.pixelColor(55,60),QColor("white"))
        e.clear_selection()
        self.assertFalse(e.scroll.isVisible())
        QTest.keyClick(e,Qt.Key.Key_A,Qt.KeyboardModifier.ControlModifier)
        wait(lambda: not e.rendering)
        self.assertEqual(e.preview.pixelColor(125,135),QColor("black"))

    def test_layer_edit_delete_undo(self):
        self.host.open_image(self.image,[],[],3)
        e = self.host.editor
        e.change(("R",QPoint(20,20),QPoint(80,80),"red",5,""))
        QTest.keyClick(e,Qt.Key.Key_Space)
        self.assertTrue(e.drawer.isVisible())
        self.assertEqual(e.layers.count(),1)
        e.pick_layer(e.layers.item(0))
        QTest.keyClick(e,Qt.Key.Key_Delete)
        self.assertEqual(e.history,[])
        QTest.keyClick(e,Qt.Key.Key_Z,Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(len(e.history),1)
        QTest.keyClick(e,Qt.Key.Key_Z,Qt.KeyboardModifier.ControlModifier|Qt.KeyboardModifier.ShiftModifier)
        self.assertEqual(e.history,[])

    def test_symmetric_and_ratio_resize(self):
        from selection import resize_rect
        original = QRect(100,100,100,50)
        self.assertEqual(resize_rect(original,"se",QPoint(219,151),Qt.KeyboardModifier.ControlModifier,
                                     self.image.rect()),QRect(100,100,120,60))
        self.assertEqual(resize_rect(original,"e",QPoint(219,100),Qt.KeyboardModifier.ShiftModifier,
                                     self.image.rect()),QRect(80,100,140,50))

    def test_freehand_without_invert(self):
        self.host.open_image(self.image,[],[],3)
        e = self.host.editor
        QTest.qWait(60)
        center = e.view().center()
        QTest.keyClick(e,Qt.Key.Key_P)
        QTest.keyClick(e,Qt.Key.Key_1)
        QTest.keyClick(e,Qt.Key.Key_2)
        QTest.mousePress(e,Qt.MouseButton.LeftButton,pos=center)
        QTest.mouseMove(e,center+QPoint(30,40))
        QTest.mouseRelease(e,Qt.MouseButton.LeftButton,pos=center+QPoint(50,60))
        self.assertEqual(e.history[-1][0],"F")
        self.assertEqual(e.history[-1][4],12)
        wait(lambda: not e.rendering)
        self.assertNotEqual(e.preview,self.image)
        QTest.keyClick(e,Qt.Key.Key_I)
        self.assertEqual(e.tool,"F")
        self.assertNotIn("V",TOOLS)

    def test_close(self):
        self.host.open_image(self.image,[],[],3)
        self.host.editor.close()
        wait(lambda: self.host.editor is None)
        self.assertFalse(self.host.isVisible())
        self.host.dispatch("--region")
        self.assertTrue(self.host.busy)
        self.host.cancel_capture()

    @unittest.skipUnless(app.platformName()=="xcb","X11 only")
    def test_x11(self):
        self.host.show()
        QTest.qWait(100)
        self.assertTrue(windows())
        image, monitors = snapshot()
        self.assertTrue(monitors and not image.isNull())
        if os.getenv("FRAMEINK_PRIVATE_DISPLAY"):
            from Xlib import display
            conn = display.Display()
            try:
                root = conn.screen().root.get_geometry()
                self.assertEqual((image.width(),image.height()),(root.width,root.height))
            finally:
                conn.close()
        self.assertIsNotNone(self.host.keys)
        with self.assertRaises(ValueError):
            Keys(DEFAULTS,lambda mode: None)


if __name__=="__main__":
    unittest.main(verbosity=2)
