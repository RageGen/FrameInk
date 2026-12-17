"""Source-pixel geometry shared by the editor and render worker."""
from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QFont, QFontMetrics


def translated(command, delta):
    tool,a,b,color,width,data = command
    if tool=="F" and isinstance(data,tuple):
        data = tuple(point+delta for point in data)
    return tool,a+delta,b+delta,color,width,data


def bounds(command):
    tool,a,b,_,width,data = command
    if tool=="T":
        font = QFont("Sans Serif")
        font.setBold(True)
        font.setPixelSize(20)
        metrics = QFontMetrics(font)
        lines = data.split("\n")
        return QRect(a.x(),a.y(),max(map(metrics.horizontalAdvance,lines)),metrics.lineSpacing()*len(lines))
    if tool=="S":
        return QRect(a.x()-17,a.y()-17,34,34)
    box = QRect(a,b).normalized()
    if tool=="F" and isinstance(data,tuple):
        for point in data:
            box |= QRect(point,point)
    return box


def hit(command, point):
    tool,a,b,_,width,_ = command
    box = bounds(command)
    pad = max(4,width//2) if tool in "ALREF" else 2
    if not box.adjusted(-pad,-pad,pad,pad).contains(point):
        return False
    if tool=="R":
        return not box.adjusted(pad,pad,-pad,-pad).contains(point)
    if tool in "AL":
        line = b-a
        t = QPoint.dotProduct(point-a,line)/max(1,QPoint.dotProduct(line,line))
        return (point-a-line*max(0,min(1,t))).manhattanLength()<=2*pad
    if tool=="E":
        dx,dy = point.x()-box.center().x(),point.y()-box.center().y()
        return abs(((2*dx/box.width())**2+(2*dy/box.height())**2)**.5-1)<=2*pad/min(box.width(),box.height())
    return True


def resize_rect(original, edge, point, modifiers, limit):
    symmetric = bool(modifiers & Qt.KeyboardModifier.ShiftModifier)
    ratio = bool(modifiers & Qt.KeyboardModifier.ControlModifier)
    x,y,w,h = original.getRect()
    factor = 2 if symmetric else 1
    dx = point.x()-original.right() if "e" in edge else x-point.x() if "w" in edge else 0
    dy = point.y()-original.bottom() if "s" in edge else y-point.y() if "n" in edge else 0
    width,height = max(1,w+factor*dx),max(1,h+factor*dy)
    if ratio:
        scale = max(width/w,height/h) if len(edge)==2 else width/w if dx else height/h
        width,height = max(1,round(w*scale)),max(1,round(h*scale))
    left = x+(w-width)//2 if symmetric or edge in ("n","s") else x+w-width if "w" in edge else x
    top = y+(h-height)//2 if symmetric or edge in ("w","e") else y+h-height if "n" in edge else y
    candidate = QRect(left,top,width,height)
    if (symmetric or ratio) and not limit.contains(candidate):
        return original
    return candidate.intersected(limit)
