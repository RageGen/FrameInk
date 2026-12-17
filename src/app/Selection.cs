using System;
using System.Drawing;
using System.Collections.Generic;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

partial class Studio {
    readonly Panel picker=new Panel();
    bool zoom=true,guides,hidePanel;
    Rectangle lastRegion,panelScreen;
    Point pointer;
    readonly string[] pickerNames={"Region","Window","Monitor","Sections","All screens","Last region","Magnifier","Guides","Multi","Settings","Cancel"};
    readonly string[] pickerKeys={"1","2","3","4","Space","L","Z","G","U","Ctrl+,","Esc"};
    readonly string[] help={"Drag a rectangle or click a window (1)","Click a window (2)","Click a monitor (3)","Sections (4) • Click a pane or drag to capture","Select the whole desktop (Space)","Reuse last selection (L)","Toggle pixel zoom (Z)","Toggle crosshair lines (G)","Multi (U) • Select several regions, then press Enter","Preferences (Ctrl+,)","Cancel capture (Esc)"};
    readonly int[] pickerActions={0,1,2,10,3,4,5,6,11,7,8};
    void InitPicker(){
        picker.AccessibleName="Capture controls";picker.AccessibleRole=AccessibleRole.ToolBar;
        picker.Paint+=delegate(object sender,PaintEventArgs e){
            using(var rule=new Pen(Color.FromArgb(60,ink))){
                foreach(int index in new[]{4,6,9}){
                    int x=picker.Controls[index].Left-Px(7);
                    e.Graphics.DrawLine(rule,x,Px(16),x,picker.Height-Px(16));
                }
            }
        };

        picker.Visible=false;picker.Cursor=Cursors.Default;Controls.Add(picker);

        for(int i=0;i<pickerNames.Length;i++){
            int index=pickerActions[i];
            var b=new ToolButton{Shortcut=pickerKeys[i],Text=pickerNames[i],AccessibleName=pickerNames[i],TabIndex=i,Id=index==7?15:index==8?10:index==10?27:index==11?28:20+index,Font=new Font("Segoe UI Semibold",9),FlatStyle=FlatStyle.Flat};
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
        bool compact=panelScreen.Width<Px(Lang.Russian?1240:1060);
        int x=Px(7),h=Px(compact?44:72);
        for(int i=0;i<picker.Controls.Count;i++){
            ToolButton b=(ToolButton)picker.Controls[i];
            int action=pickerActions[i];
            b.Visible=action!=4||(!lastRegion.IsEmpty&&desktop.Contains(lastRegion));
            if(action==4&&!desktop.Contains(lastRegion))continue;
            if(action==4&&lastRegion.IsEmpty)continue;
            if(i==4||i==6||i==9)x+=Px(12);
            int w=compact?Math.Min(Px(44),Math.Max(16,(panelScreen.Width-Px(78))/11)):Math.Max(Px(74),TextRenderer.MeasureText(b.Text,b.Font).Width+Px(17));
            b.Bounds=new Rectangle(x,Px(6),w,h);
            int active=mode==0&&controlsMode?10:mode;
            b.Selected=active==action||(action==5&&zoom)||(action==6&&guides);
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
        if(id==11&&mode==11){AcceptSections();return;}
        if(id==8){Finish();return;}
        if(id==7){Settings();return;}
        if(id==3||id==4){
            if(id==4&&(lastRegion.IsEmpty||!desktop.Contains(lastRegion)))return;
            sections.Clear();
            if(id==4)foreach(var r in lastSections)sections.Add(Local(r));
            mode=sections.Count>0?11:0;
            area=id==3?new Rectangle(Point.Empty,frame.Size):Local(lastRegion);
            RefreshCrop();return;
        }
        if(id==5)zoom=!zoom;
        else if(id==6)guides=!guides;
        else if(id==10){sections.Clear();mode=0;controlsMode=true;area=Target(pointer);}
        else if(id==9)hidePanel=!hidePanel;
        else {sections.Clear();mode=id;controlsMode=false;area=Target(pointer);}
        PositionPicker();Invalidate();
    }
    readonly List<Rectangle> sections=new List<Rectangle>(),lastSections=new List<Rectangle>();
    int sectionIndex=-1;
    int SectionAt(Point at){
        for(int i=sections.Count-1;i>=0;i--)if(sections[i].Contains(at))return i;
        return -1;
    }
    void AcceptSections(){
        if(sections.Count==0)return;
        area=sections[0];
        foreach(var r in sections)area=Rectangle.Union(area,r);
        RefreshCrop();
    }
    void FillGaps(Bitmap image){
        if(sections.Count<2)return;
        using(var gaps=new Region(new Rectangle(Point.Empty,image.Size)))
        using(var g=Graphics.FromImage(image))
        using(var brush=new SolidBrush(Color.FromArgb(30,35,46))){
            foreach(var item in sections){
                var r=item;r.Offset(-area.X,-area.Y);gaps.Exclude(r);
            }
            g.FillRegion(brush,gaps);
        }
    }
    void PaintSections(Graphics g,Rectangle dirty){
        using(var edge=new Pen(Color.FromArgb(59,227,174),2)){
            foreach(var r in sections){
                if(!Rectangle.Inflate(r,6,6).IntersectsWith(dirty))continue;
                var part=Rectangle.Intersect(r,dirty);
                if(part.Width>0&&part.Height>0)g.DrawImage(frame,part,part,GraphicsUnit.Pixel);
                g.DrawRectangle(edge,r);
                g.FillRectangle(Brushes.White,r.Right-5,r.Bottom-5,9,9);
            }
        }
    }
    bool SplitSection(int index,Point at,bool vertical){
        var first=sections[index];var second=first;
        if(vertical){
            first.Width=at.X-first.Left;
            second.Width-=first.Width;second.X=at.X;
        }else{
            first.Height=at.Y-first.Top;
            second.Height-=first.Height;second.Y=at.Y;
        }
        if(Math.Min(Math.Min(first.Width,second.Width),Math.Min(first.Height,second.Height))<2)return false;
        sections[index]=first;sections.Insert(index+1,second);
        return true;
    }
    void StartSection(MouseEventArgs e){
        Focus();pointer=start=end=e.Location;
        sectionIndex=SectionAt(start);
        if(e.Button==MouseButtons.Right){
            if(sectionIndex>=0)sections.RemoveAt(sectionIndex);
            area=Rectangle.Empty;Invalidate();return;
        }
        if(e.Button!=MouseButtons.Left)return;
        if(sectionIndex>=0&&(ModifierKeys&(Keys.Control|Keys.Shift))!=0){
            SplitSection(sectionIndex,start,(ModifierKeys&Keys.Shift)!=0);
            area=Rectangle.Empty;Invalidate();return;
        }
        if(sectionIndex>=0){
            original=sections[sectionIndex];
            drag=original.Right-start.X<=10&&original.Bottom-start.Y<=10?6:5;
        }else drag=1;
        area=Rectangle.Empty;picker.Hide();Capture=true;Invalidate();
    }
    void EndSection(){
        if(drag==1){
            var r=start==end?Target(start):area;
            r=Rectangle.Intersect(r,new Rectangle(Point.Empty,frame.Size));
            if(r.Width>0&&r.Height>0&&!sections.Contains(r))sections.Add(r);
        }
        drag=0;Capture=false;area=Rectangle.Empty;PositionPicker();Invalidate();
    }
    // Stay on the current graphics surface instead of acquiring an HDC for each label.
    void DrawOverlayLabel(Graphics g,string text,Rectangle box){
        using(var brush=new SolidBrush(ink))
        using(var format=new StringFormat(StringFormatFlags.NoWrap)){
            format.Alignment=format.LineAlignment=StringAlignment.Center;
            g.DrawString(text,Font,brush,box,format);
        }
    }
    Rectangle MagnifierLayout(Point at,Rectangle screen,out string label,out Size size){
        const int count=15;
        int pixel=Px(7),d=count*pixel,pad=Px(22);
        label=String.Format("X {0}   Y {1}",at.X+desktop.X,at.Y+desktop.Y);
        size=TextRenderer.MeasureText(label,Font);
        int w=Math.Max(d,size.Width+14),height=d+size.Height+10;
        int x=at.X+pad,y=at.Y+pad;
        if(x+w>screen.Right)x=at.X-pad-w;
        if(y+height>screen.Bottom)y=at.Y-pad-height;
        x=Math.Max(screen.Left,x);y=Math.Max(screen.Top,y);
        return new Rectangle(x,y,w,height);
    }
    Rectangle MagnifierBounds(Point at,Rectangle screen){
        string label;Size size;
        return Rectangle.Inflate(MagnifierLayout(at,screen,out label,out size),4,4);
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
        string label;Size size;
        var bounds=MagnifierLayout(pointer,screen,out label,out size);
        const int count=15;
        int pixel=Px(7),d=count*pixel,x=bounds.X,y=bounds.Y,w=bounds.Width;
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
        DrawOverlayLabel(g,label,badge);
    }
}
