import os
import gnome
import shlex
import sys
from pathlib import Path
from datetime import datetime
from PySide6.QtCore import (QSettings, QStandardPaths, QLocale, QTimer, Qt, QThread,
                            QSaveFile, QIODevice, QProcess, QProcessEnvironment)
from PySide6.QtGui import QPalette, QColor, QIcon, QCursor, QImage
from PySide6.QtWidgets import (QApplication, QDialog, QGridLayout, QFormLayout, QPushButton, QVBoxLayout,
    QHBoxLayout, QLineEdit, QLabel, QComboBox, QSpinBox, QCheckBox, QToolTip, QFileDialog,
    QMessageBox, QMenu, QSystemTrayIcon, QWidget, QScrollArea)
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from editor import Editor, COLORS, LIMITS
from shortcuts import Recorder, validate
from desktop import Keys, windows
from capture import CaptureWorker, x11_capture, helper_env

ROOT = Path(__file__).resolve().parent
ICON = ROOT/"icon.png"
DEFAULTS = ["Ctrl+Shift+4","Ctrl+Shift+5","Ctrl+Shift+6"]
ARGS = ["--region","--window","--monitor","--fullscreen","--last"]


class Writer(QThread):
    def run(self):
        self.error = ""
        self.cancelled = False
        try:
            self.path.parent.mkdir(parents=True,exist_ok=True)
            out = QSaveFile(str(self.path))
            if not out.open(QIODevice.OpenModeFlag.WriteOnly) or not self.image.save(out,"PNG"):
                raise OSError(out.errorString())
            if self.isInterruptionRequested():
                self.cancelled = True
                out.cancelWriting()
                return
            if not out.commit():
                raise OSError(out.errorString())
        except Exception as exc:
            self.error = str(exc)


