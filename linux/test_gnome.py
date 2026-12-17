"""Run with isolated XDG_CONFIG_HOME and dbus-run-session only."""
import os
import unittest
from pathlib import Path
from gnome import apply_keys, get, put, MEDIA, CUSTOM, LIST, PREFIX

@unittest.skipUnless(os.environ.get("FRAMEINK_PRIVATE_DCONF")=="1","needs private dconf")
class TestBindings(unittest.TestCase):
    def test_registration(self):
        other = "/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/custom0/"
        put(MEDIA,LIST,[other])
        put(CUSTOM+other,"binding","<Primary><Shift>7")
        keys = ["Ctrl+Shift+4","Ctrl+Shift+5","Ctrl+Shift+6"]
        command = ["/tmp/Frame Ink/frameink"]
        apply_keys(keys,command)
        apply_keys(keys,command)
        paths = get(MEDIA,LIST)
        self.assertEqual(len(paths),4)
        self.assertEqual(paths[0],other)
        for path,key,arg in zip(paths[1:],"456",["--region","--window","--monitor"]):
            self.assertTrue(path.startswith(PREFIX))
            self.assertEqual(get(CUSTOM+path,"binding"),"<Control><Shift>"+key)
            self.assertEqual(get(CUSTOM+path,"command"),"'/tmp/Frame Ink/frameink' "+arg)
        apply_keys(["Ctrl+Shift+8"],command)
        self.assertEqual(get(MEDIA,LIST),paths)
        self.assertEqual(get(CUSTOM+paths[2],"binding"),"<Control><Shift>5")
        self.assertEqual(get(CUSTOM+paths[3],"binding"),"<Control><Shift>6")
        with self.assertRaises(ValueError):
            apply_keys(["Ctrl+Shift+7","",""],command)
        self.assertEqual(get(MEDIA,LIST),paths)
        apply_keys(["","",""],command)
        self.assertEqual(get(MEDIA,LIST),[other])

if __name__=="__main__":
    unittest.main()
