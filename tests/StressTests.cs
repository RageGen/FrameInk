using System;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Imaging;
using System.IO;
using System.Runtime.InteropServices;
using System.Windows.Forms;

partial class Studio {
    [DllImport("user32.dll")] static extern int GetGuiResources(IntPtr process,int type);
    static void Stress(){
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
