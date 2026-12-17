using System;
using System.IO;
using System.Threading.Tasks;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Collections.Generic;
using System.Windows.Forms;
using System.Runtime.InteropServices;
using Microsoft.Win32;

[StructLayout(LayoutKind.Sequential)]
struct Mark {
    public int kind,x,y,u,v,label;
    public Mark(int k,Point a,Point b) {
        kind=k; x=a.X; y=a.Y; u=b.X; v=b.Y; label=0;
    }
    public Rectangle Rect {
        get { Mark m=Ink.bounds(this); return Rectangle.FromLTRB(m.x,m.y,m.u,m.v); }
    }
}

static partial class Ink {
#if !PORTABLE
    [DllImport("Ink.dll")] public static extern Mark bounds(Mark m);
#endif
#if !PORTABLE
    [DllImport("Ink.dll")] public static extern int edit(int action,Mark m);
#endif
#if !PORTABLE
    [DllImport("Ink.dll")] public static extern Mark command(UIntPtr i);
#endif
#if !PORTABLE
    [DllImport("Ink.dll")] static extern void seal(IntPtr data,IntPtr stride,int w,int h);
#endif
    public static int count,sequence,lastAction;
    public static List<string> labels=new List<string>();
    public static void Change(int op,Mark m) {
        if(op==0) labels.Clear();
        count=edit(op,m);sequence++;lastAction=op;
    }
    public static readonly Color[] palette={Color.FromArgb(237,49,73),Color.RoyalBlue,Color.SeaGreen,Color.BlueViolet,Color.White,Color.Black,Color.FromArgb(255,221,0),Color.DarkOrange,Color.DeepSkyBlue,Color.HotPink,Color.LimeGreen};
    public static int NextStep(){
        for(int i=count-1;i>=0;i--){
            Mark previous=command((UIntPtr)(uint)i);
            if(previous.kind==19)return previous.label+1;
        }
        return 1;
    }
    public static void Draw(Graphics g,Mark m,string[] text=null) {
        if(m.kind==19){
            string title=m.label.ToString(System.Globalization.CultureInfo.InvariantCulture);
            Color color=palette[m.u];
            using(var font=new Font("Segoe UI",16,FontStyle.Bold,GraphicsUnit.Pixel)){
                int width=Math.Max(34,(int)Math.Ceiling(g.MeasureString(title,font).Width)+8);
                var clip=g.VisibleClipBounds;
                int x=Math.Max(0,Math.Min(m.x-width/2,(int)clip.Right-width));
                int y=Math.Max(0,Math.Min(m.y-17,(int)clip.Bottom-34));
                var box=new Rectangle(x+1,y+1,width-2,32);
                var state=g.Save();
                g.SmoothingMode=SmoothingMode.AntiAlias;
                using(var path=ToolButton.Round(box,32))
                using(var fill=new SolidBrush(color))
                using(var outline=new Pen(color.GetBrightness()>.8f?Color.Black:Color.White,2))
                using(var format=new StringFormat{Alignment=StringAlignment.Center,LineAlignment=StringAlignment.Center}){
                    g.FillPath(fill,path);g.DrawPath(outline,path);
                    bool dark=color.R*299+color.G*587+color.B*114<140000;
                    g.DrawString(title,font,dark?Brushes.White:Brushes.Black,box,format);
                }
                g.Restore(state);
            }
            return;
        }
        Rectangle r=m.Rect;

        using(Pen pen=new Pen(palette[(m.label/100)%palette.Length],m.label%100==0?4:m.label%100)) {
            g.SmoothingMode=SmoothingMode.AntiAlias;
            switch(m.kind) {
                case 1:
                    using(var cap=new AdjustableArrowCap(4,5)) {
                        pen.CustomEndCap=cap;
                        g.DrawLine(pen,m.x,m.y,m.u,m.v);
                    }
                    break;
                case 11:case 12:
                    using(var shade=new SolidBrush(Color.FromArgb(95,105,155,255)))g.FillRectangle(shade,r);
                    g.DrawRectangle(Pens.CornflowerBlue,r);break;
                case 13:g.DrawLine(pen,m.x,m.y,m.u,m.v);break;
                case 14:g.DrawEllipse(pen,r);break;
                case 2: g.DrawRectangle(pen,r); break;
                case 3:
                    using(var font=new Font("Segoe UI",20,FontStyle.Bold,GraphicsUnit.Pixel)) {
                        string s=text==null?labels[m.label]:text[m.label];
                        var size=g.MeasureString(s,font);
                        g.FillRectangle(Brushes.White,m.x,m.y,size.Width,size.Height);
                        g.DrawString(s,font,Brushes.Black,m.x,m.y);
                    }
                    break;
                case 4:
                    using(var brush=new SolidBrush(Color.FromArgb(110,palette[(m.label/100)%palette.Length]))) g.FillRectangle(brush,r);
                    break;
                case 5:
                    g.SmoothingMode=SmoothingMode.None;
                    g.FillRectangle(Brushes.Black,r);
                    break;
            }
        }
    }
#if !PORTABLE
    [DllImport("Ink.dll")] static extern void filter(IntPtr data,IntPtr stride,UIntPtr w,UIntPtr h,UIntPtr size,int pixelate);
#endif
}

