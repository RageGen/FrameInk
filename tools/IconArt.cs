using System;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Drawing.Imaging;
using System.IO;

class IconArt {
    static GraphicsPath Shape(int x,int y,int w,int h,int r){
        var path=new GraphicsPath();
        path.AddArc(x,y,2*r,2*r,180,90);
        path.AddArc(x+w-2*r,y,2*r,2*r,270,90);
        path.AddArc(x+w-2*r,y+h-2*r,2*r,2*r,0,90);
        path.AddArc(x,y+h-2*r,2*r,2*r,90,90);
        path.CloseFigure();return path;
    }
    static Bitmap Draw(int size,bool tray){
        var art=new Bitmap(size,size,PixelFormat.Format32bppArgb);
        using(var g=Graphics.FromImage(art)){
            g.SmoothingMode=SmoothingMode.AntiAlias;
            g.PixelOffsetMode=PixelOffsetMode.HighQuality;
            float scale=size/128f;
            g.ScaleTransform(scale,scale);
            if(tray){g.TranslateTransform(-8,-8);g.ScaleTransform(1.125f,1.125f);}
            using(var depth=Shape(8,20,112,96,22))
            using(var side=new LinearGradientBrush(new Point(8,0),new Point(120,0),Color.FromArgb(26,95,180),Color.FromArgb(28,113,216)))
                g.FillPath(side,depth);
            using(var face=Shape(8,16,112,96,22)){
                using(var sky=new SolidBrush(Color.FromArgb(53,132,228)))g.FillPath(sky,face);
                var state=g.Save();g.SetClip(face);
                using(var sun=new SolidBrush(Color.FromArgb(255,211,65)))g.FillEllipse(sun,66,38,23,23);
                using(var far=new SolidBrush(Color.FromArgb(98,160,234)))
                    g.FillPolygon(far,new[]{new Point(0,76),new Point(36,47),new Point(82,98),new Point(0,120)});
                using(var mountain=new SolidBrush(Color.FromArgb(26,95,180)))
                    g.FillPolygon(mountain,new[]{new Point(0,99),new Point(47,56),new Point(69,77),new Point(86,63),new Point(130,100),new Point(130,120),new Point(0,120)});
                using(var ridge=new SolidBrush(Color.FromArgb(134,94,195)))
                    g.FillPolygon(ridge,new[]{new Point(20,115),new Point(86,63),new Point(130,98),new Point(130,120)});
                g.Restore(state);
            }
            using(var border=new Pen(Color.White,tray?10:7)){
                border.LineJoin=LineJoin.Round;border.StartCap=border.EndCap=LineCap.Round;
                foreach(int x in new[]{-1,1})foreach(int y in new[]{-1,1}){
                    int a=64+x*37,b=64+y*29;
                    g.DrawLines(border,new[]{new Point(a-16*x,b),new Point(a,b),new Point(a,b-15*y)});
                }
            }
        }
        return art;
    }
    static void Main(){
        int[] sizes={16,20,24,32,40,48,64,96,128,256};
        using(var output=new BinaryWriter(File.Create("build/app.ico"))){
            output.Write((ushort)0);output.Write((ushort)1);output.Write((ushort)sizes.Length);
            int offset=6+16*sizes.Length;
            byte[][] frames=new byte[sizes.Length][];
            for(int i=0;i<sizes.Length;i++){
                int n=sizes[i];
                using(var img=Draw(n,n<=32))
                using(var stream=new MemoryStream()){
                    img.Save(stream,ImageFormat.Png);frames[i]=stream.ToArray();
                    if(n==128)File.WriteAllBytes("build/icon.png",frames[i]);
                    if(n==32)File.WriteAllBytes("build/tray.png",frames[i]);
                }
                output.Write((byte)n);output.Write((byte)n);output.Write((ushort)0);
                output.Write((ushort)1);output.Write((ushort)32);output.Write(frames[i].Length);output.Write(offset);
                offset+=frames[i].Length;
            }
            foreach(var frame in frames)output.Write(frame);
        }
    }
}
