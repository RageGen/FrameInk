"""Single-combination recording for GNOME and X11."""
import re
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QPushButton


def validate(keys):
    enabled = [key for key in keys if key]
    if len(enabled)!=len(set(enabled)):
        return False
    for key in enabled:
        *mods, code = key.split("+")
        if not set(mods) <= {"Ctrl","Alt","Shift","Meta"} or len(mods)!=len(set(mods)):
            return False
        if code=="Print" or re.fullmatch(r"F(?:[1-9]|1[0-9]|2[0-4])",code):
            continue
        if not set(mods) & {"Ctrl","Alt","Meta"} or not re.fullmatch("[A-Z0-9]",code):
            return False
    return True


class Recorder(QPushButton):
    changed = Signal()

    def __init__(self, label, value, translate):
        super().__init__()
        self.label, self.translate = label, translate
        self.setAutoDefault(False)
        self.setCheckable(True)
        self.value = value
        self.toggled.connect(self.refresh)
        self.refresh()

    def refresh(self):
        text = self.translate("Press keys…|Нажмите клавиши…") if self.isChecked() else (
            self.value or self.translate("Disabled|Отключено"))
        self.setText(text)
        self.setAccessibleName(self.label+" — "+text)
        self.changed.emit()

    def assign(self, value):
        self.value = value
        if self.isChecked():
            self.setChecked(False)
        else:
            self.refresh()

    def focusOutEvent(self, event):
        self.setChecked(False)
        super().focusOutEvent(event)

    def keyPressEvent(self, event):
        if not self.isChecked():
            return super().keyPressEvent(event)
        key = event.key()
        if key==Qt.Key.Key_Escape:
            self.setChecked(False)
        elif key in (Qt.Key.Key_Delete,Qt.Key.Key_Backspace):
            self.assign("")
        elif key not in (Qt.Key.Key_Control,Qt.Key.Key_Shift,Qt.Key.Key_Alt,Qt.Key.Key_Meta):
            # Qt may report the shifted symbol instead of the number row.
            mods = event.modifiers()
            scan = event.nativeScanCode()
            if mods & Qt.KeyboardModifier.ShiftModifier:
                if 10 <= scan <= 19:
                    key = ord("1234567890"[scan-10])
                elif not scan and key < 128 and chr(key) in "!@#$%^&*()":
                    key = ord("1234567890"["!@#$%^&*()".index(chr(key))])
            value = QKeySequence(mods.value | key).toString()
            if value and validate([value]):
                self.assign(value)
            else:
                self.setText(self.translate("Use Ctrl, Alt, F1–F24 or Print|Ctrl, Alt, F1–F24 или Print"))
        event.accept()