partial class Studio:Form {
    [DllImport("user32.dll")] static extern bool SetProcessDpiAwarenessContext(IntPtr context);
    [DllImport("user32.dll")] static extern bool RegisterHotKey(IntPtr h,int id,uint mods,uint key);
    [DllImport("user32.dll")] static extern bool UnregisterHotKey(IntPtr h,int id);
    [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc proc,IntPtr p);
    delegate bool EnumProc(IntPtr h,IntPtr p);
    [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32.dll")] static extern bool IsIconic(IntPtr h);
    [DllImport("dwmapi.dll")] static extern int DwmGetWindowAttribute(IntPtr h,int attr,out Edges rect,int size);
    [DllImport("user32.dll")] static extern IntPtr GetShellWindow();
    [StructLayout(LayoutKind.Sequential)] struct Edges {public int l,t,r,b;}
    const string Pref=@"HKEY_CURRENT_USER\Software\FrameInk";
    static object Preference(string path,string name,object fallback){
        try {return Registry.GetValue(path,name,fallback)??fallback;}
        catch(System.Security.SecurityException){return fallback;}
        catch(UnauthorizedAccessException){return fallback;}
    }
    static string Read(string name,string fallback) {return Preference(Pref,name,fallback) as string??fallback;}
    static readonly string Pictures=Environment.GetFolderPath(Environment.SpecialFolder.MyPictures,Environment.SpecialFolderOption.DoNotVerify);
    static string DefaultFolder(string pictures,string legacy){
        if(!String.IsNullOrWhiteSpace(legacy)&&!String.Equals(legacy,pictures,StringComparison.OrdinalIgnoreCase))return legacy;
        if(String.IsNullOrWhiteSpace(pictures))pictures=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile),"Pictures");
        return Path.Combine(pictures,"FrameInk");
    }
    static readonly string DefaultPngFolder=DefaultFolder(Pictures,null);
    string folder=Read("SaveFolder",DefaultFolder(Pictures,Read("Folder","")));
    string[] modes={"Region","Window","Monitor"};
    Keys[] keys=(Keys[])defaults.Clone();
    ToolStripMenuItem[] entries=new ToolStripMenuItem[3];
    bool[] registered=new bool[3];
    NotifyIcon tray=new NotifyIcon();
    ContextMenuStrip menu=new ContextMenuStrip();
    Timer timer=new Timer();
    Bitmap frame,preview;
    Rectangle desktop,area,original;
    List<Rectangle> windows=new List<Rectangle>();
    Point start;
    int mode,tool,drag;
    bool busy;
    FlowLayoutPanel bar=new FlowLayoutPanel();
    List<Button> buttons=new List<Button>();
    TextBox field=new TextBox();
    ToolTip tips=new ToolTip();
    Color accent=Color.FromArgb(0,91,185);
    Color surface,ink;
    int scale=100;
    int Px(int n) {return n*scale/100;}
    void Theme() {
        bool contrast=SystemInformation.HighContrast;
        bool dark=Convert.ToInt32(Preference(@"HKEY_CURRENT_USER\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize","AppsUseLightTheme",1))==0;
        dark=theme=="Midnight"||(theme=="System"&&dark);
        surface=contrast?SystemColors.Window:dark?Color.FromArgb(17,27,43):Color.White;
        ink=contrast?SystemColors.WindowText:dark?Color.FromArgb(238,244,255):Color.FromArgb(29,37,48);
        accent=contrast?SystemColors.Highlight:dark?Color.FromArgb(167,194,255):Color.FromArgb(36,84,198);
        bar.BackColor=surface;MatchMenu(menu);field.BackColor=InputColor();field.ForeColor=ink;
    }
    [DllImport("user32.dll")] static extern bool DestroyIcon(IntPtr icon);
    static Icon TrayArtwork(){
        using(var stream=typeof(Studio).Assembly.GetManifestResourceStream("tray.png"))
        using(var image=new Bitmap(stream)){
            var handle=image.GetHicon();
            try{return (Icon)Icon.FromHandle(handle).Clone();}
            finally{DestroyIcon(handle);}
        }
    }
    readonly string[] names={"Move","Arrow","Box","Text","Highlight","Redact","Undo","Redo","Save","Copy","Close","Blur","Pixelate","Line","Ellipse","Settings","Style","Ink","Marker","Step","Controls"};
    readonly string[] toolHelp=new[]{"Drag to move • Shift + arrows to resize","Draw arrow","Draw rectangle","Click to type • Enter to finish","Highlight","Permanent black mask in output","Ctrl+Z","Ctrl+Y","Ctrl+S • Ctrl+Shift+S for Save As","Ctrl+C","Close","Blur (B) • Use Redact for secrets","Pixelate (P) • Use Redact for secrets","Line (L)","Ellipse (E)","Settings","Adjust the next mark","Line and shape color","Highlight color","Click to place numbered steps (S)","Target controls inside windows (C) • Click to fit, drag for a custom area"};
    void Localize(){
        menu.Items[4].Text=Lang.T("Settings…");
        menu.Items[5].Text=Lang.T("Exit");
        tray.Text=Lang.T("FrameInk • Click to capture");
        bar.AccessibleName=Lang.T("Annotation tools");
        field.AccessibleName=Lang.T("Annotation text");
        for(int i=0;i<buttons.Count;i++){
            buttons[i].Text=buttons[i].AccessibleName=Lang.T(names[i]);
            tips.SetToolTip(buttons[i],Lang.T(toolHelp[i]));
        }
        LocalizePicker();
    }
    Studio(bool testing=false) {
        Text="FrameInk"; ShowInTaskbar=false; FormBorderStyle=FormBorderStyle.None;
        StartPosition=FormStartPosition.Manual; TopMost=true; DoubleBuffered=true;
        AutoScaleMode=AutoScaleMode.None; KeyPreview=true;
        Font=new Font("Segoe UI",10);LoadOptions();
        Theme();
        for(int i=0;i<3;i++) {
            int id=i;
            Keys parsed;
            if(Enum.TryParse(Read(modes[i],keys[i].ToString()),out parsed)&&(parsed==Keys.None||ValidShortcut(parsed)))keys[i]=parsed;
            entries[i]=(ToolStripMenuItem)menu.Items.Add(modes[i],null,delegate{Begin(id);});
        }
        menu.Items.Add(new ToolStripSeparator());
        menu.Items.Add("Settings…",null,delegate{menu.Close();BeginInvoke((MethodInvoker)Settings);});
        menu.Items.Add("Exit",null,delegate{Application.Exit();});
        tray.Text="FrameInk • Click to capture";
        Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);tray.Icon=TrayArtwork();
        tray.ContextMenuStrip=menu;
        tray.MouseClick+=delegate(object sender,MouseEventArgs e){if(e.Button==MouseButtons.Left) Begin(0);};
        tray.Visible=!testing;
        timer.Interval=240;
        timer.Tick+=delegate{timer.Stop();Freeze();};
        bar.AccessibleName="Annotation tools";bar.AccessibleRole=AccessibleRole.ToolBar;bar.Cursor=Cursors.Default;
        bar.Visible=false; Controls.Add(bar);InitPicker();
        field.Visible=false; field.AccessibleName="Annotation text"; Controls.Add(field);

        for(int i=0;i<names.Length;i++) {
            int id=i;
            Button b=new ToolButton{Id=i==20?27:i,Font=new Font("Segoe UI Semibold",9),Text=names[i],AccessibleName=names[i],FlatStyle=FlatStyle.Flat,TabIndex=i};
            b.FlatAppearance.BorderSize=0;
            b.Click+=delegate{Commit();ActionFor(id);};
            buttons.Add(b);bar.Controls.Add(b);

        }
        int order=0;
        foreach(int i in new[]{0,1,13,2,14,17,3,19,4,18,11,12,5,20,16,6,7,9,8,15,10}){
            bar.Controls.SetChildIndex(buttons[i],order);buttons[i].TabIndex=order++;
        }
        Localize();
        Disposed+=delegate{ClearPopupItems();toolPopup.Dispose();};
        if(testing)return;
        Application.ApplicationExit+=OnExit;
        SystemEvents.DisplaySettingsChanged+=delegate{if(IsHandleCreated) BeginInvoke((MethodInvoker)delegate{if(Visible){Finish();Notice(Lang.T("Display changed. Please capture again."));}});};
        Register();
    }
    void OnExit(object sender,EventArgs args){
        if(IsHandleCreated)for(int i=0;i<3;i++)UnregisterHotKey(Handle,100+i);
        tray.Dispose();
    }
    void Notice(string s) {tray.ShowBalloonTip(2300,"FrameInk",s,ToolTipIcon.Info);}
    string KeyName(Keys k) {return k==Keys.None?Lang.T("Disabled"):new KeysConverter().ConvertToString(k).Replace("+"," + ");}
    void Register() {
        string failed="";
        SuspendShortcuts();
        for(int i=0;i<3;i++){
            bool enabled=keys[i]!=Keys.None;
            registered[i]=enabled&&TryBind(100+i,keys[i]);
            bool conflict=enabled&&!registered[i];
            entries[i].Text=Lang.T(modes[i])+"    "+KeyName(keys[i])+(conflict?Lang.T(" (unavailable)"):"");
            if(conflict)failed+=entries[i].Text+"\n";
        }
        if(failed!="") MessageBox.Show(failed+Lang.T("Another app or Windows may own this shortcut. Use the tray or change Settings."),"FrameInk");
    }
    [DllImport("gdi32.dll")] static extern IntPtr CreateRectRgn(int left,int top,int right,int bottom);
    [DllImport("user32.dll")] static extern int GetUpdateRgn(IntPtr hwnd,IntPtr region,bool erase);
    [DllImport("gdi32.dll")] static extern bool DeleteObject(IntPtr handle);
    Region paintDamage;
    protected override void WndProc(ref Message m) {
        // WinForms gives the back buffer only the bounding box of a complex WM_PAINT.
        // Recover the OS update region before BeginPaint validates it.
        if(m.Msg==0xF&&drag==1&&paintDamage==null){
            var handle=CreateRectRgn(0,0,0,0);
            if(handle!=IntPtr.Zero){
                try{
                    if(GetUpdateRgn(m.HWnd,handle,false)==3)paintDamage=Region.FromHrgn(handle);
                }finally{DeleteObject(handle);}
            }
            try{base.WndProc(ref m);}
            finally{if(paintDamage!=null){paintDamage.Dispose();paintDamage=null;}}
            return;
        }
        if(m.Msg==0x312) Begin(m.WParam.ToInt32()-100);
        else base.WndProc(ref m);
    }
    int Number(string key,int fallback,int min,int max){
        int n;return int.TryParse(Read(key,""),out n)&&n>=min&&n<=max?n:fallback;
    }
    int blur,block,stroke,delay,tone,marker;
    string theme=Read("Theme","Midnight");
    bool feedback=Read("Feedback","1")=="1";
    static string[] colors={"Coral","Blue","Green","Purple","White","Black","Yellow","Orange","Sky blue","Pink","Lime"};
    void LoadOptions(){
        blur=Number("Blur",10,1,40);block=Number("Pixelate",16,2,64);
        stroke=Number("Stroke",4,1,12);delay=Number("Delay",0,0,10);tone=Number("Color",0,0,colors.Length-1);marker=Number("Marker",6,0,colors.Length-1);
    }
    void WriteOption(string name,string value){
#if TEST
        if(observedPopup!=null)return;
#endif
        Registry.SetValue(Pref,name,value);
    }
    void SaveStyle(){
        WriteOption("Blur",blur.ToString());WriteOption("Pixelate",block.ToString());
        WriteOption("Stroke",stroke.ToString());WriteOption("Color",tone.ToString());
    }
    Mark Styled(Point a,Point b){
        Mark m=new Mark(tool,a,b);
        m.label=tool==11?blur:tool==12?block:tool==4?marker*100:stroke+tone*100;
        return m;
    }
