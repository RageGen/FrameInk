import math
from PIL import Image, ImageFilter
from PySide6.QtCore import Qt, QPoint, QRect, QThread, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPolygon, QFont, QKeySequence
from PySide6.QtWidgets import (QWidget, QToolBar, QColorDialog, QInputDialog,
                               QSpinBox, QVBoxLayout, QScrollArea)

TOOLS = "MALRETHSBPD"
LABELS = ["Move|Сдвиг", "Arrow|Стрелка", "Line|Линия", "Box|Рамка", "Oval|Овал",
          "Text|Текст", "Highlight|Маркер", "Step|Номер", "Blur|Размытие",
          "Pixelate|Мозаика", "Redact|Скрыть"]
MODES = ["Region|Область", "Window|Окно", "Monitor|Монитор", "All|Всё", "Last|Последняя"]


def mark(image, command):
    tool, a, b, color, width, text = command
    box = QRect(a, b).normalized().intersected(image.rect())
    if tool in "BP" and not box.isEmpty():
        part = image.copy(box).convertToFormat(QImage.Format.Format_RGBA8888)
        pixels = Image.frombytes("RGBA", (part.width(), part.height()), bytes(part.constBits()))
        if tool == "B":
            pixels = pixels.filter(ImageFilter.GaussianBlur(width))
        else:
            pixels = pixels.resize((max(1, part.width()//width), max(1, part.height()//width)),
                                   Image.Resampling.BOX).resize(pixels.size, Image.Resampling.NEAREST)
        raw = pixels.tobytes()
        with QPainter(image) as p:
            p.drawImage(box.topLeft(), QImage(raw, part.width(), part.height(), part.format()))
        return
    with QPainter(image) as p:
        ink = QColor(color)
        if tool in "HD":
            ink.setAlpha(95)
            p.fillRect(box, ink if tool == "H" else QColor("black"))
            return
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(QPen(ink, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        if tool in "AL":
            p.drawLine(a, b)
            if tool == "A":
                theta = math.atan2(a.y()-b.y(), a.x()-b.x())
                size = 10 + width*2
                p.setBrush(ink)
                p.drawPolygon(QPolygon([b]+[b + QPoint(round(size*math.cos(t)), round(size*math.sin(t)))
                                           for t in (theta-.45, theta+.45)]))
        elif tool == "R":
            p.drawRect(box)
        elif tool == "E":
            p.drawEllipse(box)
        elif tool in "ST":
            font = QFont("Sans Serif")
            font.setBold(True)
            font.setPixelSize(15+width)
            p.setFont(font)
            if tool == "S":
                r = max(15+width, p.fontMetrics().horizontalAdvance(text)//2+5)
                p.setBrush(ink)
                p.drawEllipse(a, r, r)
                p.setPen(QColor("black" if ink.lightness()>150 else "white"))
                p.drawText(QRect(a.x()-r, a.y()-r, r*2, r*2), Qt.AlignmentFlag.AlignCenter, text)
            else:
                p.drawText(a + QPoint(0, p.fontMetrics().ascent()), text)


class Renderer(QThread):
    def run(self):
        self.error = None
        try:
            self.image = self.source.copy(self.crop)
            for command in self.commands:
                if self.isInterruptionRequested():
                    return
                mark(self.image, command)
        except Exception as exc:
            self.error = str(exc)


class Editor(QWidget):
    def __init__(self, host, image, monitors, windows, mode):
        super().__init__()
        self.host, self.tr = host, host.translate
        self.source, self.monitors, self.windows = image, monitors, windows
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.mode, self.tool = mode, "A"
        self.crop, self.hover = QRect(), QRect()
        self.start = None
        self.pos = QPoint()
        self.history, self.redo = [], []
        self.guides, self.zoom = True, False
        self.preview = QImage()
        self.worker = Renderer(self)
        self.worker.finished.connect(self.rendered)
        self.pending = self.rendering = self.closing = False
        self.queued_export = None
        self.colors = [host.cfg.value("ink", "#ef414e"), host.cfg.value("marker", "#ffe441")]
        self.widths = {key: host.cfg.value("size"+key, default, int)
                       for key, default in zip("IBP", (4, 10, 14))}
        self.bar = QToolBar()
        self.bar.setMovable(False)
        self.scroll = QScrollArea()
        self.scroll.setWidget(self.bar)
        self.scroll.setWidgetResizable(True)
        self.scroll.setFixedHeight(66)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        layout = QVBoxLayout(self)
        layout.addWidget(self.scroll, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch()
        self.toolbar()
        if mode in (3,4):
            self.choose(mode)

    def toolbar(self):
        self.bar.setMinimumWidth(0)
        self.bar.clear()
        def add(label, fn, active=False, key=""):
            action = self.bar.addAction(self.tr(label))
            action.triggered.connect(lambda checked=False: fn())
            action.setToolTip(action.text()+"  "+key)
            if active:
                action.setCheckable(True)
                action.setChecked(True)
            return action
        if self.crop.isEmpty():
            for i, label in enumerate(MODES):
                add(label, lambda i=i: self.choose(i), i==self.mode, "123 L"[i])
            add("Zoom|Лупа", lambda: self.toggle("zoom"), self.zoom, "Z")
            add("Guides|Сетка", lambda: self.toggle("guides"), self.guides, "G")
        else:
            for key, label in zip(TOOLS, LABELS):
                add(label, lambda k=key: self.select(k), key==self.tool, key)
            self.bar.addSeparator()
            for i, label in enumerate(("Ink|Цвет", "Marker|Маркер")):
                action = add(label, lambda i=i: self.color(i))
                self.bar.widgetForAction(action).setStyleSheet("border-bottom:4px solid "+self.colors[i])
            self.spin = QSpinBox()
            self.spin.setRange(1, 64)
            self.spin.setPrefix(self.tr("Size |Размер "))
            self.spin.setValue(self.widths[self.style_key()])
            self.spin.valueChanged.connect(self.size_changed)
            self.bar.addWidget(self.spin)
            add("↶", lambda: self.undo(False), key="Ctrl+Z")
            add("↷", lambda: self.undo(True), key="Ctrl+Y")
            add("Copy|Копировать", lambda: self.export("copy"), key="Ctrl+C")
            add("Save|Сохранить", lambda: self.export("save"), key="Ctrl+S")
            add("Save as|Сохранить как", lambda: self.export("as"), key="Ctrl+Shift+S")
        add("⚙", self.host.settings, key="Ctrl+,")
        add("×", self.close, key="Esc")
        self.bar.setMinimumWidth(self.bar.sizeHint().width())
        self.scroll.setMaximumWidth(self.bar.sizeHint().width()+6)
        self.setFocus()
        self.update()

    def style_key(self):
        return self.tool if self.tool in "BP" else "I"

    def size_changed(self, value):
        self.widths[self.style_key()] = value
        self.host.cfg.setValue("size"+self.style_key(), value)

    def color(self, i):
        color = QColorDialog.getColor(QColor(self.colors[i]), self)
        if color.isValid():
            self.colors[i] = color.name()
            self.host.cfg.setValue(("ink","marker")[i], color.name())
            self.toolbar()

    def toggle(self, name):
        setattr(self, name, not getattr(self, name))
        self.toolbar()

    def select(self, key):
        self.tool = key
        self.toolbar()

    def choose(self, mode):
        self.hover = QRect()
        if mode in (1,2) and self.host.wayland and self.host.editor is self:
            self.close()
            from PySide6.QtCore import QTimer
            QTimer.singleShot(50, lambda: self.host.capture(mode))
            return
        if mode < 3:
            self.mode = mode
            self.toolbar()
        elif mode == 3:
            self.commit(self.source.rect())
        else:
            last = self.host.cfg.value("last", QRect())
            if isinstance(last, QRect) and self.source.rect().contains(last):
                self.commit(last)

    def commit(self, rect):
        self.crop = rect.intersected(self.source.rect())
        if self.crop.isEmpty():
            return
        self.host.cfg.setValue("last", self.crop)
        self.render()
        self.toolbar()

    def render(self):
        if self.rendering:
            self.pending = True
            self.worker.requestInterruption()
            return
        self.worker.source = self.source
        self.worker.crop = QRect(self.crop)
        self.worker.commands = self.history.copy()
        self.rendering = True
        self.worker.start()

    def rendered(self):
        self.rendering = False
        if self.closing:
            self.close()
            return
        if not self.crop:
            self.pending = False
            return
        if self.pending:
            self.pending = False
            self.render()
        elif self.worker.error:
            self.preview = QImage()
            self.host.warn(self.worker.error)
        else:
            self.preview = self.worker.image
            self.update()
            if self.queued_export:
                kind, self.queued_export = self.queued_export, None
                self.export(kind)

    def export(self, kind):
        if self.rendering:
            self.queued_export = kind
            return
        if self.preview.isNull() or self.start is not None:
            return
        self.host.export(self.preview, kind)

    def undo(self, reverse):
        src, dst = (self.redo,self.history) if reverse else (self.history,self.redo)
        if src:
            dst.append(src.pop())
            self.render()

    def view(self):
        size = self.source.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
        return QRect((self.width()-size.width())//2, (self.height()-size.height())//2, size.width(), size.height())

    def point(self, event):
        view = self.view()
        p = event.position().toPoint()-view.topLeft()
        return QPoint(max(0,min(self.source.width()-1,p.x()*self.source.width()//view.width())),
                      max(0,min(self.source.height()-1,p.y()*self.source.height()//view.height())))

    def paintEvent(self, event):
        with QPainter(self) as p:
            p.fillRect(self.rect(), QColor("#141820"))
            view = self.view()
            p.translate(view.topLeft())
            p.scale(view.width()/self.source.width(), view.height()/self.source.height())
            p.drawImage(0,0,self.source)
            rect = self.crop if self.crop else self.hover
            p.fillRect(self.source.rect(), QColor(0,0,0,105))
            if rect:
                if self.crop and not self.preview.isNull():
                    p.drawImage(rect,self.preview)
                else:
                    p.drawImage(rect,self.source,rect)
                p.setPen(QPen(QColor("#56b6ff"),2))
                p.drawRect(rect)
                p.fillRect(rect.left(),rect.top(),120,23,QColor("#143865"))
                p.setPen(QColor("white"))
                p.drawText(rect.topLeft()+QPoint(5,16),f"{rect.width()} × {rect.height()}")
                if self.crop:
                    p.fillRect(rect.right()-8,rect.bottom()-8,10,10,QColor("#56b6ff"))
            if self.start is not None and self.crop and self.tool!="M":
                p.setPen(QPen(QColor(self.colors[self.tool=="H"]),2))
                if self.tool in "AL":
                    p.drawLine(self.start,self.pos)
                else:
                    p.drawRect(QRect(self.start,self.pos).normalized())
            if not self.crop:
                x,y = self.pos.x(),self.pos.y()
                if self.guides:
                    p.setPen(QColor(255,255,255,145))
                    p.drawLine(x,0,x,self.source.height())
                    p.drawLine(0,y,self.source.width(),y)
                if self.zoom:
                    p.drawImage(QRect(x+18 if x+160<self.source.width() else x-160,
                                      y+18 if y+160<self.source.height() else y-160,140,140),
                                self.source,QRect(x-10,y-10,21,21))

    def mousePressEvent(self, event):
        if event.button()!=Qt.MouseButton.LeftButton:
            return
        self.setFocus()
        self.pos = self.point(event)
        if self.crop and not self.crop.contains(self.pos):
            return
        self.start = self.pos
        self.original = QRect(self.crop)
        self.resize_drag = (self.crop.bottomRight()-self.pos).manhattanLength()<20

    def mouseMoveEvent(self, event):
        self.pos = self.point(event)
        if not self.crop:
            if self.mode and (self.windows if self.mode==1 else self.monitors):
                items = self.windows if self.mode==1 else self.monitors
                self.hover = next((r.intersected(self.source.rect()) for r in items if r.contains(self.pos)),QRect())
            elif self.start is not None:
                diff = self.pos-self.start
                if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                    d = min(abs(diff.x()),abs(diff.y()))
                    self.pos = self.start+QPoint(d if diff.x()>0 else -d,d if diff.y()>0 else -d)
                self.hover = QRect(self.start,self.pos).normalized()
        elif self.start is not None and self.tool=="M":
            if self.resize_drag:
                self.crop = QRect(self.original.topLeft(),self.pos).normalized()
            else:
                self.crop = self.original.translated(self.pos-self.start)
                self.crop.moveLeft(max(0,min(self.source.width()-self.crop.width(),self.crop.left())))
                self.crop.moveTop(max(0,min(self.source.height()-self.crop.height(),self.crop.top())))
            self.preview = QImage()
        self.update()

    def mouseReleaseEvent(self, event):
        if self.start is None:
            return
        self.mouseMoveEvent(event)
        start, self.start = self.start, None
        if not self.crop:
            self.commit(self.hover)
        elif self.tool=="M":
            self.commit(self.crop)
        else:
            text = ""
            if self.tool=="T":
                text, ok = QInputDialog.getText(self,"FrameInk",self.tr("Text|Текст"))
                if not ok or not text:
                    return
            if self.tool=="S":
                text = str(1+sum(c[0]=="S" for c in self.history))
            self.history.append((self.tool,start-self.crop.topLeft(),self.pos-self.crop.topLeft(),
                                 self.colors[self.tool=="H"],self.widths[self.style_key()],text))
            self.redo.clear()
            self.render()
        self.update()

    def keyPressEvent(self, event):
        key = event.key()
        seq = QKeySequence(event.keyCombination()).toString()
        if key==Qt.Key.Key_Escape:
            if not self.crop:
                self.close()
            else:
                self.crop = self.hover = QRect()
                self.start = None
                self.preview = QImage()
                self.queued_export = None
                self.history.clear()
                self.redo.clear()
                self.scroll.show()
                self.toolbar()
        elif seq=="Ctrl+,":
            self.host.settings()
        elif seq=="F1":
            self.scroll.setVisible(not self.scroll.isVisible())
        elif not self.crop:
            if seq in ("1","2","3","Space","L"):
                self.choose(("1","2","3","Space","L").index(seq))
            elif seq in ("Z","G"):
                self.toggle("zoom" if seq=="Z" else "guides")
            elif key==Qt.Key.Key_Return:
                self.commit(self.source.rect().adjusted(self.source.width()//4,self.source.height()//4,
                                                      -self.source.width()//4,-self.source.height()//4))
        elif seq in ("Ctrl+C","Ctrl+S","Ctrl+Shift+S"):
            self.export({"Ctrl+C":"copy","Ctrl+S":"save","Ctrl+Shift+S":"as"}[seq])
        elif seq in ("Ctrl+Z","Ctrl+Y"):
            self.undo(seq=="Ctrl+Y")
        elif len(seq)==1 and seq in TOOLS:
            self.select(seq)
        elif key in (Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Up, Qt.Key.Key_Down):
            delta = QPoint(int(key==Qt.Key.Key_Right)-int(key==Qt.Key.Key_Left),
                           int(key==Qt.Key.Key_Down)-int(key==Qt.Key.Key_Up))
            if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                delta *= 10
            rect = QRect(self.crop)
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                rect.setBottomRight(rect.bottomRight()+delta)
            else:
                rect.translate(delta)
            if rect.isValid() and self.source.rect().contains(rect):
                self.commit(rect)
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        if self.rendering:
            self.worker.requestInterruption()
            self.pending = False
            self.hide()
            self.closing = True
            event.ignore()
            return
        self.host.restore()
        self.deleteLater()


