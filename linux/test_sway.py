"""Run only inside a disposable Sway session with grim and no screenshot portal."""
import os
from test_app import TestApp, app, wait, QImage, QTest, Qt

if __name__=="__main__":
    if os.getenv("FRAMEINK_PRIVATE_DISPLAY")!="1" or not os.getenv("SWAYSOCK"):
        raise SystemExit("Use an isolated Sway display")
    case = TestApp()
    case.setUp()
    host = case.host
    host.cfg.setValue("feedback",False)
    errors = []
    host.warn = errors.append
    try:
        from PySide6.QtWidgets import QWidget
        target = QWidget()
        target.setFixedSize(460,320)
        target.show()
        QTest.qWait(250)
        for mode in (0,1,2,3,4):
            host.capture(mode)
            wait(lambda: host.editor or errors)
            assert not errors,errors
            e = host.editor
            assert host.capture_worker.backend=="grim"
            assert e.source.size()==app.primaryScreen().size()
            if mode==0:
                QTest.keyClick(e,Qt.Key.Key_Return)
            elif mode==1:
                QTest.mouseClick(e,Qt.MouseButton.LeftButton,pos=e.rect().center())
            if mode==2:
                assert e.crop==e.source.rect()
            assert e.crop.isValid()
            if mode==1:
                assert e.windows and e.crop != e.source.rect(),e.windows
            size = e.crop.size()
            e.export("save")
            wait(lambda: not host.editor)
            path = sorted(case.path.glob("*.png"))[-1]
            assert QImage(str(path)).size()==size
            print("grim",mode,size)
    finally:
        if host.capture_worker.isRunning():
            host.cancel_capture()
            wait(lambda: not host.capture_worker.isRunning())
        wait(lambda: not host.writer.isRunning())
        case.tearDown()
        case.doCleanups()
