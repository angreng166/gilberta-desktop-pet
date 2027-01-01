using System;
using System.Collections.Generic;
using UnityEngine;

// Procedural performance layer for this rig. BeginFrame restores the last raw
// clip values before sampling. Step runs after the body clip and before cloth.
public sealed class PetExpression {
    public readonly StudioFaces Presets=new StudioFaces(); public bool Gaze=true, EyeRoam=true, Sway=true, Idle=true;
    public bool Waving=>waveTime>=0 && waveTime<WaveLength;
    public string ActiveGesture=>gesture;
    public int ShapeCount { get; private set; }
    const float WaveLength=2.8f;
    const int Blink=0, SmileEyes=1, Wide=7, Heavy=8, Small=10;
    const int A=11, I=12, U=13, E=14, O=15, Pout=18, OpenSmile=19, Up=23, Down=24;
    const int Serious=26, Worry=27, Happy=28, Angry=29, Raise=30, Lower=31;
    static readonly string[] Names={
        "まばたき","笑い","ウィンク","ウィンク右","ウィンク２","ｳｨﾝｸ２右","なごみ","びっくり","じと目","ｷﾘｯ","瞳小",
        "あ","い","う","え","お","あ２","ん","∧","ワ","ω","ω□","にやり","口角上げ","口角下げ","口横広げ",
        "真面目","困る","にこり","怒り","上","下"
    };
    static readonly string[] IdleChoices={"nod","bow","sway","bounce","shy","lookAround","surprise","shift","glance"};
    static readonly string[][] Cues={
        new[]{"smilemouth","微笑","笑一个","笑一下","笑眯","眯眼"},
        new[]{"shy","害羞","不好意思","脸红","别这样看"},
        new[]{"bow","鞠躬","行礼","弯腰","拜见"},
        new[]{"nod","点头","同意","嗯嗯","好的好的","知道了"},
        new[]{"shake","摇头","不要","拒绝","不行"},
        new[]{"wave","挥手","打招呼","招手","你好","您好","嗨","哈喽","hello","こんにちは"},
        new[]{"surprise","惊讶","吃惊","真的吗","不会吧"},
        new[]{"sad","伤心","难过","悲伤","委屈","失落","遗憾","想哭","眼泪","不开心"},
        new[]{"bounce","雀跃","比耶","开心","高兴","太棒","好耶","太好了"},
        new[]{"lookAround","看看","找找","在哪","四周","周围"},
        new[]{"sway","无奈","算了","叹气","转圈","转一圈"},
        new[]{"droop","没精神","垂头丧气","低落"},
        new[]{"glance","看旁边","往旁边"}
    };
    readonly System.Random rng;
    readonly Gilberta owner; readonly DetailRig details; public readonly PetIdle Leisure;
    readonly SpeechCurves curves;
    float curveWeight;
    internal static int DebugStyle=-2;
    internal static float DebugWeight,DebugTime;
    SpeechDirector director;
    readonly SpeechFaceLayer dialogue=new SpeechFaceLayer();
    readonly SpeechCorners corners;
    internal void SetSpeech(SpeechDirector d){director=d;}
    public float JoinedHands=>gesture=="bow"?Pulse(gestureAge/gestureLength,.25f,.245f):0;
    readonly Material cheeks;
    readonly Transform waistBow,midBow,root,spine,neck,head,lEye,rEye,arm,elbow,wrist;
    readonly Transform[] fingers;
    readonly Quaternion[] openHand;
    readonly Quaternion handBasis,bindUpper,bindLower;
    readonly Vector3 upperDir,lowerDir;
    readonly SkinnedMeshRenderer skin;
    readonly int[] index=new int[Names.Length];
    readonly float[] visible=new float[Names.Length];
    bool haveFace;
    float cheekHeat;
    readonly float[] source=new float[Names.Length], face=new float[Names.Length], amount=new float[Names.Length];
    readonly float[] lips=new float[5];
    bool captured,automatic;
    float time,blinkWait=2.1f,blinkAge=-1,glanceWait,idleWait=6,gestureAge,gestureLength,waveTime=-1;
    float emotionAge,voiceEnvelope,hold,speechMix,speechAccent,idleMix,headSway,hop;
    int lastIdle=-1,vowel=-1;
    string lastEmotion="",gesture="";
    Vector2 focus,pupils,roam;
    Vector2 lastSpeechLook; bool settlingLook;
    Vector3 trunk,tilt;

