using System;
using System.IO;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.Collections.Generic;
using System.Windows.Forms;
using System.Runtime.InteropServices;
using Microsoft.Win32;

partial class Studio {
    static void ComparePixels(){
        using(var source=new Bitmap(127,93))
        using(var stream=new MemoryStream()){
            var random=new Random(120);
            for(int y=0;y<source.Height;y++)for(int x=0;x<source.Width;x++)
                source.SetPixel(x,y,Color.FromArgb(random.Next(256),random.Next(256),random.Next(256)));
            foreach(int kind in new[]{11,12,5,11,12}){
                Mark m=new Mark(kind,new Point(86,67),new Point(-3,8));
                m.label=kind==5?0:random.Next(2,23);
                Ink.Change(1,m);
                using(var result=Ink.Render(source,new Rectangle(3,5,101,79)))result.Save(stream,ImageFormat.Png);
            }
            Ink.Change(0,new Mark());
#if PORTABLE
            const string name="portable";
#else
            const string name="native";
#endif
            using(var sha=System.Security.Cryptography.SHA256.Create())
                File.WriteAllText("build/"+name+".sha256",BitConverter.ToString(sha.ComputeHash(stream.ToArray())));
        }
    }
    static void WaitForUI(Func<bool> ready){
        var watch=System.Diagnostics.Stopwatch.StartNew();
        while(!ready()){
            if(watch.ElapsedMilliseconds>15000)throw new Exception("UI timed out");
            Application.DoEvents();System.Threading.Thread.Sleep(1);
        }
    }
    static void TestRecorder(PreferencesWindow f){
        var first=(Button)f.Controls["Shortcut0"];
        var second=(Button)f.Controls["Shortcut1"];
        var save=f.Controls["SaveSettings"];
        var reset=(Button)f.Controls["ResetShortcuts"];
        reset.PerformClick();
        string old=first.Text;
        first.PerformClick();f.Record(Keys.A);
        if(save.Enabled)throw new Exception("Unmodified letter accepted");
        f.Record(Keys.Escape);
        if(!save.Enabled||old!=first.Text)throw new Exception("Cancel shortcut");
        first.PerformClick();f.Record(Keys.F8);
        if(first.Text!="F8"||!save.Enabled)throw new Exception("Function key");
        second.PerformClick();f.Record(Keys.F8);
        if(save.Enabled)throw new Exception("Duplicate shortcuts accepted");
        ((Button)f.Controls["Disable1"]).PerformClick();
        first.PerformClick();f.Record(Keys.Delete);
        if(!save.Enabled||first.Text!=Lang.T("Disabled")||first.Text!=second.Text)throw new Exception("Disable shortcuts");
        reset.PerformClick();
        if(first.Text!=old||!save.Enabled)throw new Exception("Restore defaults");
    }
    static void ResponseTest(){
        using(var app=new Studio(true)){
            app.Opacity=0;app.Show();
            app.desktop=app.testScreen=new Rectangle(0,0,3840,2160);
            app.area=app.desktop;
            app.frame=new Bitmap(3840,2160,PixelFormat.Format32bppRgb);
            using(var g=Graphics.FromImage(app.frame))g.Clear(Color.White);
            app.RefreshCrop();
            var effect=new Mark(11,Point.Empty,new Point(3840,2160));effect.label=16;
            Ink.Change(1,effect);
            bool processed=false;
            app.BeginInvoke((MethodInvoker)delegate{processed=true;});
            var watch=System.Diagnostics.Stopwatch.StartNew();
            app.RefreshCrop();
            long blocked=watch.ElapsedMilliseconds;
            Application.DoEvents();
            Console.WriteLine("4K blur UI handler: {0} ms",blocked);
            if(!processed||blocked>200)throw new Exception("4K blur blocked input");
            WaitForUI(()=>!app.rendering);
            Ink.Change(1,new Mark(4,new Point(5,5),new Point(30,30)));
            app.RefreshCrop();
            if(app.rendering)throw new Exception("Adding a highlight replayed a completed blur");
            using(var reference=Ink.Render(app.frame,app.area)){
                if(reference.GetPixel(15,15)!=app.preview.GetPixel(15,15))throw new Exception("Incremental render mismatch");
            }
            Ink.Change(1,effect);app.RefreshCrop();
            string dir=Path.Combine(Path.GetFullPath("build"),"response-"+Guid.NewGuid());
            app.folder=dir;app.feedback=false;
            Ink.Change(1,new Mark(5,new Point(1,1),new Point(64,64)));
            app.RefreshCrop();
            app.Export(false,false);
            if(Directory.Exists(dir))throw new Exception("Saved stale preview");
            app.ReturnToSelection();
            WaitForUI(()=>!app.rendering);
            if(app.preview!=null||Directory.Exists(dir))throw new Exception("Stale render after cancel");
            app.area=app.desktop;
            app.RefreshCrop();
            watch.Restart();
            app.Export(false,false);
            Console.WriteLine("4K PNG save handler: {0} ms",watch.ElapsedMilliseconds);
            if(!app.Visible)throw new Exception("4K PNG save did not yield to input");
            WaitForUI(()=>!app.exporting&&!app.rendering&&!app.pendingPreview);if(app.Visible||!Directory.Exists(dir))throw new Exception("Save did not finish");
            foreach(var file in Directory.GetFiles(dir,"*.png"))File.Delete(file);
            Directory.Delete(dir);
            app.Show();app.frame=new Bitmap(1000,900);
            app.area=new Rectangle(0,0,1000,900);app.RefreshCrop();
            Ink.Change(1,effect);app.RefreshCrop();
            Ink.Change(1,new Mark(5,new Point(5,5),new Point(100,100)));app.RefreshCrop();
            app.Export(false,false);
            WaitForUI(()=>!app.exporting&&!app.rendering&&!app.pendingPreview);if(app.Visible||!Directory.Exists(dir))throw new Exception("Save did not finish");
            var output=Directory.GetFiles(dir,"*.png");
            if(output.Length!=1)throw new Exception("Queued export count");
            using(var png=new Bitmap(output[0]))if(png.GetPixel(20,20).ToArgb()!=Color.Black.ToArgb())throw new Exception("Stale export");
            File.Delete(output[0]);Directory.Delete(dir);
            Console.WriteLine("Queued PNG, redaction and cancellation passed");
            app.Finish();app.tray.Dispose();
        }
    }
    static void Test(){
        ResponseTest();
        ComparePixels();
        string root=Path.Combine(Path.GetFullPath("build"),"pictures-"+Guid.NewGuid());
        string destination=DefaultFolder(root,root);
        if(destination!=Path.Combine(root,"FrameInk")||DefaultFolder(root,"custom")!="custom"||DefaultFolder(root,"")!=destination)throw new Exception("Default folder migration");
        using(var saver=new Studio(true)){
            saver.feedback=false;
            saver.folder=destination;
            saver.preview=new Bitmap(20,10);
            saver.Export(false,false);WaitForUI(()=>!saver.exporting);
            var files=Directory.GetFiles(destination,"*.png");
            if(files.Length!=1)throw new Exception("Missing PNG");
            using(var png=new Bitmap(files[0]))if(png.Width!=20||png.Height!=10)throw new Exception("Invalid saved PNG");
            File.Delete(files[0]);Directory.Delete(destination);Directory.Delete(root);
            saver.tray.Dispose();
            Console.WriteLine("Default directory creation, PNG save and folder migration passed");
        }
        var russian=new System.Globalization.CultureInfo("ru-RU");
        if(!Lang.Resolve("system",russian)||Lang.Resolve("system",new System.Globalization.CultureInfo("en-US"))||
           Lang.Resolve("system",new System.Globalization.CultureInfo("de-DE"))||Lang.Resolve("en",russian)||
           !Lang.Resolve("ru",new System.Globalization.CultureInfo("en-US")))throw new Exception("Language selection");
        Lang.Select("en");
        using(var source=new Bitmap(200,100,PixelFormat.Format32bppRgb)){
            using(var g=Graphics.FromImage(source))g.Clear(Color.Cyan);
            Ink.labels.Add("ABC");
            for(int i=1;i<=5;i++)Ink.Change(1,new Mark(i,new Point(10,10),new Point(50,50)));
            using(var output=Ink.Render(source,new Rectangle(30,20,120,60)))
            using(var stream=new MemoryStream()){
                output.Save(stream,ImageFormat.Png);stream.Position=0;
                using(var check=new Bitmap(stream)){
                    if(check.Width!=120||check.GetPixel(20,20).ToArgb()!=Color.Black.ToArgb()||check.GetPixel(0,0).ToArgb()!=Color.Cyan.ToArgb())throw new Exception("Export failed");
                }
            }
        }
        Ink.Change(0,new Mark());
        using(var p=new Studio(true)){
            if(p.tray.Icon.Width!=32||p.tray.Icon.ToBitmap().GetPixel(20,12).B>160)throw new Exception("Tray artwork missing");
            Rectangle primary=Screen.PrimaryScreen.Bounds;p.desktop=primary;
            p.Bounds=p.desktop;p.Opacity=0;p.Show();
            p.frame=new Bitmap(primary.Width,primary.Height);
            using(var g=Graphics.FromImage(p.frame))g.Clear(Color.SlateGray);
            p.pointer=new Point(320,230);
            p.lastRegion=new Rectangle(primary.Left+81,primary.Top+65,230,137);
            p.theme="Midnight";p.Theme();
            p.PositionPicker();
            var problems=new List<string>();
            if(p.picker.AccessibleName!="Capture controls")problems.Add("Unnamed capture panel");
            if((p.picker.Controls[0].AccessibilityObject.State&AccessibleStates.Pressed)==0)problems.Add("Region state missing");
            if(p.picker.Height<76&&primary.Width>=1000)problems.Add("Missing shortcut row");
            if(!p.picker.Visible)throw new Exception("Panel missing");
            using(var shot=new Bitmap(p.picker.Width,p.picker.Height)){
                p.picker.DrawToBitmap(shot,new Rectangle(Point.Empty,shot.Size));
                shot.Save("build/panel.png",ImageFormat.Png);
            }
            Lang.Select("ru");p.Localize();p.PositionPicker();
            if(p.buttons[9].Text!="Копировать"||p.picker.Controls[0].Text!="Область"||p.menu.Items[5].Text!="Выход")throw new Exception("Russian UI");
            using(var image=new Bitmap(p.picker.Width,p.picker.Height)){
                p.picker.DrawToBitmap(image,new Rectangle(Point.Empty,image.Size));
                image.Save("build/panel-ru.png",ImageFormat.Png);
            }
            p.settingsProbe=delegate(Form dialog){
                using(var image=new Bitmap(dialog.Width,dialog.Height)){
                    dialog.DrawToBitmap(image,new Rectangle(Point.Empty,image.Size));
                    image.Save("build/settings-ru.png",ImageFormat.Png);
                }
                dialog.DialogResult=DialogResult.Cancel;
            };
            p.Settings();
            Lang.Select("en");p.Localize();p.PositionPicker();
            if(p.buttons[9].Text!="Copy"||p.picker.Controls[0].Text!="Region")throw new Exception("English UI");
            Console.WriteLine("System language, fallback and overrides passed");
            foreach(int width in new[]{320,768,1024,1440}){
                p.testScreen=new Rectangle(0,0,width,700);p.PositionPicker();
                if(p.picker.Left<0||p.picker.Right>width)problems.Add("Overflow at "+width);
                foreach(Control c in p.picker.Controls)if(c.Visible&&!p.picker.ClientRectangle.Contains(c.Bounds))problems.Add("Clipped "+c.Text);
            }
            p.testScreen=Rectangle.Empty;p.PositionPicker();
            p.picker.Controls[0].Focus();
            if(!p.SelectNextControl(p.picker.Controls[0],true,true,true,true)||!p.picker.Controls[1].Focused)problems.Add("Keyboard focus order");
            Message msg=new Message();
            if(!p.ProcessCmdKey(ref msg,Keys.D2)||!p.ProcessCmdKey(ref msg,Keys.G))problems.Add("Keyboard mode");
            if(!p.picker.Controls[1].AccessibilityObject.State.HasFlag(AccessibleStates.Pressed))problems.Add("Mode switch");
            if(p.mode!=1||!p.guides)throw new Exception("Panel controls");
            using(var shot=new Bitmap(560,470))
            using(var g=Graphics.FromImage(shot)){
                g.Clear(Color.SlateGray);
                p.Precision(g,new Rectangle(0,0,560,470));
                if(shot.GetPixel(320,229).ToArgb()==Color.SlateGray.ToArgb()&&shot.GetPixel(320,228).ToArgb()==Color.SlateGray.ToArgb()&&shot.GetPixel(320,227).ToArgb()==Color.SlateGray.ToArgb()&&shot.GetPixel(320,226).ToArgb()==Color.SlateGray.ToArgb())throw new Exception("Guides");
            }
            p.Pick(9);if(p.picker.Visible)throw new Exception("Panel toggle");
            p.Pick(9);p.Pick(4);
            if(p.preview.Size!=new Size(230,137)||p.picker.Visible||p.preview.GetPixel(0,0).ToArgb()!=Color.SlateGray.ToArgb())throw new Exception("Repeat region");
            p.ActionFor(11);
            p.Options();
            var popup=p.observedPopup;
            if(!popup.Visible)throw new Exception("Style menu failed to open");
            popup.Close(ToolStripDropDownCloseReason.AppClicked);
            Application.DoEvents();
            Console.WriteLine("Style menu outside click passed");
            if(p.buttons[6].Enabled||p.buttons[7].Enabled)problems.Add("Empty history actions enabled");
            if(problems.Count>0)throw new Exception(String.Join(", ",problems));
            if(p.buttons.Count<19)throw new Exception("No dedicated ink and marker swatches");
            p.tool=13;p.tone=1;
            Mark line=p.Styled(new Point(2,5),new Point(50,5));
            if(line.kind!=13)throw new Exception("Line missing");
            p.tool=4;
            Mark yellow=p.Styled(new Point(2,10),new Point(32,40));
            p.tone=2;
            if(p.Styled(new Point(2,10),new Point(32,40)).label!=yellow.label)throw new Exception("Highlighter depends on ink color");
            p.marker=6;p.stroke=4;
            Ink.Change(1,line);
            Ink.Change(1,p.Styled(new Point(2,10),new Point(32,40)));
            p.marker=9;
            Ink.Change(1,p.Styled(new Point(34,10),new Point(64,40)));
            using(var result=Ink.Render(p.frame,new Rectangle(0,0,80,60))){
                if(result.GetPixel(20,5).B<=result.GetPixel(20,5).R||result.GetPixel(10,20)==result.GetPixel(45,20))throw new Exception("Color snapshot failed");
            }
            Console.WriteLine("Independent ink and highlight colors passed");
            Ink.Change(0,new Mark());
            if(!p.ProcessCmdKey(ref msg,Keys.S)||p.tool!=19)throw new Exception("Step tool not available");
            for(int i=0;i<2;i++){
                p.OnMouseDown(new MouseEventArgs(MouseButtons.Left,1,140+100*i,110,0));
                if(Ink.command((UIntPtr)(uint)i).label!=i+1)throw new Exception("Step numbering");
            }
            if(p.preview.GetPixel(49,45).ToArgb()==Color.SlateGray.ToArgb()||p.preview.GetPixel(30,45).ToArgb()!=Color.SlateGray.ToArgb())throw new Exception("Missing step in crop");
            p.preview.Save("build/steps.png",ImageFormat.Png);
            p.ActionFor(6);p.ActionFor(7);
            if(Ink.count!=2||Ink.command((UIntPtr)1).label!=2)throw new Exception("Step redo");
            p.ActionFor(6);
            p.OnMouseDown(new MouseEventArgs(MouseButtons.Left,1,230,155,0));
            if(Ink.command((UIntPtr)1).label!=2)throw new Exception("Step branch");
            Console.WriteLine("Step placement and history passed");
            Keys probeKey=Keys.Control|Keys.Alt|Keys.Shift|Keys.F23;
            if(!p.TryBind(198,probeKey))throw new Exception("Cannot reserve temporary shortcut");
            try{
                if(p.ShortcutProblem(new[]{probeKey},true)=="")throw new Exception("Missed Windows hotkey collision");
            }finally{UnregisterHotKey(p.Handle,198);}
            if(p.ShortcutProblem(new[]{probeKey},true)!="")throw new Exception("Hotkey not released");
            Console.WriteLine("Windows hotkey reservation and conflict checks passed");
            var frozen=p.frame;
            p.hidePanel=true;
            p.ProcessCmdKey(ref msg,Keys.Escape);
            if(p.frame!=frozen||p.preview!=null||!p.picker.Visible||p.bar.Visible||Ink.count!=0)throw new Exception("Esc did not restore selection");
            p.Pick(4);
            if(p.preview==null)throw new Exception("Reselect failed");
            p.ActionFor(3);
            p.OnMouseDown(new MouseEventArgs(MouseButtons.Left,1,140,110,0));
            p.field.Text="draft";
            p.ProcessCmdKey(ref msg,Keys.Escape);
            if(p.field.Visible||!p.picker.Visible||p.preview!=null)throw new Exception("Esc during text entry");
            p.ProcessCmdKey(ref msg,Keys.Escape);
            if(p.Visible||p.frame!=null||p.busy)throw new Exception("Second Esc did not exit");
            Console.WriteLine("Two-stage Escape and reselection passed");
            p.tray.Dispose();
            if(Ink.NextStep()!=1)throw new Exception("Step reset");
            Console.WriteLine("Selection panel and last region passed");
        }
        using(var app=new Studio(true)){
            app.desktop=new Rectangle(-500,0,1200,800);
            app.ClientSize=new Size(1200,800);
            app.frame=new Bitmap(1200,800);
            app.windows.Add(new Rectangle(150,180,400,300));
            app.windows.Add(new Rectangle(100,120,650,450));
            app.mode=1;
            app.OnMouseMove(new MouseEventArgs(MouseButtons.None,0,200,220,0));
            if(app.area!=app.windows[0])throw new Exception("Window stacking");
            using(var sample=new Bitmap(1200,800))
            using(var g=Graphics.FromImage(sample)){
                app.HighlightTarget(g);
                if(sample.GetPixel(200,220).A==0||sample.GetPixel(100,100).A!=0||app.frame.GetPixel(200,220).A!=0)throw new Exception("Highlight bounds");
            }
            app.OnMouseMove(new MouseEventArgs(MouseButtons.None,0,950,220,0));
            if(app.area!=Rectangle.Empty)throw new Exception("Stale window");
            app.mode=0;
            app.OnMouseMove(new MouseEventArgs(MouseButtons.None,0,650,220,0));
            if(app.area!=app.windows[1])throw new Exception("Region hover");
            app.OnMouseDown(new MouseEventArgs(MouseButtons.Left,1,650,220,0));
            app.OnMouseUp(new MouseEventArgs(MouseButtons.Left,1,650,220,0));
            if(app.preview.Size!=app.windows[1].Size)throw new Exception("Click selection");
            app.preview.Dispose();app.preview=null;
            Console.WriteLine("Hover, overlap and click checks passed");
            app.OnMouseDown(new MouseEventArgs(MouseButtons.Left,1,700,400,0));
            app.OnMouseUp(new MouseEventArgs(MouseButtons.Left,1,300,100,0));
            if(app.area!=new Rectangle(300,100,400,300))throw new Exception("Reverse selection");
            app.ActionFor(5);
            app.OnMouseDown(new MouseEventArgs(MouseButtons.Left,1,310,110,0));
            app.OnMouseUp(new MouseEventArgs(MouseButtons.Left,1,360,160,0));
            if(app.preview.GetPixel(15,15).ToArgb()!=Color.Black.ToArgb())throw new Exception("Mask");
            app.ActionFor(6);
            if(Ink.count!=0||app.buttons[6].Enabled||!app.buttons[7].Enabled)throw new Exception("Undo");
            app.ActionFor(7);
            if(Ink.count!=1||!app.buttons[6].Enabled||app.buttons[7].Enabled)throw new Exception("Redo");
            app.testScreen=new Rectangle(0,0,app.Px(1600),900);
            app.ActionFor(11);
            using(var shot=new Bitmap(app.bar.Width,app.bar.Height)){
                using(var graphics=Graphics.FromImage(shot)){
                    graphics.Clear(Color.FromArgb(32,44,64));
                    using(var rounded=ToolButton.Round(app.bar.ClientRectangle,app.Px(22)))
                    using(var bg=new SolidBrush(app.surface))graphics.FillPath(bg,rounded);
                    int x=app.bar.Padding.Left;
                    foreach(ToolButton b in app.bar.Controls){
                        x+=b.Margin.Left;
                        using(var buttonImage=new Bitmap(b.Width,b.Height)){
                            b.DrawToBitmap(buttonImage,new Rectangle(Point.Empty,b.Size));
                            graphics.DrawImageUnscaled(buttonImage,x,app.bar.Padding.Top+1);
                        }
                        x+=b.Width+b.Margin.Right;
                    }
                }
                shot.Save("build/toolbar.png",ImageFormat.Png);
            }
            Ink.Change(0,new Mark());
            using(var g=Graphics.FromImage(app.frame)){
                g.Clear(Color.White);g.FillRectangle(Brushes.Black,300,100,20,100);
            }
            foreach(int kind in new[]{11,12}){
                Mark mark=new Mark(kind,new Point(10,10),new Point(45,60));mark.label=16;
                Ink.Change(1,mark);app.RefreshCrop();
                int val=app.preview.GetPixel(19,20).R;
                if(val==0||val==255||app.preview.GetPixel(19,5).R!=0)throw new Exception("Effect clip");
                using(var memory=new MemoryStream()){
                    app.preview.Save(memory,ImageFormat.Png);memory.Position=0;
                    using(var png=new Bitmap(memory))if(png.GetPixel(19,20).R!=val)throw new Exception("PNG mismatch");
                }
                app.ActionFor(6);
                if(app.preview.GetPixel(19,20).R!=0)throw new Exception("Effect undo");
            }
            int opened=0;bool missingName=false;bool languageSelector=false;
            string originalTheme=app.theme;
            app.settingsProbe=delegate(Form dialog){
                TestRecorder((PreferencesWindow)dialog);
                if(!dialog.Controls.ContainsKey("ResetShortcuts"))throw new Exception("No shortcut reset");
                opened++;foreach(Control c in dialog.Controls)if(c.Name=="Language"&&((ComboBox)c).Items.Count==3)languageSelector=true;
                foreach(Control c in dialog.Controls)
                    if(c is NumericUpDown&&String.IsNullOrEmpty(c.AccessibleName))missingName=true;
                foreach(Control c in dialog.Controls)if(c.AccessibleName=="Theme"){
                    var choice=(ComboBox)c;
                    for(int i=0;i<2;i++){
                        choice.SelectedIndex=i;
                        if(app.theme!=choice.Text||dialog.BackColor!=app.surface||c.BackColor!=app.InputColor())throw new Exception("Theme mismatch");
                        if(opened==1)using(var bmp=new Bitmap(dialog.Width,dialog.Height)){
                            dialog.DrawToBitmap(bmp,new Rectangle(Point.Empty,bmp.Size));
                            bmp.Save("build/settings"+i+".png",ImageFormat.Png);
                        }
                    }
                }
                dialog.DialogResult=DialogResult.Cancel;
            };
            app.Opacity=0;app.Show();app.ActionFor(15);
            if(!languageSelector)throw new Exception("Missing system, English and Russian selector");
            if(missingName)throw new Exception("Numeric fields lack accessible names");
            if(app.theme!=originalTheme||app.preview==null)throw new Exception("Cancel failed");
            app.Finish();
            app.Begin(0);app.Settings();
            if(!app.timer.Enabled)throw new Exception("Capture delay lost");
            app.timer.Stop();app.busy=false;
            app.menu.Items[4].PerformClick();Application.DoEvents();
            if(opened!=3||app.busy)throw new Exception("Settings failed");
            app.tray.Dispose();
            Console.WriteLine("Settings and theme checks passed");
        }
        Console.WriteLine("PNG and overlay rendering passed");Stress();
    }
}
