using UnityEngine;
using System;
using System.Collections.Generic;

public sealed partial class Gilberta {
    Font font;
    Vector2 scroll;
    GUIStyle textStyle,inputStyle,tile;
    Texture2D rounded;
    static readonly Color ink=new Color32(64,55,54,255), muted=new Color32(113,99,94,255),
 paper=new Color32(247,244,241,255), slate=new Color32(236,229,224,255), red=new Color32(135,75,65,255),
 border=new Color32(224,215,207,255), blush=new Color32(244,229,222,255),
 white=Color.white, green=new Color32(82,121,111,255),
 sun42=new Color32(234,208,196,255),dark42=new Color32(236,217,207,255),
 ice42=new Color32(221,189,174,255),coral42=new Color32(161,73,67,255);
 Texture2D art42;
 const float PanelExtra42=41;
 static readonly string[] entryNames42={"待机动作","其他动作","表情预设"};
 static readonly string[] links42={"对话记忆","语音试听","表演时间轴"};
 static readonly int[] linkTabs42={4,5,9};
 Vector2 replyScroll;
 float copiedUntil,confirmExit,openingUntil;
 bool longReply;
 static readonly string[] tabs={"动作","外观","对话","系统"};
 static readonly string[] phrases={"早上好","做到了","抓到啦","陪着你","别看","哼","好困","上吧","好厉害","明天见"};
    float PW=>Mathf.Min(380,Screen.width-26);
    Rect PanelRect=>new Rect(Screen.width-PW-13,Mathf.Max(6,(Screen.height-462-PanelExtra42)*.44f),PW,407+PanelExtra42);
    Rect BarRect{
        get{
            float width=Mathf.Min(panel?Screen.width-PW-40:Screen.width-32,456);
            float left=panel?Mathf.Max(8,(Screen.width-PW-width-20)/2):(Screen.width-width)/2;
            return new Rect(left,Screen.height-52,width,44);
        }
    }
    bool OnUI(Vector2 pt)=>(panel&&PanelRect.Contains(pt))||(chat&&BarRect.Contains(pt))||(Time.unscaledTime<until&&noticeRect.Contains(pt));
    Rect noticeRect;
    GUIStyle ScrollPart(Color color){
        var tex=new Texture2D(8,8,TextureFormat.RGBA32,false);
        for(int y=0;y<8;y++)for(int x=0;x<8;x++){
            float dx=Mathf.Abs(x-3.5f),dy=Mathf.Abs(y-3.5f);
            tex.SetPixel(x,y,dx*dx+dy*dy<=16?color:Color.clear);
        }
        tex.Apply();
        var style=new GUIStyle{fixedWidth=8,border=new RectOffset(3,3,3,3)};
        style.normal.background=tex;
        return style;
    }
    void SetupGUI(){
        font=Font.CreateDynamicFontFromOSFont(new[]{"Microsoft YaHei UI","Microsoft YaHei","SimHei","Arial"},16);
        GUI.skin.verticalScrollbar=ScrollPart(slate);
        GUI.skin.verticalScrollbarThumb=ScrollPart(new Color32(174,153,143,255));
        GUI.skin.verticalScrollbarUpButton=new GUIStyle();
        GUI.skin.verticalScrollbarDownButton=new GUIStyle();
        textStyle=new GUIStyle(GUI.skin.label){font=font,richText=false,clipping=TextClipping.Clip,padding=new RectOffset()};
        GUI.skin.settings.cursorColor=red;GUI.skin.settings.selectionColor=new Color32(232,206,194,255);
        inputStyle=new GUIStyle(GUI.skin.textField){font=font,fontSize=15,alignment=TextAnchor.MiddleLeft,richText=false,padding=new RectOffset(7,7,1,1)};
        foreach(var t in new[]{inputStyle.normal,inputStyle.hover,inputStyle.focused,inputStyle.active}){t.background=null;t.textColor=ink;}
        rounded=new Texture2D(18,18,TextureFormat.RGBA32,false){filterMode=FilterMode.Point};
        for(int y=0;y<18;y++)for(int x=0;x<18;x++){
            float u=Mathf.Max(0,Mathf.Abs(x-8.5f)-.5f),v=Mathf.Max(0,Mathf.Abs(y-8.5f)-.5f);
            rounded.SetPixel(x,y,new Color(1,1,1,Mathf.Clamp01(9f-Mathf.Sqrt(u*u+v*v))));
        }
        rounded.Apply();
        tile=new GUIStyle{border=new RectOffset(8,8,8,8)};tile.normal.background=rounded;
        Texture2D portrait=null;
        try{
            string root=System.IO.Path.GetFullPath(System.IO.Path.Combine(Application.dataPath,"../../../pet-demo/chat_avatar43.png"));
            if(System.IO.File.Exists(root)){
                portrait=new Texture2D(2,2,TextureFormat.RGBA32,true);
                if(ImageConversion.LoadImage(portrait,System.IO.File.ReadAllBytes(root),true)){
                    portrait.filterMode=FilterMode.Bilinear;art42=portrait;
                }
            }
        }catch(Exception ex) when(ex is System.IO.IOException||ex is UnauthorizedAccessException||ex is UnityException||ex is ArgumentException){
            Debug.LogWarning("Optional portrait unavailable: "+ex.GetType().Name);
        }finally{if(portrait&&!art42)Destroy(portrait);}
    }
    void Fill(Rect r,Color c){
        if(Event.current.type!=EventType.Repaint)return;
        GUI.color=c;tile.Draw(r,GUIContent.none,false,false,false,false);GUI.color=white;
    }
    static Rect Inset(Rect r,float pad)=>new Rect(r.x+pad,r.y+pad,r.width-2*pad,r.height-2*pad);
    void Card(Rect r,Color edge){
        Rect shade=r;shade.y+=3;
        Fill(shade,new Color32(77,57,49,27));
        Fill(r,edge);Fill(Inset(r,1),paper);
    }
    void Line(Rect r,Color c){
        if(Event.current.type!=EventType.Repaint)return;
        GUI.color=c;GUI.DrawTexture(r,Texture2D.whiteTexture);GUI.color=white;
    }
    // Draw a small family of matching line icons in panel-local coordinates.
    void Stroke42(float x,float y,float ex,float ey,Color c,float weight=1.7f){
        if(Event.current.type!=EventType.Repaint)return;
        var prev=GUI.matrix;var dir=new Vector2(ex-x,ey-y);
        GUIUtility.RotateAroundPivot(Mathf.Atan2(dir.y,dir.x)*Mathf.Rad2Deg,new Vector2(x,y));
        Line(new Rect(x,y-weight/2,dir.magnitude+.45f,weight),c);
        GUI.matrix=prev;
    }
    void Glyph42(int i,float x,float y,Color c){
        if(Event.current.type!=EventType.Repaint)return;
        if(i==0){
            Stroke42(x+2,y+1,x+15,y+8,c);Stroke42(x+15,y+8,x+2,y+15,c);Line(new Rect(x+1,y+1,2,15),c);
        }else if(i==1){
            Stroke42(x+2,y+6,x+8,y+1,c);Stroke42(x+8,y+1,x+14,y+6,c);
            Stroke42(x+1,y+6,x+8,y+15,c);Stroke42(x+8,y+15,x+15,y+6,c);Line(new Rect(x+1,y+5,14,2),c);
        }else if(i==2){
            Line(new Rect(x,y+1,16,2),c);Line(new Rect(x,y+2,2,10),c);
            Line(new Rect(x+14,y+2,2,10),c);Line(new Rect(x+6,y+11,10,2),c);
            Stroke42(x+1,y+12,x+1,y+15,c);Stroke42(x+1,y+15,x+6,y+12,c);
            Line(new Rect(x+5,y+6,6,2),c);
        }else if(i==3){
            for(int n=0;n<3;n++){
                Line(new Rect(x,y+2+n*5,16,1),c);
                Line(new Rect(x+(n==1?10:3),y+n*5,3,5),c);
            }
        }else if(i==4){
            Line(new Rect(x+1,y+1,14,2),c);Line(new Rect(x+1,y+1,2,14),c);
            Line(new Rect(x+13,y+1,2,14),c);Line(new Rect(x+1,y+13,14,2),c);
            Line(new Rect(x+5,y+5,6,1),c);Line(new Rect(x+5,y+9,4,1),c);
        }else if(i==5){
            for(int n=0;n<5;n++){int h=n==0||n==4?4:n==1?12:n==2?16:9;Line(new Rect(x+1+n*3,y+8-h/2,2,h),c);}
        }else if(i==6){
            Line(new Rect(x,y+1,10,3),c);Line(new Rect(x+5,y+7,11,3),c);
            Line(new Rect(x+1,y+13,7,2),c);
        }else{
            Stroke42(x+2,y+8,x+8,y+2,c);Stroke42(x+8,y+2,x+14,y+8,c);
            Stroke42(x+2,y+8,x+8,y+14,c);Stroke42(x+8,y+14,x+14,y+8,c);
        }
    }
    void Header42(){
        GUI.BeginGroup(new Rect(1,1,PW-2,94));
        Line(new Rect(0,0,PW-2,94),white);
        // Place the same portrait as the chat window beside the display name.
        float titleX=17;
        if(art42!=null){
            GUI.DrawTexture(new Rect(16,14,66,66),art42,ScaleMode.ScaleToFit,true,1f,white,0f,33f);
            titleX=96;
        }
        Label(new Rect(titleX,16,185,32),"洁尔佩塔",21,ink,true);
        bool ready=voice.Online;
        var led=ready?green:muted;
        string status=ready?(voice.Observing?"读取中":voice.Busy?"正在回复":voice.Brain!=""?"千问 "+voice.Brain:"已连接"):voice.Starting?"正在连接":"离线陪伴";
        GUI.DrawTexture(new Rect(titleX+1,58,8,8),Texture2D.whiteTexture,ScaleMode.StretchToFill,true,0,led,0,4);
        Label(new Rect(titleX+15,48,185,28),status,13,led,false);
        Rect close=new Rect(PW-43,10,30,30);
        if(close.Contains(Event.current.mousePosition))Fill(PressRect(close),blush);
        Label(close,"×",19,muted,false,TextAnchor.MiddleCenter);
        if(GUI.Button(close,GUIContent.none,GUIStyle.none))panel=false;
        GUI.EndGroup();
        Line(new Rect(1,95,PW-2,40),white);
        Line(new Rect(1,134,PW-2,1),border);
        for(int i=0;i<4;i++){
            float dx=(PW-2)/4;
            var tr=new Rect(1+dx*i,95,dx,40);
            bool active=(tab==6||tab==7||tab==8?0:tab>=4?2:tab)==i;
            bool hot=tr.Contains(Event.current.mousePosition);
            if(hot)Fill(Inset(tr,3),paper);
            if(active)Line(new Rect(tr.center.x-22,tr.yMax-3,44,2),red);
            Color col=active||hot?red:muted;
            Glyph42(i,tr.center.x-28,tr.y+12,col);
            Label(new Rect(tr.center.x-4,tr.y,38,40),tabs[i],14,col,active);
            if(GUI.Button(tr,GUIContent.none,GUIStyle.none)){confirmExit=0;Tab(i);}
        }
    }
    bool Feature42(Rect r,string title,string hint,int icon){
        bool hot=r.Contains(Event.current.mousePosition);
        var a=PressRect(r);
        Fill(a,hot?dark42:blush);
        float yy=a.center.y;
        Glyph42(icon,a.x+14,yy-8,red);
        Label(new Rect(a.x+42,a.y+4,a.width-91,26),title,16,ink,true);
        Label(new Rect(a.x+42,a.y+27,a.width-89,22),hint,12,muted);
        var chip=new Rect(a.xMax-41,yy-14,28,28);
        Fill(chip,hot?white:paper);
        Line(new Rect(chip.x+7,chip.y+13,14,2),ink);
        Stroke42(chip.x+15,chip.y+8,chip.x+21,chip.y+14,ink);
        Stroke42(chip.x+21,chip.y+14,chip.x+15,chip.y+20,ink);
        return GUI.Button(r,GUIContent.none,GUIStyle.none);
    }
    void Dialogue42(){
        if(Feature42(new Rect(16,108,PW-32,54),Time.unscaledTime<openingUntil?"正在打开…":"打开聊天",
            voice.Observing?"正在读取指定范围":"发送消息、图片或查看聊天记录",2))OpenConversation();
        Fill(new Rect(16,172,PW-32,57),white);
        Label(new Rect(29,173,110,30),"本地模型",14,ink,true);
        Label(new Rect(29,197,144,25),voice.Switching!=""?"切换中…":voice.Online?"已连接":voice.Starting?"连接中…":"尚未连接",12,muted);
        if(voice.Online&&(voice.Brain=="4B"||voice.Brain=="9B")){
            float dx=(PW-166)/2;
            for(int i=0;i<2;i++){
                string model=i==0?"4B":"9B";
                if(Button(new Rect(PW-22-(2-i)*dx,183,dx-6,35),"千问 "+model,voice.Brain==model,false,13)&&voice.Brain!=model){
                    if(voice.Busy||voice.Switching!="")Notice("请等这一轮结束再切换");else voice.SwitchBrain();
                }
            }
        }else if(Button(new Rect(PW-158,183,130,35),voice.Online?"本地服务已连接":voice.Starting?"正在连接…":"连接本地服务",false,false,13)&&!voice.Online)voice.Connect();
        if(Toggle(0,"主动关心",voice.Proactive,238)){if(voice.Online)voice.Care();else Notice("请先连接本地服务");}
        if(Toggle(1,"动作导演",voice.Direct,238))ToggleDirector();
        Section(281,"对话工具");
        float step=(PW-26)/3;
        for(int i=0;i<3;i++){
            var r=new Rect(16+i*step,312,step-6,54);
            bool hot=r.Contains(Event.current.mousePosition);
            Fill(PressRect(r),hot?blush:white);
            Glyph42(4+i,r.center.x-8,r.y+8,red);
            Label(new Rect(r.x,r.y+23,r.width,28),links42[i],13,ink,true,TextAnchor.MiddleCenter);
            if(GUI.Button(r,GUIContent.none,GUIStyle.none))Tab(linkTabs42[i]);
        }
        if(voice.Online||voice.Starting||voice.Status!="语音未连接")Label(new Rect(18,372,PW-36,24),voice.Status,12,muted,false,TextAnchor.MiddleCenter);
    }
    void Label(Rect r,string str,int size,Color c,bool bold=false,TextAnchor anchor=TextAnchor.MiddleLeft,bool wrap=false){
        textStyle.alignment=anchor;textStyle.normal.textColor=c;textStyle.fontSize=size;
        textStyle.fontStyle=bold?FontStyle.Bold:FontStyle.Normal;textStyle.wordWrap=wrap;
        GUI.Label(r,str??"",textStyle);
    }
    Rect PressRect(Rect r){
  if(!r.Contains(Event.current.mousePosition)||!Input.GetMouseButton(0))return r;
  r.y+=1;r.height-=1;r.x+=1;r.width-=2;return r;
 }
 bool Button(Rect r,string str,bool active=false,bool dark=false,int size=14){
  bool hover=r.Contains(Event.current.mousePosition);
  bool down=hover&&Input.GetMouseButton(0);
  Color bg=active?red:dark?muted:white;
  var face=PressRect(r);
  if(hover)bg=active||dark?Color.Lerp(bg,down?Color.black:white,down?.2f:.10f):down?new Color32(227,196,180,255):blush;
  if(!active&&!dark){Fill(face,hover?new Color32(190,146,128,255):border);Fill(Inset(face,1),bg);}
  else Fill(face,bg);
  Label(face,str,size,active||dark?white:hover?red:ink,active,TextAnchor.MiddleCenter);
  return GUI.Button(r,GUIContent.none,GUIStyle.none);
 }
 void Section(int y,string title,string note=""){
  Line(new Rect(17,y+6,3,12),red);
  Label(new Rect(26,y,119,24),title,13,ink,true);
  Label(new Rect(134,y,PW-152,24),note,12,muted,false,TextAnchor.MiddleRight);
 }
 void OpenConversation(){
  if(Time.unscaledTime<openingUntil)return;
  typing=focusField=false;
  voice.OpenChatPanel();openingUntil=Time.unscaledTime+.85f;
 }
 int variantPage;
    static readonly string[] extraNames={"害羞","鞠躬","雀跃"};
    static readonly string[] extraCommands={"shy","bow","bounce"};
    static readonly int[] allKeys=BuildIdleKeys();
    static readonly int[] selectedKeys=Array.FindAll(allKeys,LeisureLibrary.IsIdle);
    static readonly int[] otherKeys=Array.FindAll(allKeys,k=>!LeisureLibrary.IsIdle(k));
    static int[] BuildIdleKeys(){
        var keys=new SortedSet<int>(LeisureLibrary.MenuIds);
        for(int i=1;i<=13;i++)keys.Add(i);
        var result=new int[keys.Count];keys.CopyTo(result);return result;
    }
    static string IdleCaption(int key){
        if(key<=10)return PetIdle.Titles[key-1];
        if(key<=13)return extraNames[key-11];
        int w=Array.IndexOf(LeisureLibrary.WandIds,key);
        if(w>=0)return LeisureLibrary.WandNames[w];
        switch(key){
            case 24:return "叉腰讲解";
            case 25:return "叉腰讲解Ⅱ";
            case 28:return "背手";
            case 29:return "平腰讲解";
            case 31:return "平腰讲解Ⅱ";
            case 35:return "摆手拒绝";
            case 37:return "伸懒腰";
            case 38:return "抬手讲解";
            case 39:return "脚步不稳";
            case 40:return "高举挥手";
            case 41:return "向前挥手";
            case 49:return "双手叉腰";
            case 59:return "双手相扣";
            case 62:return "双手掩面";
            case 65:return "晕眩";
            case 68:return "握拳鼓劲";
            case 72:return "伸手接物";
            case 82:return "自我介绍";
            case 88:return "左顾";
            case 91:return "右盼";
            case 94:return "看掌心";
            case 99:return "拍照摆姿";
            case 102:return "指向";
            case 105:return "祈愿";
            case 108:return "前倾休息";
            case 114:return "轻挠鼻尖";
            case 117:return "活动手腕";
            case 124:return "托脸";
            case 136:return "指尖相对";
            case 139:return "轻移重心";
            case 142:return "背手前倾";
            case 144:return "摊手示意";
            case 147:return "耳语";
            case 148:return "点头";
            case 149:return "摇头";
            case 150:return "双手说明";
            case 152:return "左手展开";
            case 154:return "右手展开";
            case 175:return "挠耳朵";
            case 178:return "思考";
            case 286:return "接听";
            case 287:return "俯身轻抚";
            case 289:return "伸手轻触";
            case 602:return "羞怯迈步";
            case 605:return "伸手比划";
            case 609:return "特殊互动";
            case 625:return "放松Ⅱ";
            case 626:return "施法";
            case 627:return "展开讲述";
            case 208:return "指向鼓励";
        case 222:return "比耶";
        case 223:return "疑惑";
        case 608:return "背手微笑";
        case 616:return "微笑";
        default:return "待机变体";
        }
    }
    void VariantMenu(){
        bool other=tab==8;
        var idleKeys=other?otherKeys:selectedKeys;
        const int perPage=12;
        int pages=(idleKeys.Length+perPage-1)/perPage;
        variantPage=Mathf.Clamp(variantPage,0,pages-1);
        int start=variantPage*perPage;
        Label(new Rect(17,100,PW-34,27),(other?"其他动作  ·  ":"待机动作  ·  ")+idleKeys.Length+" 项",15,ink,true);
        Label(new Rect(PW-106,100,88,27),(variantPage+1)+" / "+pages,14,muted,true,TextAnchor.MiddleRight);
        for(int j=0;j<perPage&&start+j<idleKeys.Length;j++){
            int key=idleKeys[start+j];
            var idle=expression.Leisure;
            bool selected=mode==0&&(key<=10?idle.Current==key-1:key<=13?expression.ActiveGesture==extraCommands[key-11]:idle.library.Playing&&idle.library.Key==key);
            float width=(PW-26)/3;
            var rect=new Rect(16+j%3*width,130+j/3*46,width-6,41);
            bool hot=rect.Contains(Event.current.mousePosition);
            Rect tileRect=PressRect(rect);
            Fill(tileRect,selected?sun42:hot?blush:white);
            Label(new Rect(tileRect.x+3,tileRect.y+1,tileRect.width-6,16),key.ToString("D3"),11,selected?ink:red,true,TextAnchor.MiddleCenter);
            Label(new Rect(tileRect.x+1,tileRect.y+16,tileRect.width-2,22),IdleCaption(key),13,ink,selected,TextAnchor.MiddleCenter);
            if(!GUI.Button(rect,GUIContent.none,GUIStyle.none))continue;
            if(key<=10)PlayIdle(key-1);
            else if(key<=13){
                if(mode!=0||ended)SelectMotion(0);
                paused=false;expression.Trigger(extraCommands[key-11]);
            }else PlayIdle(PetIdle.Titles.Length+Array.IndexOf(LeisureLibrary.MenuIds,key));
        }
        if(Cell(0,"上一页",false,3,317,41))variantPage=(variantPage+pages-1)%pages;
        if(Cell(1,"回到首页",false,3,317,41))variantPage=0;
        if(Cell(2,"下一页",false,3,317,41))variantPage=(variantPage+1)%pages;
        if(other){if(Cell(0,"待机动作",false,2,359)){variantPage=0;Tab(6);}}
        else if(Toggle(0,"自动待机",expression.Idle,359))Flip(ref expression.Idle,"idle");
        if(Cell(1,"返回动作",false,2,359))Tab(0);
    }
    bool Cell(int i,string s,bool on=false,int n=2,int start=109,int gap=43){
        float width=(PW-26)/n;
        return Button(new Rect(16+i%n*width,start+i/n*gap,width-6,gap-7),s,on);
    }
    // Only interpolate the presentation. The setting itself changes immediately.
    readonly Dictionary<string,float> switchPositions=new Dictionary<string,float>();
    void SwitchMark(Rect r,bool value,string id){
        if(Event.current.type!=EventType.Repaint)return;
        float target=value?1f:0f;
        if(!switchPositions.TryGetValue(id,out float position))position=target;
        position=Mathf.MoveTowards(position,target,Time.unscaledDeltaTime/.145f);
        switchPositions[id]=position;
        float t=Mathf.SmoothStep(0,1,position);
        var track=new Rect(r.xMax-48,r.center.y-9,36,18);
        var knob=new Rect(track.x+2+18*t,track.y+2,14,14);
        GUI.DrawTexture(track,Texture2D.whiteTexture,ScaleMode.StretchToFill,true,0,Color.Lerp(new Color32(171,160,154,255),green,t),0,9);
        GUI.DrawTexture(knob,Texture2D.whiteTexture,ScaleMode.StretchToFill,true,0,white,0,7);
    }
    bool Toggle(int i,string s,bool v,int start=109){
        float dx=(PW-26)*.5f;
        var r=new Rect(16+i%2*dx,start+i/2*43,dx-6,36);
        Fill(PressRect(r),r.Contains(Event.current.mousePosition)?(Input.GetMouseButton(0)?border:blush):white);
        Label(new Rect(r.x+12,r.y,r.width-57,36),s,14,ink);
        SwitchMark(r,v,s);
        return GUI.Button(r,GUIContent.none,GUIStyle.none);
    }
    bool Setting(int row,string title,bool enabled,string key=""){
        var r=new Rect(16,104+row*43,PW-32,42);
        if(r.Contains(Event.current.mousePosition))Fill(PressRect(r),Input.GetMouseButton(0)?blush:slate);
        Label(new Rect(28,r.y,105,42),title,15,ink);
        Label(new Rect(125,r.y,PW-202,42),key,13,muted,false,TextAnchor.MiddleRight);
        SwitchMark(r,enabled,title);
        if(row<3)Line(new Rect(26,r.yMax,PW-52,1),slate);
        return GUI.Button(r,GUIContent.none,GUIStyle.none);
    }
    void DrawPanel(){
        var p=PanelRect;Card(p,border);
        GUI.BeginGroup(p);
        Header42();
        GUI.BeginGroup(new Rect(0,PanelExtra42,PW,407));
        switch(tab){
            case 0:
                if(Feature42(new Rect(16,108,PW-32,54),"待机动作",selectedKeys.Length+" 个动作　·　"+(expression.Idle?"自动待机已开":"手动点播"),0)){
                    variantPage=0;Tab(6);
                }
                float half=(PW-26)/2;
                for(int n=1;n<3;n++){
                    var link=new Rect(16+(n-1)*half,170,half-6,34);
                    bool hot=link.Contains(Event.current.mousePosition);
                    Fill(PressRect(link),hot?blush:white);
                    Glyph42(n==1?6:7,link.x+12,link.y+9,red);
                    Label(new Rect(link.x+37,link.y,link.width-64,34),entryNames42[n],14,ink,true);
                    Label(new Rect(link.xMax-22,link.y,18,34),"›",18,muted,true);
                    if(GUI.Button(link,GUIContent.none,GUIStyle.none)){variantPage=0;Tab(n==1?8:7);}
                }
                Section(211,"播放",moves[mode]);
                if(Cell(0,moves[0],mode==0,2,239,37))SelectMotion(0);
                if(Cell(1,moves[SpecialDash],mode==SpecialDash,2,239,37))SelectMotion(SpecialDash);
                for(int i=1;i<=3;i++)if(Cell(i-1,moves[i],mode==i,3,276,37))SelectMotion(i);
                var d=dances[mode];float duration=d==null?0:IsTake?TakeDuration:d.count/d.rate;float fraction=duration>0?Mathf.Clamp01(clock/duration):0;
                var bar=new Rect(17,320,PW-34,3);
                Line(bar,border);bar.width*=fraction;if(bar.width>0)Line(bar,red);
                Label(new Rect(17,325,PW-36,21),duration>0?clock.ToString("0.0")+" / "+duration.ToString("0.0")+" 秒":paused?"已暂停":"播放中",12,muted);
                Label(new Rect(PW-188,325,170,21),"播放速度",11,muted,false,TextAnchor.MiddleRight);
                float slot=(PW-190)/2;
                if(Button(new Rect(16,352,slot-6,36),ended?"重播":paused?"继续":"暂停",false,true))Pause();
                if(Button(new Rect(16+slot,352,slot-6,36),loop?"循环":"单次",loop))Flip(ref loop,"loop");
                if(Button(new Rect(PW-174,352,39,36),"－"))Rate(speed-.25f);
                if(Button(new Rect(PW-131,352,72,36),speed.ToString("0.##")+" ×"))Rate(1);
                if(Button(new Rect(PW-55,352,39,36),"＋"))Rate(speed+.25f);
                break;
            case 8:case 6:VariantMenu();break;
            case 7:FaceMenu();break;
            case 1:
   Section(102,"服装","选择一套造型");
   if(Cell(0,"原装",!cardigan,2,128)&&cardigan)Wear(false,true);
   if(Cell(1,"约会开衫",cardigan,2,128)&&!cardigan)Wear(true,true);
   Section(174,"人物大小","点击比例复原");
   if(Cell(0,"－  缩小",false,3,201))Zoom(-1);
   if(Cell(1,Mathf.RoundToInt((testing?scale:window.Scale)*100)+"%",false,3,201))ResetView();
   if(Cell(2,"＋  放大",false,3,201))Zoom(1);
   Section(243,"动态与显示");
   if(Toggle(0,"布料物理",physicsOn,270))Cloth();
   if(Toggle(1,"脚下投影",shadow,270))Flip(ref shadow,"shadow");
   if(Toggle(2,"视线跟随",expression.Gaze,270))Flip(ref expression.Gaze,"gaze");
   if(Toggle(3,"眼神微动",expression.EyeRoam,270))Flip(ref expression.EyeRoam,"eye");
   if(Toggle(4,"自然摆头",expression.Sway,270))Flip(ref expression.Sway,"sway");
   if(Toggle(5,"自动旋转",autoRotate,270))autoRotate=!autoRotate;
   break;
  case 2:Dialogue42();break;
  case 9:DrawSpeechTrace();break;
            case 3:
                Fill(new Rect(16,103,PW-32,173),white);
                if(Setting(0,"始终置顶",window.Top,"Ctrl + Alt + T"))window.Pin();
                if(Setting(1,"点击穿透",window.Through,"Ctrl + Alt + P")){
                    if(window.CanPass)window.Pass();else Notice("恢复热键已被占用，请关闭其他桌宠实例");
                }
                if(Setting(2,"快捷输入栏",chat))Chat();
                if(Setting(3,"自动待机",expression.Idle))Flip(ref expression.Idle,"idle");
                Section(283,"窗口与视角");
   if(Cell(0,"重置视角",false,2,310))ResetView();
   if(Cell(1,"窗口归位",false,2,310))window.Move(new Vector2(30,30));
   bool sure=Time.unscaledTime<confirmExit;
   var quit=new Rect(16,357,PW-32,35);
   if(sure){
    if(Cell(0,"取消",false,2,357))confirmExit=0;
    if(Cell(1,"确认退出",true,2,357))Application.Quit();
   }else{
    if(quit.Contains(Event.current.mousePosition))Fill(PressRect(quit),blush);
    Label(new Rect(24,357,112,35),"退出桌宠",14,coral42,true);
    Label(new Rect(PW-150,357,125,35),"Ctrl + Alt + Q",13,muted,false,TextAnchor.MiddleRight);
    if(GUI.Button(quit,GUIContent.none,GUIStyle.none))confirmExit=Time.unscaledTime+4;
   }
   break;
  case 4:
                if(Button(new Rect(15,104,(PW-42)*.34f,31),"返回对话"))Tab(2);
                if(Button(new Rect(21+(PW-42)*.34f,104,(PW-42)*.39f,31),"打开聊天"))OpenConversation();
                if(Button(new Rect(27+(PW-42)*.73f,104,(PW-42)*.27f,31),"刷新"))voice.ReadMemory();
                textStyle.fontSize=14;textStyle.wordWrap=true;textStyle.fontStyle=FontStyle.Normal;
                float h=Mathf.Max(210,textStyle.CalcHeight(new GUIContent(voice.Memory),PW-60)+8);
                scroll=GUI.BeginScrollView(new Rect(17,149,PW-34,212),scroll,new Rect(0,0,PW-57,h));
                Label(new Rect(0,0,PW-60,h),voice.Memory,14,ink,false,TextAnchor.UpperLeft,true);GUI.EndScrollView();
                Help("按 Y 打开或收起记忆");break;
            case 5:
                for(int i=0;i<10;i++)if(Cell(i,phrases[i],sound.isPlaying&&line==i))PlayLine(i);
                if(Cell(10,"停止播放")){sound.Stop();until=0;}
                if(Cell(11,"返回对话"))Tab(2);
                Label(new Rect(17,367,95,26),"音量  "+Mathf.RoundToInt(sound.volume*100)+"%",13,muted);
                float vol=GUI.HorizontalSlider(new Rect(115,376,PW-132,17),sound.volume,0,1);
                if(!Mathf.Approximately(vol,sound.volume)){sound.volume=vol;Save("volume",Mathf.RoundToInt(100*vol));}break;
        }
        GUI.EndGroup();GUI.EndGroup();
    }
    void Help(string s){Label(new Rect(16,365,PW-32,28),s,13,muted);}
    void OnGUI(){
        if(startupFailure!=null){
            if(tile==null)SetupGUI();
            float width=Mathf.Min(390,Screen.width-24);
            Rect warning=new Rect((Screen.width-width)*.5f,(Screen.height-192)*.5f,width,192);
            Card(warning,border);
            Label(new Rect(warning.x+18,warning.y+12,width-36,28),"桌宠未能启动",17,red,true);
            Label(new Rect(warning.x+18,warning.y+46,width-36,90),startupFailure,14,ink,false,TextAnchor.UpperLeft,true);
            if(Button(new Rect(warning.x+18,warning.y+141,width-36,36),"退出"))Application.Quit(1);
            return;
        }
        if(expression==null||sizingTest||(testing&&!panelTest))return;
        if(tile==null)SetupGUI();
        if(window.Through){
            var pass=new Rect(Screen.width/2-120,Screen.height-44,240,35);
            Fill(pass,ink);Label(pass,"穿透中    Ctrl + Alt + P 恢复",14,white,false,TextAnchor.MiddleCenter);return;
        }
        if(panel)DrawPanel();
        var r=BarRect;
        if(Time.unscaledTime<until&&!string.IsNullOrEmpty(bubble))DrawReply(r);
        if(!chat)return;
        var e=Event.current;
        bool listening=voice.Listening, waiting=voice.Transcribing;
        if(typing&&e.type==EventType.KeyDown&&(e.keyCode==KeyCode.Return||e.keyCode==KeyCode.KeypadEnter)&&Input.compositionString==""){Submit();e.Use();}
        Card(r,typing?red:voice.Observing?green:border);
        var menu=new Rect(r.x+5,r.y+5,34,34);
        if(panel||menu.Contains(e.mousePosition))Fill(PressRect(menu),blush);
        for(int i=0;i<4;i++)Line(new Rect(menu.x+9+i%2*9,menu.y+9+i/2*9,6,6),panel?red:ink);
        if(GUI.Button(menu,GUIContent.none,GUIStyle.none)){panel=!panel;typing=focusField=false;}
        var inner=new Rect(r.x+43,r.y+5,r.width-169,34);
        Fill(inner,typing?white:inner.Contains(e.mousePosition)?blush:new Color32(244,240,236,255));
        if(Button(new Rect(r.xMax-121,r.y+5,52,34),listening?"结束":waiting?"识别":"听写",listening)){
            if(!waiting){sound.Stop();voice.Dictate();typing=focusField=false;}
        }
        if(e.type==EventType.MouseDown)typing=inner.Contains(e.mousePosition)&&!listening&&!waiting;
        if(typing&&draft.Length>=200) {
            var counter=new Rect(inner.xMax-62,inner.y,62,34);
            Label(counter,draft.Length+"/240",12,red,false,TextAnchor.MiddleCenter);
            inner.width-=62;
        }
        if(listening||waiting){
            Label(Inset(inner,5),listening?"正在听写，Esc 取消":"正在识别语音…",14,red);
        }else{
            GUI.SetNextControlName("petChat");
            draft=GUI.TextField(inner,draft,240,inputStyle);
            if(focusField){GUI.FocusControl("petChat");typing=true;focusField=false;}
            if(typing)Input.compositionCursorPos=new Vector2(inner.x,inner.yMax);
            if(!typing&&GUI.GetNameOfFocusedControl()=="petChat")GUI.FocusControl(null);
            if(draft.Length==0&&!typing)Label(Inset(inner,6),voice.Busy?"正在回复…":voice.Starting?"语音启动中…":voice.Observing?"正在读取指定范围…":voice.Online?"和洁尔佩塔聊聊…":"发消息连接本地对话",14,muted);
        }
        var send=new Rect(r.xMax-64,r.y+5,59,34);
        if(!listening&&!waiting&&string.IsNullOrWhiteSpace(draft)){
            Fill(PressRect(send),send.Contains(e.mousePosition)?ice42:sun42);
            Label(send,Time.unscaledTime<openingUntil?"打开中":voice.Observing?"读取中":"聊天",14,ink,true,TextAnchor.MiddleCenter);
            if(GUI.Button(send,GUIContent.none,GUIStyle.none))OpenConversation();
        }else if(listening||waiting){
            Fill(send,blush);Label(send,"发送",14,red,true,TextAnchor.MiddleCenter);
        }else if(Button(send,"发送",true))Submit();
    }
    // Balance short Chinese endings without changing the text copied from a bubble.
 string wrapSource;
 float wrapLimit,wrapWidth;
 float ReadableWidth(string raw,float width,GUIContent content){
  if(wrapSource==raw&&wrapLimit==width)return wrapWidth;
  wrapSource=raw;wrapLimit=width;wrapWidth=width;
  if(raw.Length<10||raw.IndexOf('\n')>=0)return width;
  float length=textStyle.CalcSize(content).x;
  if(length<=width||length>width*3)return width;
  int rows=Mathf.CeilToInt(length/width);
  float pool=textStyle.CalcHeight(content,width);
  float candidate=Mathf.Min(width,Mathf.Ceil(length/rows)+18);
  if(candidate<width&&textStyle.CalcHeight(content,candidate)<=pool)wrapWidth=candidate;
  return wrapWidth;
 }
 void DrawReply(Rect bar){
        var content=new GUIContent(bubble);
        textStyle.fontStyle=FontStyle.Normal;textStyle.fontSize=16;textStyle.wordWrap=true;
        float w=Mathf.Min(bar.width,Mathf.Max(278,textStyle.CalcSize(content).x+36));
        float row=Mathf.Max(1,textStyle.lineHeight);
        float cap=row*Mathf.Floor(Mathf.Clamp(Screen.height*.27f-50,2*row,7*row)/row);
        float textWidth=Mathf.Max(Mathf.Min(w,278)-32,ReadableWidth(bubble,w-32,content));w=textWidth+32;
        float full=textStyle.CalcHeight(content,textWidth)+4;
        longReply=full>cap;
        if(longReply){textWidth-=15;full=textStyle.CalcHeight(content,textWidth)+4;}
        float height=Mathf.Min(full,cap)+52;
        var box=noticeRect=new Rect(bar.center.x-w/2,(chat?bar.y:Screen.height-8)-height-8,w,height);
        if(box.Contains(Event.current.mousePosition))until=Mathf.Max(until,Time.unscaledTime+2);
        Card(box,border);Line(new Rect(box.x+15,box.y+34,box.width-30,1),border);
        Glyph42(2,box.x+14,box.y+12,red);Label(new Rect(box.x+37,box.y+6,72,28),"洁尔佩塔",14,ink,true);
  if(Button(new Rect(box.xMax-166,box.y+6,59,25),"聊天",false,false,13))OpenConversation();
  if(Button(new Rect(box.xMax-102,box.y+6,59,25),Time.unscaledTime<copiedUntil?"已复制":"复制",Time.unscaledTime<copiedUntil,false,13)){
   GUIUtility.systemCopyBuffer=bubble;copiedUntil=Time.unscaledTime+1.5f;
  }
  if(Button(new Rect(box.xMax-38,box.y+6,29,25),"×",false,false,17))until=0;
  var body=new Rect(box.x+16,box.y+40,w-32,height-52);
  if(longReply){
            replyScroll=GUI.BeginScrollView(body,replyScroll,new Rect(0,0,textWidth,full),false,true);
            Label(new Rect(0,0,textWidth,full),bubble,16,ink,false,TextAnchor.UpperLeft,true);
            GUI.EndScrollView();
        }else Label(body,bubble,16,ink,false,TextAnchor.UpperLeft,true);
    }
}


