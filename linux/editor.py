import math
from panel import Tool, palette
from selection import translated, bounds, hit, resize_rect
from overlay import outline, precision, hint
from PIL import Image, ImageFilter
from PySide6.QtCore import Qt, QPoint, QRect, QThread, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPolygon, QFont, QKeySequence, QPixmap, QIcon
from PySide6.QtWidgets import (QWidget, QFrame, QGridLayout, QColorDialog, QInputDialog, QMenu, QPlainTextEdit, QLabel, QListWidget, QSlider, QPushButton,
                                QVBoxLayout, QScrollArea)

COLORS = [("Coral|Коралловый","#ed3149"),("Blue|Синий","#4169e1"),
          ("Green|Зелёный","#2e8b57"),("Purple|Фиолетовый","#8a2be2"),
          ("White|Белый","#ffffff"),("Black|Чёрный","#000000"),
          ("Yellow|Жёлтый","#ffdd00"),("Orange|Оранжевый","#ff8c00"),
          ("Sky blue|Голубой","#00bfff"),("Pink|Розовый","#ff69b4"),("Lime|Лаймовый","#32cd32")]
LIMITS = {"I":(1,12),"B":(1,40),"P":(2,64)}
PRESETS = {"I":(1,2,4,6,8,12),"B":(3,6,10,16,24,40),"P":(4,8,12,16,24,32,48,64)}

TOOLS = "MALRETHSBPDF"
LABELS = ["Move|Сдвиг", "Arrow|Стрелка", "Line|Линия", "Box|Рамка", "Ellipse|Овал",
          "Text|Текст", "Highlight|Маркер", "Step|Номер", "Blur|Размытие",
          "Pixelate|Мозаика", "Redact|Скрыть", "Pencil|Карандаш"]
SHORTCUTS = {"M":"Ctrl+M","H":"M","E":"C","P":"B","B":"Shift+B","S":"N","D":"Shift+D",
             "A":"A","L":"L","R":"R","T":"T","F":"P"}
KEY_TO_TOOL = {key:tool for tool,key in SHORTCUTS.items()}
KEY_TO_TOOL.update({"E":"E","H":"H"})

