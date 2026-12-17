using System;
using System.Drawing;
using System.Drawing.Imaging;
using System.Threading.Tasks;
using System.Windows.Forms;

static partial class Ink {
    // History is thread-local in Rust. Only the UI thread reads it.
    public static Mark[] Snapshot(out bool expensive){
        var commands=new Mark[count];
        long pixels=0;
        for(int i=0;i<commands.Length;i++){
            var mark=commands[i]=command((UIntPtr)(uint)i);
            if(mark.kind==11||mark.kind==12){
                var r=mark.Rect;
                pixels+=(long)r.Width*r.Height;
            }
        }
        expensive=pixels>=250000||commands.Length>80;
        return commands;
    }
    public static void PaintMarks(Bitmap result,Mark[] commands,string[] text,Func<bool> obsolete){
        foreach(var m in commands){
            if(obsolete!=null&&obsolete())return;
            if(m.kind==11||m.kind==12){
                Rectangle r=Rectangle.Intersect(m.Rect,new Rectangle(Point.Empty,result.Size));
                if(r.Width<=0||r.Height<=0)continue;
                var part=result.LockBits(r,ImageLockMode.ReadWrite,PixelFormat.Format32bppArgb);
                try {filter(part.Scan0,(IntPtr)part.Stride,(UIntPtr)(uint)r.Width,(UIntPtr)(uint)r.Height,(UIntPtr)(uint)m.label,m.kind==12?1:0);}
                finally {result.UnlockBits(part);}
            } else using(Graphics g=Graphics.FromImage(result))Draw(g,m,text);
        }
    }
    public static void ApplyMasks(Bitmap result){
        var data=result.LockBits(new Rectangle(Point.Empty,result.Size),ImageLockMode.ReadWrite,PixelFormat.Format32bppArgb);
        try {seal(data.Scan0,(IntPtr)data.Stride,result.Width,result.Height);}
        finally {result.UnlockBits(data);}
    }
    public static Bitmap Render(Bitmap frame,Rectangle area,Mark[] commands=null,Action<Bitmap> prepare=null){
        var result=frame.Clone(area,PixelFormat.Format32bppArgb);
        try{
            bool expensive;
            if(prepare!=null)prepare(result);
            PaintMarks(result,commands??Snapshot(out expensive),labels.ToArray(),null);
            ApplyMasks(result);
            return result;
        }catch{result.Dispose();throw;}
    }
}

partial class Studio {
    volatile int revision;
    int displayedSequence;
    Rectangle displayedArea;
    void RememberPreview(){
        displayedSequence=Ink.sequence;
        displayedArea=area;
    }
    bool rendering,pendingPreview,failedPreview;
    Action queuedExport;

    void CancelPreview(){
        revision++;
        pendingPreview=failedPreview=false;
        queuedExport=null;
        bar.Enabled=true;
    }
    void ShowPreview(Bitmap result){
        FillGaps(result);
        var previous=preview;
        preview=result;RememberPreview();
        if(previous!=null)previous.Dispose();
        pendingPreview=false;
        LayoutBar();Invalidate();
    }
    void RefreshCrop(){
        if(frame==null||area.Width<1||area.Height<1)return;
        revision++;
        failedPreview=false;
        picker.Hide();lastRegion=area;lastRegion.Offset(desktop.Location);
        lastSections.Clear();
        foreach(var item in sections){var r=item;r.Offset(desktop.Location);lastSections.Add(r);}
        bool expensive;
        // A new non-filter mark can be drawn directly over an unchanged crop.
        // Never reuse a stale preview, and always seal the redactions again.
        if(preview!=null&&!pendingPreview&&displayedArea==area&&
            displayedSequence+1==Ink.sequence&&Ink.lastAction==1){
            var mark=Ink.command((UIntPtr)(uint)(Ink.count-1));
            if(mark.kind!=11&&mark.kind!=12){
                using(var g=Graphics.FromImage(preview))Ink.Draw(g,mark);
                Ink.ApplyMasks(preview);FillGaps(preview);
                RememberPreview();LayoutBar();Invalidate();return;
            }
        }
        var commands=Ink.Snapshot(out expensive);
        if(preview!=null&&expensive){
            pendingPreview=true;
            LayoutBar();Invalidate();
            if(!rendering)RenderLatest();
        }else{
            ShowPreview(Ink.Render(frame,area,commands,FillGaps));
        }
    }
    // One worker at a time. Superseded requests share one pending slot.
    async void RenderLatest(){
        rendering=true;
        while(pendingPreview&&!IsDisposed){
            int version=revision;
            Bitmap work=null;
            try{
                bool expensive;
                var commands=Ink.Snapshot(out expensive);
                var text=Ink.labels.ToArray();
                work=frame.Clone(area,PixelFormat.Format32bppArgb);
                FillGaps(work);
                await Task.Run(()=>Ink.PaintMarks(work,commands,text,()=>revision!=version));
                if(version!=revision||IsDisposed)continue;
                Ink.ApplyMasks(work);
                var result=work;work=null;
                ShowPreview(result);
            }catch(Exception ex){
                if(version!=revision||IsDisposed)continue;
                pendingPreview=false;failedPreview=true;queuedExport=null;bar.Enabled=true;
                Invalidate();
                MessageBox.Show(this,ex.Message,Lang.T("Preview failed"));
            }finally{if(work!=null)work.Dispose();}
        }
        rendering=false;
        if(IsDisposed)return;
        var export=queuedExport;queuedExport=null;bar.Enabled=true;
        if(export!=null)export();
    }
    void PaintPending(Graphics g){
        if(!pendingPreview&&!failedPreview)return;
        using(var shade=new SolidBrush(surface))g.FillRectangle(shade,area);
        TextRenderer.DrawText(g,Lang.T(failedPreview?"Preview failed":"Processing…"),Font,area,ink,
            TextFormatFlags.HorizontalCenter|TextFormatFlags.VerticalCenter);
    }
}
