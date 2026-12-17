"""Register only FrameInk's own GNOME custom keyboard shortcuts."""
import ast
import os
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from capture import helper_env

MEDIA = "org.gnome.settings-daemon.plugins.media-keys"
CUSTOM = MEDIA+".custom-keybinding:"
LIST = "custom-keybindings"
PREFIX = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/frameink-"
MODIFIERS = {"Ctrl":"Control","Meta":"Super","Alt":"Alt","Shift":"Shift"}


def run(*args):
    result = subprocess.run(["gsettings",*args],env=helper_env(),capture_output=True,text=True,timeout=3)
    if result.returncode:
        raise RuntimeError(result.stderr.strip())
    return result.stdout.strip()


def get(schema,key):
    return ast.literal_eval(run("get",schema,key).removeprefix("@as "))


def put(schema,key,value):
    run("set",schema,key,repr(value))


def command():
    if os.getenv("APPIMAGE"):
        return [os.environ["APPIMAGE"]]
    if getattr(sys,"frozen",False):
        link = Path.home()/".local/bin/frameink"
        return [str(link) if link.resolve()==Path(sys.executable) else sys.executable]
    return [sys.executable,str(Path(__file__).with_name("frameink.py").absolute())]


def available():
    return "GNOME" in os.getenv("XDG_CURRENT_DESKTOP","").upper().split(":") and shutil.which("gsettings") is not None


def accelerator(key):
    if not key:
        return ""
    *mods,code = key.split("+")
    return "".join("<"+MODIFIERS[m]+">" for m in mods)+(code.lower() if len(code)==1 else code)


def apply_keys(keys,executable):
    current = get(MEDIA,LIST)
    modes = ("region","window","monitor")[:len(keys)]
    owned = [PREFIX+mode+"/" for mode in modes]
    others = [p for p in current if p not in owned]
    bindings = [accelerator(key) for key in keys]
    for path in others:
        binding = get(CUSTOM+path,"binding").replace("<Primary>","<Control>")
        if binding and binding in bindings:
            raise ValueError(binding)
    active = current.copy()
    for path,mode,binding in zip(owned,modes,bindings):
        schema = CUSTOM+path
        if binding:
            put(schema,"name","FrameInk — "+mode.title())
            put(schema,"command",shlex.join([*executable,"--"+mode]))
            if path not in active:
                active.append(path)
        elif path in active:
            active.remove(path)
        put(schema,"binding",binding)
    if current!=active:
        put(MEDIA,LIST,active)
    if get(MEDIA,LIST)!=active:
        raise RuntimeError("GNOME did not save the shortcuts")
