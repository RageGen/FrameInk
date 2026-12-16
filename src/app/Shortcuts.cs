using System;
using System.Drawing;
using System.Windows.Forms;

sealed class PreferencesWindow:Form {
    public Func<Keys,bool> Record;
    protected override bool ProcessCmdKey(ref Message msg,Keys key){
        return (Record!=null&&Record(key))||base.ProcessCmdKey(ref msg,key);
    }
}

partial class Studio {
    static readonly Keys[] defaults={Keys.Control|Keys.Shift|Keys.D4,Keys.Control|Keys.Shift|Keys.D5,Keys.Control|Keys.Shift|Keys.D6};
    static bool ValidShortcut(Keys key){
        Keys code=key&Keys.KeyCode;
        if(code==Keys.None||code==Keys.ControlKey||code==Keys.Menu||code==Keys.ShiftKey||
            code==Keys.LWin||code==Keys.RWin||code==Keys.Escape||code==Keys.Tab||code==Keys.F12)return false;
        return (key&(Keys.Control|Keys.Alt))!=0||(code>=Keys.F1&&code<=Keys.F24)||code==Keys.PrintScreen;
    }
    bool TryBind(int id,Keys key){
        uint mods=16384u|((key&Keys.Alt)!=0?1u:0u)|((key&Keys.Control)!=0?2u:0u)|((key&Keys.Shift)!=0?4u:0u);
        return RegisterHotKey(Handle,id,mods,(uint)(key&Keys.KeyCode));
    }
    void SuspendShortcuts(){
        for(int i=0;i<3;i++)if(registered[i]){
            UnregisterHotKey(Handle,100+i);
            registered[i]=false;
        }
    }
    string ShortcutProblem(Keys[] draft,bool probe){
        for(int i=0;i<draft.Length;i++){
            Keys key=draft[i];
            if(key==Keys.None)continue;
            if(!ValidShortcut(key))return Lang.T(modes[i])+" — "+Lang.T("Use Ctrl, Alt, a function key or Print Screen.");
            for(int j=0;j<i;j++)if(key==draft[j])
                return KeyName(key)+" — "+Lang.T(modes[j])+" / "+Lang.T(modes[i])+". "+Lang.T("Choose different shortcuts.");
            if(probe){
                if(!TryBind(199,key))return KeyName(key)+" — "+Lang.T("Unavailable. Choose another shortcut or disable it.");
                UnregisterHotKey(Handle,199);
            }
        }
        return "";
    }
    void BuildShortcuts(PreferencesWindow f,Keys[] draft,Button save){
        var inputs=new Button[3];
        var clear=new Button[3];
        var reset=new Button{Name="ResetShortcuts",Text=Lang.T("Restore defaults"),Bounds=new Rectangle(368,14,170,31),FlatStyle=FlatStyle.Flat,TabIndex=6};
        var info=Caption("",24,53);
        info.Name="ShortcutStatus";info.AutoSize=false;info.Size=new Size(518,29);
        info.AccessibleRole=AccessibleRole.StatusBar;
        f.Controls.Add(reset);f.Controls.Add(info);
        int recording=-1;
        Action<string> update=delegate(string warning){
            string issue=ShortcutProblem(draft,settingsProbe==null);
            save.Enabled=issue==""&&recording<0;
            info.Text=warning!=""?warning:recording>=0?Lang.T("Press keys now. Esc cancels. Delete disables."):
                issue!=""?issue:Lang.T("Click a shortcut to change it. Use Ctrl, Alt or a function key.");
            for(int i=0;i<3;i++){
                inputs[i].Text=i==recording?Lang.T("Press keys…"):KeyName(draft[i]);
                inputs[i].AccessibleName=Lang.T(modes[i])+" — "+inputs[i].Text;
                clear[i].Enabled=draft[i]!=Keys.None;
                clear[i].TabStop=clear[i].Enabled;
            }
        };
        for(int i=0;i<3;i++){
            int index=i;
            var caption=Caption(modes[i],24,90+36*i);
            var input=inputs[i]=new Button{Name="Shortcut"+i,TabIndex=i*2,FlatStyle=FlatStyle.Flat,Bounds=new Rectangle(171,83+i*36,250,31)};
            var off=clear[i]=new Button{Name="Disable"+i,Text=Lang.T("Disable"),TabIndex=i*2+1,FlatStyle=FlatStyle.Flat,Bounds=new Rectangle(430,83+i*36,108,31)};
            off.AccessibleName=Lang.T("Disable")+" — "+Lang.T(modes[i]);
            input.Click+=delegate{recording=recording==index?-1:index;update("");};
            input.Leave+=delegate{if(recording==index){recording=-1;update("");}};
            off.Click+=delegate{recording=-1;draft[index]=Keys.None;update("");};
            f.Controls.AddRange(new Control[]{caption,input,off});
        }
        reset.Click+=delegate{recording=-1;defaults.CopyTo(draft,0);update("");};
        f.Record=delegate(Keys key){
            if(recording<0)return false;
            Keys code=key&Keys.KeyCode;
            if(code==Keys.Tab){recording=-1;update("");return false;}
            if(key==Keys.Escape){recording=-1;update("");return true;}
            if(code==Keys.ControlKey||code==Keys.Menu||code==Keys.ShiftKey)return true;
            if(key==Keys.Delete||key==Keys.Back)key=Keys.None;
            else if(!ValidShortcut(key)){update(Lang.T("Use Ctrl, Alt, a function key or Print Screen."));return true;}
            draft[recording]=key;recording=-1;update("");return true;
        };
        update("");
    }
}
