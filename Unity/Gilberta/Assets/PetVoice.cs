using System;
using System.IO;
using UnityEngine;
using UnityEngine.Networking;
using System.Collections;
using Newtonsoft.Json.Linq;
using System.Linq;
using Process=System.Diagnostics.Process;

public sealed class PetVoice:MonoBehaviour {
    public bool Online,Busy,Starting,Proactive;
    public bool Observing;
 public string Brain="",Switching="";
    bool modelRequest,panelRequest;
    // A rejected request can be edited and sent again without replaying it automatically.
    internal string Unsent="";
    public void SwitchBrain(){
        if(!Online||Busy||Switching!=""||modelRequest||Brain=="")return;
        StartCoroutine(ChangeBrain(Brain=="9B"?"4B":"9B"));
    }
    IEnumerator ChangeBrain(string target){
        modelRequest=true;
        using(var request=new UnityWebRequest(endpoint+"/brain/"+target,"POST")){
            request.SetRequestHeader("X-Pet",token);
            request.timeout=5;request.redirectLimit=0;
            yield return request.SendWebRequest();
            if(request.result!=UnityWebRequest.Result.Success)
                Alert=request.responseCode==409?"等这轮说完再切换":request.responseCode==404?"未找到目标模型":"切换请求失败";
        }
        modelRequest=false;
    }
    internal bool Direct=true;
    internal SpeechFrame AudioFrame;
    string lipFrames;
    // A short preview sampled on the output clock keeps lips moving between HTTP polls.
    internal void SampleMouth(double now){
        if(!Direct||!Online||string.IsNullOrEmpty(lipFrames))return;
        double age=Math.Max(0,now-AudioFrame.Stamp);
        float pos=(float)(age*100)+3.4f;
        int i=(int)pos*2;
        if(AudioFrame.Interrupted||AudioFrame.Done||i+3>=lipFrames.Length){
            Level=0;Viseme="";return;
        }
        Level=Mathf.Clamp01((Mathf.Lerp(lipFrames[i],lipFrames[i+2],pos-(int)pos)-33f)/90f);
        char v=lipFrames[i+1];
        Viseme=v=='A'?"A":v=='I'?"I":v=='U'?"U":v=='E'?"E":v=='O'?"O":v=='N'?"N":"";
    }
    internal int Reconnect;
    internal event Action OnInterrupt;
    internal void StopSpeech(){
        if(!Direct)return;
        OnInterrupt?.Invoke();
        if(Online)StartCoroutine(Post("/interrupt"));
    }
    public string Status="语音未连接",Reply="",Emotion="",Viseme="",Memory="",Mode="",Emote="";
    public int ReplySeq,EmoteSeq;
    public float Level;
    string pending="",endpoint,token,previous="";
    public string Alert="",Transcript="";
    public bool Listening=>mic!=null;
    public bool Transcribing;
    AudioClip mic;
    float micAt;
    void Update(){if(Listening&&Time.unscaledTime-micAt>14.5f)Dictate();}
    public void CancelMic(){
        if(!Listening)return;
        try{Microphone.End(null);}
        catch(Exception){Alert="麦克风已断开";}
        finally{Destroy(mic);mic=null;}
    }
    void OnDestroy(){
        CancelMic();
        // The local server watches the parent process. Only release our own process handle.
        child?.Dispose();child=null;
    }
    public void Dictate(){
        if(Transcribing)return;
        if(!Listening){
            if((Busy&&!Direct)||Microphone.devices.Length==0){Alert=Busy?"等播放结束后再听写":"没有检测到麦克风";return;}
            try{mic=Microphone.Start(null,false,16,16000);micAt=Time.unscaledTime;}
            catch{mic=null;}
            if(!mic)Alert="无法启动麦克风";else if(Direct)StopSpeech();
            return;
        }
        float[] buf;int count,c;
        try{
            count=Microphone.GetPosition(null);
            if(count<1600){Alert="录音太短，请再试一次";return;}
            c=mic.channels;buf=new float[count*c];
            if(!mic.GetData(buf,0)){Alert="未读到录音，请再试一次";return;}
        }catch(Exception){Alert="录音设备不可用，请检查麦克风";return;}
        finally{CancelMic();}
        var bytes=new byte[count*2];
        for(int i=0;i<count;i++){
            short v=(short)(Mathf.Clamp(buf[i*c],-1,1)*32767);
            bytes[i*2]=(byte)v;bytes[2*i+1]=(byte)(v>>8);
        }
        StartCoroutine(Recognize(bytes));
    }
    public IEnumerator Recognize(byte[] bytes){
        Transcript="";Transcribing=true;Connect();
        while(Starting)yield return null;
        if(Online){
            using(var r=new UnityWebRequest(endpoint+"/dictate","POST")){
                r.uploadHandler=new UploadHandlerRaw(bytes);r.downloadHandler=new DownloadHandlerBuffer();
                r.timeout=65;r.redirectLimit=0;r.SetRequestHeader("X-Pet",token);
                yield return r.SendWebRequest();
                if(r.result==UnityWebRequest.Result.Success)Transcript=r.downloadHandler.text.Trim();
                if(Transcript.Length==0)Alert="未能识别语音，请重试";
            }
        }
        Transcribing=false;
    }
    float deadline,touchAt;
    Process child;
    bool demo,reading,liveTest,speechDemo;
    static string Folder=>Path.GetFullPath(Path.Combine(Application.dataPath,"../.."));
    static string VoicePython(){
        // The explicit override wins, including when it points to a missing interpreter.
        var value=Environment.GetEnvironmentVariable("GILBERTA_PYTHON");
        if(!string.IsNullOrWhiteSpace(value)){
            var file=Environment.ExpandEnvironmentVariables(value.Trim().Trim('"'));
            return Path.GetFullPath(Path.IsPathRooted(file)?file:Path.Combine(Folder,file));
        }
        var local=Path.Combine(Folder,"Tools/Voice/.venv/Scripts/python.exe");
        return local;
    }
    void Awake(){
        speechDemo=!DesktopPet.Check&&Array.IndexOf(Environment.GetCommandLineArgs(),"-speechDemo")>=0;
        liveTest=DesktopPet.Check&&DesktopPet.Sandbox&&Array.IndexOf(Environment.GetCommandLineArgs(),"-speechLive")>=0;
        demo=!liveTest&&(DesktopPet.Check||DesktopPet.Sandbox);token=demo?"Gilberta":Guid.NewGuid().ToString("N");
        endpoint=demo?"http://127.0.0.1:18770":"http://127.0.0.1:18771";
    }
    IEnumerator Start(){
        if(demo||Application.isEditor)yield break;
        yield return null;
        Connect();
    }
    public void Connect(){
        if(Online||Starting)return;
        try{
            if(child==null||child.HasExited){
                child?.Dispose();child=null;
                var exe=VoicePython();
                var tool=Path.Combine(Folder,"Tools/Voice/service.py");
                if(!File.Exists(tool)){Fail("缺少本地对话程序 Tools/Voice/service.py");return;}
                if(!File.Exists(exe)){Fail("未找到语音环境，可用 GILBERTA_PYTHON 指定 python.exe");return;}
                var cfg=new System.Diagnostics.ProcessStartInfo(exe,"-u \""+tool+"\" --parent "+Process.GetCurrentProcess().Id+(demo?" --mock":(liveTest||speechDemo)?" --isolated":"")){
                    CreateNoWindow=true,UseShellExecute=false,WorkingDirectory=Folder};
                cfg.EnvironmentVariables["PYTHONIOENCODING"]="utf-8";cfg.EnvironmentVariables["GILBERTA_SESSION"]=token;child=Process.Start(cfg);
            }
            AudioFrame=default;Reconnect++;Starting=true;deadline=Time.realtimeSinceStartup+120;Status="正在启动本机语音…";
            StartCoroutine(Poll(Reconnect));
        }catch{Fail("未找到语音运行环境");}
    }
    void Fail(string message){
        Observing=Starting=Busy=Online=Proactive=false;
        Level=0;AudioFrame=default;lipFrames=null;
        if(pending!="")Unsent=pending;
        Viseme=Emotion=pending=Brain=Switching=previous="";
        Status=Alert=message;
    }
    UnityWebRequest Request(string path){
        var req=UnityWebRequest.Get(endpoint+path);
        req.SetRequestHeader("X-Pet",token);req.timeout=3;req.redirectLimit=0;return req;
    }
    IEnumerator Poll(int generation){
        int errors=0;
        while(generation==Reconnect&&(Starting||Online)){
            double sent=Time.realtimeSinceStartupAsDouble;
            using(var r=Request(Direct?"/state?director=1":"/state?director=0")){
                yield return r.SendWebRequest();
                if(generation!=Reconnect)yield break;
                if(r.result!=UnityWebRequest.Result.Success){
                    if(Starting && (Time.realtimeSinceStartup>deadline || (child!=null&&child.HasExited)))Fail("语音启动失败，请重试");
                    else if(Online && ++errors>=3)Fail("连接中断，请重新连接");
                    yield return new WaitForSecondsRealtime(.45f);continue;
                }
                try{
                    JObject s=JObject.Parse(r.downloadHandler.text);
                    Mode=(string)s["mode"]??"";
                    Brain=(string)s["brain"]??"";
   Observing=(bool?)s["observing"]??false;
                    Switching=(string)s["switching"]??"";
                    if(s["seq"]==null || Mode=="")throw new FormatException();
                    bool warm=(bool?)s["warming"]??false;
                    if(warm&&Time.realtimeSinceStartup>deadline){
                        Fail("本地语音预热超时，请稍后重新连接");
                        yield break;
                    }
                    if(!Online&&!warm)Debug.Log("VOICE_READY "+Mode);
                    errors=0;Online=!warm;Starting=warm;
                    
                    Proactive=(bool?)s["proactive"]??false;
                    Level=(float?)s["level"]??0;Viseme=(string)s["viseme"]??"";
                    Emotion=(string)s["emotion"]??"";Reply=(string)s["say"]??"";
                    Emote=(string)s["emote"]??"";EmoteSeq=(int)s["emote_seq"];ReplySeq=(int)s["seq"];
                    Busy=(bool)s["busy"]||Switching!="";
                    try{
                        double received=Time.realtimeSinceStartupAsDouble;
                    var meta=s["director"] as JObject;
                    lipFrames=Direct?(string)meta?["lips"]:null;
                    AudioFrame=Direct?SpeechFrame.Parse(meta,received-Math.Min(.025,(received-sent)*.5)):default;
                    }catch(Exception){AudioFrame=default;lipFrames=null;}
                    var error=(string)s["error"]??"";
                    if(error!=""&&previous!=error)Alert=error;
                    previous=error;
                    Status=Switching!=""?"正在切换至千问 "+Switching+"…":warm?"正在预热本机语音…":!string.IsNullOrEmpty(error)?error:Busy?((string)s["phase"]=="speaking"?"正在说话":"正在思考…"):Mode+" 已连接";
                    if(Online&&pending!=""){var q=pending;pending="";if(!Send(q))Unsent=q;}
                }catch{Fail("本地语音服务不兼容");}
            }
            if(Direct&&Busy)yield return null;
            else yield return new WaitForSecondsRealtime(Busy?.018f:.23f);
        }
    }
    public bool Send(string text){
        if(string.IsNullOrWhiteSpace(text)||text.Length>240||pending!="")return false;
        if(!Online){
            Connect();
            if(!Starting)return false;
            pending=text;return true;
        }
        if(Switching!=""||modelRequest){Alert="正在切换模型，请稍后再发";return false;}
        string encoded;
        try{encoded=Uri.EscapeDataString(text);}
        catch(UriFormatException){Alert="末尾字符不完整，请修改后重试";return false;}
        if(Direct)OnInterrupt?.Invoke();
        StartCoroutine(Post("/say?text="+encoded,text));return true;
    }
    public void Touch(string zone){
        if(!Online||Busy||Time.unscaledTime<touchAt)return;
        touchAt=Time.unscaledTime+2;StartCoroutine(Post("/touch?part="+zone));
    }
    public void Care(){if(Online)StartCoroutine(Post("/care?on="+(Proactive?"0":"1")));}
    IEnumerator Post(string path,string text=null){
        int generation=Reconnect;
        using(var r=Request(path)){
            yield return r.SendWebRequest();
            if(generation!=Reconnect||r.result==UnityWebRequest.Result.Success)yield break;
            if(text!=null)Unsent=text;
            // A busy queue isn't a lost connection. Only Poll decides when to go offline.
            Alert=r.responseCode==429?"消息过多，请稍后重试":
                  r.responseCode==409?"服务正在切换，请稍后重试":
                  r.responseCode==400?"消息格式不正确，请检查输入":"请求未确认，请先检查聊天记录";
        }
    }
    public void OpenChatPanel(){
        if(panelRequest)return;
        if(!Online)Connect();
        StartCoroutine(ShowChatPanel());
    }
    IEnumerator ShowChatPanel(){
        panelRequest=true;
        while(Starting&&!Online)yield return null;
        if(!Online){panelRequest=false;yield break;}
        using(var req=Request("/panel")){
            yield return req.SendWebRequest();
            panelRequest=false;
            if(req.result!=UnityWebRequest.Result.Success)Alert="请先连接本地千问聊天服务";
        }
    }
    public void ReadMemory(){if(!reading)StartCoroutine(Recall());}
    IEnumerator Recall(){
        reading=true;Memory="正在读取…";
        string json=null;
        if(Online){
            using(var r=Request("/memory")){
                yield return r.SendWebRequest();
                if(r.result==UnityWebRequest.Result.Success)json=r.downloadHandler.text;
            }
        }
        try{
            if(json==null&&!demo&&!speechDemo&&!liveTest)json=File.ReadAllText(Path.Combine(Folder,"../pet-demo/memory.json"));
            var items=JObject.Parse(json??"{}")["facts"] as JArray;
            Memory=items==null||items.Count==0?"还没有记下的事情。":string.Join("\n\n",items.Reverse().Select(x=>"·  "+(string)x["text"]));
        }catch(FileNotFoundException){Memory="还没有记下的事情。";}
        catch{Memory="暂时无法读取记忆";}
        reading=false;
    }
}
