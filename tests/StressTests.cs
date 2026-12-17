using System;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Runtime.InteropServices;
using System.Windows.Forms;

partial class Studio {
    [DllImport("user32.dll")] static extern int GetGuiResources(IntPtr process,int type);
    static void TestSections(){
        using(var app=new Studio(true)){
            app.desktop=new Rectangle(-200,0,1000,700);
            app.testScreen=new Rectangle(0,0,1000,700);
            app.frame=new Bitmap(1000,700,PixelFormat.Format32bppRgb);
            using(var g=Graphics.FromImage(app.frame))g.Clear(Color.Cyan);
            app.area=new Rectangle(100,100,400,200);
            app.RefreshCrop();
            Message msg=new Message();
            app.ProcessCmdKey(ref msg,Keys.U);
            if(app.sections.Count!=1||app.preview!=null)throw new Exception("Convert crop to sections");
            app.SplitSection(0,new Point(250,180),true);
            app.SplitSection(1,new Point(300,200),false);
            if(app.sections[2]!=new Rectangle(250,200,250,100))throw new Exception("Split bounds");
            app.OnMouseDown(new MouseEventArgs(MouseButtons.Right,1,300,150,0));
            app.OnMouseDown(new MouseEventArgs(MouseButtons.Left,1,300,220,0));
            app.OnMouseUp(new MouseEventArgs(MouseButtons.Left,1,330,230,0));
            if(app.sections[1].Location!=new Point(280,210))throw new Exception("Move section");
            app.OnMouseDown(new MouseEventArgs(MouseButtons.Left,1,529,309,0));
            app.OnMouseUp(new MouseEventArgs(MouseButtons.Left,1,550,350,0));
            if(app.sections[1].Size!=new Size(270,140))throw new Exception("Resize section");
            app.OnMouseDown(new MouseEventArgs(MouseButtons.Left,1,660,190,0));
            app.OnMouseUp(new MouseEventArgs(MouseButtons.Left,1,600,100,0));
            app.ProcessCmdKey(ref msg,Keys.Enter);
            if(app.preview.Size!=new Size(560,250))throw new Exception("Sections union");
            int gap=Color.FromArgb(30,35,46).ToArgb();
            if(app.preview.GetPixel(160,20).ToArgb()!=gap||app.preview.GetPixel(520,20).ToArgb()!=Color.Cyan.ToArgb())
                throw new Exception("Section privacy");
            app.ActionFor(11);
            var pt=new MouseEventArgs(MouseButtons.Left,1,350,240,0);
            app.OnMouseDown(pt);app.OnMouseUp(pt);
            if(Ink.command(UIntPtr.Zero).Rect!=new Rectangle(180,110,270,140))throw new Exception("Fit section");
            app.ActionFor(6);
            if(app.preview.GetPixel(160,20).ToArgb()!=gap)throw new Exception("Undo exposed gap");
            app.ReturnToSelection();app.Pick(4);
            if(app.sections.Count!=3||app.preview.GetPixel(160,20).ToArgb()!=gap)throw new Exception("Recall sections");
            app.Finish();
        }
        Console.WriteLine("Split, move, resize, gap masking, effects and recall passed");
    }
    static void TestWindowSnap(){
        using(var app=new Studio(true))
        using(var host=new Form{StartPosition=FormStartPosition.Manual,Bounds=new Rectangle(40,40,500,370),Opacity=0}){
            var pane=new Panel{Bounds=new Rectangle(20,20,360,220)};
            var button=new Button{Bounds=new Rectangle(20,25,110,40)};
            pane.Controls.Add(button);host.Controls.Add(pane);host.Show();
            app.desktop=new Rectangle(-100,0,1200,800);
            app.testScreen=new Rectangle(0,0,1200,800);
            app.frame=new Bitmap(1200,800);
            var outer=app.Local(host.Bounds);
            var inner=app.Local(pane.RectangleToScreen(button.Bounds));
            app.windows.Add(outer);
            app.panes.Add(app.SnapshotPanes(host.Handle,outer));
            host.Hide();
            Point at=new Point(inner.X+10,inner.Y+10);
            app.pointer=at;
            if(app.Target(at)!=outer)throw new Exception("Window fallback");
            Message msg=new Message();
            app.ProcessCmdKey(ref msg,Keys.D4);
            if(app.mode!=0||!app.controlsMode||app.area!=inner)throw new Exception("Sections hover");
            if(app.Target(at)!=inner)throw new Exception("Nested control bounds: "+app.Target(at)+" expected "+inner);
            var mouse=new MouseEventArgs(MouseButtons.Left,1,at.X,at.Y,0);
            app.OnMouseDown(mouse);app.OnMouseUp(mouse);
            if(app.area!=inner||app.preview==null||app.sections.Count!=0)throw new Exception("Immediate section click");
            app.ReturnToSelection();
            app.OnMouseDown(mouse);
            app.OnMouseUp(new MouseEventArgs(MouseButtons.Left,1,at.X+32,at.Y+18,0));
            if(app.preview==null||app.preview.Size!=new Size(32,18))throw new Exception("Immediate section drag");
            app.ReturnToSelection();
            app.Pick(0);
            if(app.Target(at)!=outer)throw new Exception("Region restores window targeting");
            app.Pick(10);
            app.OnMouseDown(mouse);app.OnMouseUp(mouse);
            app.ReturnToSelection();
            app.area=new Rectangle(inner.Left+4,inner.Top+3,300,200);
            app.RefreshCrop();
            var clipped=Rectangle.Intersect(inner,app.area);
            var crop=app.area;clipped.Offset(-crop.X,-crop.Y);
            foreach(int kind in new[]{11,12,4,2,14,5}){
                app.ActionFor(kind);app.OnMouseMove(mouse);
                if(app.snap!=Rectangle.Intersect(inner,app.area))throw new Exception("Snap preview "+kind);
                app.OnMouseDown(mouse);app.OnMouseUp(mouse);
                var mark=Ink.command(UIntPtr.Zero);
                if(Ink.count!=1||mark.kind!=kind||mark.Rect!=clipped)throw new Exception("Click fit "+kind+" "+mark.Rect);
                app.ActionFor(6);
            }
            app.ActionFor(11);app.OnMouseDown(mouse);
            app.OnMouseUp(new MouseEventArgs(MouseButtons.Left,1,at.X+21,at.Y+15,0));
            if(Ink.command(UIntPtr.Zero).Rect.Size!=new Size(21,15))throw new Exception("Custom blur drag");
            app.ActionFor(1);
            if(!app.ToolTarget(at).IsEmpty)throw new Exception("Arrow snapped");
            app.Finish();
        }
        Console.WriteLine("Nested native controls, clipped window effects, undo and custom drag passed");
    }
    static void TestSelectionPaint(){
        using(var app=new Studio(true))
        using(var actual=new Bitmap(800,600))
        using(var expected=new Bitmap(800,600)){
            app.desktop=app.Bounds=new Rectangle(0,0,800,600);
            app.frame=new Bitmap(800,600,PixelFormat.Format32bppRgb);
            using(var g=Graphics.FromImage(app.frame))g.Clear(Color.LightBlue);
            app.drag=1;app.start=app.pointer=new Point(210,190);
            app.zoom=true;
            foreach(bool showGuides in new[]{false,true}){
                app.guides=showGuides;
                using(var g=Graphics.FromImage(actual))app.OnPaint(new PaintEventArgs(g,app.desktop));
                foreach(Point at in new[]{new Point(680,460),new Point(696,488),new Point(792,592),
                                           new Point(440,300),new Point(210,250),new Point(24,32),app.start}){
                    var before=app.area;var prior=app.pointer;
                    app.OnMouseMove(new MouseEventArgs(MouseButtons.Left,0,at.X,at.Y,0));
                    using(var damage=app.SelectionDamage(before,prior))
                    using(var g=Graphics.FromImage(actual)){
                        app.paintDamage=damage;
                        app.OnPaint(new PaintEventArgs(g,app.desktop));
                        app.paintDamage=null;
                    }
                    using(var g=Graphics.FromImage(expected))app.OnPaint(new PaintEventArgs(g,app.desktop));
                    for(int y=0;y<600;y+=3)for(int x=0;x<800;x+=3)
                        if(actual.GetPixel(x,y)!=expected.GetPixel(x,y))
                            throw new Exception("Stale selection pixel "+x+","+y+" at "+at);
                }
            }
            app.Finish();
        }
        Console.WriteLine("Selection edge, reverse drag, zoom and guide repaints match");
    }
    static void TestLivePaint(){
        using(var app=new Studio(true))
        using(var actual=new Bitmap(800,600))
        using(var expected=new Bitmap(800,600)){
            app.desktop=app.Bounds=new Rectangle(0,0,800,600);
            app.Opacity=0;app.Show();
            app.frame=new Bitmap(800,600,PixelFormat.Format32bppRgb);
            using(var g=Graphics.FromImage(app.frame))g.Clear(Color.White);
            app.area=new Rectangle(30,30,730,530);
            app.preview=app.frame.Clone(app.area,PixelFormat.Format32bppArgb);
            app.drag=3;app.stroke=12;
            app.start=new Point(320,300);
            Rectangle dirty=Rectangle.Empty;
            app.Invalidated+=delegate(object sender,InvalidateEventArgs args){dirty=args.InvalidRect;};
            foreach(int kind in new[]{1,2,4,5,11,12,13,14}){
                app.tool=kind;
                app.end=new Point(450,300);
                using(var g=Graphics.FromImage(actual))app.OnPaint(new PaintEventArgs(g,app.desktop));
                dirty=Rectangle.Empty;
                app.OnMouseMove(new MouseEventArgs(MouseButtons.Left,0,250,170,0));
                if(!dirty.Contains(450,300)||!dirty.Contains(250,170)||dirty.Width>=600)
                    throw new Exception("Invalid live stroke damage "+kind+" "+dirty);
                using(var g=Graphics.FromImage(actual)){
                    g.SetClip(dirty);
                    app.OnPaint(new PaintEventArgs(g,dirty));
                }
                using(var g=Graphics.FromImage(expected))app.OnPaint(new PaintEventArgs(g,app.desktop));
                for(int y=90;y<390;y+=2)for(int x=160;x<550;x+=2)
                    if(actual.GetPixel(x,y)!=expected.GetPixel(x,y))throw new Exception("Stale pixels "+kind);
            }
            app.drag=0;app.Finish();
        }
        Console.WriteLine("Partial and full live stroke repaints match");
    }
    static void Stress(){
        TestSections();
        TestWindowSnap();
        TestSelectionPaint();
        TestLivePaint();
        var watch=Stopwatch.StartNew();
        using(var app=new Studio(true))
        using(var process=Process.GetCurrentProcess()){
            app.desktop=new Rectangle(0,0,960,640);
            app.Bounds=app.desktop;
            app.testScreen=app.desktop;
            app.Opacity=0;
            app.Show();
            app.frame=new Bitmap(960,640);
            app.OnMouseDown(new MouseEventArgs(MouseButtons.Left,1,100,120,0));
            Message msg=new Message();
            app.ProcessCmdKey(ref msg,Keys.Escape);
            if(app.drag!=0||app.Capture)throw new Exception("Drag remains active after Escape");
            app.OnMouseUp(new MouseEventArgs(MouseButtons.Left,1,230,250,0));
            if(app.drag!=0||app.Capture||app.frame!=null||app.busy)throw new Exception("Cancel left active drag");
            Console.WriteLine("Cancel with pending mouse release passed");
            int[] tools={1,2,3,4,5,11,12,13,14,19};
            int gdi=0,user=0;
            for(int cycle=0;cycle<120;cycle++){
                app.busy=true;app.mode=0;app.tool=0;
                app.frame=new Bitmap(960,640,PixelFormat.Format32bppRgb);
                app.Show();
                app.OnMouseDown(new MouseEventArgs(MouseButtons.Left,1,40,50,0));
                app.OnMouseUp(new MouseEventArgs(MouseButtons.Left,1,750,560,0));
                for(int j=0;j<5;j++){
                    app.ActionFor(new[]{1,11,12,13,14}[j]);
                    app.ActionFor(j<3?16:j==3?17:18);
                    var popup=app.observedPopup;
                    if(!popup.Visible||popup.Items.Count==0)throw new Exception("Missing popup");
                    var cause=new[]{ToolStripDropDownCloseReason.Keyboard,ToolStripDropDownCloseReason.AppClicked,
                        ToolStripDropDownCloseReason.ItemClicked,ToolStripDropDownCloseReason.AppFocusChange,ToolStripDropDownCloseReason.CloseCalled};
                    if(cycle%2==0){
                        popup.Items[cycle%popup.Items.Count].PerformClick();
                    }
                    if(popup.Visible)popup.Close(cause[(j+cycle)%5]);
                    Application.DoEvents();
                    if(popup.Visible)throw new Exception("Stuck popup");
                }
                app.ActionFor(tools[cycle%tools.Length]);
                app.OnMouseDown(new MouseEventArgs(MouseButtons.Left,1,90,100,0));
                if(app.tool==3){app.field.Text="Тест "+cycle;app.Commit();}
                else app.OnMouseUp(new MouseEventArgs(MouseButtons.Left,1,370,260,0));
                if(Ink.count!=1)throw new Exception("Missing edit "+cycle);
                app.ActionFor(6);app.ActionFor(7);
                if(Ink.count!=1)throw new Exception("History "+cycle);
                if(cycle%10==0)using(var buffer=new MemoryStream())app.preview.Save(buffer,ImageFormat.Png);
                app.Finish();Application.DoEvents();
                if(cycle==19||cycle==119){
                    GC.Collect();GC.WaitForPendingFinalizers();GC.Collect();
                    int nowGdi=GetGuiResources(process.Handle,0),nowUser=GetGuiResources(process.Handle,1);
                    Console.WriteLine("Cycle {0}: GDI {1}, USER {2}",cycle+1,nowGdi,nowUser);
                    if(cycle==119&&(nowGdi>gdi+12||nowUser>user+12))throw new Exception("Resource growth");
                    gdi=nowGdi;user=nowUser;
                }
            }
            app.tray.Dispose();
        }
        using(var frame=new Bitmap(3840,2160,PixelFormat.Format32bppRgb)){
            using(var g=Graphics.FromImage(frame))g.Clear(Color.Azure);
            for(int i=0;i<4;i++){
                Mark m=new Mark(i%2==0?11:12,new Point(3840,2160),Point.Empty);m.label=16;
                Ink.Change(1,m);
                Ink.Change(1,new Mark(5,new Point(16,16),new Point(100,100)));
                using(var result=Ink.Render(frame,new Rectangle(Point.Empty,frame.Size))){
                    if(result.GetPixel(50,50).ToArgb()!=Color.Black.ToArgb()||result.GetPixel(0,0).ToArgb()!=Color.Azure.ToArgb())throw new Exception("4K rendering");
                }
                Ink.Change(0,new Mark());
            }
        }
        Console.WriteLine("120 synthetic sessions, 600 menu cycles including 300 item clicks, all 10 markup tools and four 4K renders passed in {0} ms",watch.ElapsedMilliseconds);
    }
}
