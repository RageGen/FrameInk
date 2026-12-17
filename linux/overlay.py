"""Selection decorations are painted on the widget, never on exported pixels."""
from PySide6.QtCore import QRect, QPoint, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen
from panel import palette


def outline(p, rect, hovering):
    p.save()
    if hovering:
        p.fillRect(rect,QColor(48,129,255,34))
    r = rect.adjusted(1,1,-1,-1)
    if r.isValid():
        p.setPen(QPen(QColor(8,20,41,190),4))
        p.drawRect(r)
        p.setPen(QPen(QColor("#61a8ff"),2))
        p.drawRect(r)
        arm = min(17,r.width()//3,r.height()//3)
        p.setPen(QPen(QColor("white"),3))
        for x,dx in [(r.left(),arm),(r.right(),-arm)]:
            for y,dy in [(r.top(),arm),(r.bottom(),-arm)]:
                p.drawLine(x,y,x+dx,y)
                p.drawLine(x,y,x,y+dy)
    p.restore()


def precision(p, editor, screen):
    bg,fg,accent,_ = map(QColor,palette())
    x,y = editor.pos.x(),editor.pos.y()
    if editor.guides:
        p.setPen(QPen(accent,1,Qt.PenStyle.DashLine))
        p.drawLine(screen.left(),y,screen.right(),y)
        p.drawLine(x,screen.top(),x,screen.bottom())
    if not editor.zoom:
        return
    label = f"X {x}   Y {y}"
    w = max(105,p.fontMetrics().horizontalAdvance(label)+14)
    left = max(screen.left(),x+22 if x+w+22<=screen.right() else x-22-w)
    top = max(screen.top(),y+22 if y+160<=screen.bottom() else y-158)
    lens = QRect(left+(w-105)//2,top,105,105)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.save()
    clip = QPainterPath()
    clip.addEllipse(lens)
    p.setClipPath(clip)
    p.fillRect(lens,bg)
    p.drawImage(lens,editor.source,QRect(x-7,y-7,15,15))
    p.setPen(QColor(0,0,0,65))
    for n in range(7,105,7):
        p.drawLine(lens.x()+n,top,lens.x()+n,top+105)
        p.drawLine(lens.x(),top+n,lens.x()+105,top+n)
    p.restore()
    for color,width in [("black",4),("white",1)]:
        p.setPen(QPen(QColor(color),width))
        p.drawEllipse(lens)
        p.drawRect(lens.adjusted(49,49,-49,-49))
    badge = QRect(left,top+109,w,26)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(bg)
    p.drawRoundedRect(badge,5,5)
    p.setPen(fg)
    p.drawText(badge,Qt.AlignmentFlag.AlignCenter,label)


def hint(p, editor, rect, screen):
    tr = editor.tr
    bg,fg,accent,_ = map(QColor,palette())
    message = f"{rect.width()} × {rect.height()}"+tr(" px| пикс.") if rect else ""
    if editor.start is None:
        action = (tr("Click monitor|Выберите монитор") if editor.mode==2 else
                  tr("Click window|Выберите окно") if editor.mode==1 else
                  tr("Drag to select|Выделите область мышью"))
        message = "   •   ".join(filter(None,[message,action,tr("Ctrl+A select all   •   Esc cancel|Ctrl+A весь экран   •   Esc отмена")]))
    fm = p.fontMetrics()
    w,h = min(screen.width(),fm.horizontalAdvance(message)+32),fm.height()+18
    x = min(screen.right()-w+1,max(screen.left(),rect.x())) if rect else screen.center().x()-w//2
    y = rect.top()-h-10 if rect and rect.top()-h-10>=screen.top() else screen.bottom()-h-20
    if rect and y>rect.top() and rect.bottom()+h+10<screen.bottom():
        y = rect.bottom()+10
    box = QRect(x,y,w,h)
    if editor.scroll.isVisible():
        bar = editor.scroll.geometry()
        if p.transform().mapRect(box).intersects(bar):
            box.moveTop(round(p.transform().inverted()[0].map(QPoint(0,bar.bottom()+9)).y()))
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(bg)
    p.setPen(accent)
    p.drawRoundedRect(box,7,7)
    p.setPen(fg)
    p.drawText(box,Qt.AlignmentFlag.AlignCenter,fm.elidedText(message,Qt.TextElideMode.ElideRight,w-14))
    p.setBrush(Qt.BrushStyle.NoBrush)