    public PetExpression(Gilberta pet,int seed=-1){
        owner=pet;rng=seed<0?new System.Random():new System.Random(seed);
        Leisure=new PetIdle(pet,rng);details=new DetailRig(pet);
        waistBow=pet.Bone("上半身");midBow=pet.Bone("上半身1");root=pet.Model;spine=pet.Bone("上半身2");neck=pet.Bone("首");head=pet.Bone("頭");
        lEye=pet.Bone("目.L");rEye=pet.Bone("目.R");
        arm=pet.Bone("腕.R");elbow=pet.Bone("ひじ.R");wrist=pet.Bone("手首.R");
        skin=root.GetComponentInChildren<SkinnedMeshRenderer>(true);
        for(int i=0;i<Names.Length;i++){
            index[i]=skin?skin.sharedMesh.GetBlendShapeIndex(Names[i]):-1;
            if(index[i]>=0)ShapeCount++;
        }
        corners=new SpeechCorners(skin,index[Up]);
        if(skin)cheeks=Array.Find(skin.sharedMaterials,m=>m&&m.name=="面");
        var fingerList=new List<Transform>();
        if(arm&&elbow&&wrist){
            bindUpper=Quaternion.Inverse(root.rotation)*arm.rotation;
            bindLower=Quaternion.Inverse(root.rotation)*elbow.rotation;
            upperDir=root.InverseTransformDirection(elbow.position-arm.position).normalized;
            lowerDir=root.InverseTransformDirection(wrist.position-elbow.position).normalized;
            var mid=pet.Bone("中指１.R");var first=pet.Bone("人指１.R");var little=pet.Bone("小指１.R");
            if(mid&&first&&little){
                Vector3 y=mid.position-wrist.position;
                Vector3 facing=Vector3.Cross(y,first.position-little.position);
                if(facing.sqrMagnitude>1e-10f)
                    handBasis=Quaternion.Inverse(Quaternion.LookRotation(facing,y))*wrist.rotation;
            }
            foreach(string prefix in new[]{"親指","人指","中指","薬指","小指"})
                foreach(char n in "０１２３"){
                    var joint=pet.Bone(prefix+n+".R");
                    if(joint)fingerList.Add(joint);
                }
        }
        fingers=fingerList.ToArray();
        openHand=Array.ConvertAll(fingers,t=>t.localRotation);
        curves=SpeechCurves.Load();
        Debug.Log($"EXPRESSION shapes={ShapeCount}/{Names.Length} fingers={fingers.Length} eyes={(lEye&&rEye)} build=dense3");
    }
    internal void HoldBlinkForReview(){blinkAge=-1;blinkWait=10;} public void BeginFrame(){
        if(captured && skin){
            for(int i=0;i<index.Length;i++)if(index[i]>=0 && skin.GetBlendShapeWeight(index[i])!=source[i])
                skin.SetBlendShapeWeight(index[i],source[i]);
        }
        captured=false;
    }
    public void Reset(){
        BeginFrame();Leisure.Reset();
        corners.Clear();dialogue.Reset();director=null;Presets.Rest.Clear();
        Array.Clear(lips,0,lips.Length);Array.Clear(face,0,face.Length);Array.Clear(amount,0,amount.Length);
        gesture=lastEmotion="";gestureLength=gestureAge=emotionAge=0;
        tilt=trunk=Vector3.zero;focus=pupils=roam=Vector2.zero;
        blinkAge=waveTime=-1;blinkWait=Between(1.9f,4.4f);idleWait=Between(5,9);
        speechMix=voiceEnvelope=hold=hop=idleMix=headSway=0;
        speechAccent=0;
        vowel=-1;automatic=false;
    }
    public bool FromText(string text){
        if(string.IsNullOrWhiteSpace(text))return false;
        if(text.Trim().Equals("hi",StringComparison.OrdinalIgnoreCase)){Trigger("wave");return true;}
        foreach(var cue in Cues)for(int i=1;i<cue.Length;i++)
            if(text.IndexOf(cue[i],StringComparison.OrdinalIgnoreCase)>=0){Trigger(cue[0]);return true;}
        return false;
    }
    public void Trigger(string key){
        if(string.IsNullOrEmpty(key))return;
        if(key.StartsWith("faceact:",StringComparison.Ordinal))key=key.Substring(8);
        switch(key){
            case "touch:head": key="shy";break;
            case "touch:body": case "touch:shoulder": key="surprise";break;
            case "touch:hair": case "touch:ponytail":key="glance";break;
            case "touch:tail":case "touch:skirt":case "touch:hem":key="bounce";break;
            case "cheer":key="bounce";break;
            case "cry":key="sad";break;
            case "lookaside":key="glance";break;
            case "blink":blinkAge=0;blinkWait=Between(2.7f,5.8f);return;
            case "wave":
                if(!Waving)waveTime=0;
                idleWait=Between(6,11);return;
        }
        if(gesture==key && gestureAge<.45f)return;
        float duration;
        switch(key){
            case "smile":case "smilemouth":duration=2.55f;break;
            case "surprise":duration=1.55f;break;
            case "sad":case "droop":duration=2.8f;break;
            case "lookAround":duration=2.65f;break;
            case "bounce":duration=2.62f;break;
            case "nod":duration=1.15f;break;
            case "bow":duration=2.82f;break;
            case "shy":duration=4.72f;break;
            case "glance":case "shake":duration=1.70f;break;
            case "sway":case "shift":duration=3.0f;break;
            default:return;
        }
        gesture=key;gestureAge=0;gestureLength=duration;
        automatic=false;idleWait=duration+Between(7,15);
    }
    float Between(float min,float max)=>min+(max-min)*(float)rng.NextDouble();
    static float Follow(float rate,float dt)=>1-Mathf.Exp(-rate*dt);
    static float Ramp(float x)=>Mathf.SmoothStep(0,1,Mathf.Clamp01(x));
    static float Pulse(float x,float start,float release)=>Ramp(x/start)*Ramp((1-x)/release);
    // The waist leads, the chest settles, then the head follows on recovery.
    static float BowArc(float k,float lag){
        float t=k-lag;
        return Ramp((t-.154f)/.303f)*Ramp((.812f-t)/.327f);
    }
    static float Sin(float turns)=>Mathf.Sin(turns*2*Mathf.PI);

