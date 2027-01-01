using UnityEngine;
using System;
using System.Runtime.InteropServices;
using System.Threading;
public sealed class DesktopPet:MonoBehaviour {
    public static readonly bool Sandbox=Array.IndexOf(Environment.GetCommandLineArgs(),"-petSandbox")>=0;
    public static readonly bool Check=Array.IndexOf(Environment.GetCommandLineArgs(),"-petCheck")>=0;
    public static Color Key=>Check||Application.isEditor ? new Color(.84f,.88f,.91f) : new Color32(1,255,1,255);
    [DllImport("user32.dll",CharSet=CharSet.Unicode,ExactSpelling=true)]
    static extern IntPtr FindWindowExW(IntPtr parent,IntPtr after,string windowClass,string title);
    [DllImport("user32.dll")]static extern uint GetWindowThreadProcessId(IntPtr window,out uint process);
    [DllImport("kernel32.dll")]static extern uint GetCurrentProcessId();
    static IntPtr PlayerWindow(){
        // MainWindowHandle can refer to the IME indicator on Windows.
        // Multiple Unity players may coexist, so also verify ownership.
        uint pid=GetCurrentProcessId();
        IntPtr h=IntPtr.Zero;
        while((h=FindWindowExW(IntPtr.Zero,h,"UnityWndClass",null))!=IntPtr.Zero){
            GetWindowThreadProcessId(h,out uint owner);
            if(owner==pid)return h;
        }
        return IntPtr.Zero;
    }
    [DllImport("user32.dll")]static extern int GetWindowLong(IntPtr h,int index);
    [DllImport("user32.dll")]static extern int SetWindowLong(IntPtr h,int index,int value);
    [DllImport("user32.dll")]static extern bool SetLayeredWindowAttributes(IntPtr h,uint color,byte alpha,uint flags);
    [DllImport("user32.dll")]static extern bool SetWindowPos(IntPtr h,IntPtr after,int x,int y,int w,int height,uint flags);
    [DllImport("user32.dll")]static extern int GetSystemMetrics(int i);
    [DllImport("user32.dll")]static extern bool GetCursorPos(out Point p);
    [DllImport("user32.dll")]static extern bool GetWindowRect(IntPtr h,out Box b);
    [DllImport("user32.dll")]static extern bool RegisterHotKey(IntPtr h,int id,uint mod,uint key);
    [DllImport("user32.dll")]static extern bool UnregisterHotKey(IntPtr h,int id);
    [DllImport("user32.dll")]static extern int GetMessageW(out Message m,IntPtr h,uint lo,uint hi);
    [DllImport("user32.dll")]static extern bool PostThreadMessageW(uint id,uint message,IntPtr w,IntPtr l);
    [DllImport("kernel32.dll")]static extern uint GetCurrentThreadId();
    [DllImport("user32.dll")]static extern IntPtr WindowFromPoint(Point pt);
    public bool UnderPointer=>hwnd!=IntPtr.Zero && GetCursorPos(out var pt) && WindowFromPoint(pt)==hwnd;
    struct Point{public int x,y;}
    struct Box{public int x,y,r,b;}
    struct Message{public IntPtr hwnd;public uint msg;public IntPtr wp,lp;public uint time;public Point pt;public uint extra;}
    IntPtr hwnd;
    public bool Top=true,Through;
    public volatile bool CanPass;
    volatile uint threadId;
    int cmd;
    public Vector2 Cursor{get{GetCursorPos(out var p);return new Vector2(p.x,p.y);}}
    public Vector2 Origin{get{GetWindowRect(hwnd,out var b);return new Vector2(b.x,b.y);}}
    [StructLayout(LayoutKind.Sequential)]struct MonitorInfo{public int size; public Box full,work;public int flags;}
    [DllImport("user32.dll")]static extern IntPtr MonitorFromPoint(Point p,uint flags);
    [DllImport("user32.dll")]static extern bool GetMonitorInfoW(IntPtr monitor,ref MonitorInfo info);
    static Box WorkArea(Vector2 center){
        var m=MonitorFromPoint(new Point{x=(int)center.x,y=(int)center.y},2);
        var info=new MonitorInfo{size=Marshal.SizeOf(typeof(MonitorInfo))};
        if(m!=IntPtr.Zero && GetMonitorInfoW(m,ref info))return info.work;
        return new Box{r=GetSystemMetrics(0),b=GetSystemMetrics(1)};
    }
    int w,h,extra;
    Vector2 center;
    public float Scale{get;private set;}=1;
    float requested=1;
    bool menu;
    public void Resize(float size,bool expanded){
        requested=size;menu=expanded;
        if(hwnd==IntPtr.Zero)return;
        Fit(center,false);
    }
    void Fit(Vector2 pivot,bool force){
        Box work=WorkArea(pivot);
        int maxW=work.r-work.x-8,maxH=work.b-work.y-8;
        Scale=Mathf.Clamp(requested,.35f,Mathf.Min(maxW/752f,(maxH-65)/700f));
        int height=Mathf.Min(maxH,Mathf.Max(menu?504:365,Mathf.RoundToInt(65+725*Scale)));
        int width=Mathf.Min(maxW,Mathf.Max(menu?792:440,Mathf.RoundToInt(802*Scale)+(menu?346:0)));
        int inset=menu?346:0;
        int x=Mathf.Clamp(Mathf.RoundToInt(pivot.x-(width-inset)*.5f),work.x+4,work.r-width-4);
        int y=Mathf.Clamp(Mathf.RoundToInt(pivot.y-height*.5f),work.y+4,work.b-height-4);
        if(force||width!=w||height!=h||inset!=extra){
            w=width;h=height;extra=inset;
            SetWindowPos(hwnd,IntPtr.Zero,x,y,w,h,0x54);
        }
        if(force){
            center=new Vector2(x+(w-extra)*.5f,y+h*.5f);
            if(!Sandbox){
                PlayerPrefs.SetInt("pet.cx",Mathf.RoundToInt(center.x));
                PlayerPrefs.SetInt("pet.cy",Mathf.RoundToInt(center.y));
            }
        }
    }
    public void Move(Vector2 pos){
        if(hwnd!=IntPtr.Zero)Fit(pos+new Vector2((w-extra)*.5f,h*.5f),true);
    }
    float nextCheck;
    public void Pin(){
        Top=!Top;if(hwnd==IntPtr.Zero)return;
        SetWindowPos(hwnd,new IntPtr(Top?-1:-2),0,0,0,0,0x13);if(!Sandbox)PlayerPrefs.SetInt("pet.top",Top?1:0);
    }
    public void Pass(){
        if(!CanPass||hwnd==IntPtr.Zero)return;
        int flags=GetWindowLong(hwnd,-20);
        SetWindowLong(hwnd,-20,Through?flags&~32:flags|32);
        Through=(GetWindowLong(hwnd,-20)&32)!=0;
    }
    void Hotkeys(){
        threadId=GetCurrentThreadId();
        var zero=IntPtr.Zero;
        CanPass=RegisterHotKey(zero,1,0x4003,80);
        RegisterHotKey(zero,2,0x4003,84);RegisterHotKey(zero,3,0x4003,81);
        while(GetMessageW(out var m,zero,0,0)>0)
            if(m.msg==0x312)Interlocked.Exchange(ref cmd,m.wp.ToInt32());
        for(int i=1;i<=3;i++)UnregisterHotKey(zero,i);
    }
    void OnDestroy(){if(threadId!=0)PostThreadMessageW(threadId,18,IntPtr.Zero,IntPtr.Zero);}
    System.Collections.IEnumerator Start(){
#if UNITY_STANDALONE_WIN && !UNITY_EDITOR
        if(Check)yield break;
        yield return new WaitForSecondsRealtime(.35f);
        for(int i=0;i<120&&hwnd==IntPtr.Zero;i++){
            hwnd=PlayerWindow();
            yield return null;
        }
        if(hwnd==IntPtr.Zero){Debug.LogError("Window handle unavailable");yield break;}
        SetWindowLong(hwnd,-16,(GetWindowLong(hwnd,-16)&~0x00CF0000)|unchecked((int)0x80000000));
        SetWindowLong(hwnd,-20,GetWindowLong(hwnd,-20)|0x80000);
        bool keyed=SetLayeredWindowAttributes(hwnd,0x0001FF01,255,1);
        Top=PlayerPrefs.GetInt("pet.top",1)!=0;
        int cx=PlayerPrefs.GetInt("pet.cx",PlayerPrefs.GetInt("pet.x",40)+421);
        int cy=PlayerPrefs.GetInt("pet.cy",PlayerPrefs.GetInt("pet.y",GetSystemMetrics(1)-850)+395);
        Fit(new Vector2(cx,cy),true);
        SetWindowPos(hwnd,new IntPtr(Top?-1:-2),0,0,0,0,0x73);
        new Thread(Hotkeys){IsBackground=true}.Start();
        Debug.Log("Desktop transparent="+keyed+" hwnd="+hwnd);
#else
        yield break;
#endif
    }
    void Update(){
        if(hwnd!=IntPtr.Zero&&Time.unscaledTime>nextCheck){
            nextCheck=Time.unscaledTime+1;
            GetWindowRect(hwnd,out var r);
            var work=WorkArea(center);
            Fit(center,r.x<work.x||r.y<work.y||r.r>work.r||r.b>work.b);
        }
        switch(Interlocked.Exchange(ref cmd,0)){
            case 1:Pass();break;
            case 2:Pin();break;
            case 3:Application.Quit();break;
        }
    }
}
