import os
import re
import sys
from pathlib import Path
from datetime import datetime
from PySide6.QtCore import (QSettings, QStandardPaths, QLocale, QTimer, Qt, QThread,
                            QSaveFile, QIODevice)
from PySide6.QtGui import QIcon, QKeySequence, QImage
from PySide6.QtWidgets import (QApplication, QDialog, QFormLayout, QPushButton, QVBoxLayout,
    QHBoxLayout, QLineEdit, QLabel, QComboBox, QSpinBox, QKeySequenceEdit, QFileDialog,
    QMessageBox, QMenu, QSystemTrayIcon, QWidget)
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from editor import Editor, MODES
from desktop import Portal, snapshot, windows, Keys

DEFAULTS = ["Ctrl+Shift+4","Ctrl+Shift+5","Ctrl+Shift+6"]
ARGS = ["--region","--window","--monitor","--fullscreen","--last"]


def validate(keys):
    enabled = [s for s in keys if s]
    return (len(set(enabled))==len(enabled) and
            all(re.fullmatch(r"(?:(?:Ctrl|Alt|Shift|Meta)\+)*(?:[A-Z0-9]|F[1-9]|F1[0-9]|F2[0-4])", s)
                and ("Ctrl+" in s or "Alt+" in s or "Meta+" in s or re.search(r"F\d+$",s)) for s in enabled))


class Writer(QThread):
    def run(self):
        self.error = ""
        try:
            self.path.parent.mkdir(parents=True,exist_ok=True)
            out = QSaveFile(str(self.path))
            if not out.open(QIODevice.OpenModeFlag.WriteOnly) or not self.image.save(out,"PNG") or not out.commit():
                raise OSError(out.errorString())
        except Exception as exc:
            self.error = str(exc)


