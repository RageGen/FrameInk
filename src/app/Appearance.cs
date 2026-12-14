using System;
using System.Windows.Forms;
using System.Drawing;
using System.Runtime.InteropServices;

class AppMenuRenderer:ToolStripProfessionalRenderer {
    Color surface,ink,hover;
    public AppMenuRenderer(Color bg,Color text,Color highlight){
        surface=bg;ink=text;hover=highlight;RoundedEdges=false;
    }
    protected override void OnRenderToolStripBackground(ToolStripRenderEventArgs e){e.Graphics.Clear(surface);}
    protected override void OnRenderImageMargin(ToolStripRenderEventArgs e){}
    protected override void OnRenderMenuItemBackground(ToolStripItemRenderEventArgs e){
        using(var brush=new SolidBrush(e.Item.Selected?hover:surface))e.Graphics.FillRectangle(brush,new Rectangle(Point.Empty,e.Item.Size));
    }
    protected override void OnRenderItemText(ToolStripItemTextRenderEventArgs e){
        e.TextColor=ink;base.OnRenderItemText(e);
    }
    protected override void OnRenderItemCheck(ToolStripItemImageRenderEventArgs e){
        TextRenderer.DrawText(e.Graphics,"✓",e.Item.Font,e.ImageRectangle,ink,TextFormatFlags.HorizontalCenter|TextFormatFlags.VerticalCenter);
    }
}

class ThemeChoice:ComboBox {
    public ThemeChoice(){
        DrawMode=DrawMode.OwnerDrawFixed;
        SetStyle(ControlStyles.UserPaint|ControlStyles.OptimizedDoubleBuffer,true);
    }
    protected override void OnDrawItem(DrawItemEventArgs e){
        if(e.Index<0)return;
        bool selected=(e.State&DrawItemState.Selected)!=0;
        Color bg=selected?SystemColors.Highlight:BackColor;
        using(var brush=new SolidBrush(bg))e.Graphics.FillRectangle(brush,e.Bounds);
        TextRenderer.DrawText(e.Graphics,Items[e.Index].ToString(),Font,e.Bounds,selected?SystemColors.HighlightText:ForeColor,TextFormatFlags.Left|TextFormatFlags.VerticalCenter);
    }
    protected override void OnPaint(PaintEventArgs e){
        e.Graphics.Clear(BackColor);
        var r=ClientRectangle;r.Inflate(-6,0);
        TextRenderer.DrawText(e.Graphics,Text,Font,r,ForeColor,TextFormatFlags.Left|TextFormatFlags.VerticalCenter);
        int x=Width-15,y=Height/2;
        using(var p=new Pen(ForeColor,1.5f))e.Graphics.DrawLines(p,new[]{new Point(x-4,y-2),new Point(x,y+2),new Point(x+4,y-2)});
        if(Focused)ControlPaint.DrawFocusRectangle(e.Graphics,ClientRectangle,ForeColor,BackColor);
    }
    protected override void OnSelectedIndexChanged(EventArgs e){base.OnSelectedIndexChanged(e);Invalidate();}
}

class AmountField:NumericUpDown {
    public AmountField(){
        BorderStyle=BorderStyle.FixedSingle;
        foreach(Control child in Controls)if(!(child is TextBox)){
            child.Paint+=delegate(object s,PaintEventArgs e){
                e.Graphics.Clear(BackColor);
                int x=child.Width/2,y=child.Height/2;
                using(var p=new Pen(ForeColor,1.4f))
                    foreach(int sign in new[]{-1,1})
                        e.Graphics.DrawLines(p,new[]{new Point(x-3,y+sign*4),new Point(x,y+sign*7),new Point(x+3,y+sign*4)});
            };
        }
    }
}

partial class Studio {
    [DllImport("dwmapi.dll")]static extern int DwmSetWindowAttribute(IntPtr h,int attribute,ref int value,int size);
    Color InputColor(){
        return SystemInformation.HighContrast?SystemColors.Window:surface.GetBrightness()<.5f?Color.FromArgb(34,49,71):Color.FromArgb(235,241,251);
    }
    void MatchMenu(ContextMenuStrip strip){
        strip.BackColor=surface;strip.ForeColor=ink;
        if(SystemInformation.HighContrast)strip.RenderMode=ToolStripRenderMode.System;
        else strip.Renderer=new AppMenuRenderer(surface,ink,InputColor());
    }
    void StyleSettings(Form f,Button apply){
        int dark=surface.GetBrightness()<.5f?1:0;
        if(!SystemInformation.HighContrast)DwmSetWindowAttribute(f.Handle,20,ref dark,4);
        f.BackColor=surface;f.ForeColor=ink;
        foreach(Control c in f.Controls){
            if((string)c.Tag=="rule"){c.BackColor=InputColor();continue;}
            bool label=c is Label||c is CheckBox;
            c.BackColor=label?surface:InputColor();
            c.ForeColor=c is Label&&c.Font.Size>11&&!SystemInformation.HighContrast?accent:ink;
            var button=c as Button;
            if(button!=null){
                button.FlatAppearance.BorderSize=SystemInformation.HighContrast?1:0;
                button.UseVisualStyleBackColor=false;
            }
            var box=c as TextBox;
            if(box!=null)box.BorderStyle=BorderStyle.FixedSingle;
            c.Invalidate(true);
        }
        apply.BackColor=accent;apply.ForeColor=SystemInformation.HighContrast?SystemColors.HighlightText:surface;
        f.Invalidate(true);
    }
}
