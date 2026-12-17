using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Windows.Forms;

class ToolButton : Button {
    public int Id;
    public bool Selected,Compact;
    public string Shortcut;
    sealed class ToolAccessibility:ControlAccessibleObject {
        readonly ToolButton button;
        public ToolAccessibility(ToolButton button):base(button){this.button=button;}
        public override AccessibleStates State {
            get{return base.State|(button.Selected?AccessibleStates.Pressed:AccessibleStates.None);}
        }
        public override string KeyboardShortcut {get{return button.Shortcut??base.KeyboardShortcut;}}
    }
    protected override AccessibleObject CreateAccessibilityInstance(){return new ToolAccessibility(this);}
    public Color Accent,Swatch;
    bool hover;
    public ToolButton() { AccessibleRole=AccessibleRole.PushButton;DoubleBuffered=true; }
    protected override void OnMouseEnter(EventArgs e){base.OnMouseEnter(e);hover=true;Invalidate();}
    protected override void OnMouseLeave(EventArgs e){base.OnMouseLeave(e);hover=false;Invalidate();}
    public static GraphicsPath Round(Rectangle r,int d){
        var path=new GraphicsPath();
        path.AddArc(r.X,r.Y,d,d,180,90);
        path.AddArc(r.Right-d,r.Y,d,d,270,90);
        path.AddArc(r.Right-d,r.Bottom-d,d,d,0,90);
        path.AddArc(r.X,r.Bottom-d,d,d,90,90);
        path.CloseFigure();return path;
    }
    protected override void OnPaint(PaintEventArgs e){
        var g=e.Graphics;
        g.SmoothingMode=SmoothingMode.AntiAlias;
        g.Clear(BackColor);
        bool primary=Id==9;
        Color fg=primary?BackColor:Selected?Accent:ForeColor;
        if(SystemInformation.HighContrast&&(primary||Selected))fg=SystemColors.HighlightText;
        bool keys=!Compact&&Shortcut!=null;
        if(!Enabled)fg=SystemInformation.HighContrast?SystemColors.GrayText:Color.FromArgb((fg.R+BackColor.R)/2,(fg.G+BackColor.G)/2,(fg.B+BackColor.B)/2);
        if(primary||Selected||(Enabled&&(hover||Focused))) {
            using(var path=Round(new Rectangle(1,1,Width-3,Height-3),Height/4))
            using(var brush=new SolidBrush(primary||(SystemInformation.HighContrast&&Selected)?Accent:Color.FromArgb(Selected?48:29,Accent)))
                g.FillPath(brush,path);
        }
        bool label=!Compact||primary||Id==8;
        if(Selected){
            using(var indicator=new SolidBrush(Accent))
            using(var line=Round(new Rectangle(Width/3,Height-5,Width/3,3),3))g.FillPath(indicator,line);
        }
        float unit=Height/(keys?70f:50f);
        var state=g.Save();
        g.TranslateTransform(Width/2f,keys?Height*.225f:label?Height*.295f:Height*.5f);
        g.ScaleTransform(unit,unit);
        using(var p=new Pen(fg,1.8f))
        using(var fill=new SolidBrush(fg)){
            p.StartCap=p.EndCap=LineCap.Round;p.LineJoin=LineJoin.Round;
            switch(Id){
                case 20:p.DashStyle=DashStyle.Dash;g.DrawRectangle(p,-8,-6,16,12);break;
                case 21:g.DrawRectangle(p,-8,-7,16,14);g.DrawLine(p,-8,-3,8,-3);break;
                case 22:g.DrawRectangle(p,-9,-7,18,12);g.DrawLine(p,0,5,0,8);g.DrawLine(p,-4,8,4,8);break;
                case 23:for(int i=0;i<4;i++){g.DrawLines(p,new[]{new Point(-8,-3),new Point(-8,-8),new Point(-3,-8)});g.RotateTransform(90);}break;
                case 24:g.DrawArc(p,-7,-7,14,14,-135,300);g.DrawLine(p,0,0,0,-4);g.DrawLine(p,0,0,3,2);g.DrawLines(p,new[]{new Point(-7,-8),new Point(-7,-4),new Point(-3,-4)});break;
                case 25:g.DrawEllipse(p,-8,-8,12,12);g.DrawLine(p,3,3,8,8);g.DrawLine(p,-5,-2,1,-2);g.DrawLine(p,-2,-5,-2,1);break;
                case 28:g.DrawRectangle(p,-9,-7,7,14);g.DrawRectangle(p,2,-7,7,5);g.DrawRectangle(p,2,2,7,5);break;
                case 27:g.DrawRectangle(p,-9,-7,18,14);g.DrawLine(p,-9,-3,9,-3);g.FillRectangle(fill,-6,0,6,5);break;
                case 26:g.DrawEllipse(p,-6,-6,12,12);for(int i=0;i<4;i++){g.DrawLine(p,0,-9,0,-3);g.RotateTransform(90);}break;
                case 0:
                    g.DrawLine(p,-9,0,9,0);g.DrawLine(p,0,-9,0,9);
                    for(int i=0;i<4;i++){g.DrawLines(p,new[]{new Point(-3,-6),new Point(0,-9),new Point(3,-6)});g.RotateTransform(90);}break;
                case 1: g.DrawLines(p,new[]{new Point(0,-7),new Point(7,-7),new Point(7,0)});goto case 13;
                case 13:g.DrawLine(p,-7,7,7,-7);break;
                case 2:g.DrawRectangle(p,-8,-6,16,12);break;
                case 3:g.DrawLine(p,-7,-7,7,-7);g.DrawLine(p,0,-7,0,7);g.DrawLine(p,-3,7,3,7);break;
                case 4:using(var highlighter=new SolidBrush(Swatch))g.FillRectangle(highlighter,-9,7,18,2);g.RotateTransform(40);g.DrawRectangle(p,-3,-9,6,12);g.FillRectangle(fill,-2,3,4,4);break;
                case 5:g.FillRectangle(fill,-9,-5,18,10);break;
                case 7:g.ScaleTransform(-1,1);goto case 6;
                case 6:g.DrawArc(p,-4,-4,12,11,270,180);g.DrawLine(p,-8,-4,2,-4);g.DrawLines(p,new[]{new Point(-4,-8),new Point(-8,-4),new Point(-4,0)});break;
                case 8:g.DrawRectangle(p,-7,-8,14,16);g.DrawRectangle(p,-4,2,8,6);g.DrawLine(p,-3,-5,2,-5);break;
                case 9:g.DrawRectangle(p,-3,-4,10,12);g.DrawLines(p,new[]{new Point(-7,4),new Point(-7,-8),new Point(3,-8)});break;
                case 10:g.DrawLine(p,-6,-6,6,6);g.DrawLine(p,6,-6,-6,6);break;
                case 11:
                    for(int x=-3;x<=3;x++)for(int y=-3;y<=3;y++){
                        float r=1.6f-.13f*(x*x+y*y);
                        if(r>0)g.FillEllipse(fill,3*x-r,3*y-r,r*2,r*2);
                    }break;
                case 12:for(int i=0;i<9;i++)if(i!=1&&i!=5)g.FillRectangle(fill,i%3*6-8,i/3*6-8,5,5);break;
                case 14:g.DrawEllipse(p,-9,-6,18,12);break;
                case 15:
                    g.DrawEllipse(p,-6,-6,12,12);g.DrawEllipse(p,-2,-2,4,4);
                    for(int i=0;i<8;i++){g.DrawLine(p,0,-6,0,-9);g.RotateTransform(45);}break;
                case 19:
                    g.DrawEllipse(p,-9,-9,18,18);
                    g.DrawLines(p,new[]{new Point(-3,-2),new Point(0,-5),new Point(0,5)});
                    g.DrawLine(p,-3,5,3,5);break;
                case 17:case 18:
                    using(var sample=new SolidBrush(Swatch))g.FillEllipse(sample,-11,-8,16,16);
                    using(var ring=new Pen(fg,1.2f))g.DrawEllipse(ring,-11,-8,16,16);
                    g.DrawLines(p,new[]{new Point(8,-1),new Point(11,2),new Point(14,-1)});break;
                case 16:
                    for(int i=-1;i<=1;i++){int x=i==0?4:-4;g.DrawLine(p,-8,i*6,8,i*6);g.FillEllipse(fill,x-2,i*6-2,5,5);}break;
            }
        }
        g.Restore(state);
        if(label)TextRenderer.DrawText(g,Text,Font,new Rectangle(0,keys?Height*38/100:Height/2,Width,keys?Height*27/100:Height*42/100),fg,TextFormatFlags.HorizontalCenter|TextFormatFlags.VerticalCenter|TextFormatFlags.NoPadding);
        if(keys){
            using(var small=new Font(Font.FontFamily,Font.Size*.87f)){
                var hint=SystemInformation.HighContrast?fg:Color.FromArgb((fg.R*3+BackColor.R)/4,(fg.G*3+BackColor.G)/4,(fg.B*3+BackColor.B)/4);
                TextRenderer.DrawText(g,Shortcut,small,new Rectangle(0,Height*63/100,Width,Height*26/100),hint,TextFormatFlags.HorizontalCenter|TextFormatFlags.VerticalCenter|TextFormatFlags.NoPadding);
            }
        }
        if(Focused&&ShowFocusCues)ControlPaint.DrawFocusRectangle(g,new Rectangle(3,3,Width-6,Height-6),fg,BackColor);
    }
}