class Launcher(QWidget):
    def __init__(self, cfg=None, standalone=False):
        super().__init__()
        self.standalone = standalone
        self.cfg = cfg if cfg is not None else QSettings("FrameInk","FrameInk")
        self.wayland = bool(os.getenv("WAYLAND_DISPLAY")) or QApplication.platformName().startswith("wayland")
        self.capture_worker = CaptureWorker(self)
        self.capture_worker.result.connect(self.received)
        self.writer = Writer(self)
        self.writer.finished.connect(self.saved)
        self.editor = self.keys = None
        self.busy = False
        self.setWindowTitle("FrameInk")
        self.mode = 0
        self.zoom = self.cfg.value("zoom",True,bool)
        self.guides = self.cfg.value("guides",False,bool)
        self.hide_timer = QTimer(self)
        self.hide_timer.setSingleShot(True)
        self.hide_timer.timeout.connect(self.request_image)
        self.delay_timer = QTimer(self)
        self.delay_timer.setSingleShot(True)
        self.delay_timer.timeout.connect(self.take)
        self.cancel = QPushButton(self.translate("Cancel capture|Отменить снимок"))
        self.cancel.clicked.connect(self.cancel_capture)
        self.cancel.closeEvent = lambda event: self.cancel_capture()
        self.toast = QLabel(self, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint |
                            Qt.WindowType.WindowStaysOnTopHint | Qt.WindowType.WindowDoesNotAcceptFocus |
                            Qt.WindowType.WindowTransparentForInput)
        self.toast.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.toast.setWindowTitle("FrameInk — Clipboard")
        self.toast.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.toast.setStyleSheet("QLabel {background:palette(window);color:palette(window-text);"
                                 "border:1px solid palette(mid);padding:14px 24px;font-size:15px;font-weight:600;}")
        self.toast_timer = QTimer(self)
        self.toast_timer.setSingleShot(True)
        self.toast_timer.timeout.connect(self.toast.hide)
        self.tray = QSystemTrayIcon(QApplication.windowIcon(), self)
        self.tray.activated.connect(lambda reason: self.capture(0) if reason==QSystemTrayIcon.ActivationReason.Trigger else None)
        self.menu = QMenu(self)
        self.tray.setContextMenu(self.menu)
        # Qt registers visible items when the tray becomes available after login.
        if not standalone:
            self.tray.show()
        self.refresh()
        if not standalone and not self.wayland and QApplication.platformName()=="xcb":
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
        scheme = [Qt.ColorScheme.Unknown,Qt.ColorScheme.Light,Qt.ColorScheme.Dark][self.cfg.value("theme",2,int)]
        QApplication.styleHints().setColorScheme(scheme)
        colors = QApplication.style().standardPalette()
        if scheme != Qt.ColorScheme.Unknown:
            dark = scheme == Qt.ColorScheme.Dark
            for role, night, day in [
                ("Window","#111c2e","#f8faff"), ("WindowText","#eff4ff","#152339"),
                ("Base","#1d2b41","#ffffff"), ("Text","#eff4ff","#152339"),
                ("Button","#25344b","#e5edfc"), ("ButtonText","#eff4ff","#152339"),
                ("Highlight","#3264a8","#215daf"), ("HighlightedText","#ffffff","#ffffff"),
                ("Mid","#42526a","#bfcce1")]:
                colors.setColor(getattr(QPalette.ColorRole,role),QColor(night if dark else day))
        QApplication.setPalette(colors if scheme != Qt.ColorScheme.Unknown else QPalette())
        QApplication.instance().setStyleSheet("""
            QPushButton,QToolButton { padding: 7px; border-radius: 6px; background:palette(button);
                                      color:palette(button-text); border:1px solid palette(mid); }
            QPushButton:hover,QToolButton:hover,QToolButton:checked,QPushButton:focus {
                background:#2767bc;color:white; }
            QToolBar,QScrollArea {background:palette(window);border:0;spacing:3px;}
            QLineEdit,QComboBox,QSpinBox {padding:5px; border:1px solid palette(mid);
                border-radius:5px; background:palette(base);color:palette(text);}
            QPushButton#apply {background:#3264a8;color:white;}""")
        self.tray.setToolTip(self.translate("FrameInk is running|FrameInk запущен"))
        self.menu.clear()
        self.menu.addAction(self.translate("Capture|Снимок"),lambda:self.capture(0))
        self.menu.addAction(self.translate("Paste|Вставить"),self.paste)
        self.menu.addAction(self.translate("Settings|Настройки"),self.settings)
        self.menu.addAction(self.translate("Quit|Выход"),self.quit)

    def toggle(self, name):
        setattr(self,name,not getattr(self,name))
        self.cfg.setValue(name,getattr(self,name))

    def paste(self):
        if self.busy or self.editor:
            return
        image = QApplication.clipboard().image()
        if image.isNull():
            self.warn(self.translate("Copy a screenshot first.|Сначала скопируйте снимок экрана."))
        else:
            self.hide()
            self.open_image(image,[],[],3)

    def dispatch(self, command):
        if command=="--cancel":
            if self.busy:
                self.cancel_capture()
        elif command in ARGS:
            self.capture(ARGS.index(command))
        elif not self.busy and not self.editor and not QApplication.activeModalWidget():
            if command=="--settings":
                self.settings()
            elif command=="--paste":
                self.paste()
            elif command=="--quit":
                self.quit()

    def folder(self):
        pictures = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.PicturesLocation)
        return self.cfg.value("folder", str(Path(pictures or Path.home())/"FrameInk"))

    def settings(self):
        t = self.translate
        dialog = QDialog(self.editor or self)
        dialog.setWindowTitle(t("FrameInk settings|Настройки FrameInk"))
        content = QWidget()
        form = QFormLayout(content)
        dialog.setMinimumWidth(min(566,dialog.screen().availableGeometry().width()-32))
        form.setContentsMargins(24,18,24,18)
        form.setVerticalSpacing(9)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.AllNonFixedFieldsGrow)
        form.addRow(QLabel("<h3>"+t("Capture shortcut|Горячая клавиша")+"</h3>"))
        field = None
        apply = QPushButton(t("Save changes|Сохранить"))
        native_gnome = self.wayland and gnome.available()
        if self.wayland and not native_gnome:
            form.addRow(QLabel(t("Assign this command in desktop keyboard settings.|Назначьте команду в настройках клавиатуры рабочего стола.")))
            command = QLineEdit(shlex.join([*gnome.command(),"gui"]))
            command.setReadOnly(True)
            form.addRow(t("Capture|Снимок"),command)
        else:
            if native_gnome:
                form.addRow(QLabel(t("Save changes to register the shortcut in GNOME.|Сохраните изменения, чтобы назначить сочетание в GNOME.")))
            if self.keys:
                self.keys.close()
                self.keys = None
            status = QLabel()
            status.setWordWrap(True)
            form.addRow(status)
            existing = self.shortcuts()
            field = Recorder(t("Capture|Снимок"),existing[0],t)
            def check():
                draft = [field.value, *existing[1:]]
                recording = field.isChecked()
                error = ""
                if not validate(draft):
                    error = t("Shortcut already in use.|Сочетание уже используется.")
                elif not recording and not native_gnome and QApplication.platformName()=="xcb":
                    try:
                        probe = Keys(draft,lambda mode: None)
                        probe.close()
                    except Exception as exc:
                        error = t("Unavailable. Change or disable |Измените или отключите ")+str(exc)
                apply.setEnabled(not recording and not error)
                status.setText(error or (t("Esc cancels. Delete disables.|Esc — отменить. Delete — отключить.")
                    if recording else t("Click a shortcut, then press Ctrl, Alt, a function key or Print Screen.|Выберите сочетание и нажмите Ctrl, Alt, F1–F24 или Print Screen.")))
            field.changed.connect(check)
            row = QHBoxLayout()
            row.addWidget(field,1)
            off = QPushButton(t("Disable|Отключить"))
            off.clicked.connect(lambda:field.assign(""))
            row.addWidget(off)
            reset = QPushButton(t("Restore defaults|По умолчанию"))
            reset.clicked.connect(lambda:field.assign(DEFAULTS[0]))
            row.addWidget(reset)
            form.addRow(field.label,row)
            check()
        row = QHBoxLayout()
        path = QLineEdit(self.folder())
        browse = QPushButton(t("Browse…|Обзор…"))
        browse.clicked.connect(lambda: path.setText(QFileDialog.getExistingDirectory(dialog,"FrameInk",path.text()) or path.text()))
        row.addWidget(path)
        row.addWidget(browse)
        form.addRow(t("PNG folder|Папка PNG"),row)
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(9)
        def setting(row,column,label,widget):
            widget.setAccessibleName(t(label))
            grid.addWidget(QLabel(t(label)),row,column)
            grid.addWidget(widget,row,column+1)
        theme = QComboBox()
        for name,index in [("Midnight|Полночь",2),("Light|Светлая",1),("System|Системная",0)]:
            theme.addItem(t(name),index)
        theme.setCurrentIndex(theme.findData(self.cfg.value("theme",2,int)))
        setting(0,0,"Theme|Тема",theme)
        delay = QSpinBox()
        delay.setRange(0,10)
        delay.setValue(self.cfg.value("delay",0,int))
        setting(0,2,"Capture delay (s)|Задержка (с)",delay)
        sizes = {}
        for key,default in zip("IBP",(4,10,16)):
            spin = QSpinBox()
            spin.setRange(*LIMITS[key])
            spin.setValue(self.cfg.value("size"+key,default,int))
            sizes[key] = spin
        ink = QComboBox()
        current = self.cfg.value("ink",COLORS[0][1])
        for label,value in COLORS:
            ink.addItem(t(label),value)
        if ink.findData(current)<0:
            ink.addItem(current,current)
        ink.setCurrentIndex(ink.findData(current))
        setting(1,0,"Ink color|Цвет линий",ink)
        setting(1,2,"Stroke width (px)|Толщина (пикс.)",sizes["I"])
        setting(2,0,"Blur radius (px)|Радиус (пикс.)",sizes["B"])
        setting(2,2,"Block size (px)|Блок (пикс.)",sizes["P"])
        language = QComboBox()
        language.addItems([t("System default|Системный"),"English","Русский"])
        language.setCurrentIndex(self.cfg.value("language",0,int))
        setting(3,0,"Language|Язык",language)
        form.addRow(grid)
        feedback = QCheckBox(t("Show notifications after copy or save|Уведомлять после копирования или сохранения"))
        feedback.setChecked(self.cfg.value("feedback",True,bool))
        form.addRow(feedback)
        double_click = QCheckBox(t("Copy on double-click|Копировать двойным щелчком"))
        double_click.setChecked(self.cfg.value("doubleClick",False,bool))
        form.addRow(double_click)
        def save():
            if not Path(path.text()).is_absolute():
                return QMessageBox.warning(dialog,"FrameInk",t("Choose an absolute path|Укажите полный путь"))
            if field is not None:
                keys = [field.value, *existing[1:]]
                if not validate(keys):
                    return QMessageBox.warning(dialog,"FrameInk",t("Use unique Ctrl/Alt/Meta + letter or digit, or function keys.|Укажите разные сочетания Ctrl/Alt/Meta с буквой или цифрой либо клавиши F1–F24."))
                if native_gnome:
                    try:
                        gnome.apply_keys([field.value],gnome.command())
                    except Exception as exc:
                        return QMessageBox.warning(dialog,"FrameInk",t("Cannot register shortcuts in GNOME. |Не удалось назначить сочетания в GNOME. ")+str(exc))
                elif QApplication.platformName()=="xcb":
                    try:
                        self.bind(keys)
                    except Exception as exc:
                        try:
                            self.bind(self.shortcuts())
                        except Exception:
                            pass
                        return QMessageBox.warning(dialog,"FrameInk",t("Shortcut unavailable |Сочетание недоступно ")+str(exc))
                self.cfg.setValue("key0",field.value)
            self.cfg.setValue("theme",theme.currentData())
            self.cfg.setValue("language",language.currentIndex())
            self.cfg.setValue("feedback",feedback.isChecked())
            self.cfg.setValue("doubleClick",double_click.isChecked())
            self.cfg.setValue("ink",ink.currentData())
            if self.editor:
                self.editor.colors[0] = ink.currentData()
            self.cfg.setValue("delay",delay.value())
            self.cfg.setValue("folder",path.text())
            for key,spin in sizes.items():
                self.cfg.setValue("size"+key,spin.value())
                if self.editor:
                    self.editor.widths[key] = spin.value()
            dialog.accept()
        apply.clicked.connect(save)
        buttons = QHBoxLayout()
        buttons.setSpacing(10)
        buttons.addStretch()
        cancel = QPushButton(t("Cancel|Отмена"))
        cancel.clicked.connect(dialog.reject)
        buttons.addWidget(cancel)
        apply.setObjectName("apply")
        buttons.addWidget(apply)
        form.addRow(buttons)
        container = QVBoxLayout(dialog)
        container.setContentsMargins(0,0,0,0)
        work = dialog.screen().availableGeometry()
        if content.sizeHint().height()>work.height()-64 or content.minimumSizeHint().width()>work.width()-24:
            scroll = QScrollArea()
            scroll.setWidgetResizable(True)
            scroll.setWidget(content)
            container.addWidget(scroll)
            dialog.resize(min(work.width()-24,600),max(180,work.height()-64))
        else:
            container.addWidget(content)
        accepted = dialog.exec()
        if not accepted and field is not None and not native_gnome and QApplication.platformName()=="xcb":
            try:
                self.bind(self.shortcuts())
            except Exception as exc:
                self.warn(t("Shortcut unavailable |Сочетание недоступно ")+str(exc))
        if accepted:
            self.refresh()
            if self.editor:
                self.editor.toolbar()
        dialog.deleteLater()

    def warn(self, message):
        QMessageBox.warning(self.editor or self,"FrameInk",message)

    def capture(self, mode):
        if self.busy or self.editor or QApplication.activeModalWidget() or self.capture_worker.isRunning():
            return
        self.toast.hide()
        self.mode = mode
        self.busy = True
        delay = self.cfg.value("delay",0,int)
        if delay:
            self.hide()
            self.cancel.setText(self.translate("Cancel capture|Отменить снимок"))
            self.cancel.show()
            self.delay_timer.start(delay*1000)
        else:
            self.take()

    def cancel_capture(self):
        self.delay_timer.stop()
        self.hide_timer.stop()
        self.cancel.hide()
        if self.capture_worker.isRunning():
            self.capture_worker.requestInterruption()
            return
        self.restore()

    def take(self):
        self.cancel.hide()
        self.hide()
        self.hide_timer.start(250)

    def request_image(self):
        if not self.wayland and os.getenv("FRAMEINK_BACKEND")=="x11":
            self.direct_capture()
            return
        worker = self.capture_worker
        worker.mode = self.mode
        worker.wayland = self.wayland
        worker.parent_window = "wayland:" if self.wayland else f"x11:0x{int(self.winId()):x}"
        worker.screens = [s.geometry() for s in QApplication.screens()]
        worker.start()

    def direct_capture(self):
        try:
            self.open_image(*x11_capture(),self.mode)
        except Exception as exc:
            self.restore()
            self.warn(str(exc))

    def received(self, image, monitors, error):
        if self.capture_worker.backend=="x11" and not error:
            self.direct_capture()
            return
        if image.isNull():
            self.restore()
            if error:
                self.warn(self.translate("Capture failed. Check portal permissions or use Print Screen and paste with Ctrl+V in FrameInk.|Не удалось сделать снимок. Проверьте разрешения портала или нажмите Print Screen и вставьте снимок в FrameInk с помощью Ctrl+V.")+"\n"+error)
        else:
            items = self.capture_worker.items
            if not self.wayland:
                try:
                    items = windows()
                except Exception:
                    items = []
            picked = self.wayland and self.mode==1 and not items
            self.open_image(image, monitors, items, 3 if picked else self.mode)

    def open_image(self, image, monitors, items, mode):
        self.busy = False
        if mode==2 and monitors==[image.rect()]:
            mode = 3
        self.editor = Editor(self,image,monitors,items,mode)
        if self.wayland or not monitors:
            self.editor.setGeometry(QApplication.primaryScreen().geometry())
            self.editor.showFullScreen()
        else:
            self.editor.setGeometry(QApplication.primaryScreen().virtualGeometry())
            self.editor.show()
        self.editor.activateWindow()

    def restore(self):
        self.busy = False
        self.editor = None
        self.mode = 0
        if self.standalone:
            clipboard = QApplication.clipboard()
            if clipboard.ownsClipboard():
                clipboard.dataChanged.connect(lambda: None if clipboard.ownsClipboard() else QApplication.quit())
            else:
                QApplication.quit()

    def show_copy_notice(self):
        if not self.cfg.value("feedback",True,bool):
            return
        self.toast.setText(self.translate("✓  Screenshot copied to clipboard|✓  Снимок скопирован в буфер обмена"))
        self.toast.adjustSize()
        screen = QApplication.screenAt(QCursor.pos()) or QApplication.primaryScreen()
        work = screen.availableGeometry()
        self.toast.move(work.center().x()-self.toast.width()//2,work.top()+48)
        self.toast.show()
        self.toast_timer.start(2800)

    def notify(self, message):
        if not self.cfg.value("feedback",True,bool):
            return
        sender = QStandardPaths.findExecutable("notify-send")
        if not sender:
            self.fallback_notice(message)
            return
        process = QProcess(self)
        env = QProcessEnvironment()
        for key,value in helper_env().items():
            env.insert(key,value)
        process.setProcessEnvironment(env)

        def finished(code, *_):
            process.deleteLater()
            if code:
                self.fallback_notice(message)

        process.errorOccurred.connect(lambda error: finished(1) if error==QProcess.ProcessError.FailedToStart else None)
        process.finished.connect(finished)
        process.start(sender,["-a","FrameInk","-i",str(ICON),"-h","string:desktop-entry:frameink",
                              "-t","2300","FrameInk",message])

    def fallback_notice(self, message):
        if self.tray.isVisible() and self.tray.isSystemTrayAvailable() and self.tray.supportsMessages():
            self.tray.showMessage("FrameInk",message,QSystemTrayIcon.MessageIcon.Information,2300)
        else:
            QToolTip.showText(QCursor.pos(),message)

    def export(self, image, kind):
        if kind=="copy":
            QApplication.clipboard().setImage(image)
            self.editor.close()
            self.show_copy_notice()
        else:
            if self.writer.isRunning():
                return
            path = Path(self.folder())/datetime.now().strftime("FrameInk-%Y%m%d-%H%M%S-%f.png")
            if kind=="as":
                name,_ = QFileDialog.getSaveFileName(self.editor,"FrameInk",str(path),"PNG (*.png)")
                if not name:
                    return
                path = Path(name if name.lower().endswith(".png") else name+".png")
            self.save_kind = kind
            self.saving = self.editor
            self.editor.setEnabled(False)
            self.save_cancel = QPushButton(self.translate("Cancel save|Отменить сохранение"))
            self.save_cancel.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
            self.save_cancel.clicked.connect(self.writer.requestInterruption)
            self.save_cancel.show()
            self.writer.path = path
            self.writer.image = image
            self.writer.start()

    def saved(self):
        self.save_cancel.deleteLater()
        self.writer.image = QImage()
        owner, self.saving = self.saving, None
        if self.editor is not owner:
            if self.writer.error:
                self.warn(self.writer.error)
            return
        self.editor.setEnabled(True)
        if self.writer.error:
            buttons = QMessageBox.StandardButton
            answer = QMessageBox.warning(self.editor,"FrameInk",self.writer.error+"\n"+
                self.translate("Retry or cancel to keep editing. Ctrl+Shift+S opens Save As.|Повторите или отмените для продолжения. Ctrl+Shift+S — Сохранить как."),
                buttons.Retry | buttons.Cancel,buttons.Cancel)
            if answer==buttons.Retry:
                self.editor.export(self.save_kind)
        elif self.editor and not self.writer.cancelled:
            self.editor.close()
            self.notify(self.translate("Saved |Сохранено ")+str(self.writer.path))

    def quit(self):
        if not self.busy and not self.editor and not self.writer.isRunning() and not self.capture_worker.isRunning():
            QApplication.quit()

if __name__=="__main__":
    QApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setApplicationName("FrameInk")
    app.setDesktopFileName("frameink")
    app.setWindowIcon(QIcon(str(ICON)))
    arg = sys.argv[1] if len(sys.argv)>1 else "--background"
    arg = {"gui":"--region","launcher":"--background","--launcher":"--background","config":"--settings"}.get(arg,arg)
    if arg not in (*ARGS,"--settings","--background","--paste","--quit","--cancel","--smoke","--edit"):
        sys.exit("Usage: frameink [gui|config|--background|--paste|--edit FILE|--region|--window|--monitor|--fullscreen|--last|--cancel|--quit]")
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
    if arg in ("--cancel","--quit"):
        sys.exit(0)
    launcher = Launcher(standalone=arg in ("--edit","--smoke"))

    def incoming():
        connection = server.nextPendingConnection()
        def dispatch():
            if not connection.canReadLine():
                return
            command = bytes(connection.readLine()).decode(errors="replace").strip()
            connection.deleteLater()
            launcher.dispatch(command)
        connection.readyRead.connect(dispatch)
        dispatch()

    server.newConnection.connect(incoming)
    if arg=="--edit":
        if len(sys.argv)<3 or (image:=QImage(sys.argv[2])).isNull():
            sys.exit("FrameInk: cannot open image")
        launcher.open_image(image, [], [], 3)
    elif arg=="--smoke":
        QTimer.singleShot(500,app.quit)
    else:
        QTimer.singleShot(0, lambda: launcher.dispatch(arg))
    sys.exit(app.exec())
