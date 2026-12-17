"""Resolution-independent FrameInk toolbar art, in a 24-unit view box."""
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QColor, QPainter, QImage
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QAbstractButton, QApplication

ART = {
    "F":"M3 21L5 15L17 3L21 7L9 19Z M5 15L9 19 M14 6L18 10",
    "1":"M3 9V5H8 M10 5H14 M16 5H21V9 M21 12V15 M21 17V19H16 M14 19H10 M8 19H3V15 M3 12V11",
    "2":"M3 4H21V20H3Z M3 9H21",
    "3":"M2 4H22V18H2Z M12 18V21 M8 21H16",
    "Space":"M3 9V3H9 M15 3H21V9 M21 15V21H15 M9 21H3V15",
    "last":"M4 4V10H10 M4 10A8 8 0 1 1 5 17 M12 8V13L15 15",
    "Z":"M16 10A7 7 0 1 1 2 10A7 7 0 1 1 16 10 M14 15L21 22 M6 10H12 M9 7V13",
    "G":"M19 12A7 7 0 1 1 5 12A7 7 0 1 1 19 12 M12 2V8 M12 16V22 M2 12H8 M16 12H22",
    "M":"M2 12H22 M12 2V22 M9 5L12 2L15 5 M9 19L12 22L15 19 M5 9L2 12L5 15 M19 9L22 12L19 15",
    "A":"M4 20L20 4 M12 4H20V12", "L":"M4 20L20 4",
    "R":"M3 5H21V19H3Z", "E":"M22 12A10 6.5 0 1 1 2 12A10 6.5 0 1 1 22 12",
    "T":"M4 4H20 M12 4V20 M8 20H16",
    "S":"M22 12A10 10 0 1 1 2 12A10 10 0 1 1 22 12 M9 10L12 7V17 M9 17H15",
    "H":"M5 13L15 2L20 6L10 17Z M6 15L4 18H7L9 16 M2 22H22",
    "style":"M3 5H21 M3 12H21 M3 19H21 M7 3V7H9V3Z M15 10V14H17V10Z M8 17V21H10V17Z",
    "Ctrl+Z":"M9 4L3 10L9 16 M3 10H15A5 5 0 0 1 15 20H11",
    "Ctrl+Y":"M15 4L21 10L15 16 M21 10H9A5 5 0 0 0 9 20H13",
    "Ctrl+C":"M8 7H21V22H8Z M4 17V2H17V4",
    "Ctrl+S":"M4 3H17L21 7V21H4Z M8 3V9H16V3 M8 21V14H17V21",
    "Ctrl+,":"M19 12A7 7 0 1 1 5 12A7 7 0 1 1 19 12 M15 12A3 3 0 1 1 9 12A3 3 0 1 1 15 12 M12 2V5 M12 19V22 M2 12H5 M19 12H22 M5 5L7 7 M17 17L19 19 M5 19L7 17 M17 7L19 5",
    "Esc":"M5 5L19 19 M5 19L19 5",
}


def palette():
    if QApplication.palette().window().color().lightness() < 128:
        return "#111c2e", "#eff4ff", "#a8c5ff", "#2d3c53"
    return "#f8faff", "#152339", "#194fae", "#dce8fc"


class Tool(QAbstractButton):
    def __init__(self, label, symbol, key, active, picker, swatch=None):
        super().__init__()
        self.setText(label)
        self.setToolTip(label + ("  " + key if key else ""))
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.symbol, self.key, self.active = symbol, key, active
        self.picker, self.swatch = picker, swatch
        font = self.font()
        font.setPixelSize(12)
        self.setFont(font)
        self.setFixedSize(max(76 if picker else 56, self.fontMetrics().horizontalAdvance(label)+6),
                          70 if picker else 52)
        self.full_size = self.size()
        self.compact = False
        self.svg = None
        if symbol in ART:
            path = ART[symbol]
            self.svg = QSvgRenderer(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"><path d="{path}" fill="none" stroke="white" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/></svg>'.encode(), self)

    def fit(self, compact, width):
        self.compact = compact
        if compact:
            self.setFixedSize(width,44)
        else:
            self.setFixedSize(self.full_size)

    def paintEvent(self, event):
        bg, fg, accent, hover = palette()
        primary = self.symbol == "Ctrl+C"
        color = QColor(bg if primary else accent if self.active else fg)
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(Qt.PenStyle.NoPen)
            if primary or self.active or self.underMouse():
                p.setBrush(QColor(accent if primary else hover))
                p.drawRoundedRect(self.rect().adjusted(2,1,-2,-1),8,8)
            if self.active:
                p.setBrush(color)
                p.drawRoundedRect(self.width()//3,self.height()-5,self.width()//3,3,1,1)
            if not self.isEnabled():
                p.setOpacity(.46)
            if self.hasFocus():
                p.setPen(QColor(accent))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(self.rect().adjusted(1,1,-2,-2),8,8)
            p.save()
            p.translate(self.width()/2-11,10 if self.compact else 5)
            if self.svg:
                # Tint the vector in an isolated layer so the panel stays opaque.
                scale = self.devicePixelRatioF()
                layer = QImage(round(22*scale), round(22*scale), QImage.Format.Format_ARGB32_Premultiplied)
                layer.fill(0)
                with QPainter(layer) as icon:
                    self.svg.render(icon)
                    icon.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
                    icon.fillRect(layer.rect(),color)
                p.drawImage(QRectF(0,0,22,22),layer)
            elif self.swatch:
                p.setPen(color)
                p.setBrush(QColor(self.swatch))
                p.drawEllipse(0,2,17,17)
                p.drawLine(19,10,22,13)
                p.drawLine(22,13,25,10)
            elif self.symbol=="D":
                p.fillRect(2,6,18,10,color)
            else:
                step = 3 if self.symbol=="B" else 7
                for x in range(2,21,step):
                    for y in range(2,21,step):
                        if step==3 or (x+y-4)%14==0:
                            p.fillRect(x,y,step-1,step-1,color)
            p.restore()
            if self.compact:
                return
            p.setPen(color)
            p.drawText(0,26,self.width(),19,Qt.AlignmentFlag.AlignCenter,self.text())
            if self.picker:
                p.drawText(0,44,self.width(),18,Qt.AlignmentFlag.AlignCenter,self.key)