class Launcher(QWidget):
    def __init__(self, cfg=None):
        super().__init__()
        self.cfg = cfg if cfg is not None else QSettings("FrameInk","FrameInk")
        self.wayland = bool(os.getenv("WAYLAND_DISPLAY")) or QApplication.platformName().startswith("wayland")
        self.portal = Portal(self)
        self.portal.result.connect(self.received)
        self.writer = Writer(self)
        self.writer.finished.connect(self.saved)
        self.editor = self.keys = None
        self.busy = False
        self.setWindowTitle("FrameInk")
        self.setMinimumWidth(320)
        self.layout_box = QVBoxLayout(self)
        self.tray = QSystemTrayIcon(QApplication.windowIcon(), self)
        self.tray.activated.connect(lambda reason: self.capture(0) if reason==QSystemTrayIcon.ActivationReason.Trigger else None)
        self.menu = QMenu(self)
        self.tray.setContextMenu(self.menu)
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray.show()
        self.refresh()
        if not self.wayland and QApplication.platformName()=="xcb":
            try:
                self.bind(self.shortcuts())
                self.refresh()
            except Exception as exc:
                self.warn(self.translate("Shortcut unavailable |Сочетание недоступно ")+str(exc))

    def translate(self, string):
        parts = string.split("|")
        lang = self.cfg.value("language",0,int)
        ru = lang==2 or (lang==0 and QLocale.system().language()==QLocale.Language.Russian)
        return parts[-1] if ru else parts[0]

    def shortcuts(self):
        return [self.cfg.value("key"+str(i),key) for i,key in enumerate(DEFAULTS)]

    def bind(self, keys):
        if self.keys:
            self.keys.close()
            self.keys = None
        self.keys = Keys(keys,self.capture)

    def refresh(self):
        scheme = [Qt.ColorScheme.Unknown,Qt.ColorScheme.Light,Qt.ColorScheme.Dark][self.cfg.value("theme",0,int)]
        QApplication.styleHints().setColorScheme(scheme)
        QApplication.instance().setStyleSheet("""
            QPushButton,QToolButton { padding: 7px; border-radius: 6px; background:palette(button);
                                      color:palette(button-text); border:1px solid palette(mid); }
            QPushButton:hover,QToolButton:hover,QToolButton:checked,QPushButton:focus {
                background:#2767bc;color:white; }
            QToolBar,QScrollArea {background:palette(window);border:0;spacing:3px;}
            QLineEdit,QComboBox,QSpinBox {padding:5px;}""")
        while self.layout_box.count():
            self.layout_box.takeAt(0).widget().deleteLater()
        self.menu.clear()
        title = QLabel("<h2>FrameInk</h2>"+self.translate("Capture and annotate|Снимок и разметка"))
        self.layout_box.addWidget(title)
        for i, label in enumerate(MODES+["Settings|Настройки","Quit|Выход"]):
            fn = (lambda checked=False, i=i: self.capture(i)) if i<5 else (self.settings if i==5 else self.quit)
            text = self.translate(label)
            if i<3 and self.keys and self.shortcuts()[i]:
                text += "    "+self.shortcuts()[i]
            btn = QPushButton(text)
            btn.clicked.connect(fn)
            self.layout_box.addWidget(btn)
            self.menu.addAction(text).triggered.connect(fn)

    def folder(self):
        pictures = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.PicturesLocation)
        return self.cfg.value("folder", str(Path(pictures or Path.home())/"FrameInk"))

    def settings(self):
        t = self.translate
        dialog = QDialog(self.editor or self)
        dialog.setWindowTitle(t("FrameInk settings|Настройки FrameInk"))
        form = QFormLayout(dialog)
        choices = []
        for name, labels, key in [("Language|Язык",["System|Системный","English","Русский"],"language"),
                                  ("Theme|Тема",["System|Системная","Light|Светлая","Dark|Тёмная"],"theme")]:
            box = QComboBox()
            box.addItems([t(v) for v in labels])
            box.setCurrentIndex(self.cfg.value(key,0,int))
            form.addRow(t(name),box)
            choices.append((key,box))
        delay = QSpinBox()
        delay.setRange(0,60)
        delay.setValue(self.cfg.value("delay",0,int))
        form.addRow(t("Delay (seconds)|Задержка (сек.)"),delay)
        row = QHBoxLayout()
        path = QLineEdit(self.folder())
        browse = QPushButton("…")
        browse.clicked.connect(lambda: path.setText(QFileDialog.getExistingDirectory(dialog,"FrameInk",path.text()) or path.text()))
        row.addWidget(path)
        row.addWidget(browse)
        form.addRow(t("Save folder|Папка"),row)
        fields = []
        if self.wayland:
            form.addRow(QLabel(t("Assign these commands in desktop keyboard settings.|Добавьте команды в настройки клавиатуры рабочего стола.")))
            for label,arg in zip(MODES,ARGS):
                command = QLineEdit("frameink "+arg)
                command.setReadOnly(True)
                form.addRow(t(label),command)
        else:
            form.addRow(QLabel(t("Press a shortcut. Use × to disable.|Нажмите сочетание. Кнопка × отключает его.")))
            for label, key in zip(MODES,self.shortcuts()):
                field = QKeySequenceEdit(QKeySequence(key))
                field.setMaximumSequenceLength(1)
                field.setClearButtonEnabled(True)
                fields.append(field)
                form.addRow(t(label),field)
            reset = QPushButton(t("Restore defaults|По умолчанию"))
            reset.clicked.connect(lambda: [f.setKeySequence(QKeySequence(k)) for f,k in zip(fields,DEFAULTS)])
            form.addRow(reset)
        apply = QPushButton(t("Apply|Применить"))
        def save():
            if not Path(path.text()).is_absolute():
                return QMessageBox.warning(dialog,"FrameInk",t("Choose an absolute path|Укажите полный путь"))
            if fields:
                keys = [f.keySequence().toString() for f in fields]
                if not validate(keys):
                    return QMessageBox.warning(dialog,"FrameInk",t("Use unique Ctrl/Alt/Meta + letter or digit, or function keys.|Укажите разные сочетания Ctrl/Alt/Meta с буквой или цифрой либо клавиши F1–F24."))
                if QApplication.platformName()=="xcb":
                    try:
                        self.bind(keys)
                    except Exception as exc:
                        try:
                            self.bind(self.shortcuts())
                        except Exception:
                            pass
                        return QMessageBox.warning(dialog,"FrameInk",t("Shortcut unavailable |Сочетание недоступно ")+str(exc))
                for i,key in enumerate(keys):
                    self.cfg.setValue("key"+str(i),key)
            for key,box in choices:
                self.cfg.setValue(key,box.currentIndex())
            self.cfg.setValue("delay",delay.value())
            self.cfg.setValue("folder",path.text())
            dialog.accept()
        apply.clicked.connect(save)
        form.addRow(apply)
        if dialog.exec():
            self.refresh()
            if self.editor:
                self.editor.toolbar()

    def warn(self, message):
        QMessageBox.warning(self.editor or self,"FrameInk",message)

    def capture(self, mode):
        if self.busy or self.editor or QApplication.activeModalWidget() or self.portal.isRunning():
            return
        self.mode = mode
        self.busy = True
        self.hide()
        QTimer.singleShot(250+1000*self.cfg.value("delay",0,int), self.take)

    def take(self):
        if self.wayland:
            self.portal.interactive = self.mode in (1,2)
            self.portal.start()
        else:
            try:
                image, monitors = snapshot()
                self.open_image(image, monitors, windows(), self.mode)
            except Exception as exc:
                self.restore()
                self.warn(str(exc))

    def received(self, image, error):
        if image.isNull():
            self.restore()
            if error:
                self.warn(error)
        else:
            self.open_image(image, [], [], 3 if self.mode in (1,2) else self.mode)

    def open_image(self, image, monitors, items, mode):
        self.busy = False
        self.editor = Editor(self,image,monitors,items,mode)
        if self.wayland or not monitors:
            self.editor.showFullScreen()
        else:
            self.editor.setGeometry(image.rect())
            self.editor.show()
        self.editor.activateWindow()

    def restore(self):
        self.busy = False
        self.editor = None
        self.show()

    def export(self, image, kind):
        if kind=="copy":
            QApplication.clipboard().setImage(image)
            self.editor.close()
        else:
            if self.writer.isRunning():
                return
            path = Path(self.folder())/datetime.now().strftime("FrameInk-%Y%m%d-%H%M%S-%f.png")
            if kind=="as":
                name,_ = QFileDialog.getSaveFileName(self.editor,"FrameInk",str(path),"PNG (*.png)")
                if not name:
                    return
                path = Path(name if name.lower().endswith(".png") else name+".png")
            self.saving = self.editor
            self.editor.setEnabled(False)
            self.writer.path = path
            self.writer.image = image
            self.writer.start()

    def saved(self):
        if self.editor is not self.saving:
            if self.writer.error:
                self.warn(self.writer.error)
            return
        self.editor.setEnabled(True)
        if self.writer.error:
            self.warn(self.writer.error)
        elif self.editor:
            self.editor.close()

    def quit(self):
        if not self.busy and not self.editor and not self.writer.isRunning() and not self.portal.isRunning():
            QApplication.quit()

    def closeEvent(self,event):
        self.hide()
        event.ignore()
        if not self.tray.isVisible():
            self.quit()