    public void Step(float dt,int mode,Vector2 gaze,string emotion,string viseme,float level,float idleDelta=-1,float blend=1){
        if(!root||!skin||dt<=0)return;
        dt=Mathf.Min(.08f,dt);time+=dt;Presets.Tick(dt);
        bool relaxed=mode==0||mode==3||(mode==4&&Presets.Selected>=0);
        idleMix=Mathf.Lerp(idleMix,relaxed?1:0,Follow(7,dt));
        if(waveTime>=0 && (waveTime+=dt)>=WaveLength)waveTime=-1;
        if(gesture!="" && (gestureAge+=dt)>=gestureLength){gesture="";automatic=false;}
        if(automatic&&(!Idle||!relaxed)){gesture="";automatic=false;}
        if(mode==3&&Idle&&!Waving&&gesture==""&&level<.025f&&speechMix<.05f&&(idleWait-=dt)<=0){
            int id=rng.Next(IdleChoices.Length);
            if(id==lastIdle)id=(id+1)%IdleChoices.Length;
            lastIdle=id;Trigger(IdleChoices[id]);automatic=true;
        }
        float k=gesture!=""?Mathf.Clamp01(gestureAge/gestureLength):0;
        float envelope=(gesture=="bow"?BowArc(k,0):Pulse(k,gesture=="surprise"?.11f:.25f,.27f))*(automatic?.55f:1f);
        float wave=Waving?Pulse(waveTime/WaveLength,.22f,.24f):0;
        bool manual=Waving||gesture!="";
        var speech=mode==0?director:null;
        if(speech!=null&&speech.Active){
            // Don't replay the old coarse TTS emotion after the planned tail.
            lastEmotion=emotion;emotionAge=4;
        }else{
            if(lastEmotion!=emotion){lastEmotion=emotion;emotionAge=0;}
            if(level>.025f)emotionAge=0;
            else emotionAge+=dt;
        }
        float mood=1-Ramp((emotionAge-2.4f)/1.25f);
        var currentEmotion=mood>.01f?emotion:null;
        owner.gripDelta=dt;
        Leisure.ClearReflection();
        Leisure.SetSpeech(speech,manual);
        if(mode==0 && blend>=1){
            Leisure.Apply(idleDelta<0?dt:idleDelta,Idle,manual||level>.025f||speechMix>.05f,Sway);
            Leisure.ApplyLibraryPose();
        }
        if(director!=null){
            // Keep the gesture amplitude tied to the actual voice envelope.
            float loud=director.Active?Mathf.Clamp01(level*1.35f):1f;
            director.Loudness=Mathf.Lerp(director.Loudness,loud,1-Mathf.Exp(-dt*5f));
        }
        dialogue.Evaluate(speech,Presets,Leisure.library,manual,dt,level);
        var clip=Leisure.library;
        // Local procedural gestures already carry eyelid and smile curves.
        // Keep the idle bag entirely separate from their expression clock.
        bool rest=mode==0&&blend>=1&&!manual&&Presets.Selected<0&&Leisure.Current<0
            &&!clip.HasNativeFace&&!clip.SpeechPlaying&&!dialogue.Active
            &&level<.022f&&speechMix<.04f&&(string.IsNullOrEmpty(currentEmotion)||currentEmotion=="默认"||currentEmotion=="平静");
        Presets.Rest.Tick(dt,rest,clip.Playing?clip.Key:0);
        Face(dt,currentEmotion,viseme,level,envelope,wave,mood,relaxed);
        Body(dt,mode,gaze,currentEmotion,mood,k,envelope,wave);
        if(gesture=="bow")Leisure.Courtesy(k,envelope,1-wave);
        if(wave>0)Wave(wave);
        if((gesture=="shy"||gesture=="bounce")&&relaxed)
            Leisure.Emote(gesture=="shy",k,(1-wave)*(automatic?.78f:1));
        if(mode==0)Leisure.ProtectHands();
        if(cheeks&&lEye&&rEye){
            float heat=gesture=="shy"?Pulse(k,.21f,.24f):gesture=="bounce"?.29f*envelope:0;
            if(mode==0)heat=Mathf.Max(Mathf.Max(heat,Leisure.library.Blush),dialogue.Blush);
            cheekHeat=Mathf.Lerp(cheekHeat,heat,1-Mathf.Exp(-dt*(heat>cheekHeat?9:5)));heat=cheekHeat;cheeks.SetFloat("_CheekHeat",heat);
            if(heat>0){
                cheeks.SetVector("_EyeCenter",(lEye.position+rEye.position)*.5f);
                cheeks.SetVector("_EyeSide",(lEye.position-rEye.position).normalized);
                cheeks.SetVector("_EyeUp",head.up);
            }
        }
    }