#if TEST
    ContextMenuStrip observedPopup;
    void ObserveMenu(ContextMenuStrip pop){observedPopup=pop;pop.Opacity=0;}
#endif
    // WinForms reparents dropdowns after Closed returns. Keep this one alive
    // for the lifetime of the overlay and replace only its entries.
    readonly ContextMenuStrip toolPopup=new ContextMenuStrip();
    void ClearPopupItems(){
        while(toolPopup.Items.Count>0){
            var item=toolPopup.Items[0];
            var image=item.Image;
            toolPopup.Items.RemoveAt(0);
            item.Dispose();
            if(image!=null)image.Dispose();
        }
    }
    ContextMenuStrip PreparePopup(bool colors){
        if(toolPopup.Visible)toolPopup.Close();
        ClearPopupItems();
        toolPopup.ShowCheckMargin=true;
        toolPopup.ShowImageMargin=colors;
        return toolPopup;
    }
    void PickColor(bool highlight){
        var pop=PreparePopup(true);
        int current=highlight?marker:tone;
        for(int i=0;i<colors.Length;i++){
            int index=i;
            var chip=new Bitmap(18,18);
            using(var g=Graphics.FromImage(chip)){
                g.SmoothingMode=SmoothingMode.AntiAlias;
                using(var fill=new SolidBrush(Ink.palette[i]))g.FillEllipse(fill,1,1,15,15);
                g.DrawEllipse(Pens.Gray,1,1,15,15);
            }
            var item=new ToolStripMenuItem(Lang.T(colors[i]),chip){Checked=current==i};
            item.Click+=delegate{
                if(highlight)marker=index;else tone=index;
                LayoutBar();Focus();
                try{WriteOption(highlight?"Marker":"Color",index.ToString());}
                catch(System.Security.SecurityException){Notice(Lang.T("Color changed for this session only."));}
                catch(UnauthorizedAccessException){Notice(Lang.T("Color changed for this session only."));}
            };
            pop.Items.Add(item);
        }
#if TEST
        ObserveMenu(pop);
#endif
        MatchMenu(pop);
        var owner=buttons[highlight?18:17];
        pop.Show(owner,new Point(0,owner.Height));
    }
    void Options(){
        var pop=PreparePopup(false);
        if(tool==11||tool==12){
            bool soft=tool==11;
            foreach(int n in soft?new[]{3,6,10,16,24,40}:new[]{4,8,12,16,24,32,48,64}){
                int value=n;
                var item=new ToolStripMenuItem((soft?Lang.T("Radius  "):Lang.T("Block  "))+n+Lang.T(" px")){Checked=n==(soft?blur:block)};
                item.Click+=delegate{if(soft)blur=value;else block=value;SaveStyle();};pop.Items.Add(item);
            }
        } else {
            foreach(int n in new[]{1,2,4,6,8,12}){
                int value=n;
                var item=new ToolStripMenuItem(n+Lang.T(" px")){Checked=stroke==n};
                item.Click+=delegate{stroke=value;SaveStyle();};pop.Items.Add(item);
            }
        }

#if TEST
        ObserveMenu(pop);
#endif
        MatchMenu(pop);pop.Show(buttons[16],new Point(0,buttons[16].Height));
    }
    Label Caption(string text,int x,int y){
        return new Label{Text=Lang.T(text),AutoSize=true,Location=new Point(x,y)};
    }
    NumericUpDown Amount(int n,int min,int max,int x,int y){
        return new AmountField{Minimum=min,Maximum=max,Value=n,Bounds=new Rectangle(x,y,82,28),BackColor=surface,ForeColor=ink};
    }
    ComboBox Choice(string[] values,int selected,int x,int y){
        var c=new ThemeChoice{DropDownStyle=ComboBoxStyle.DropDownList,Bounds=new Rectangle(x,y,155,30),FlatStyle=FlatStyle.Flat,BackColor=surface,ForeColor=ink};
        c.Items.AddRange(values);c.SelectedIndex=Math.Max(0,selected);return c;
    }
    Form activeSettings;
    Action<Form> settingsProbe=null;
    void Settings(){
        if(exporting)return;
        if(activeSettings!=null){activeSettings.Activate();return;}
        bool pending=timer.Enabled;
        if(pending)timer.Stop();
        busy=true;
        string previous=theme;
        try {
            Theme();
            SuspendShortcuts();
            if(!ShowPreferences())theme=previous;


        } finally {
            activeSettings=null;
            if(settingsProbe==null&&!IsDisposed)Register();
            Theme();
            busy=frame!=null||pending;
            if(preview!=null)LayoutBar();else if(frame!=null)PositionPicker();
            if(Visible){Activate();Focus();Invalidate();}
            if(pending)timer.Start();
        }
    }
    bool ShowPreferences(){
        var work=Screen.FromPoint(MousePosition).WorkingArea;
        using(var f=new PreferencesWindow{Icon=this.Icon,Text=Lang.T("FrameInk settings"),Font=Font,StartPosition=FormStartPosition.Manual,Location=work.Location,AutoScaleMode=AutoScaleMode.None,TopMost=Visible,ShowInTaskbar=!Visible,FormBorderStyle=FormBorderStyle.FixedDialog,MaximizeBox=false,MinimizeBox=false,BackColor=surface,ForeColor=ink,ClientSize=new Size(566,594),AutoScroll=true}) {
            activeSettings=f;
            Keys[] next=(Keys[])keys.Clone();
            var heading=Caption("Capture shortcuts",24,19);
            heading.Font=new Font("Segoe UI Semibold",13);
            f.Controls.Add(heading);
            var ok=new Button{Text=Lang.T("Save changes"),Name="SaveSettings",Bounds=new Rectangle(421,533,117,38),FlatStyle=FlatStyle.Flat,BackColor=accent,ForeColor=surface};
            BuildShortcuts(f,next,ok);
            f.Controls.Add(Caption("Save PNG files to",24,200));
            var path=new TextBox{Text=folder,AccessibleName=Lang.T("PNG folder"),Bounds=new Rectangle(24,226,408,28),BackColor=surface,ForeColor=ink};
            f.Controls.Add(path);
            var browse=new Button{Text=Lang.T("Browse…"),Bounds=new Rectangle(442,223,96,32),FlatStyle=FlatStyle.Flat};
            browse.Click+=delegate{using(var d=new FolderBrowserDialog{SelectedPath=path.Text}) if(d.ShowDialog(f)==DialogResult.OK)path.Text=d.SelectedPath;};
            f.Controls.Add(browse);
            var title=Caption("Appearance and tools",24,274);title.Font=heading.Font;f.Controls.Add(title);
            var themes=new[]{"Midnight","Light","System"};
            var themeBox=Choice(Array.ConvertAll(themes,Lang.T),Array.IndexOf(themes,theme),117,318);
            var palette=Choice(Array.ConvertAll(colors,Lang.T),tone,117,358);
            var wait=Amount(delay,0,10,456,318);
            var width=Amount(stroke,1,12,456,358);
            var radius=Amount(blur,1,40,190,398);
            var pixels=Amount(block,2,64,456,398);
            wait.AccessibleName=Lang.T("Capture delay in seconds");
            width.AccessibleName=Lang.T("Stroke width in pixels");
            radius.AccessibleName=Lang.T("Blur radius in pixels");
            pixels.AccessibleName=Lang.T("Pixel block size in pixels");
            var language=Choice(new[]{Lang.T("System default"),"English","Русский"},Array.IndexOf(Lang.Options,Lang.Choice),117,442);
            language.Name="Language";language.AccessibleName=Lang.T("Language");
            f.Controls.Add(Caption("Language",24,445));f.Controls.Add(language);
            var notices=new CheckBox{Text=Lang.T("Show notifications after copy or save"),Checked=feedback,AutoSize=true,Location=new Point(24,490)};
            f.Controls.AddRange(new Control[]{Caption("Theme",24,321),themeBox,Caption("Capture delay (s)",295,321),wait,Caption("Ink color",24,361),palette,Caption("Stroke width (px)",295,361),width,Caption("Blur radius (px)",24,401),radius,Caption("Block size (px)",295,401),pixels,notices});

            var cancel=new Button{Text=Lang.T("Cancel"),DialogResult=DialogResult.Cancel,Bounds=new Rectangle(300,533,105,38),FlatStyle=FlatStyle.Flat};
            f.Controls.Add(ok);f.Controls.Add(cancel);f.CancelButton=cancel;
            foreach(int y in new[]{264,523}){
                var rule=new Label{AutoSize=false,Bounds=new Rectangle(24,y,514,1),Tag="rule"};
                f.Controls.Add(rule);
            }
            ok.Click+=delegate{
                string issue=ShortcutProblem(next,settingsProbe==null);
                if(issue!=""){MessageBox.Show(f,issue);return;}
                if(!Directory.Exists(path.Text)&&path.Text!=DefaultPngFolder){MessageBox.Show(f,Lang.T("Choose an existing folder."));return;}
                folder=path.Text;keys=next;theme=themes[themeBox.SelectedIndex];tone=palette.SelectedIndex;
                blur=(int)radius.Value;block=(int)pixels.Value;stroke=(int)width.Value;delay=(int)wait.Value;feedback=notices.Checked;
                SaveStyle();
                Registry.SetValue(Pref,"Theme",theme);Registry.SetValue(Pref,"Delay",delay.ToString());Registry.SetValue(Pref,"Feedback",feedback?"1":"0");
                Registry.SetValue(Pref,"SaveFolder",folder);
                for(int i=0;i<3;i++)Registry.SetValue(Pref,modes[i],keys[i].ToString());
                string selected=Lang.Options[language.SelectedIndex];
                Registry.SetValue(Pref,"Language",selected);
                Lang.Select(selected);Localize();
                f.DialogResult=DialogResult.OK;
            };
            using(var graphics=f.CreateGraphics()){
                float ratio=graphics.DpiX/96f;
                if(ratio>1)f.Scale(new SizeF(ratio,ratio));
            }
            f.AutoScrollMinSize=f.ClientSize;
            f.MaximumSize=work.Size;
            f.Location=new Point(work.Left+(work.Width-f.Width)/2,work.Top+(work.Height-f.Height)/2);
            themeBox.AccessibleName=Lang.T("Theme");palette.AccessibleName=Lang.T("Ink color");
            themeBox.SelectedIndexChanged+=delegate{
                theme=themes[themeBox.SelectedIndex];Theme();StyleSettings(f,ok);
                if(preview!=null)LayoutBar();else if(frame!=null)PositionPicker();
            };
            StyleSettings(f,ok);
            f.Shown+=delegate{f.Activate();};
            if(settingsProbe!=null){
                f.Opacity=0;
                f.Shown+=delegate{settingsProbe(f);};
            }
            return (Visible?f.ShowDialog(this):f.ShowDialog())==DialogResult.OK;
        }
    }

    void Begin(int id) {
        if(busy||exporting)return;
        busy=true;mode=id;menu.Close();timer.Interval=240+delay*1000;timer.Start();
    }
    Rectangle Local(Rectangle r) {r.Offset(-desktop.X,-desktop.Y);return Rectangle.Intersect(new Rectangle(Point.Empty,desktop.Size),r);}
    Rectangle MonitorAt(Point p) {return Local(Screen.FromPoint(new Point(p.X+desktop.X,p.Y+desktop.Y)).Bounds);}
    [DllImport("user32.dll")] static extern bool EnumChildWindows(IntPtr parent,EnumProc callback,IntPtr data);
    [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr window,out Edges bounds);
    [DllImport("user32.dll")] static extern IntPtr GetAncestor(IntPtr window,uint flag);
    sealed class Pane {
        public Rectangle bounds;
        public List<Pane> children=new List<Pane>();
        public Pane(Rectangle bounds){this.bounds=bounds;}
        public Rectangle At(Point p){
            foreach(var child in children)if(child.bounds.Contains(p))return child.At(p);
            return bounds;
        }
    }
    readonly List<Pane> panes=new List<Pane>();
    bool controlsMode;
    Rectangle snap;
    Pane SnapshotPanes(IntPtr window,Rectangle bounds){
        var root=new Pane(bounds);
        var parents=new Dictionary<IntPtr,Pane>{{window,root}};
        // Record visible child HWNDs in stacking order before the overlay covers them.
        EnumChildWindows(window,delegate(IntPtr child,IntPtr unused){
            Edges r;Pane parent;
            if(!IsWindowVisible(child)||!parents.TryGetValue(GetAncestor(child,1),out parent)||
               !GetWindowRect(child,out r))return true;
            var clipped=Rectangle.Intersect(parent.bounds,Local(Rectangle.FromLTRB(r.l,r.t,r.r,r.b)));
            if(clipped.Width<3||clipped.Height<3)return true;
            var item=new Pane(clipped);
            parents[child]=item;parent.children.Add(item);
            return true;
        },IntPtr.Zero);
        return root;
    }
    Rectangle CapturedTarget(Point p){
        for(int i=0;i<windows.Count;i++)
            if(windows[i].Contains(p))return (controlsMode||mode==11)&&i<panes.Count?panes[i].At(p):windows[i];
        return Rectangle.Empty;
    }
    Rectangle ToolTarget(Point p){
        if(preview==null||!area.Contains(p)||field.Visible||
           !(tool==2||tool==4||tool==5||tool==11||tool==12||tool==14))return Rectangle.Empty;
        if(sections.Count>0){
            int index=SectionAt(p);
            return index<0?Rectangle.Empty:sections[index];
        }
        return Rectangle.Intersect(area,CapturedTarget(p));
    }
    void SetSnap(Rectangle next){
        if(next==snap)return;
        if(!snap.IsEmpty)Invalidate(Rectangle.Inflate(snap,3,3));
        snap=next;
        if(!snap.IsEmpty)Invalidate(Rectangle.Inflate(snap,3,3));
    }
    protected override void OnMouseLeave(EventArgs e){
        SetSnap(Rectangle.Empty);
        base.OnMouseLeave(e);
    }
    Rectangle Target(Point p) {
        if(mode==11&&SectionAt(p)>=0)return Rectangle.Empty;
        if(mode==2)return MonitorAt(p);
        return CapturedTarget(p);
    }
    [DllImport("user32.dll",CharSet=CharSet.Unicode)]
    static extern int GetClassName(IntPtr h,System.Text.StringBuilder name,int size);
    static bool DesktopHost(IntPtr h){
        var name=new System.Text.StringBuilder(256);
        GetClassName(h,name,name.Capacity);
        return name.ToString()=="WorkerW"||name.ToString()=="Progman";
    }
    void Freeze() {
        try {
            Theme();desktop=SystemInformation.VirtualScreen;
            windows.Clear();panes.Clear();
            EnumWindows(delegate(IntPtr h,IntPtr unused){
                Edges r,cloak;
                if(h!=GetShellWindow()&&IsWindowVisible(h)&&!IsIconic(h)&&!DesktopHost(h)&&
                    (DwmGetWindowAttribute(h,14,out cloak,4)!=0||cloak.l==0)&&DwmGetWindowAttribute(h,9,out r,16)==0)
                {
                    var bounds=Local(Rectangle.FromLTRB(r.l,r.t,r.r,r.b));
                    windows.Add(bounds);
                    panes.Add(SnapshotPanes(h,bounds));
                }
                return true;
            },IntPtr.Zero);
            frame=new Bitmap(desktop.Width,desktop.Height,PixelFormat.Format32bppRgb);
            using(Graphics g=Graphics.FromImage(frame))g.CopyFromScreen(desktop.Location,Point.Empty,desktop.Size);
            area=Rectangle.Empty;drag=0;tool=0;
            Bounds=desktop; Cursor=Cursors.Cross;
            Show();Bounds=desktop;Activate();Focus();
            pointer=PointToClient(MousePosition);area=Target(pointer);hidePanel=false;PositionPicker();
            Invalidate();
        } catch(Exception ex) {Finish();MessageBox.Show(Lang.T("Desktop capture unavailable. ")+ex.Message,"FrameInk");}
    }
    void ReturnToSelection(){
        snap=Rectangle.Empty;CancelPreview();drag=0;Capture=false;tool=0;
        if(toolPopup.Visible)toolPopup.Close();
        field.Hide();field.Clear();bar.Hide();
        preview.Dispose();preview=null;
        Ink.Change(0,new Mark());
        hidePanel=false;Cursor=Cursors.Cross;Focus();
        pointer=PointToClient(MousePosition);
        area=Target(pointer);
        PositionPicker();Invalidate();
    }
    void Finish() {
        snap=Rectangle.Empty;CancelPreview();drag=0;Capture=false;area=Rectangle.Empty;
        if(toolPopup.Visible)toolPopup.Close();
        Hide();picker.Hide();bar.Hide();field.Hide();field.Clear();
        if(frame!=null)frame.Dispose();
        if(preview!=null)preview.Dispose();
        frame=preview=null;sections.Clear();panes.Clear();windows.Clear();
        Ink.Change(0,new Mark());busy=false;
    }
    Rectangle testScreen;
    void LayoutBar() {
        Rectangle screen=testScreen.IsEmpty?MonitorAt(new Point(area.Left+area.Width/2,area.Top+area.Height/2)):testScreen;
        using(Graphics g=CreateGraphics()) scale=Math.Max(100,(int)(g.DpiX*100/96));
        bar.SuspendLayout();
        buttons[0].Enabled=sections.Count==0||Ink.count==0;
        buttons[6].Enabled=Ink.count>0;
        buttons[7].Enabled=Ink.command((UIntPtr)(uint)Ink.count).kind!=0;
        bool style=tool==1||tool==2||(tool>=11&&tool<=14);
        buttons[16].Visible=style;
        if(!snap.IsEmpty&&!area.Contains(snap))SetSnap(Rectangle.Empty);
        bool compact=screen.Width<Px(Lang.Russian?1490:1210);
        int margin=Px(7),height=Px(52);
        int limit=screen.Width-16,total=2*margin,row=2*margin,rows=1;
        foreach(ToolButton b in bar.Controls){
            if(!style&&b.Id==16)continue;
            int gap= b.Id==6||b.Id==9||b.Id==15?Px(7):1;
            b.Margin=new Padding(gap,1,1,1);
            int w=compact&&b.Id!=9&&b.Id!=8?Px(37):Math.Max(Px(54),TextRenderer.MeasureText(b.Text,b.Font).Width+Px(9));
            b.Size=new Size(w,height);
            int span=w+gap+1;
            if(row+span>limit){rows++;row=2*margin;}
            row+=span;total+=span;
        }
        bar.Padding=new Padding(margin);
        int width=Math.Min(total,limit),h=rows*(height+2)+margin*2;
        int x=Math.Max(screen.Left+6,Math.Min(area.Right-width,screen.Right-width-6));
        int y=area.Bottom+8;
        if(y+h>screen.Bottom-6)y=area.Top-8-h;
        if(y<screen.Top+6)y=screen.Bottom-h-8;
        bar.Bounds=new Rectangle(x,y,width,h);
        var old=bar.Region;
        using(var path=ToolButton.Round(bar.ClientRectangle,Px(22)))bar.Region=new Region(path);
        if(old!=null)old.Dispose();
        foreach(ToolButton b in buttons){
            if(b.Id==17||b.Id==18||b.Id==4){
                int index=b.Id==17?tone:marker;
                b.Swatch=Ink.palette[index];
                if(b.Id!=4){
                    b.AccessibleName=Lang.T(b.Id==17?"Line and shape color":"Highlight color")+", "+Lang.T(colors[index]);
                    tips.SetToolTip(b,b.AccessibleName);
                }
            }
            b.Selected=b.Id==27?controlsMode:b.Id==tool;b.Compact=compact;b.Accent=accent;
            b.BackColor=surface;b.ForeColor=ink;
            b.AccessibleDescription=b.Selected?Lang.T("Selected"):null;b.Invalidate();
        }
        bar.ResumeLayout();bar.Show();Cursor=tool==0?Cursors.SizeAll:Cursors.Cross;
    }
    Point Relative(Point p){return new Point(p.X-area.X,p.Y-area.Y);}
    Point end;
    void HighlightTarget(Graphics g){
        // This layer belongs to the overlay only. The crop always uses frame.
        Color line=SystemInformation.HighContrast?SystemColors.Highlight:Color.FromArgb(97,168,255);
        if(!SystemInformation.HighContrast&&drag==0){
            using(var wash=new SolidBrush(Color.FromArgb(34,48,129,255)))g.FillRectangle(wash,area);
        }
        if(area.Width<4||area.Height<4)return;
        var r=new Rectangle(area.X+1,area.Y+1,area.Width-3,area.Height-3);
        using(var outline=new Pen(Color.FromArgb(190,8,20,41),4))
        using(var edge=new Pen(line,2)){
            g.DrawRectangle(outline,r);g.DrawRectangle(edge,r);
        }
        int arm=Math.Min(17,Math.Min(r.Width,r.Height)/3);
        using(var corner=new Pen(SystemInformation.HighContrast?SystemColors.HighlightText:Color.White,3)){
            foreach(int dx in new[]{1,-1})foreach(int dy in new[]{1,-1}){
                int x=dx==1?r.Left:r.Right,y=dy==1?r.Top:r.Bottom;
                g.DrawLines(corner,new[]{new Point(x+dx*arm,y),new Point(x,y),new Point(x,y+dy*arm)});
            }
        }
    }
    Rectangle SelectionHint(Rectangle selection,Point at,out Rectangle screen,out string hint){
        screen=MonitorAt(at);
        bool found=selection.Width>0&&selection.Height>0;
        string action=controlsMode&&mode==0?Lang.T("Click a section or drag a region"):mode==2?Lang.T("Click monitor"):mode==1?(found?Lang.T("Click window"):Lang.T("Point at a window")):
            (found?Lang.T("Click window or drag a region"):Lang.T("Drag a region or press Enter"));
        string dimension=selection.Width+" × "+selection.Height+Lang.T(" px");
        hint=drag!=0?dimension:(found?dimension+"    •    ":"")+action+Lang.T("    •    F1 panel    •    Esc cancel");
        if(mode==11&&drag==0)hint=sections.Count+"  •  "+Lang.T("Click or drag • Shift/Ctrl + click to split • Right-click removes • Enter to edit");
        var size=TextRenderer.MeasureText(hint,Font);
        int w=Math.Min(screen.Width,size.Width+32),h=size.Height+20;
        int y=screen.Top+24;
        if(found&&selection.Top-h-10>=screen.Top)y=selection.Top-h-10;
        else if(found&&selection.Bottom+h+10<=screen.Bottom)y=selection.Bottom+10;
        else if(at.Y<y+h+10)y=screen.Bottom-h-24;
        int x=found?Math.Max(screen.Left,Math.Min(selection.Left,screen.Right-w)):screen.Left+(screen.Width-w)/2;
        var box=new Rectangle(x,y,w,h);
        if(picker.Visible&&box.IntersectsWith(picker.Bounds))box.Y=picker.Bottom+8;
        return box;
    }
    protected override void OnPaint(PaintEventArgs e) {
        if(frame==null)return;
        var g=e.Graphics;
        var dirty=Rectangle.Intersect(e.ClipRectangle,new Rectangle(Point.Empty,frame.Size));
        if(dirty.Width<=0||dirty.Height<=0)return;
        if(paintDamage!=null)g.SetClip(paintDamage,CombineMode.Intersect);
        var blend=g.CompositingMode;
        g.CompositingMode=CompositingMode.SourceCopy;
        bool selecting=preview==null||drag==2||drag==4;
        var part=Rectangle.Intersect(dirty,area);
        bool inside=part.Width>0&&part.Height>0;
        // The selected pixels are already bright. Shade only the four outside strips.
        if(selecting||part!=dirty)g.DrawImage(frame,dirty,dirty,GraphicsUnit.Pixel);
        g.CompositingMode=blend;
        if(part!=dirty){
            using(var dim=new SolidBrush(Color.FromArgb(133,9,16,27))){
                if(!inside)g.FillRectangle(dim,dirty);
                else {
                    if(part.Top>dirty.Top)g.FillRectangle(dim,dirty.X,dirty.Y,dirty.Width,part.Top-dirty.Top);
                    if(part.Bottom<dirty.Bottom)g.FillRectangle(dim,dirty.X,part.Bottom,dirty.Width,dirty.Bottom-part.Bottom);
                    if(part.Left>dirty.Left)g.FillRectangle(dim,dirty.X,part.Y,part.Left-dirty.Left,part.Height);
                    if(part.Right<dirty.Right)g.FillRectangle(dim,part.Right,part.Y,dirty.Right-part.Right,part.Height);
                }
            }
        }
        if(area.Width>0&&area.Height>0){
            if(!selecting&&inside){
                var source=part;source.Offset(-area.X,-area.Y);
                if(!pendingPreview&&!failedPreview){
                    g.CompositingMode=CompositingMode.SourceCopy;
                    g.DrawImage(preview,part,source,GraphicsUnit.Pixel);
                    g.CompositingMode=blend;
                }
                PaintPending(g);
            }
            if(drag==3){
                var state=g.Save();g.SetClip(area,CombineMode.Intersect);g.TranslateTransform(area.X,area.Y);
                Ink.Draw(g,Styled(Relative(start),Relative(end)));g.Restore(state);
            }
            if(preview==null||drag==2||drag==4)HighlightTarget(g);
            else using(var border=new Pen(SystemInformation.HighContrast?accent:Color.FromArgb(113,157,255),2))g.DrawRectangle(border,area);
        }
        if(preview==null&&mode==11)PaintSections(g,dirty);
        if(preview!=null&&drag==0&&snap.Width>1&&snap.Height>1&&!pendingPreview&&!failedPreview){
            var outline=Rectangle.Inflate(snap,-1,-1);
            using(var fill=new SolidBrush(Color.FromArgb(38,50,145,255)))
            using(var pen=new Pen(Color.FromArgb(70,162,255),2)){
                g.FillRectangle(fill,snap);
                pen.DashStyle=DashStyle.Dash;
                if(tool==14)g.DrawEllipse(pen,outline);
                else g.DrawRectangle(pen,outline);
            }
        }
        if(preview!=null&&tool==0&&drag==0&&sections.Count==0) {
            g.FillRectangle(Brushes.LightSteelBlue,area.Right-6,area.Bottom-6,12,12);
        }
        if(preview==null||drag==2||drag==4){
            Rectangle screen;string hint;
            var box=SelectionHint(area,pointer,out screen,out hint);
            using(var shape=ToolButton.Round(box,14))
            using(var bg=new SolidBrush(surface))
            using(var edge=new Pen(accent)){
                g.SmoothingMode=SmoothingMode.AntiAlias;
                g.FillPath(bg,shape);g.DrawPath(edge,shape);
            }
            DrawOverlayLabel(g,hint,box);
            if(preview==null)Precision(g,screen);
        }
    }
    protected override void OnMouseDown(MouseEventArgs e) {
        if(frame==null||exporting||queuedExport!=null)return;
        if(mode==11&&preview==null){if(drag==0)StartSection(e);return;}
        if(e.Button!=MouseButtons.Left)return;
        if(preview!=null&&sections.Count>0&&tool==0)return;
        SetSnap(Rectangle.Empty);Commit();Focus();pointer=start=end=e.Location;
        if(preview==null) {
            if(mode==0){drag=1;picker.Hide();area=Rectangle.Empty;Capture=true;Invalidate();}
            else {area=Target(start);if(area.IsEmpty)Notice(Lang.T("No visible window here."));else RefreshCrop();}
        } else if(tool==0&&Math.Abs(start.X-area.Right)<=9&&Math.Abs(start.Y-area.Bottom)<=9){
            drag=4;Capture=true;bar.Hide();
        } else if(area.Contains(start)) {
            if(tool==19){
                Mark step=new Mark(19,Relative(start),new Point(tone,0));
                step.label=Ink.NextStep();
                Ink.Change(1,step);RefreshCrop();
            } else if(tool==3){
                field.Bounds=new Rectangle(start.X,start.Y,Math.Max(32,Math.Min(320,area.Right-start.X)),32);
                field.Show();field.BringToFront();field.Focus();
            } else {
                drag=tool==0?2:3;original=area;Capture=true;
                if(drag==2)bar.Hide();
            }
        }
    }
    static int Clamp(int x,int max){return Math.Max(0,Math.Min(x,max));}
    void AddPointerDamage(Region damage,Rectangle selection,Point at){
        Rectangle screen;string hint;
        Rectangle box=SelectionHint(selection,at,out screen,out hint);
        box.Inflate(3,3);
        damage.Union(box);
        if(zoom)damage.Union(MagnifierBounds(at,screen));
        if(guides){
            damage.Union(new Rectangle(screen.Left,at.Y-2,screen.Width,5));
            damage.Union(new Rectangle(at.X-2,screen.Top,5,screen.Height));
        }
    }
    Region SelectionDamage(Rectangle before,Point prior){
        // Only the moving edges change brightness. Preserve the common interior.
        const int margin=6;
        var damage=new Region();
        try{
            damage.MakeEmpty();
            if(before.Width>0&&before.Height>0)damage.Union(Rectangle.Inflate(before,margin,margin));
            if(area.Width>0&&area.Height>0)damage.Union(Rectangle.Inflate(area,margin,margin));
            var common=Rectangle.Intersect(before,area);
            // Include the decorative corner strokes at both ends of each edge.
            if(common.Width>44&&common.Height>44)damage.Exclude(Rectangle.Inflate(common,-22,-22));
            AddPointerDamage(damage,before,prior);
            AddPointerDamage(damage,area,pointer);
            return damage;
        }catch{damage.Dispose();throw;}
    }
    void MoveArea(Rectangle r,int dx,int dy){
        area=r;area.Location=new Point(Clamp(r.Left+dx,frame.Width-r.Width),Clamp(r.Top+dy,frame.Height-r.Height));
    }
    protected override void OnMouseMove(MouseEventArgs e) {
        if(frame==null)return;
        Rectangle priorArea=area;
        Point priorEnd=end;
        end=new Point(Clamp(e.X,frame.Width),Clamp(e.Y,frame.Height));
        Point prior=pointer;
        pointer=new Point(Clamp(end.X,frame.Width-1),Clamp(end.Y,frame.Height-1));
        if(drag==5||drag==6){
            if(drag==5)MoveArea(original,end.X-start.X,end.Y-start.Y);
            else area=new Rectangle(original.X,original.Y,Math.Max(1,end.X-original.X),Math.Max(1,end.Y-original.Y));
            sections[sectionIndex]=area;Invalidate();return;
        }
        if(drag==1){
            if((ModifierKeys&Keys.Shift)!=0){
                int dx=end.X-start.X,dy=end.Y-start.Y;
                int side=Math.Min(Math.Abs(dx),Math.Abs(dy));
                end=new Point(start.X+Math.Sign(dx)*side,start.Y+Math.Sign(dy)*side);
            }
            // Small pointer drift should still capture the highlighted control.
            if(controlsMode&&mode==0&&area.IsEmpty&&!Target(start).IsEmpty&&
               Math.Abs(end.X-start.X)<SystemInformation.DragSize.Width/2&&
               Math.Abs(end.Y-start.Y)<SystemInformation.DragSize.Height/2)end=start;
            area=Rectangle.FromLTRB(Math.Min(start.X,end.X),Math.Min(start.Y,end.Y),
                Math.Max(start.X,end.X),Math.Max(start.Y,end.Y));
            if(priorArea!=area||prior!=pointer)using(var damage=SelectionDamage(priorArea,prior))Invalidate(damage);
            return;
        }
        else if(drag==4)area.Size=new Size(Math.Max(1,end.X-area.X),Math.Max(1,end.Y-area.Y));
        else if(drag==2) MoveArea(original,end.X-start.X,end.Y-start.Y);
        else if(drag==0&&preview==null){
            Rectangle next=Target(end);
            if(!panelScreen.Contains(pointer))PositionPicker();
            if(next==area&&!guides&&((prior.Y<panelScreen.Top+80)==(pointer.Y<panelScreen.Top+80))){
                if(zoom){
                    int radius=Px(240);
                    foreach(Point pt in new[]{prior,pointer})Invalidate(new Rectangle(pt.X-radius,pt.Y-radius,2*radius,2*radius));
                }
                return;
            }
            area=next;
        }
        else if(drag==0){SetSnap(ToolTarget(pointer));return;}
        else if(drag==3){
            if(priorEnd==end)return;
            // Cover both live strokes including the custom arrow cap and antialiasing.
            var bounds=Rectangle.FromLTRB(
                Math.Min(start.X,Math.Min(priorEnd.X,end.X)),Math.Min(start.Y,Math.Min(priorEnd.Y,end.Y)),
                Math.Max(start.X,Math.Max(priorEnd.X,end.X)),Math.Max(start.Y,Math.Max(priorEnd.Y,end.Y)));
            int pad=tool==1?6*Math.Max(4,stroke)+3:Math.Max(4,stroke)+3;
            bounds.Inflate(pad,pad);
            bounds.Intersect(area);
            if(bounds.Width>0&&bounds.Height>0)Invalidate(bounds);
            return;
        }
        Invalidate();
    }
    protected override void OnMouseUp(MouseEventArgs e){
        if(frame==null||drag==0||e.Button!=MouseButtons.Left)return;
        OnMouseMove(e);
        if(mode==11&&preview==null){EndSection();return;}
        if(drag==1&&start==end)area=Target(start);
        if(drag==3&&start==end){
            var target=ToolTarget(start);
            if(target.Width>0&&target.Height>0){
                // Rectangular marks use exclusive right and bottom edges.
                start=target.Location;end=new Point(target.Right,target.Bottom);
            }
        }
        if(drag==3&&start!=end){
            Mark m=Styled(Relative(start),Relative(end));
            if(tool==1||tool==13||(m.Rect.Width>0&&m.Rect.Height>0))Ink.Change(1,m);
        }
        drag=0;Capture=false;RefreshCrop();if(preview==null){area=Target(pointer);PositionPicker();}Invalidate();
    }
    void Commit(){
        if(!field.Visible)return;
        if(field.Text.Length>0){
            Mark m=new Mark(3,Relative(start),Relative(start));m.label=Ink.labels.Count;
            Ink.labels.Add(field.Text);Ink.Change(1,m);
        }
        field.Hide();field.Clear();Focus();RefreshCrop();
    }
    void ActionFor(int id){
        SetSnap(Rectangle.Empty);
        if(id==0&&sections.Count>0){if(Ink.count==0)ReturnToSelection();return;}
        if(id==20){controlsMode=!controlsMode;LayoutBar();Focus();return;}
        if(id==15){Settings();return;}
        if(id==17||id==18){PickColor(id==18);return;}
        if(id==16){Options();return;}
        if(id<6||id>=11){tool=id;LayoutBar();Focus();}
        else if(id<8){Ink.Change(id-4,new Mark());RefreshCrop();}
        else if(id==10)Finish();
        else Export(id==9,false);
    }
    protected override bool ProcessCmdKey(ref Message msg,Keys key){
        if(exporting)return true;
        if(key==(Keys.Control|Keys.Oemcomma)&&drag==0){Settings();return true;}
        if(key==Keys.Escape){
            if(preview!=null)ReturnToSelection();
            else if(mode==11&&(sections.Count>0||drag!=0)){
                drag=0;Capture=false;sections.Clear();area=Target(pointer);PositionPicker();Invalidate();
            }
            else Finish();
            return true;
        }
        if(field.Visible) {
            if(key==Keys.Enter){Commit();return true;}

            return base.ProcessCmdKey(ref msg,key);
        }

        if(drag!=0||queuedExport!=null)return true;
        if(key==Keys.C){
            if(preview==null)Pick(controlsMode&&mode==0?0:10);
            else {ActionFor(20);SetSnap(ToolTarget(pointer));}
            return true;
        }
        if(preview==null){
            if(key==Keys.D4){Pick(10);return true;}
            if(key==Keys.U){Pick(11);return true;}
            if(mode==11){
                if(key==Keys.Enter&&!picker.ContainsFocus){AcceptSections();return true;}
                if(key==Keys.Delete||key==Keys.Back||key==(Keys.Control|Keys.Z)){
                    int i=key==Keys.Delete?SectionAt(pointer):sections.Count-1;
                    if(i>=0)sections.RemoveAt(i);
                    area=Rectangle.Empty;Invalidate();return true;
                }
            }
            if(key==Keys.Oemtilde){sections.Clear();mode=0;area=MonitorAt(pointer);RefreshCrop();return true;}
            int action=Array.IndexOf(new[]{Keys.D1,Keys.D2,Keys.D3,Keys.Space,Keys.L,Keys.Z,Keys.G,Keys.Oemcomma,Keys.Escape,Keys.F1},key);
            if(action>=0&&!(picker.ContainsFocus&&key==Keys.Space)){Pick(action);return true;}
            if(picker.ContainsFocus&&key==Keys.Enter)return base.ProcessCmdKey(ref msg,key);
        }
        if(preview==null&&key==Keys.Enter){
            var s=MonitorAt(PointToClient(MousePosition));
            if(mode==0)area=new Rectangle(s.X+s.Width/4,s.Y+s.Height/4,s.Width/2,s.Height/2);
            RefreshCrop();return true;
        }
        if(preview!=null){
            if(key==Keys.U&&Ink.count==0){
                if(sections.Count==0)sections.Add(area);
                mode=11;ReturnToSelection();return true;
            }
            int index=Array.IndexOf(new[]{Keys.M,Keys.A,Keys.R,Keys.T,Keys.H,Keys.D,Keys.B,Keys.P,Keys.L,Keys.E,Keys.S},key);
            if(index>=0){ActionFor(new[]{0,1,2,3,4,5,11,12,13,14,19}[index]);return true;}
            if(key==(Keys.Control|Keys.C)){Export(true,false);return true;}
            if(key==(Keys.Control|Keys.S)||key==(Keys.Control|Keys.Shift|Keys.S)){Export(false,(key&Keys.Shift)!=0);return true;}
            if(key==(Keys.Control|Keys.Z)||key==(Keys.Control|Keys.Y)){ActionFor(key==(Keys.Control|Keys.Z)?6:7);return true;}
            Keys k=key&Keys.KeyCode;
            int step=(key&Keys.Control)!=0?10:1;
            int dx=k==Keys.Left?-step:k==Keys.Right?step:0,dy=k==Keys.Up?-step:k==Keys.Down?step:0;
            if((dx!=0||dy!=0)&&!bar.ContainsFocus&&sections.Count==0){
                if((key&Keys.Shift)!=0)area.Size=new Size(Math.Max(1,Clamp(area.Width+dx,frame.Width-area.Left)),Math.Max(1,Clamp(area.Height+dy,frame.Height-area.Top)));
                else MoveArea(area,dx,dy);
                RefreshCrop();return true;
            }
        }
        return base.ProcessCmdKey(ref msg,key);
    }
    bool exporting;
    async void Export(bool copy,bool choose){
        if(exporting||preview==null)return;
        if(failedPreview){RefreshCrop();if(failedPreview)return;}
        if(pendingPreview){
            queuedExport=delegate{Export(copy,choose);};
            bar.Enabled=false;
            return;
        }
        exporting=true;bar.Enabled=false;UseWaitCursor=true;
        int version=revision;
        try{
            while(version==revision&&!IsDisposed){
                try{
                    string path=Path.Combine(folder,"FrameInk-"+DateTime.Now.ToString("yyyyMMdd-HHmmss-fff")+".png");
                    if(copy){
                        // Clipboard access stays on the STA. Yield between attempts.
                        var data=new DataObject(DataFormats.Bitmap,preview);
                        for(int attempt=0;;attempt++){
                            try{Clipboard.SetDataObject(data,true,0,0);break;}
                            catch(ExternalException){if(attempt>=8)throw;}
                            await Task.Delay(80);
                            if(version!=revision||IsDisposed)return;
                        }
                    }else{
                        if(choose)using(var dialog=new SaveFileDialog{Filter=Lang.T("PNG image")+"|*.png",InitialDirectory=folder,FileName=Path.GetFileName(path)}){
                            if(dialog.ShowDialog(this)!=DialogResult.OK||version!=revision)return;
                            path=dialog.FileName;
                        }
                        using(var image=(Bitmap)preview.Clone()){
                            await Task.Run(delegate{
                                if(!choose)Directory.CreateDirectory(Path.GetDirectoryName(path));
                                using(var stream=new FileStream(path,choose?FileMode.Create:FileMode.CreateNew,FileAccess.Write))
                                    image.Save(stream,ImageFormat.Png);
                            });
                        }
                    }
                    if(version!=revision||IsDisposed)return;
                    Finish();if(feedback)Notice(copy?Lang.T("Copied. Paste with Ctrl+V."):Lang.T("Saved ")+path);return;
                }catch(Exception ex){
                    if(version!=revision||IsDisposed)return;
                    if(MessageBox.Show(this,ex.Message+"\n"+Lang.T("Retry or cancel to continue editing. Ctrl+Shift+S opens Save As."),"FrameInk",MessageBoxButtons.RetryCancel)!=DialogResult.Retry)return;
                }
            }
        }finally{
            exporting=false;
            if(!IsDisposed){UseWaitCursor=false;bar.Enabled=true;}
        }
    }

    [STAThread] static void Main(string[] args){
        SetProcessDpiAwarenessContext((IntPtr)(-4));
        Lang.Select(Read("Language","system"));
        Application.EnableVisualStyles();
        #if TEST
        if(args.Length>0&&args[0]=="--exit-test"){
            using(var app=new Studio(true)){
                app.Opacity=0;app.Show();app.Hide();
                Application.ApplicationExit+=app.OnExit;
                app.BeginInvoke((MethodInvoker)delegate{app.menu.Items[5].PerformClick();});
                Application.Run();
            }
            Console.WriteLine("Tray exit passed");return;
        }
        if(args.Length>0&&args[0]=="--test"){
            Application.SetUnhandledExceptionMode(UnhandledExceptionMode.ThrowException);
            using(var host=new Control()){
                host.CreateControl();
                host.BeginInvoke((MethodInvoker)delegate{try{Test();}finally{Application.ExitThread();}});
                Application.Run();
            }
            return;
        }
#endif
        bool first;
        using(var mutex=new System.Threading.Mutex(true,"Local\\FrameInkApp",out first)){
            if(!first){MessageBox.Show(Lang.T("FrameInk is already in the notification area."));return;}
            using(var app=new Studio()){app.Begin(0);Application.Run();}
        }
    }
}
