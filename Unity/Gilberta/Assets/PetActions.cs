using System;
using UnityEngine;
using System.IO;
using System.Collections;

public sealed partial class Gilberta {
    DesktopPet window;
    PetExpression expression;
    PetVoice voice;
    AudioSource sound;
    AudioClip[] lines=new AudioClip[10];
    readonly float[] samples=new float[256];
    static readonly string[] captions={
        "管理员，早上好呀，今天也要一起加油哦。","太好了！我就知道你一定可以做到的！","嘿嘿，被我抓到了吧？","别担心，我会一直陪着你的。",
        "诶……别、别这样一直看着我啦。","哼，再这样的话，我可要生气了！","呼……好困啊，让我靠一会儿就好。","上吧！把挡路的家伙统统打倒！","哇！这是什么？好厉害！","那我先走啦，明天见！"};
    static readonly string[] moods={"开心","开心","调皮","温柔","害羞","生气","困倦","战斗","惊讶","开心"};
    static readonly string[] acts={"wave","bounce","glance","nod","shy","shake","droop","nod","surprise","wave"};
    static readonly string[] moves={"自然待机","猫耳舞","I Can't Wait","920","放松阿尔法","特殊冲刺"};
    bool testing,panelTest,ended,loop=true,chat=true,panel,typing,focusField,autoRotate,shadow=true;
    int tab,replySeq,emoteSeq,line;
    float speed=1,pitch,until,level,lastTap=-2,scale=1,pixels;
    bool wasPanel;
    string bubble="",draft="";
    bool dragging,turning,moved;
    Vector2 startMouse,winPos,turnStart,tap;
    int LoadInt(string k,int def)=>testing?def:PlayerPrefs.GetInt("pet."+k,def);
    void Save(string k,int v){if(!testing&&!DesktopPet.Sandbox)PlayerPrefs.SetInt("pet."+k,v);}
    void InitPet(){
        testing=DesktopPet.Check;
        panelTest=Array.IndexOf(Environment.GetCommandLineArgs(),"-petUI")>=0;
        if(testing&&!panelTest)return;
        expression=new PetExpression(this);
        voice=gameObject.AddComponent<PetVoice>();
        InitDirector();
        cam.gameObject.AddComponent<AudioListener>();
        sound=gameObject.AddComponent<AudioSource>();sound.playOnAwake=false;
        for(int i=0;i<10;i++)lines[i]=Resources.Load<AudioClip>("Greetings/"+(i+1).ToString("00"));
        expression.Gaze=LoadInt("gaze",1)!=0;expression.Sway=LoadInt("sway",1)!=0;
        expression.EyeRoam=LoadInt("eye",1)!=0;expression.Idle=LoadInt("idle",1)!=0;
        physicsOn=LoadInt("cloth",1)!=0;chat=LoadInt("chat",1)!=0;shadow=LoadInt("shadow",1)!=0;
        loop=LoadInt("loop",1)!=0;speed=Mathf.Clamp(LoadInt("speed",100)/100f,.2f,3);
        scale=Mathf.Clamp(LoadInt("scale",100)/100f,.35f,3.8f);window.Resize(scale,false);
        sound.volume=Mathf.Clamp01(LoadInt("volume",70)/100f);
        InitShadow();
        if(!Application.isEditor)PetPresentation.Attach(cam);
        Input.imeCompositionMode=IMECompositionMode.Auto;
    }
    void Notice(string text,float seconds=4){bubble=text;replyScroll=Vector2.zero;copiedUntil=0;until=Time.unscaledTime+seconds;}
    void PlayLine(int i){
        if(voice.Busy){Notice("等我说完这一句吧");return;}
        if(!lines[i]){Notice("语音文件不可用");return;}
        line=i;sound.clip=lines[i];sound.Play();expression.Trigger(acts[i]);Notice(captions[i],Mathf.Max(3,lines[i].length+.8f));
    }
    void PlayIdle(int index){
        if(index>=PetIdle.Titles.Length&&LeisureLibrary.MenuIds[index-PetIdle.Titles.Length]==609&&!BackView){
            Notice("转到背面后可播放 609",2);return;
        }
        if(mode!=0||ended)SelectMotion(0);
        paused=false;
        expression.Leisure.Request(index);
    }
    void SelectMotion(int m){Switch(m);Save("motion",m);}
    void Pause(){if(ended)Switch(mode);else paused=!paused;}
    void Rate(float v){speed=Mathf.Clamp(v,.2f,3);Save("speed",Mathf.RoundToInt(speed*100));}
    void Zoom(float delta){
        scale=Mathf.Clamp(scale*Mathf.Pow(1.10f,delta),.35f,3.8f);
        window.Resize(scale,panel);
        if(!testing)scale=window.Scale;
        Save("scale",Mathf.RoundToInt(100*scale));
    }
    void ResetView(){
        pitch=yaw=0;autoRotate=false;scale=1;Zoom(0);
    }
    void FrameBody(){
        int width=Screen.width,height=Screen.height;
        if(width<16||height<16)return;
        float side=panel?Mathf.Min(PW+20,width*.56f):0;
        float foot=chat?60:12;
        if(Time.unscaledTime<until && noticeRect.height>0)
            foot+=Mathf.Min(height*.27f,noticeRect.height+6);
        float mx=Mathf.Max(12,width*.016f),my=Mathf.Max(12,height*.021f);
        float availW=width-side-2*mx,availH=height-foot-2*my;
        var rot=Quaternion.Euler(pitch,0,0);
        Rect bounds=cuffs.ViewBounds(rot,physicsOn);
        expression.Leisure.IncludeProps(ref bounds,rot);
        if(mode==SpecialDash)staff.Include(ref bounds,rot);else if(mode==0)WandBounds(ref bounds,rot);
        float target=Mathf.Min(359*(testing?scale:window.Scale),Mathf.Min(availW/(bounds.width+.03f),availH/(bounds.height+.03f)));
        if(target<=1)return;
        if(pixels<=0||target<pixels)pixels=target;
        else pixels=Mathf.Lerp(pixels,target,1-Mathf.Exp(-18*Time.deltaTime));
        cam.aspect=(float)width/height;cam.orthographicSize=height/(2*pixels);
        float halfW=availW/(2*pixels),halfH=availH/(2*pixels);
        float x=Mathf.Clamp(0,bounds.xMax-halfW,bounds.xMin+halfW);
        float y=Mathf.Clamp(.86f*Mathf.Cos(pitch*Mathf.Deg2Rad),bounds.yMax-halfH,bounds.yMin+halfH);
        cam.transform.SetPositionAndRotation(rot*new Vector3(x+side/(2*pixels),y-foot/(2*pixels),-4),rot);
    }
    void Flip(ref bool v,string key){v=!v;Save(key,v?1:0);}
    void Cloth(){
        Flip(ref physicsOn,"cloth");spring.StripMotion();spring.Reset();cuffs.Reset();
    }
    void Submit(){
        if(voice.Listening||voice.Transcribing||sizingTest)return;
        string s=draft.Trim();if(s=="")return;
        if(s.StartsWith("/")){
            string[] keys={"待机","猫耳舞","ICW","920","放松阿尔法","特殊冲刺"};
            int i=Array.FindIndex(keys,x=>x.Equals(s.Substring(1),StringComparison.OrdinalIgnoreCase));
            if(i>=0)SelectMotion(i);
            else if(!expression.FromText(s.Substring(1))){Notice("试试 /挥手、/微笑、/待机 或 /猫耳舞");return;}
        }else{
            if(!voice.Send(s)){Notice(voice.Alert!=""?voice.Alert:voice.Starting?"正在启动，请稍后再发":voice.Status);return;}
            sound.Stop();
            if(voice.Direct){
                if(mode!=0||ended)Switch(0);
                paused=false;awaitingUntil=Time.realtimeSinceStartupAsDouble+2.5;
            }else expression.FromText(s);
            Notice(voice.Starting?"正在启动本机对话…":"已发出，等我想一想…",5);
        }
        draft="";focusField=true;
    }
    void Tab(int i){tab=i;panel=true;typing=focusField=false;scroll=Vector2.zero;if(i==4)voice.ReadMemory();}
    void Chat(){voice.CancelMic();Flip(ref chat,"chat");typing=focusField=false;}
    void Act(){
        if(voice.Unsent!=""){
            // Do not overwrite edits made while the backend was connecting.
            if(draft.Length==0){draft=voice.Unsent;voice.Alert+="，消息已放回输入框";}
            voice.Unsent="";
        }
        if(voice.Alert!=""){Notice(voice.Alert,6);voice.Alert="";}
        if(voice.Transcript!=""){
            draft+=voice.Transcript;
            bool shortened=draft.Length>240;
            if(shortened)draft=draft.Substring(0,char.IsHighSurrogate(draft[239])?239:240);
            voice.Transcript="";chat=focusField=true;
            Notice(shortened?"听写超出输入长度，已截短，请先核对文字":"听写已完成，确认文字后再发送");
        }
        if(voice.ReplySeq!=replySeq){
            replySeq=voice.ReplySeq;if(!string.IsNullOrEmpty(voice.Reply))Notice(voice.Reply,Mathf.Clamp(voice.Reply.Length*.18f,4,15));
        }
        if(voice.EmoteSeq!=emoteSeq){
            emoteSeq=voice.EmoteSeq;
            if(!voice.Direct||voice.AudioFrame.Turn==0)expression.Trigger(voice.Emote);
        }
        bool playing=sound.isPlaying;
        voice.SampleMouth(Time.realtimeSinceStartupAsDouble);
        level=voice.Level;
        if(playing){
            sound.GetOutputData(samples,0);float sum=0;
            foreach(float v in samples)sum+=v*v;
            level=Mathf.Clamp01(Mathf.Sqrt(sum/samples.Length)*5);
        }
        Vector2 anchor=cam.WorldToScreenPoint(Bone("頭").position);
        Vector2 mouse=Input.mousePosition;
        if(!testing){var c=window.Cursor-window.Origin;mouse=new Vector2(c.x,Screen.height-c.y);}
        Vector2 gaze=(mouse-anchor)/Mathf.Max(160,Screen.height*.47f);
        if(Mathf.Abs(Mathf.DeltaAngle(yaw,0))>80)gaze=Vector2.zero;
        DirectSpeech(playing);
        expression.Step(Time.deltaTime,mode,gaze,playing?moods[line]:voice.Emotion,playing?"":voice.Viseme,level,paused?0:Mathf.Min(.085f,Time.deltaTime)*speed,blend);
        UpdateShadow();
    }
    string Zone(Vector2 mouse){
        var h=cam.WorldToScreenPoint(Bone("頭").position);
        var body=cam.WorldToScreenPoint(Bone("上半身2").position);
        var low=cam.WorldToScreenPoint(Bone("上半身").position);
        float px=Screen.height/(2*cam.orthographicSize);
        if(mouse.y>h.y-.105f*px&&Mathf.Abs(mouse.x-h.x)<.17f*px)return "head";
        if(mouse.y>body.y-.06f*px && Mathf.Abs(mouse.x-body.x)>.17f*px)return "hair";
        return mouse.y<low.y+.02f*px?"tail":"body";
    }
    void Touch(string z){
        expression.Trigger("touch:"+z);
        if(voice.Online)voice.Touch(z);
        else Notice(z=="head"?"嘿嘿，头发要乱啦。":z=="hair"?"轻一点哦，刚扎好的马尾。":z=="tail"?"小心踩到我的衣摆呀。":"嗯？你在叫我吗？",2.6f);
    }
    void Control(){
        var pos=(Vector2)Input.mousePosition;
        var pt=new Vector2(pos.x,Screen.height-pos.y);
        bool over=OnUI(pt);
        bool ctrl=Input.GetKey(KeyCode.LeftControl)||Input.GetKey(KeyCode.RightControl);
        if(DesktopPet.Sandbox&&Input.GetKeyDown(KeyCode.F8))Debug.Log($"SANDBOX mode={mode} t={tab} panel={panel} paused={paused} text={draft.Length} typing={typing} pass={window.Through} top={window.Top} chat={chat} voice={voice.Status} reply={voice.ReplySeq} scale={scale} px={pixels} zoom={cam.orthographicSize} yaw={yaw} touch={expression.ActiveGesture}");
        if(window.Through){voice.CancelMic();panel=typing=focusField=dragging=turning=false;}
        if(!window.Through&&!panelTest&&!sizingTest){
            if(Input.GetMouseButtonDown(0)&&!over){
                dragging=true;startMouse=window.Cursor;winPos=window.Origin;moved=false;typing=focusField=false;
            }
            if(Input.GetMouseButtonDown(1)&&!over){
                turning=true;startMouse=window.Cursor;turnStart=new Vector2(yaw,pitch);moved=false;
            }
            if(dragging||turning){
                var delta=window.Cursor-startMouse;if(delta.sqrMagnitude>25)moved=true;
                if(moved&&dragging)window.Move(winPos+delta);
                if(moved&&turning){yaw=turnStart.x-delta.x*.42f;pitch=Mathf.Clamp(turnStart.y+delta.y*.27f,-42,42);autoRotate=false;}
                if(dragging&&!Input.GetMouseButton(0)){
                    dragging=false;
                    if(!moved){
                        if(panel)panel=false;
                        else if(Time.unscaledTime-lastTap<.42f&&(tap-pos).sqrMagnitude<200){lastTap=-2;Touch(Zone(pos));}
                        else{tap=pos;lastTap=Time.unscaledTime;}
                    }
                }
                if(turning&&!Input.GetMouseButton(1)){turning=false;if(!moved){panel=!panel;typing=focusField=false;if(tab==4)tab=2;}}
            }
            if(!over&&Input.mouseScrollDelta.y!=0&&window.UnderPointer)Zoom(Mathf.Clamp(Input.mouseScrollDelta.y,-4,4));
            if(Input.GetKeyDown(KeyCode.Escape)){
                if(voice.Listening)voice.CancelMic();
                else if(typing||focusField||voice.Transcribing)typing=focusField=false;
                else if(panel)panel=false;
                else Application.Quit();
            }
            if(!typing&&!ctrl&&!focusField){
                if(Input.GetKeyDown(KeyCode.Return)||Input.GetKeyDown(KeyCode.KeypadEnter))chat=focusField=true;
                if(Input.GetKeyDown(KeyCode.F1))window.Pin();
                if(Input.GetKeyDown(KeyCode.Space))Pause();
                for(int i=0;i<moves.Length;i++)if(i!=RelaxAlpha&&Input.GetKeyDown(KeyCode.Alpha0+i))SelectMotion(i);
                if(Input.GetKeyDown(KeyCode.P))Cloth();
                if(Input.GetKeyDown(KeyCode.Y)){if(panel&&tab==4)panel=false;else Tab(4);}
                if(Input.GetKeyDown(KeyCode.S))expression.Trigger("smile");
                if(Input.GetKeyDown(KeyCode.M))Flip(ref expression.Idle,"idle");
                if(Input.GetKeyDown(KeyCode.G))Flip(ref expression.Gaze,"gaze");
                if(Input.GetKeyDown(KeyCode.R))yaw+=180;
                if(Input.GetKeyDown(KeyCode.Equals)||Input.GetKeyDown(KeyCode.KeypadPlus))Zoom(1);
                if(Input.GetKeyDown(KeyCode.Minus)||Input.GetKeyDown(KeyCode.KeypadMinus))Zoom(-1);
                if(Input.GetKeyDown(KeyCode.Home))ResetView();
                if(Input.GetKeyDown(KeyCode.F2))panel=!panel;
                float delta=Time.deltaTime*80;
                if(Input.GetKey(KeyCode.LeftArrow))yaw-=delta;
                if(Input.GetKey(KeyCode.RightArrow))yaw+=delta;
                if(Input.GetKey(KeyCode.UpArrow))pitch=Mathf.Clamp(pitch+delta,-42,42);
                if(Input.GetKey(KeyCode.DownArrow))pitch=Mathf.Clamp(pitch-delta,-42,42);
            }
        }
        if(autoRotate)yaw+=Time.deltaTime*23;
        if(wasPanel!=panel){window.Resize(scale,panel);wasPanel=panel;}
        root.localRotation=Quaternion.Euler(0,yaw,0);
    }
    Transform shade;
    void InitShadow(){
        var obj=GameObject.CreatePrimitive(PrimitiveType.Quad);Destroy(obj.GetComponent<Collider>());
        shade=obj.transform;
        obj.GetComponent<Renderer>().material=new Material(Resources.Load<Shader>("PetShadow"));
    }
    void UpdateShadow(){
        shade.gameObject.SetActive(shadow);
        if(!shadow)return;
        var l=Bone("足首D.L").position;var r=Bone("足首D.R").position;
        var p=(l+r)*.5f;p.y=.018f;
        shade.SetPositionAndRotation(p+cam.transform.forward*.35f,cam.transform.rotation);
        shade.localScale=new Vector3(.34f+Mathf.Abs(l.x-r.x),.051f,1);
    }
}