    static int Vowel(string key){
        switch(key){
            case "A":case "a":case "あ":return 0;
            case "I":case "i":case "い":return 1;
            case "U":case "u":case "う":return 2;
            case "E":case "e":case "え":return 3;
            case "O":case "o":case "お":return 4;
            default:return -1;
        }
    }
    void Speech(float dt,string viseme,float level){
        if(float.IsNaN(level)||float.IsInfinity(level))level=0;
        if(dialogue.Interrupted){level=0;viseme="";hold=0;voiceEnvelope=0;}
        bool closed=viseme=="N"||level<.022f;
        if(closed){level=0;viseme="";hold=0;}
        level=Mathf.Clamp01(level*1.24f);
        voiceEnvelope=Mathf.Lerp(voiceEnvelope,level,Follow(level>voiceEnvelope?52:30,dt));
        int current=Vowel(viseme);
        if(current>=0){vowel=current;hold=dialogue.Active?.028f:.075f;}
        else if((hold-=dt)<=0)vowel=!closed&&voiceEnvelope>.042f?0:-1;
        // Equal-rate crossfades keep the total opening bounded. Volume alone
        // is enough for recorded lines without phoneme timings.
        float power=Mathf.Sqrt(voiceEnvelope);
        float max=vowel==0?.57f:vowel==1?.43f:vowel==2?.40f:vowel==3?.47f:.52f;
        float target=vowel<0?0:max*power;
        if(dialogue.Active)target*=dialogue.LipGain;
        float mix=Follow(target>.01f?37:dialogue.Active?56:32,dt);
        for(int i=0;i<5;i++)lips[i]=Mathf.Lerp(lips[i],vowel==i?target:0,mix);
        speechMix=Mathf.Lerp(speechMix,vowel>=0?1:0,Follow(vowel>=0?38:14,dt));
        float onset=Mathf.Clamp01((level-voiceEnvelope)*3.2f);
        speechAccent=Mathf.Lerp(speechAccent,onset,Follow(onset>speechAccent?30:8,dt));
    }
    void UpdateFaceCurves(float dt){
        if(curves==null||!curves.Ready){curveWeight=0;return;}
        if(DebugStyle!=-2){curveWeight=DebugWeight;curves.Sample(DebugStyle,DebugTime);return;}
        bool speaking=director!=null&&director.Active;
        int style=curves.StyleFor(speaking?director.Emotion:"neutral");
        float t=speaking?director.TurnTime:time;
        float target=speaking?0f:.22f;
        target*=(1-Presets.ManualWeight*.8f)*(1-Presets.Rest.Weight*.78f)*(1-Leisure.library.NativeWeight);
        curveWeight=Mathf.Lerp(curveWeight,target,1-Mathf.Exp(-dt*4f));
        curves.Sample(style,t);
    }
    void Face(float dt,string emotion,string viseme,float level,float t,float wave,float mood,bool relaxed){
        Speech(dt,viseme,level);
        UpdateFaceCurves(dt);
        if(blinkAge>=0){
            blinkAge+=dt;
            if(blinkAge>.205f)blinkAge=-1;
        }else if(relaxed&&Leisure.Current!=3&&Leisure.Current<9&&Leisure.Lids<.035f&&Leisure.Close<.035f&&Leisure.Drowsy<.15f&&(blinkWait-=dt)<=0){
            if(dialogue.DelayBlink){
                blinkWait=.12f;dialogue.BlinkWaited(true);
            }else{
                blinkAge=0;blinkWait=Between(2.7f,5.8f);dialogue.BlinkWaited(false);
            }
        }
        if(Leisure.Lids>.15f||Leisure.Close>.15f)blinkWait=Mathf.Max(.95f,blinkWait);
        float blink=blinkAge<0?0:Pulse(blinkAge/.205f,.35f,.51f);
        if(dialogue.EyeClosure>.01f){
            blink=Mathf.Max(blink,dialogue.EyeClosure);
            blinkWait=Mathf.Max(blinkWait,1.24f);
        }
        float smile=0,wide=0,sad=0,soft=0,tired=0,angry=0,serious=0,mouth=0,open=0;
        float phase=gestureLength>0?gestureAge/gestureLength:0;
        float wink=0,fluster=0;
        float mask=1-t;
        switch(emotion){
            case "开心":case "happy":mouth=.47f;soft=.34f;break;
            case "激动":case "兴奋":mouth=.52f;soft=.55f;wide=.28f;break;
            case "温柔":case "耳语":mouth=.25f;soft=.22f;break;
            case "惊讶":case "surprise":wide=.76f;break;
            case "低沉":case "悲伤":case "sad":sad=.65f;break;
            case "害羞":case "撒娇":soft=.51f;mouth=.29f;break;
            case "生气":angry=.7f;break;
            case "严肃":serious=.55f;break;
            case "困倦":case "无奈":tired=.58f;break;
        }
        mask*=mood;
        wide*=mask;sad*=mask;soft*=mask;tired*=mask;angry*=mask;serious*=mask;
        mouth=Mathf.Max(mouth*mask,.32f*wave*(1-t));
        switch(gesture){
            case "smile":smile=t;mouth+=.22f*t;soft+=.30f*t;break;
            case "smilemouth":smile=t;mouth+=.68f*t;soft+=.56f*t;open=.14f*t;break;
            case "bounce":
                wink=Ramp((phase-.335f)/.05f)*Ramp((.566f-phase)/.07f);
                mouth+=.76f*t;soft+=.62f*t;
                wide+=.37f*t*(1-wink);
                open=.43f*t*Pulse(phase,.34f,.46f);
                smile=.66f*Pulse(Mathf.Clamp01((phase-.58f)/.27f),.28f,.48f);
                blink*=1-wink;
                break;
            case "surprise":wide+=t;open=.39f*t;break;
            case "sad":sad+=t;break;
            case "droop":sad+=t*.72f;tired+=.28f*t;break;
            case "shy":
                fluster=Pulse(Mathf.Clamp01((phase-.42f)/.43f),.22f,.26f);
                smile=.9f*Pulse(Mathf.Clamp01((phase-.16f)/.29f),.28f,.42f);
                soft+=.36f*t;mouth+=.38f*t;wide+=.41f*fluster;
                open=fluster*(.16f+.075f*Sin(phase*8));tired=.21f*t*(1-smile)*(1-fluster);
                break;
            case "glance":wide+=t*.29f;mouth+=t*.27f;break;
        }
        float free=(1-t)*(1-wave)*(1-speechMix)*(string.IsNullOrEmpty(emotion)?1:1-mood);
        blink=Mathf.Max(blink,Leisure.Lids*free);
        tired+=.24f*Leisure.Drowsy*free;
        if(gesture=="bow"){smile+=.92f*t;mouth+=.42f*t;} smile+=Leisure.Close*free;
        mouth+=Leisure.Smile*free;soft+=Leisure.Soft*free;open+=Leisure.Open*free;
        Array.Clear(amount,0,amount.Length);
        float ease=Follow(21,dt);
        // Keep the reference iris size while the upper lid opens.
        amount[3]=wink;
        amount[OpenSmile]=Leisure.Grin*free+.14f*wink*(1-speechMix);
        amount[SmileEyes]=smile;amount[Wide]=wide*.88f+Leisure.Alert*free;amount[Small]=wide*.16f;amount[Heavy]=tired;
        amount[Happy]=soft;amount[Angry]=angry;amount[Serious]=serious;
        amount[Worry]=(gesture=="shy"?.47f*t:0)+.77f*sad+.14f*Leisure.Drowsy*free;amount[Raise]=.37f*wide+Leisure.Raise*free;amount[Lower]=.31f*sad;
        amount[Up]=mouth*(1-.7f*speechMix);amount[Down]=.80f*sad*(1-.8f*speechMix);
        amount[Pout]=.20f*sad*(1-speechMix);
        // Tiny brow/eye react on each voiced syllable onset: the face follows
        // the actual emphasis of the voice instead of holding one still mask.
        float accentGate=dialogue.Voiced?1f:speechMix;
        float accent=speechAccent*accentGate;
        amount[Raise]+=.18f*accent;
        amount[Wide]+=.07f*accent;
        if(emotion=="happy"||emotion=="开心"||emotion=="温柔")amount[SmileEyes]+=.10f*accent;
        for(int i=0;i<amount.Length;i++)face[i]=Mathf.Lerp(face[i],amount[i],ease);
        face[O]=Leisure.Round*free;face[Blink]=blink;face[A]=open*(1-speechMix);
        for(int i=0;i<5;i++)face[A+i]+=lips[i];
        float dash=owner.DashSeconds;
        if(dash>=0&&Presets.Selected<0&&gesture==""){
            float Beat(float center,float width){
                float x=(dash-center)/width;
                return Mathf.Exp(-x*x);
            }
            float focus=Beat(.78f,.35f)+Beat(3.89f,.29f);
            float lift=Beat(1.36f,.32f)+Beat(2.65f,.38f);
            blink=Mathf.Max(blink,.96f*Beat(.84f,.062f),.89f*Beat(3.97f,.071f));
            face[Blink]=blink;
            face[Wide]=Mathf.Max(face[Wide],.24f*lift);
            face[Raise]=Mathf.Max(face[Raise],.31f*lift);
            face[Serious]=Mathf.Max(face[Serious],.34f*focus);
            face[Heavy]=Mathf.Max(face[Heavy],.22f*focus);
            face[Up]=Mathf.Max(face[Up],.24f*Beat(2.25f,.74f)*(1-speechMix));
        }
        Presets.action=Leisure.library;
        float eyeCover=Mathf.Clamp01(Mathf.Max(face[Blink],Mathf.Max(face[SmileEyes],face[Wide]+face[Heavy])));
        eyeCover=Mathf.Max(eyeCover,face[3]);
        float mouthCover=Mathf.Clamp01(Mathf.Max(speechMix,Mathf.Max(face[Up],Mathf.Max(face[Down],open*2.4f+face[OpenSmile]))));
        float browCover=Mathf.Clamp01(face[Happy]+face[Angry]+face[Serious]+face[Worry]+face[Raise]);
        float eyelid=1-blink;
        float vowelSum=0;
        for(int i=A;i<=O;i++)vowelSum+=face[i];
        if(vowelSum>1)for(int i=A;i<=O;i++)face[i]/=vowelSum;
        float eyeBudget=Mathf.Max(1,face[SmileEyes]+face[Wide]+face[Heavy]);
        float voiceGate=dialogue.Voiced?1:speechMix;
        float native=dialogue.NativeWeight(Leisure.library);
        for(int i=0;i<index.Length;i++){
            if(index[i]<0)continue;
            float original=source[i]=skin.GetBlendShapeWeight(index[i]);
            float opacity=i<A?eyeCover:i<Serious?mouthCover:browCover;
            float val=face[i];
            if(i>Blink && i<A)val*=eyelid/eyeBudget;
            float combined=Mathf.Clamp(original*(1-opacity)+100*val,0,100);
            combined=Presets.Apply(i,combined,blink,voiceGate);
            bool lower=i>=A&&i<Serious;
            combined=Mathf.Lerp(combined,original,native*(lower?1-voiceGate:1));
            if(Leisure.library.Excited>0)combined=Presets.Excitement(i,combined,blink,voiceGate,Leisure.library.Excited*dialogue.NativeGain*dialogue.CheerGain);
            if(dialogue.Active)combined=dialogue.Morph(Presets,i,combined,blink,native);
            if(curveWeight>0&&(i<11||i>=Serious))
                combined=Mathf.Clamp(combined+curves.Delta[i]*curveWeight*.55f,0,100);
            if(dialogue.Voiced&&i==Blink)combined=Mathf.Max(combined,blink*100);
            // Final writes of all 15 lower-face morphs come from audio alone.
            // Zero amplitude (including inter-word silence) must remain zero.
            if(dialogue.Voiced&&lower)combined=i<=O?100*lips[i-A]:0;
            if(haveFace&&relaxed&&i!=Blink&&!(lower&&voiceGate>.03f)&&!(i<A&&blink>.03f)){
                float rate=i>=Serious?8.2f:i>=A?11f:15f;
                if(dialogue.Active)rate=dialogue.Interrupted?13f:i>=Serious?10.5f:14f;
                combined=Mathf.Lerp(visible[i],combined,1-Mathf.Exp(-rate*dt));
            }
            visible[i]=combined;
            if(Mathf.Abs(combined-original)>.005f)skin.SetBlendShapeWeight(index[i],combined);
        }
        corners.Apply(dt,dialogue,lips[2]+lips[4],lips[0],visible[Up]+visible[Down]+visible[22]);
        details.Apply(Presets.Selected,dt,blink,voiceGate,face[Up],face[Wide],face[Worry],Leisure.library,dialogue,Presets);
        Leisure.library.Face(voiceGate,dialogue.NativeGain);
        owner.SampleRelaxFace(voiceGate,Presets.Selected<0);
        details.FinishFace(dt,relaxed,native,voiceGate,blink,dialogue.Voiced);
        haveFace=relaxed;captured=true;
        // The envelope already smoothed these five targets.
        for(int i=A;i<=O;i++)face[i]=0;
    }
    void Body(float dt,int mode,Vector2 gaze,string emotion,float mood,float k,float a,float wave){
        glanceWait-=dt;
        if(glanceWait<=0){glanceWait=Between(1.8f,4.9f);roam=new Vector2(Between(-3,3),Between(-1.8f,1.6f));}
        float mix=mode>=4?0:(.22f+.78f*idleMix)*(1-.91f*Leisure.Attention);
        focus=Vector2.Lerp(focus,Gaze?Vector2.ClampMagnitude(gaze,1)*mix:Vector2.zero,Follow(4,dt));
        pupils=Vector2.Lerp(pupils,EyeRoam?roam*mix+Leisure.Look:Vector2.zero,Follow(14,dt));
        headSway=Mathf.Lerp(headSway,Sway&&mode<4?idleMix*(Leisure.Current>=10?1-Leisure.Attention:1):0,Follow(6,dt));
        Vector3 target=Vector3.zero, lean=Vector3.zero;
        float y=0;
        switch(gesture){
            case "nod": target.x=11*Sin(k*1.6f);break;
            case "bow":
                // The model faces -Z. Distribute the bend above the pelvis to keep feet planted.
                float strength=(automatic?.55f:1f)*(mode==1||mode==2?.68f:1f);
                float prep=Pulse(Mathf.Clamp01(k/.205f),.49f,.51f);
                float recover=Pulse(Mathf.Clamp01((k-.78f)/.22f),.43f,.57f);
                float bend=strength*(BowArc(k,0)-.056f*prep-.034f*recover);
                if(waistBow)waistBow.Rotate(root.right,-17f*bend,Space.World);
                if(midBow)midBow.Rotate(root.right,-5f*strength*BowArc(k,.016f),Space.World);
                spine.Rotate(root.right,-4f*strength*BowArc(k,.032f),Space.World);
                if(head)head.Rotate(root.right,-strength*(4.8f*BowArc(k,.047f)+1.55f*BowArc(k,-.052f)),Space.World);
                break;
            case "sway": lean.z=5*Sin(k);target.z=-3*Sin(k);break;
            case "bounce":break;
            case "shy":break;
            case "lookAround": target.y=17*Sin(k);break;
            case "surprise": target.x=-9;lean.x=-3;break;
            case "shift":lean.z=3.7f;target.z=-3;break;
            case "glance":target.y=-16;break;
            case "shake":target.y=12*Sin(2*k);break;
            case "sad":case "droop": target.x=10;lean.x=5;break;
            case "smilemouth":target.z=6;break;
        }
        float gain=a*(mode==1||mode==2?.68f:1);
        float smooth=Follow(13,dt);
        hop=Mathf.Lerp(hop,y*gain,smooth);
        trunk=Vector3.Lerp(trunk,lean*gain,smooth);
        tilt=Vector3.Lerp(tilt,target*gain+new Vector3(-2,0,5)*wave,smooth);
        root.localPosition+=Vector3.up*hop;
        if(spine)spine.Rotate(trunk+new Vector3(1.1f*Mathf.Sin(time*1.4f),0,1.3f*Mathf.Sin(time*.7f))*headSway*(mode==0?.33f:1)*dialogue.MotionGain);
        Vector3 look=new Vector3(focus.y*6,-focus.x*11,0);
        if(dialogue.Active){
            look*=dialogue.HeadGain;
            if(EyeRoam&&Sway)look+=new Vector3(dialogue.Head.y,dialogue.Head.x,0);
        }
        if(neck)neck.Rotate(look*.35f,Space.Self);
        if(head)head.Rotate(tilt+look*.65f+new Vector3(-.9f*Mathf.Sin(time*1.4f),3*Mathf.Sin(time*.65f),0)*headSway*dialogue.HeadGain);
        Vector3 eyes=new Vector3(focus.y*3+pupils.y,Presets.Gaze(-focus.x*4+pupils.x),0);
        var lookClip=Leisure.library;
        if(lookClip.Key==88||lookClip.Key==91){
            float u=lookClip.Phase;
            float follow=Mathf.SmoothStep(0,1,u/.12f)*Mathf.SmoothStep(0,1,(.90f-u)/.17f);
            eyes.y=Mathf.Lerp(-focus.x*4+pupils.x,(lookClip.Key==88?-12:12)*follow,lookClip.PairWeight);
        }
        if(dialogue.Active&&EyeRoam){
            float follow=1-Mathf.Clamp01(dialogue.Eyes.magnitude*.063f);
            eyes.x=Mathf.Clamp(eyes.x*follow+dialogue.Eyes.y,-8.5f,8.5f);
            eyes.y=Mathf.Clamp(eyes.y*follow+dialogue.Eyes.x,-16,16);
        }
        eyes*=1-dialogue.NativeWeight(Leisure.library);
        // Resolve cursor, preset and intentional acting together before rotating either eye.
        bool bound=dialogue.Active&&lookClip.Key!=88&&lookClip.Key!=91;
        var targetLook=new Vector2(eyes.x,eyes.y);
        if(bound){
            var unit=Vector2.ClampMagnitude(new Vector2(eyes.x/4.2f,eyes.y/7.4f),1);
            targetLook=new Vector2(unit.x*4.2f,unit.y*7.4f);
        }
        if((bound||settlingLook)&&mode==0&&dt<.15f)
            lastSpeechLook=Vector2.MoveTowards(lastSpeechLook,targetLook,dt*52);
        else lastSpeechLook=targetLook;
        settlingLook=bound||(targetLook-lastSpeechLook).sqrMagnitude>.0001f;
        eyes.x=lastSpeechLook.x;eyes.y=lastSpeechLook.y;
        if(lEye)lEye.Rotate(eyes);if(rEye)rEye.Rotate(eyes);
    }
    void Wave(float weight){
        if(!arm||!elbow||!wrist)return;
        var hand=Quaternion.LookRotation(Vector3.back,new Vector3(.16f*Sin(1.65f*waveTime),1,0));
        var upper=Quaternion.FromToRotation(upperDir,new Vector3(-.90f,-.40f,-.56f))*bindUpper;
        var lower=Quaternion.FromToRotation(lowerDir,new Vector3(-.34f+.29f*Sin(1.65f*waveTime),1,-.34f))*bindLower;
        var low=elbow.rotation;var palm=wrist.rotation;
        arm.rotation=Quaternion.Slerp(arm.rotation,root.rotation*upper,weight);
        elbow.rotation=Quaternion.Slerp(low,root.rotation*lower,weight);
        if(handBasis!=default(Quaternion))wrist.rotation=Quaternion.Slerp(palm,root.rotation*hand*handBasis,weight);
        for(int i=0;i<fingers.Length;i++)fingers[i].localRotation=Quaternion.Slerp(fingers[i].localRotation,openHand[i],weight);
    }
}










