using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;

// Single-file edition. Keep integer rounding and pass order identical to effects.rs.
static partial class Ink {
    static readonly List<Mark> history=new List<Mark>();
    public static Mark bounds(Mark m){
        if(m.x>m.u){int x=m.x;m.x=m.u;m.u=x;}
        if(m.y>m.v){int y=m.y;m.y=m.v;m.v=y;}
        return m;
    }
    public static Mark command(UIntPtr index){
        ulong i=index.ToUInt64();
        return i<(ulong)history.Count?history[(int)i]:new Mark();
    }
    public static int edit(int op,Mark m){
        switch(op){
            case 0:history.Clear();return 0;
            case 1:history.RemoveRange(count,history.Count-count);history.Add(m);return history.Count;
            case 2:return Math.Max(count-1,0);
            case 3:return Math.Min(count+1,history.Count);
            default:return count;
        }
    }
    static void seal(IntPtr data,IntPtr stride,int w,int h){
        for(int i=0;i<count;i++){
            if(history[i].kind!=5)continue;
            var r=System.Drawing.Rectangle.Intersect(history[i].Rect,new System.Drawing.Rectangle(0,0,w,h));
            if(r.Width<=0||r.Height<=0)continue;
            int[] row=new int[r.Width];
            for(int x=0;x<row.Length;x++)row[x]=unchecked((int)0xff000000);
            for(int y=r.Top;y<r.Bottom;y++)Marshal.Copy(row,0,data+y*(int)stride+4*r.Left,row.Length);
        }
    }
    struct Average {
        int r,g,b;
        public void Add(int p,int sign){
            r+=((p>>16)&255)*sign;g+=((p>>8)&255)*sign;b+=(p&255)*sign;
        }
        public int Pixel(int n){return unchecked((int)0xff000000)|((r/n)<<16)|((g/n)<<8)|(b/n);}
    }
    static void Smooth(int[] src,int[] dst,int w,int h,int radius){
        for(int y=0;y<h;y++){
            int left=0,right=0,offset=y*w;
            var avg=new Average();
            for(int x=0;x<w;x++){
                while(right<w&&right<=x+radius)avg.Add(src[offset+right++],1);
                if(x>radius)avg.Add(src[offset+left++],-1);
                dst[x*h+y]=avg.Pixel(right-left);
            }
        }
    }
    static void filter(IntPtr data,IntPtr stride,UIntPtr width,UIntPtr height,UIntPtr amount,int pixelate){
        int w=(int)width.ToUInt32(),h=(int)height.ToUInt32(),size=Math.Max(1,Math.Min(64,(int)amount.ToUInt32()));
        int[] pixels=new int[checked(w*h)];
        for(int y=0;y<h;y++)Marshal.Copy(data+y*(int)stride,pixels,y*w,w);
        if(pixelate==0){
            var temp=new int[pixels.Length];
            for(int pass=0;pass<2;pass++){
                Smooth(pixels,temp,w,h,size);Smooth(temp,pixels,h,w,size);
            }
        }else{
            for(int top=0;top<h;top+=size)for(int left=0;left<w;left+=size){
                int bottom=Math.Min(top+size,h),right=Math.Min(left+size,w);
                var avg=new Average();
                for(int y=top;y<bottom;y++)for(int x=left;x<right;x++)avg.Add(pixels[y*w+x],1);
                int color=avg.Pixel((right-left)*(bottom-top));
                for(int y=top;y<bottom;y++)for(int x=left;x<right;x++)pixels[y*w+x]=color;
            }
        }
        for(int y=0;y<h;y++)Marshal.Copy(pixels,y*w,data+y*(int)stride,w);
    }
}