def mark(image, command):
    tool, a, b, color, width, text = command
    box = QRect(a, b).normalized().intersected(image.rect())
    if tool=="F":
        with QPainter(image) as p:
            pencil(p,text if isinstance(text,tuple) else (a,b),color,width)
        return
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
        if tool not in "ST":
            draw_shape(p,tool,a,b,box,color,width)
            return
        ink = QColor(color)
        p.setPen(ink)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        font = QFont("Sans Serif")
        font.setBold(True)
        font.setPixelSize(16 if tool=="S" else 20)
        p.setFont(font)
        if tool == "S":
            w = max(34,p.fontMetrics().horizontalAdvance(text)+8)
            badge = QRect(max(0,min(a.x()-w//2,image.width()-w)),
                          max(0,min(a.y()-17,image.height()-34)),w,34)
            p.setBrush(ink)
            p.setPen(QPen(QColor("black" if ink.lightnessF()>.8 else "white"),2))
            p.drawRoundedRect(badge.adjusted(1,1,-1,-1),16,16)
            dark = ink.red()*299+ink.green()*587+ink.blue()*114 < 140000
            p.setPen(QColor("white" if dark else "black"))
            p.drawText(badge,Qt.AlignmentFlag.AlignCenter,text)
        else:
            for i,line in enumerate(text.split("\n")):
                p.drawText(a + QPoint(0,p.fontMetrics().ascent()+i*p.fontMetrics().lineSpacing()),line)



def pencil(p,points,color,width):
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(QColor(color),width,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin))
    if len(points)==1:
        p.drawPoint(points[0])
    else:
        p.drawPolyline(QPolygon(points))


def draw_shape(p,tool,a,b,box,color,width):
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


class Renderer(QThread):
    def run(self):
        self.error = None
        try:
            self.image = self.source.copy(self.crop)
            for command in self.commands:
                if self.isInterruptionRequested():
                    return
                mark(self.image, command)
            # Masks must survive later highlights, filters and incremental draws.
            for command in self.masks:
                mark(self.image,command)
        except Exception as exc:
            self.error = str(exc)


class TextField(QPlainTextEdit):
    committed = Signal()

    def keyPressEvent(self,event):
        if event.key()==Qt.Key.Key_Escape or (event.key() in (Qt.Key.Key_Return,Qt.Key.Key_Enter)
                                                and event.modifiers() & Qt.KeyboardModifier.ControlModifier):
            self.committed.emit()
        else:
            super().keyPressEvent(event)

    def focusOutEvent(self,event):
        super().focusOutEvent(event)
        self.committed.emit()


class Editor(QWidget):
    def __init__(self, host, image, monitors, windows, mode):
        super().__init__()
        self.host, self.tr = host, host.translate
        self.source, self.monitors, self.windows = image, monitors, windows
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setMouseTracking(True)
        from PySide6.QtGui import QGuiApplication
        app = QGuiApplication.instance()
        app.screenAdded.connect(self.screen_changed)
        app.screenRemoved.connect(self.screen_changed)
        for screen in app.screens():
            screen.geometryChanged.connect(self.screen_changed)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.move_only = False
        self.mode, self.tool = mode if mode < 3 else 0, "M"
        self.crop, self.hover = QRect(), QRect()
        self.start = None
        self.panel_hidden = False
        self.edits = []
        self.drag_object = None
        self.edit_text = None
        self.selected = None
        self.path = []
        self.digits = ""
        self.pos = QPoint()
        self.history, self.redo = [], []
        self.guides, self.zoom = host.guides, host.zoom
        self.preview = QImage()
        self.preview_crop = QRect()
        self.preview_commands = []
        self.field = TextField(self)
        self.field.setAccessibleName(self.tr("Annotation text|Текст подписи"))
        self.field.setPlaceholderText(self.tr("Ctrl+Enter to finish|Ctrl+Enter — готово"))
        self.field.hide()
        self.field.setStyleSheet("font-weight:bold;font-size:20px;")
        self.field.committed.connect(self.finish_text)
        self.failed = False
        self.worker = Renderer(self)
        self.worker.finished.connect(self.rendered)
        self.pending = self.rendering = self.closing = False
        self.queued_export = None
        self.colors = [host.cfg.value("ink", "#ed3149"), host.cfg.value("marker", "#ffdd00")]
        self.widths = {key: host.cfg.value("size"+key, default, int)
                       for key, default in zip("IBP", (4, 10, 16))}
        self.scroll = QScrollArea(self)
        self.scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.drawer = QFrame(self)
        self.drawer.setObjectName("drawer")
        self.drawer.setStyleSheet("QFrame#drawer {background:palette(window);border-radius:12px;}")
        row = QVBoxLayout(self.drawer)
        row.setContentsMargins(14,14,14,14)
        self.size_label = QLabel()
        row.addWidget(self.size_label)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(1,64)
        self.slider.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.slider.valueChanged.connect(self.size_changed)
        row.addWidget(self.slider)
        row.addWidget(QLabel(self.tr("Layers|Слои")))
        self.layers = QListWidget()
        self.layers.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.layers.itemClicked.connect(self.pick_layer)
        row.addWidget(self.layers)
        remove = QPushButton(self.tr("Delete selected|Удалить выбранное"))
        remove.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        remove.clicked.connect(self.delete_selected)
        row.addWidget(remove)
        self.drawer.hide()
        self.toolbar()
        if mode == 3:
            self.commit(self.source.rect())
        elif mode == 4:
            last = self.host.cfg.value("last", QRect())
            if isinstance(last, QRect) and self.source.rect().contains(last):
                self.commit(last)

    def screen_changed(self, *_):
        if self.host.editor is self and not self.closing and self.isEnabled():
            self.close()
            self.host.notify(self.tr("Display changed. Capture again.|Экран изменился. Сделайте новый снимок."))

    def resizeEvent(self, event):
        self.drawer.setGeometry(12,12,min(240,self.width()-24),min(380,self.height()-24))
        self.place_bar()

    def pick_layer(self,item):
        self.move_only = False
        self.tool = "M"
        self.selected = self.layers.row(item)
        self.toolbar()

    def delete_selected(self):
        if self.selected is not None and not self.queued_export:
            self.change(None,self.selected)

    def sync_drawer(self):
        if self.drawer.isHidden():
            return
        self.layers.clear()
        labels = dict(zip(TOOLS,LABELS))
        for i,command in enumerate(self.history):
            self.layers.addItem(f"{i+1}   "+self.tr(labels[command[0]]))
        if self.selected is not None:
            self.layers.setCurrentRow(self.selected)
        self.slider.blockSignals(True)
        self.slider.setRange(*LIMITS[self.style_key()])
        self.slider.setValue(self.widths[self.style_key()])
        self.slider.blockSignals(False)
        self.size_label.setText(self.tr("Size|Размер")+f"  {self.slider.value()} px")
        self.drawer.raise_()

    def place_bar(self):
        if self.picking:
            return
        view = self.view()
        anchor = self.crop.center() if self.crop else self.pos
        screen = next((r for r in self.monitors if r.contains(anchor)),self.source.rect())
        left = view.x()+screen.left()*view.width()//self.source.width()
        available = min(self.width(),screen.width()*view.width()//self.source.width())
        # A letterboxed single image still has the full window for controls.
        if len(self.monitors)<2:
            left,available = 0,self.width()
        layout = self.bar.layout()
        compact = available < self.natural_width+12
        count = layout.count()
        columns = min(count,max(1,(available-26)//39))
        if compact:
            columns = math.ceil(count/math.ceil(count/columns))
        if self.bar_layout != (compact,columns):
            self.bar_layout = (compact,columns)
            buttons = self.bar.findChildren(Tool)
            for index, button in enumerate(buttons):
                button.fit(compact,37)
                layout.removeWidget(button)
                layout.addWidget(button,index//columns,index%columns)
            layout.invalidate()
            self.bar.setFixedSize(layout.sizeHint())
        width = min(max(1,available-12),self.bar.width())
        extra = self.scroll.horizontalScrollBar().sizeHint().height() if width < self.bar.width() else 0
        height = self.bar.height()+extra
        y = 12
        if self.crop:
            view = self.view()
            top = view.top()+self.crop.top()*view.height()//self.source.height()
            bottom = view.top()+(self.crop.bottom()+1)*view.height()//self.source.height()
            if bottom+height+16 <= self.height():
                y = bottom+10
            elif top > height+16:
                y = top-height-10
        x = left+(available-width)//2
        if self.crop:
            right = view.x()+(self.crop.right()+1)*view.width()//self.source.width()
            x = max(left+6,min(right-width,left+available-width-6))
            if y==12 and top<=height+16:
                y = max(0,self.height()-height-8)
        self.scroll.setGeometry(x,y,width,height)

    def toolbar(self):
        self.sync_drawer()
        self.picking = self.crop.isEmpty()
        self.setCursor(Qt.CursorShape.CrossCursor)
        if self.picking:
            self.scroll.hide()
            old = self.scroll.takeWidget()
            if old:
                old.deleteLater()
            self.bar = None
            self.setFocus()
            self.update()
            return
        self.scroll.setVisible(not self.panel_hidden)
        self.bar = QWidget()
        self.bar.setObjectName("panel")
        self.bar.setCursor(Qt.CursorShape.ArrowCursor)
        self.scroll.setStyleSheet("QScrollArea {background:transparent;border:none} "
                                  "QWidget#panel {background:"+palette()[0]+";border-radius:11px}")
        layout = QGridLayout(self.bar)
        layout.setContentsMargins(6,8,6,8)
        layout.setSpacing(2)
        def add(label, fn, key="", active=False, symbol=None, swatch=None):
            button = Tool(self.tr(label),symbol or key,key,active,False,swatch)
            button.clicked.connect(lambda checked=False: self.activate(fn,button))
            layout.addWidget(button,0,layout.count())
            return button
        labels = dict(zip(TOOLS,LABELS))
        for key in "MFALREITSHKBPD":
            if key in "IK":
                i = int(key=="K")
                add(("Ink|Цвет","Marker|Маркер")[i],lambda i=i: self.color(i),swatch=self.colors[i])
            else:
                add(labels[key],lambda k=key: self.select(k),SHORTCUTS[key],key==self.tool,key)
        if self.tool in "ALREBPF":
            add("Style|Стиль",self.style_dialog,symbol="style")
        self.back = add("Undo|Отмена",lambda: self.undo(False),"Ctrl+Z")
        self.forward = add("Redo|Повтор",lambda: self.undo(True),"Ctrl+Shift+Z",symbol="Ctrl+Y")
        self.update_history()
        add("Copy|Копия",lambda: self.export("copy"),"Ctrl+C")
        save = add("Save|Сохранить",lambda: self.export("save"),"Ctrl+S")
        save.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        save.customContextMenuRequested.connect(lambda _: self.export("as"))
        save.setToolTip(save.toolTip()+self.tr("\nSave As|\nСохранить как")+"  Ctrl+Shift+S")
        add("Settings|Настройки",self.host.settings,"Ctrl+,")
        add("Close|Закрыть",self.close,"Ctrl+Q",symbol="Esc")
        self.natural_width = layout.sizeHint().width()
        self.bar_layout = None
        self.bar.setFixedSize(layout.sizeHint())
        old = self.scroll.takeWidget()
        if old:
            old.deleteLater()
        self.scroll.setWidget(self.bar)
        self.place_bar()
        self.setFocus()
        self.update()

    def activate(self, fn, button):
        self.finish_text()
        self.popup_point = button.mapToGlobal(QPoint(0,button.height()))
        fn()

    def finish_text(self):
        if self.field.isHidden():
            return
        text = self.field.toPlainText()
        self.field.clear()
        self.field.hide()
        if text and self.crop:
            command = ("T",self.text_origin,self.text_origin,self.colors[0],self.widths["I"],text)
            if self.edit_text is not None:
                command = (*self.history[self.edit_text][:-1],text)
            self.change(command,self.edit_text)
        self.edit_text = None
        self.setFocus()

    def update_history(self):
        self.back.setEnabled(bool(self.history or self.edits))
        self.forward.setEnabled(bool(self.redo))
        self.sync_drawer()

    def style_dialog(self):
        key = self.style_key()
        menu = QMenu(self)
        prefix = {"I":"","B":self.tr("Radius |Радиус "),"P":self.tr("Block |Блок ")}[key]
        for n in PRESETS[key]:
            action = menu.addAction(prefix+str(n)+self.tr(" px| пикс."))
            action.setCheckable(True)
            action.setChecked(n==self.widths[key])
            action.setData(n)
        other = menu.addAction(self.tr("Custom…|Другой размер…"))
        action = menu.exec(self.popup_point)
        if action==other:
            value, ok = QInputDialog.getInt(self,"FrameInk",self.tr("Size (px)|Размер (пикс.)"),
                                            self.widths[key],*LIMITS[key])
            if ok:
                self.size_changed(value)
        elif action:
            self.size_changed(action.data())
        menu.deleteLater()

    def style_key(self):
        return self.tool if self.tool in "BP" else "I"

    def size_changed(self, value):
        low,high = LIMITS[self.style_key()]
        value = min(high,max(low,value))
        self.widths[self.style_key()] = value
        self.host.cfg.setValue("size"+self.style_key(), value)
        self.sync_drawer()

    def color(self, i):
        menu = QMenu(self)
        for label, value in COLORS:
            chip = QPixmap(18,18)
            chip.fill(Qt.GlobalColor.transparent)
            with QPainter(chip) as painter:
                painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                painter.setBrush(QColor(value))
                painter.setPen(QColor("gray"))
                painter.drawEllipse(1,1,15,15)
            action = menu.addAction(QIcon(chip),self.tr(label))
            action.setData(value)
            action.setCheckable(True)
            action.setChecked(self.colors[i]==value)
        other = menu.addAction(self.tr("Custom…|Другой цвет…"))
        action = menu.exec(self.popup_point)
        menu.deleteLater()
        if not action:
            return
        color = QColorDialog.getColor(QColor(self.colors[i]),self) if action==other else QColor(action.data())
        if color.isValid():
            if self.selected is not None:
                command = list(self.history[self.selected])
                command[3] = color.name()
                self.change(tuple(command),self.selected)
            self.colors[i] = color.name()
            self.host.cfg.setValue(("ink","marker")[i], color.name())
            self.toolbar()

    def toggle(self, name):
        self.host.toggle(name)
        setattr(self, name, getattr(self.host, name))
        self.toolbar()

    def select(self, key, move_only=False):
        self.move_only = move_only
        self.selected = None
        self.tool = "M" if self.tool==key else key
        self.toolbar()

    def commit(self, rect):
        self.crop = rect.intersected(self.source.rect())
        if self.crop.isEmpty():
            self.update()
            return
        self.mode = 0
        self.host.cfg.setValue("last", self.crop)
        self.render()
        self.toolbar()

    def render(self):
        if hasattr(self,"back") and self.crop and not self.picking:
            self.update_history()
        if self.rendering:
            self.update()
            self.pending = True
            self.worker.requestInterruption()
            return
        count = len(self.preview_commands)
        if (not self.preview.isNull() and self.preview_crop == self.crop
                and self.history[:count] == self.preview_commands):
            self.worker.source = self.preview
            self.worker.crop = self.preview.rect()
            self.worker.commands = self.history[count:]
        else:
            self.worker.source = self.source
            self.worker.crop = QRect(self.crop)
            self.worker.commands = self.history.copy()
        # Keep annotations fixed to the source when the selection moves.
        delta = -self.crop.topLeft()
        self.worker.commands = [translated(c,delta) for c in self.worker.commands]
        self.worker.masks = [translated(c,delta) for c in self.history if c[0]=="D"]
        self.failed = False
        self.request_crop = QRect(self.crop)
        self.request_commands = self.history.copy()
        self.rendering = True
        self.worker.start()
        self.update()

    def rendered(self):
        self.rendering = False
        self.worker.source = QImage()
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
            self.queued_export = None
            self.failed = True
            self.scroll.setEnabled(True)
            self.update()
            self.host.warn(self.worker.error)
        else:
            self.preview = self.worker.image
            self.preview_crop = self.request_crop
            self.preview_commands = self.request_commands
            self.update()
            if self.queued_export:
                kind, self.queued_export = self.queued_export, None
                self.scroll.setEnabled(True)
                self.export(kind)

    def export(self, kind):
        self.finish_text()
        if self.start is not None or self.closing or self.queued_export or not self.crop:
            return
        if self.failed:
            self.render()
        if self.rendering:
            self.drawer.hide()
            self.scroll.setEnabled(False)
            self.queued_export = kind
            return
        if self.preview.isNull() or self.preview_crop != self.crop or self.preview_commands != self.history:
            return
        self.host.export(self.preview, kind)

    def change(self,command,index=None):
        self.edits.append(self.history.copy())
        if len(self.edits)>100:
            self.edits.pop(0)
        self.redo.clear()
        if index is None:
            self.history.append(command)
        elif command is None:
            del self.history[index]
            self.selected = None
            number = 0
            for i,item in enumerate(self.history):
                if item[0]=="S":
                    number += 1
                    self.history[i] = (*item[:-1],str(number))
        else:
            self.history[index] = command
        self.render()

    def undo(self, reverse):
        src,dst = (self.redo,self.edits) if reverse else (self.edits,self.redo)
        if src:
            dst.append(self.history)
            self.history = src.pop()
        elif not reverse and self.history:
            self.redo.append(self.history)
            self.history = self.history[:-1]
        else:
            return
        self.selected = None
        self.render()

    def view(self):
        size = self.source.size().scaled(self.size(), Qt.AspectRatioMode.KeepAspectRatio)
        return QRect((self.width()-size.width())//2, (self.height()-size.height())//2, size.width(), size.height())

    def point(self, event):
        view = self.view()
        p = event.position().toPoint()-view.topLeft()
        return QPoint(max(0,min(self.source.width()-1,p.x()*self.source.width()//view.width())),
                      max(0,min(self.source.height()-1,p.y()*self.source.height()//view.height())))

    def monitor(self):
        return next((r for r in self.monitors if r.contains(self.pos)),self.source.rect())

    def target(self):
        if self.mode==2:
            return self.monitor()
        if not self.mode:
            return QRect()
        return next((r.intersected(self.source.rect()) for r in self.windows if r.contains(self.pos)),QRect())

    def paintEvent(self, event):
        with QPainter(self) as p:
            p.fillRect(self.rect(), QColor("#141820"))
            view = self.view()
            p.translate(view.topLeft())
            p.scale(view.width()/self.source.width(), view.height()/self.source.height())
            p.drawImage(0,0,self.source)
            rect = self.crop if self.crop else self.hover
            p.fillRect(self.source.rect(),QColor(9,16,27,133))
            moving = self.crop and self.start is not None and self.tool=="M" and self.drag_object is None
            picking = not self.crop or moving
            if rect:
                if picking:
                    p.drawImage(rect,self.source,rect)
                    if not self.preview.isNull() and self.preview_commands == self.history:
                        p.save()
                        p.setClipRect(rect)
                        p.drawImage(self.preview_crop.topLeft(),self.preview)
                        p.restore()
                    outline(p,rect,self.start is None)
                else:
                    if self.failed or self.rendering:
                        bg,fg,_,_ = palette()
                        p.fillRect(rect,QColor(bg))
                        p.setPen(QColor(fg))
                        msg = self.tr("Preview failed|Ошибка просмотра") if self.failed else self.tr("Processing…|Обработка…")
                        p.drawText(rect,Qt.AlignmentFlag.AlignCenter,msg)
                    elif not self.preview.isNull():
                        p.drawImage(rect,self.preview)
                    p.setPen(QPen(QColor("#719dff"),2))
                    p.drawRect(rect)
                    if self.tool=="M":
                        radius = max(2,round(4*self.source.width()/view.width()))
                        p.setBrush(QColor("white"))
                        for point in self.handles().values():
                            p.drawEllipse(point,radius,radius)
                        p.setBrush(Qt.BrushStyle.NoBrush)
            if self.start is not None and self.crop and self.tool not in "MST":
                p.save()
                p.setClipRect(self.crop)
                box = QRect(self.start,self.pos).normalized()
                if self.tool=="F":
                    pencil(p,self.path,self.colors[0],self.widths["I"])
                elif self.tool in "BP":
                    p.fillRect(box,QColor(105,155,255,95))
                    p.setPen(QColor("#719dff"))
                    p.drawRect(box)
                else:
                    draw_shape(p,self.tool,self.start,self.pos,box,self.colors[self.tool=="H"],
                               self.widths[self.style_key()])
                for command in self.history:
                    if command[0]=="D":
                        mask = QRect(command[1],command[2]).normalized()
                        p.fillRect(mask,QColor("black"))
                p.restore()
            if self.selected is not None and self.crop:
                box = bounds(self.history[self.selected])
                if self.drag_object is not None and self.start is not None:
                    box.translate(self.pos-self.start)
                p.setPen(QPen(QColor("#a8c5ff"),2,Qt.PenStyle.DashLine))
                p.drawRect(box.adjusted(-4,-4,4,4))
            if picking:
                screen = self.monitor()
                hint(p,self,rect,screen)
                if not self.crop:
                    precision(p,self,screen)

    def handles(self):
        r = self.crop
        return {"nw":r.topLeft(),"ne":r.topRight(),"sw":r.bottomLeft(),"se":r.bottomRight(),
                "n":QPoint(r.center().x(),r.top()),"s":QPoint(r.center().x(),r.bottom()),
                "w":QPoint(r.left(),r.center().y()),"e":QPoint(r.right(),r.center().y())}

    def handle_at(self, pos):
        if self.crop and self.tool=="M":
            radius = 9*self.source.width()/max(1,self.view().width())
            distance, name = min(((p-pos).manhattanLength(),name) for name,p in self.handles().items())
            if distance <= radius:
                return name

    def clear_selection(self):
        self.drawer.hide()
        self.field.clear()
        self.field.hide()
        self.worker.requestInterruption()
        self.queued_export = self.selected = self.start = self.drag_object = None
        self.scroll.setEnabled(True)
        self.crop = self.hover = QRect()
        self.mode,self.tool = 0,"M"
        self.panel_hidden = self.failed = False
        self.preview = QImage()
        self.toolbar()

    def object_at(self,point):
        return next((i for i in reversed(range(len(self.history))) if hit(self.history[i],point)),None)

    def mousePressEvent(self,event):
        if self.queued_export or self.start is not None:
            return
        self.finish_text()
        self.setFocus()
        if event.button()==Qt.MouseButton.RightButton:
            self.popup_point = event.globalPosition().toPoint()
            self.color(int(self.tool=="H"))
            return
        if event.button()!=Qt.MouseButton.LeftButton or not self.view().contains(event.position().toPoint()):
            return
        self.pos = self.point(event)
        self.resize_drag = self.handle_at(self.pos)
        self.selected = self.drag_object = None
        if self.crop and not self.resize_drag and not self.crop.contains(self.pos):
            if self.tool!="M":
                return
            self.clear_selection()
        if self.crop and self.tool=="M" and not self.resize_drag:
            self.selected = self.drag_object = None if self.move_only else self.object_at(self.pos)
            self.sync_drawer()
        self.start = self.pos
        self.original = QRect(self.crop)
        self.path = [self.pos]
        if not self.crop or self.tool=="M":
            self.scroll.hide()
        self.update()

    def mouseMoveEvent(self,event):
        self.pos = self.point(event)
        if not self.crop:
            if self.mode or self.start is None or self.start==self.pos:
                self.hover = self.target()
            else:
                diff = self.pos-self.start
                if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                    side = min(abs(diff.x()),abs(diff.y()))
                    diff = QPoint(side if diff.x()>0 else -side,side if diff.y()>0 else -side)
                if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                    x,y = self.start.x(),self.start.y()
                    dx = min(abs(diff.x()),x,self.source.width()-1-x)
                    dy = min(abs(diff.y()),y,self.source.height()-1-y)
                    self.hover = QRect(self.start-QPoint(dx,dy),self.start+QPoint(dx,dy))
                else:
                    self.hover = QRect(self.start,self.start+diff).normalized()
        elif self.tool=="M":
            if self.start is None:
                edge = self.handle_at(self.pos)
                cursors = {"nw":Qt.CursorShape.SizeFDiagCursor,"se":Qt.CursorShape.SizeFDiagCursor,
                           "sw":Qt.CursorShape.SizeBDiagCursor,"ne":Qt.CursorShape.SizeBDiagCursor,
                           "n":Qt.CursorShape.SizeVerCursor,"s":Qt.CursorShape.SizeVerCursor,
                           "w":Qt.CursorShape.SizeHorCursor,"e":Qt.CursorShape.SizeHorCursor}
                self.setCursor(cursors.get(edge,Qt.CursorShape.OpenHandCursor if self.crop.contains(self.pos)
                                           else Qt.CursorShape.CrossCursor))
            elif self.drag_object is None:
                if self.resize_drag:
                    self.crop = resize_rect(self.original,self.resize_drag,self.pos,event.modifiers(),self.source.rect())
                else:
                    self.crop = self.original.translated(self.pos-self.start)
                    self.crop.moveLeft(max(0,min(self.source.width()-self.crop.width(),self.crop.left())))
                    self.crop.moveTop(max(0,min(self.source.height()-self.crop.height(),self.crop.top())))
        elif self.start is not None and self.tool=="F" and self.pos!=self.path[-1]:
            self.path.append(self.pos)
        self.update()

    def begin_text(self,point,position,index=None):
        self.edit_text = index
        self.text_origin = point
        width = min(320,self.width())
        self.field.setGeometry(max(0,min(position.x(),self.width()-width)),max(0,min(position.y(),self.height()-104)),width,104)
        if index is not None:
            self.field.setPlainText(self.history[index][-1])
            self.field.selectAll()
        self.field.show()
        self.field.raise_()
        self.field.setFocus()

    def mouseDoubleClickEvent(self,event):
        if self.queued_export or event.button()!=Qt.MouseButton.LeftButton:
            return
        point = self.point(event)
        if not self.crop.contains(point):
            return
        index = self.object_at(point)
        if index is not None and self.history[index][0]=="T":
            self.begin_text(self.history[index][1],event.position().toPoint(),index)
        elif index is None and self.host.cfg.value("doubleClick",False,bool):
            self.export("copy")

    def mouseReleaseEvent(self,event):
        if self.start is None or event.button()!=Qt.MouseButton.LeftButton:
            return
        self.mouseMoveEvent(event)
        start,self.start = self.start,None
        if not self.crop:
            self.commit(self.hover)
        elif self.tool=="M":
            self.scroll.setVisible(not self.panel_hidden)
            if self.drag_object is not None:
                index,self.drag_object = self.drag_object,None
                if start!=self.pos:
                    self.change(translated(self.history[index],self.pos-start),index)
            elif self.crop!=self.original:
                self.commit(self.crop)
        elif self.tool=="T":
            self.begin_text(start,event.position().toPoint())
        elif start!=self.pos or self.tool in "SF":
            data = ""
            if self.tool=="S":
                data = str(1+sum(c[0]=="S" for c in self.history))
            elif self.tool=="F":
                data = tuple(self.path)
            self.change((self.tool,start,self.pos,self.colors[self.tool=="H"],self.widths[self.style_key()],data))
        self.update()

    def wheelEvent(self,event):
        if self.queued_export or not event.angleDelta().y():
            return
        step = 1 if event.angleDelta().y()>0 else -1
        if self.selected is not None:
            command = list(self.history[self.selected])
            low,high = LIMITS.get(command[0],LIMITS["I"])
            command[4] = min(high,max(low,command[4]+step))
            self.change(tuple(command),self.selected)
            value = command[4]
        else:
            self.size_changed(self.widths[self.style_key()]+step)
            value = self.widths[self.style_key()]
        from PySide6.QtWidgets import QToolTip
        QToolTip.showText(event.globalPosition().toPoint(),f"{value} px",self)
        event.accept()

    def keyPressEvent(self,event):
        key = event.key()
        seq = QKeySequence(event.keyCombination()).toString()
        if not seq.isdigit():
            self.digits = ""
        if key==Qt.Key.Key_Escape:
            if self.queued_export or self.start is not None:
                self.clear_selection()
            elif not self.field.isHidden():
                self.field.clear()
                self.field.hide()
                self.setFocus()
            elif self.selected is not None or self.tool!="M":
                self.select("M")
            elif self.drawer.isVisible():
                self.drawer.hide()
            else:
                self.close()
        elif self.queued_export or self.start is not None:
            return
        elif seq.isdigit():
            self.digits = (self.digits+seq)[-2:]
            self.size_changed(max(1,min(64,int(self.digits))))
        elif seq=="Ctrl+Q":
            self.close()
        elif seq=="Ctrl+Backspace":
            self.clear_selection()
        elif seq=="Ctrl+,":
            self.host.settings()
        elif seq=="Space":
            self.drawer.setVisible(self.drawer.isHidden())
            self.sync_drawer()
        elif seq=="Ctrl+A":
            self.commit(self.source.rect())
        elif seq in ("Ctrl+C","Ctrl+S","Ctrl+Shift+S"):
            if not self.crop:
                self.commit(self.source.rect())
            self.export({"Ctrl+C":"copy","Ctrl+S":"save","Ctrl+Shift+S":"as"}[seq])
        elif seq=="F1":
            self.panel_hidden = not self.panel_hidden
            self.scroll.setVisible(bool(self.crop) and not self.panel_hidden)
        elif seq=="G":
            color = self.source.pixelColor(self.pos).name()
            self.colors[0] = color
            self.host.cfg.setValue("ink",color)
            self.toolbar()
        elif not self.crop:
            if seq in ("Z","Shift+G"):
                self.toggle("zoom" if seq=="Z" else "guides")
            elif key in (Qt.Key.Key_QuoteLeft,Qt.Key.Key_AsciiTilde):
                self.commit(self.monitor())
            elif key in (Qt.Key.Key_Return,Qt.Key.Key_Enter):
                r = self.monitor()
                self.commit(self.target() if self.mode else QRect(r.x()+r.width()//4,r.y()+r.height()//4,
                                                                  r.width()//2,r.height()//2))
            elif seq in KEY_TO_TOOL:
                self.commit(self.source.rect())
                self.select(KEY_TO_TOOL[seq],seq=="Ctrl+M")
        elif seq in ("Ctrl+Z","Ctrl+Y","Ctrl+Shift+Z"):
            self.undo(seq!="Ctrl+Z")
        elif key==Qt.Key.Key_Delete:
            self.delete_selected()
        elif seq=="S":
            self.select("M")
        elif seq in KEY_TO_TOOL:
            self.select(KEY_TO_TOOL[seq],seq=="Ctrl+M")
        elif key in (Qt.Key.Key_Left,Qt.Key.Key_Right,Qt.Key.Key_Up,Qt.Key.Key_Down):
            delta = QPoint(int(key==Qt.Key.Key_Right)-int(key==Qt.Key.Key_Left),
                           int(key==Qt.Key.Key_Down)-int(key==Qt.Key.Key_Up))
            rect = QRect(self.crop)
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                    delta.setY(-delta.y())
                    rect.setTopLeft(rect.topLeft()-delta)
                rect.setBottomRight(rect.bottomRight()+delta)
            else:
                rect.translate(delta)
            if rect.isValid() and self.source.rect().contains(rect):
                self.commit(rect)
        else:
            super().keyPressEvent(event)

    def closeEvent(self, event):
        self.field.clear()
        self.field.hide()
        if self.rendering:
            self.worker.requestInterruption()
            self.pending = False
            self.hide()
            self.closing = True
            event.ignore()
            return
        self.host.restore()
        self.deleteLater()


