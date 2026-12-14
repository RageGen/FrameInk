using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

partial class Studio {
    readonly Panel picker=new Panel();
    bool zoom=true,guides,hidePanel;
    Rectangle lastRegion,panelScreen;
    Point pointer;
    readonly string[] pickerNames={"Region","Window","Monitor","All screens","Last region","Magnifier","Guides","Settings","Cancel"};
    readonly string[] pickerKeys={"1","2","3","Space","L","Z","G","Ctrl+,","Esc"};
    readonly string[] help={"Drag a rectangle or click a window (1)","Click a window (2)","Click a monitor (3)","Select the whole desktop (Space)","Reuse last selection (L)","Toggle pixel zoom (Z)","Toggle crosshair lines (G)","Preferences (Ctrl+,)","Cancel capture (Esc)"};
    void InitPicker(){
        picker.AccessibleName="Capture controls";picker.AccessibleRole=AccessibleRole.ToolBar;
        picker.Paint+=delegate(object sender,PaintEventArgs e){
            using(var rule=new Pen(Color.FromArgb(60,ink))){
                foreach(int index in new[]{3,5,7}){
                    int x=picker.Controls[index].Left-Px(7);
                    e.Graphics.DrawLine(rule,x,Px(16),x,picker.Height-Px(16));
                }
            }
        };

        picker.Visible=false;picker.Cursor=Cursors.Default;Controls.Add(picker);

        for(int i=0;i<pickerNames.Length;i++){
            int index=i;
            var b=new ToolButton{Shortcut=pickerKeys[i],Text=pickerNames[i],AccessibleName=pickerNames[i],TabIndex=i,Id=i==7?15:i==8?10:20+i,Font=new Font("Segoe UI Semibold",9),FlatStyle=FlatStyle.Flat};
            b.Click+=delegate{Pick(index);};
            tips.SetToolTip(b,help[i]);picker.Controls.Add(b);
        }
    }
    void LocalizePicker(){
        picker.AccessibleName=Lang.T("Capture controls");
        for(int i=0;i<pickerNames.Length;i++){
            ToolButton b=(ToolButton)picker.Controls[i];
            b.Text=b.AccessibleName=Lang.T(pickerNames[i]);
            b.Shortcut=Lang.T(pickerKeys[i]);
            tips.SetToolTip(b,Lang.T(help[i]));
        }
    }
    void PositionPicker(){
        if(frame==null||preview!=null||drag!=0||hidePanel){picker.Hide();return;}
        panelScreen=testScreen.IsEmpty?MonitorAt(pointer):testScreen;
        using(var g=CreateGraphics())scale=Math.Max(100,(int)(g.DpiX*100/96));
        picker.SuspendLayout();
        picker.BackColor=surface;
        bool compact=panelScreen.Width<Px(Lang.Russian?1010:830);
        int x=Px(7),h=Px(compact?44:72);
        for(int i=0;i<picker.Controls.Count;i++){
            ToolButton b=(ToolButton)picker.Controls[i];
            b.Visible=i!=4||(!lastRegion.IsEmpty&&desktop.Contains(lastRegion));
            if(i==4&&!desktop.Contains(lastRegion))continue;
            if(i==4&&lastRegion.IsEmpty)continue;
            if(i==3||i==5||i==7)x+=Px(12);
            int w=compact?Math.Min(Px(44),Math.Max(24,(panelScreen.Width-Px(76))/9)):Math.Max(Px(74),TextRenderer.MeasureText(b.Text,b.Font).Width+Px(17));
            b.Bounds=new Rectangle(x,Px(6),w,h);
            b.Selected=mode==i||(i==5&&zoom)||(i==6&&guides);
            b.AccessibleDescription=b.Selected?Lang.T("Selected"):null;
            b.Compact=compact;b.Accent=accent;b.ForeColor=ink;b.BackColor=surface;b.Invalidate();
            x+=w+Px(2);
        }
        int width=x+Px(5);
        picker.Bounds=new Rectangle(panelScreen.Left+(panelScreen.Width-width)/2,panelScreen.Top+Px(14),width,h+Px(12));
        var old=picker.Region;
        using(var path=ToolButton.Round(picker.ClientRectangle,Px(22)))picker.Region=new Region(path);
        if(old!=null)old.Dispose();
        picker.ResumeLayout();picker.Show();picker.Invalidate();
    }
    void Pick(int id){
        if(preview!=null||frame==null)return;
        Focus();
        if(id==8){Finish();return;}
        if(id==7){Settings();return;}
        if(id==3||id==4){
            if(id==4&&(lastRegion.IsEmpty||!desktop.Contains(lastRegion)))return;
            area=id==3?new Rectangle(Point.Empty,frame.Size):Local(lastRegion);
            RefreshCrop();return;
        }
        if(id==5)zoom=!zoom;
        else if(id==6)guides=!guides;
        else if(id==9)hidePanel=!hidePanel;
        else {mode=id;area=Target(pointer);}
        PositionPicker();Invalidate();
    }
    void Precision(Graphics g,Rectangle screen){
        if(picker.Visible&&picker.Bounds.Contains(pointer))return;
        if(guides){
            using(var p=new Pen(Color.FromArgb(210,accent),1)){
                p.DashStyle=DashStyle.Dash;
                g.DrawLine(p,screen.Left,pointer.Y,screen.Right,pointer.Y);
                g.DrawLine(p,pointer.X,screen.Top,pointer.X,screen.Bottom);
            }
        }
        if(!zoom)return;
        const int count=15;
        int pixel=Px(7),d=count*pixel,pad=Px(22);
        string label=String.Format("X {0}   Y {1}",pointer.X+desktop.X,pointer.Y+desktop.Y);
        var size=TextRenderer.MeasureText(label,Font);
        int w=Math.Max(d,size.Width+14),height=d+size.Height+10;
        int x=pointer.X+pad,y=pointer.Y+pad;
        if(x+w>screen.Right)x=pointer.X-pad-w;
        if(y+height>screen.Bottom)y=pointer.Y-pad-height;
        x=Math.Max(screen.Left,x);y=Math.Max(screen.Top,y);
        var circle=new Rectangle(x+(w-d)/2,y,d,d);
        var state=g.Save();
        using(var path=new GraphicsPath()){
            path.AddEllipse(circle);g.SetClip(path,CombineMode.Intersect);
            g.InterpolationMode=InterpolationMode.NearestNeighbor;g.PixelOffsetMode=PixelOffsetMode.Half;
            using(var bg=new SolidBrush(surface))g.FillRectangle(bg,circle);
            g.DrawImage(frame,circle,new Rectangle(pointer.X-7,pointer.Y-7,count,count),GraphicsUnit.Pixel);
            using(var grid=new Pen(Color.FromArgb(65,0,0,0))){
                for(int i=1;i<count;i++){
                    g.DrawLine(grid,circle.Left+i*pixel,y,circle.Left+i*pixel,y+d);
                    g.DrawLine(grid,circle.Left,y+i*pixel,circle.Right,y+i*pixel);
                }
            }
        }
        g.Restore(state);
        var focus=new Rectangle(circle.X+7*pixel,y+7*pixel,pixel,pixel);
        using(var shadow=new Pen(Color.Black,4))
        using(var edge=new Pen(accent,2)){
            g.DrawEllipse(shadow,circle);g.DrawEllipse(edge,circle);
            g.DrawRectangle(shadow,focus);g.DrawRectangle(Pens.White,focus);
        }
        var badge=new Rectangle(x,circle.Bottom+4,w,size.Height+6);
        using(var bg=new SolidBrush(surface))
        using(var path=ToolButton.Round(badge,10))g.FillPath(bg,path);
        TextRenderer.DrawText(g,label,Font,badge,ink,TextFormatFlags.HorizontalCenter|TextFormatFlags.VerticalCenter);
    }
}
