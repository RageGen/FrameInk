"""Repeat synthetic 4K edits without reading the desktop or writing screenshots."""
import resource
import time
from test_app import TestApp, QImage, QPoint, QColor, wait

case = TestApp()
case.setUp()
start = time.monotonic()
try:
    image = QImage(3840,2160,QImage.Format.Format_RGB32)
    image.fill(QColor("white"))
    for cycle in range(20):
        case.host.open_image(image,[],[],3)
        editor = case.host.editor
        for i in range(50):
            tool = "AHBP"[i%4]
            editor.history.append((tool,QPoint(i*10,20),QPoint(640,360),"red",8,""))
            editor.render()
        wait(lambda: not editor.rendering)
        assert editor.preview.size()==image.size()
        assert editor.preview_commands==editor.history
        editor.close()
        wait(lambda: case.host.editor is None)
        if cycle in (0,9,19):
            print(cycle+1,round(time.monotonic()-start,2),"s",
                  resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"KiB peak RSS")
finally:
    case.tearDown()
    case.doCleanups()