if __name__=="__main__":
    if not os.getenv("WAYLAND_DISPLAY"):
        os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "0")
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("FrameInk")
    app.setDesktopFileName("frameink")
    root = Path(__file__).resolve().parent
    icon = root/"icon.png"
    app.setWindowIcon(QIcon(str(icon if icon.exists() else root.parent/"docs/images/icon.png")))
    arg = sys.argv[1] if len(sys.argv)>1 else ""
    server = QLocalServer()
    if arg not in ("--edit","--smoke") and os.getenv("XDG_RUNTIME_DIR"):
        socket_name = str(Path(os.environ["XDG_RUNTIME_DIR"])/"frameink-v1.sock")
        client = QLocalSocket()
        client.connectToServer(socket_name)
        if client.waitForConnected(500):
            client.write((arg+"\n").encode())
            client.flush()
            client.waitForBytesWritten(500)
            client.disconnectFromServer()
            sys.exit(0)
        if client.error()==QLocalSocket.LocalSocketError.ConnectionRefusedError:
            QLocalServer.removeServer(socket_name)
        server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        server.listen(socket_name)
    launcher = Launcher()

    def incoming():
        connection = server.nextPendingConnection()
        def dispatch():
            if not connection.canReadLine():
                return
            command = bytes(connection.readLine()).decode(errors="replace").strip()
            connection.deleteLater()
            if command in ARGS:
                launcher.capture(ARGS.index(command))
            elif not launcher.busy and not launcher.editor:
                launcher.show()
                launcher.raise_()
                launcher.activateWindow()
                if command=="--settings":
                    launcher.settings()
        connection.readyRead.connect(dispatch)
        dispatch()

    server.newConnection.connect(incoming)
    if arg in ARGS:
        launcher.capture(ARGS.index(arg))
    elif arg=="--edit" and len(sys.argv)>2 and not (image:=QImage(sys.argv[2])).isNull():
        launcher.open_image(image, [], [], 3)
    else:
        launcher.show()
        if arg=="--settings":
            launcher.settings()
        if arg=="--smoke":
            QTimer.singleShot(500,app.quit)
    sys.exit(app.exec())
