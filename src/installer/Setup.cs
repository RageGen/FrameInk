using System;
using System.IO;
using System.Reflection;
using System.Windows.Forms;
using System.Diagnostics;

class Setup {
    [STAThread] static void Main(){
        string root=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Programs","FrameInk");
        string link=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.Programs),"FrameInk.lnk");
        string exe=Path.Combine(root,"FrameInk.exe");
        bool exists=File.Exists(exe);
        var answer=MessageBox.Show(Lang.T("Install FrameInk for this user in")+"\n"+root+"\n"+Lang.T("and add a Start menu shortcut?")+(exists?"\n\n"+Lang.T("Yes updates the app. No uninstalls it and keeps preferences."):""),
            Lang.T("FrameInk Setup"),exists?MessageBoxButtons.YesNoCancel:MessageBoxButtons.OKCancel);
        if(answer==DialogResult.Cancel)return;
        try {
            if(Process.GetProcessesByName("FrameInk").Length>0){MessageBox.Show(Lang.T("Exit FrameInk from the tray before running Setup."));return;}
            if(answer==DialogResult.No){
                if(MessageBox.Show(Lang.T("Remove FrameInk and its shortcut?"),Lang.T("Uninstall"),MessageBoxButtons.OKCancel)!=DialogResult.OK)return;
                File.Delete(link);File.Delete(exe);File.Delete(Path.Combine(root,"Ink.dll"));
                if(Directory.GetFileSystemEntries(root).Length==0) Directory.Delete(root);
                MessageBox.Show(Lang.T("FrameInk removed."));return;
            }
            Directory.CreateDirectory(root);
            foreach(string file in new[]{"FrameInk.exe","Ink.dll"})
                using(var input=Assembly.GetExecutingAssembly().GetManifestResourceStream(file))
                using(var output=File.Create(Path.Combine(root,file)))input.CopyTo(output);
            dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
            dynamic shortcut=shell.CreateShortcut(link);
            shortcut.TargetPath=exe;shortcut.WorkingDirectory=root;shortcut.Save();
            MessageBox.Show(Lang.T("Installed. Open FrameInk from Start. Run this setup again to uninstall."),"FrameInk");
        } catch(Exception ex){MessageBox.Show(ex.Message,Lang.T("FrameInk setup failed"));}
    }
}
