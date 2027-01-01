using UnityEngine;
using System.Collections.Generic;

sealed partial class LeisureLibrary {
    // Variants share one slot so conversation gestures cannot crowd out quiet poses.
    internal static readonly int[][] Groups={
        new[]{24,25,49,622},new[]{28},new[]{37},new[]{40,41},new[]{59},new[]{62},
        new[]{68},new[]{88,91},new[]{94},new[]{99},new[]{105},new[]{108},new[]{114,175},
        new[]{117,178},new[]{124,136,602},new[]{142,147},new[]{148,149},new[]{186,616},
        new[]{222,223,224},new[]{29,31,150,152,154},
        new[]{35},new[]{65},new[]{82},new[]{102},new[]{38},new[]{39},new[]{72},new[]{139},new[]{144},new[]{190},new[]{201,208},new[]{286},new[]{287},new[]{289},new[]{501,503,504,505},
        new[]{605},new[]{608},new[]{609},new[]{610},new[]{612,613},new[]{619},new[]{625},new[]{626},new[]{627}};
    internal static readonly int[] WandIds={501,503,504,505,506,507,508,509,510,511};
    internal static readonly string[] WandNames={"斜持法杖","举杖眺望","浮空展杖","持杖小憩","装备展示","双手横杖","斜杖侧望","掩唇持杖","翘腿远望","悬杖浮游"};
    readonly Gilberta pet;
    readonly System.Random rng;
    readonly List<int> bag=new List<int>();
    readonly Dictionary<int,PetDance> cache=new Dictionary<int,PetDance>();
    readonly Dictionary<Transform,Quaternion> bind=new Dictionary<Transform,Quaternion>();
    struct Channel {public string name;public float influence;public Transform node;public Quaternion rest;public Quaternion[] keys;}
    readonly List<Channel> channels=new List<Channel>();
    readonly int[] variants=new int[idleGroups.Length];
    internal float Blush {get;private set;}
    readonly Dictionary<int,RelaxAlphaFace> faces=new Dictionary<int,RelaxAlphaFace>();
    RelaxAlphaFace native;
    SpeechStages.StrokeSample expressionJoin;
    internal bool HasNativeFace=>native!=null;
    internal float NativeWeight {get;private set;}
    internal void Face(float speech,float autoWeight){
        if(autoWeight>0&&native!=null)native.Apply(Team?PoseFrame():age*sampleRate,NativeWeight*autoWeight*(1-.52f*Excited),speech,expressionJoin);
        else native?.Apply(-1,0,0);
    }
    void ClearFace(){expressionJoin=default;first=last=-1;PairWeight=Reaction=0;native?.Apply(-1,0,0);native=null;NativeWeight=0;}
    readonly Dictionary<int,float[]> pacing=new Dictionary<int,float[]>();
    float[] pace;
    static float Budget(string key){
        if(key.StartsWith("上半身"))return 3.2f;
        if(key=="頭"||key=="首")return 4.8f;
        if(key.StartsWith("肩"))return 6;
        if(key.StartsWith("腕")||key.StartsWith("ひじ"))return 8f;
        return key.StartsWith("手首")?11.5f:16;
    }
    // Smooth in rotation space, leaving first and last source poses intact.
    float sampleRate;
    bool StudioBody=>Team||id==609||id==625||id==626||id==627||id==506;
    static float[] Prepare(PetDance clip,int id){
        int n=clip.count;
        var curve=new float[n];
        if(id==627||IsTeamStaff(id)){
            // The joined start, loop and end already share the source clock and poses.
            for(int i=0;i<n;i++)curve[i]=1;
            return curve;
        }
        var cost=new float[n];
        Quaternion[] src=new Quaternion[n];
        foreach(var pair in clip.tracks){
            var q=pair.Value;float budget=Budget(pair.Key);
            // The source turns on both feet. On planted feet keep lean, remove the full revolution.
            if(pair.Key=="上半身"&&(id==33||id==614)){
                for(int i=0;i<n;i++){
                    var raw=q[i];
                    var twist=new Quaternion(0,raw.y,0,raw.w).normalized;
                    var lean=raw*Quaternion.Inverse(twist);
                    float yaw=2*twist.y*twist.w;
                    q[i]=Quaternion.Slerp(Quaternion.identity,lean,.68f)*Quaternion.AngleAxis(38*yaw,Vector3.up);
                }
            }
            if(id==190&&(pair.Key=="頭"||pair.Key=="首"||pair.Key.EndsWith(".R")))budget*=.73f;
            for(int pass=0;pass<(id==506?9:id==622||id==190?4:2);pass++){
                System.Array.Copy(q,src,n);
                for(int i=1;i<n-1;i++){
                    var centre=Quaternion.Slerp(src[i-1],src[i+1],.5f);
                    float k=Mathf.SmoothStep(.28f,.66f,Mathf.InverseLerp(.4f,7,Quaternion.Angle(centre,src[i])));
                    q[i]=Quaternion.Slerp(src[i],centre,k);
                }
            }
            for(int i=1;i<n;i++)cost[i]=Mathf.Max(cost[i],Quaternion.Angle(q[i-1],q[i])/budget);
        }
        // Let the whole pose anticipate a fast joint by about 160 ms.
        for(int i=0;i<n;i++){
            float stretch=1;
            for(int j=Mathf.Max(1,i-6);j<=Mathf.Min(n-1,i+6);j++){
                float d=(i-j)/6f;
                stretch=Mathf.Max(stretch,1+(cost[j]-1)*Mathf.SmoothStep(0,1,1-Mathf.Abs(d)));
            }
            if(id==504)stretch=Mathf.Max(stretch,1+1.45f*Mathf.SmoothStep(0,1,1-Mathf.Abs(i-201)/10f));
            if(id==504&&i>=120&&i<=165)stretch=Mathf.Min(stretch,2.05f);
            curve[i]=1/Mathf.Min(3.6f,stretch);
            float t=i/(n-1f);
            if(id==102||id==114||id==117 ){
                float begin=id==114?.2f:.145f;
                float end=.78f;
                float hold=Mathf.SmoothStep(0,1,(t-begin)/.085f)*Mathf.SmoothStep(0,1,(end-t)/.085f);
                float factor=id==117?3.8f:2.35f;
                curve[i]*=Mathf.Lerp(1,factor,hold);
            }
            // Retain source timing across the Studio transitions and their facial tracks.
            if(clip.rate==60 && (id==609||id==625||id==506))curve[i]=1;
            if(id==506){
                // Ease the landing impulse after the two equipment cycles.
                float land=Mathf.SmoothStep(0,1,1-Mathf.Abs(i/clip.rate-6.77f)/.51f);
                float recover=Mathf.SmoothStep(0,1,1-Mathf.Abs(i/clip.rate-6.43f)/.36f);
                float launch=Mathf.SmoothStep(0,1,1-Mathf.Abs(i/clip.rate-.39f)/.38f);
                float settleHand=Mathf.SmoothStep(0,1,1-Mathf.Abs(i/clip.rate-7.43f)/.48f);
                curve[i]*=(1-.24f*Mathf.SmoothStep(0,1,1-Mathf.Abs(i/clip.rate-6.34f)/.32f))*(1-.34f*settleHand)*(1-.41f*land)*(1-.32f*recover)*(1-.19f*launch);
            }
            if(id==626){
                // Preserve the route of the casting hand but budget the very
                // fast last wrist sweep in seconds, not in clip frames.
                float release=Mathf.SmoothStep(0,1,(t-.67f)/.15f);
                float fall=Mathf.SmoothStep(0,1,1-Mathf.Abs(i/clip.rate-3.98f)/.35f);
                curve[i]=Mathf.Max(Mathf.Lerp(.76f,.38f,release),curve[i])*(1-.42f*fall);
            }
        }
        return curve;
    }
    int prior=-1,id;
    float age,length,fade,speed;
    bool stopping;
    internal static readonly int[] MenuIds=MakeMenu();
    // Yellow selections in 24.docx. Non-selected clips remain available for manual playback.
    static readonly HashSet<int> selectedIdle=new HashSet<int>{1,2,3,4,5,6,7,8,9,10,28,35,37,39,40,41,49,59,62,65,68,82,88,91,94,99,102,105,108,114,117,124,136,139,142,148,149,175,178,186,190,201,208,222,223,224,286,287,289,501,503,504,505,506,507,508,509,510,511,602,605,608,609,610,612,613,616,619,622,625,626,627};
    internal static bool IsIdle(int key)=>selectedIdle.Contains(key);
    static readonly int[][] idleGroups=FilterGroups();
    static int[][] FilterGroups(){
        var result=new List<int[]>();
        foreach(var group in Groups){
            var allowed=System.Array.FindAll(group,IsIdle);
            if(allowed.Length>0&&allowed[0]!=609)result.Add(allowed);
        }
        return result.ToArray();
    }
    static int[] MakeMenu(){
        var ids=new List<int>(WandIds);
        foreach(var group in Groups)foreach(int key in group)if(!ids.Contains(key))ids.Add(key);
        ids.Sort(WandIds.Length,ids.Count-WandIds.Length,Comparer<int>.Default);
        return ids.ToArray();
    }
    internal int Key=>id;
    internal float Phase=>Playing?Mathf.Clamp01(age/length):0;
    internal int first=-1,last=-1;
    internal float Reaction,PairWeight;
    internal float Excited=>id==208?NativeWeight*Mathf.SmoothStep(0,1,Phase/.33f)*Mathf.SmoothStep(0,1,(1-Phase)/.32f):0;
    void MatchExpression(){
        if(native!=null)return;
        switch(id){
            case 24: first=17; last=60; break; // 左手叉腰 · 自信 → 浅笑
            case 25: first=22; last=61; break; // 右手叉腰 · 得意 → 微笑
            case 28: first=25; last=60; break; // 背手 · 好感 → 浅笑
            case 29: first=61; last=47; break; // 左手交谈 · 微笑 → 疑问
            case 30: first=17; last=29; break; // 左手介绍 · 自信 → 愉快
            case 31: first=60; last=25; break; // 右手讲述 · 浅笑 → 好感
            case 32: first=47; last=61; break; // 右手回应 · 疑问 → 微笑
            case 626: first=58; last=22; break; // 施法 · 认真 → 得意
            case 35: first=25; last=61; break; // 握手 · 好感 → 微笑
            case 37: first=50; last=63; break; // 伸懒腰 · 闭眼休息 → 释然
            case 38: first=76; last=47; break; // 思索交谈 · 静思 → 疑问
            case 39: first=67; last=63; break; // 脚步不稳 · 惊讶 → 释然
            case 40: first=28; last=61; break; // 挥手招呼 · 开心 → 微笑
            case 41: first=29; last=62; break; // 挥手回应 · 愉快 → 甜笑
            case 49: first=17; last=22; break; // 双手叉腰 · 自信 → 得意
            case 52: first=36; last=47; break; // 低头抬眼 · 微眯 → 疑问
            case 55: first=83; last=57; break; // 低头抱臂 · 担忧 → 淡淡忧伤
            case 59: first=25; last=60; break; // 双手相扣 · 好感 → 浅笑
            case 62: first=62; last=30; break; // 双手掩面 · 甜笑 → 眯眼笑
            case 65: first=82; last=32; break; // 晕眩 · 眩晕 → 困扰一
            case 68: first=83; last=58; break; // 握拳鼓劲 · 紧张 → 认真
            case 72: first=25; last=62; break; // 递出礼物 · 好感 → 甜笑
            case 82: first=17; last=61; break; // 自我介绍 · 自信 → 微笑
            case 85: first=73; last=47; break; // 回头张望 · 略惊 → 疑问
            case 88: first=77; last=47; break; // 左顾 · 向左思考 → 疑问
            case 91: first=78; last=16; break; // 右盼 · 侧目思考 → 小心观察
            case 94: first=16; last=47; break; // 看掌心 · 小心观察 → 疑问
            case 99: first=29; last=62; break; // 拍照摆姿 · 愉快 → 甜笑
            case 102: first=58; last=17; break; // 指向 · 认真 → 自信
            case 105: first=50; last=63; break; // 祈愿 · 闭眼休息 → 释然
            case 108: first=49; last=50; break; // 前倾休息 · 放松 → 闭眼休息
            case 111: first=50; last=49; break; // 放松休息 · 闭眼休息 → 放松
            case 114: first=32; last=59; break; // 轻挠脸颊 · 困扰一 → 害羞
            case 117: first=83; last=60; break; // 犹豫后浅笑
            case 124: first=59; last=60; break; // 害羞 · 害羞 → 浅笑
            case 136: first=33; last=59; break; // 对指致歉 · 困扰二 → 害羞
            case 139: first=29; last=61; break; // 上前一步 · 愉快 → 微笑
            case 142: first=73; last=47; break; // 俯身 · 小心观察 → 疑问
            case 144: first=47; last=60; break; // 摊手示意 · 疑问 → 浅笑
            case 147: first=16; last=14; break; // 耳语 · 小心观察 → 坏笑一
            case 148: first=61; last=25; break; // 点头 · 微笑 → 好感
            case 149: first=32; last=60; break; // 摇头 · 困扰一 → 浅笑
            case 150: first=58; last=29; break; // 双手说明 · 认真 → 愉快
            case 151: first=25; last=61; break; // 左手示意 · 好感 → 微笑
            case 152: first=47; last=60; break; // 左手展开 · 疑问 → 浅笑
            case 153: first=29; last=17; break; // 右手示意 · 愉快 → 自信
            case 154: first=60; last=28; break; // 右手展开 · 浅笑 → 开心
            case 160: first=80; last=17; break; // 叉腰挺身 · 傲娇一 → 自信
            case 163: first=47; last=60; break; // 左侧叉腰 · 疑问 → 浅笑
            case 166: first=17; last=29; break; // 右侧叉腰 · 自信 → 愉快
            case 169: first=47; last=78; break; // 侧耳听 · 疑问 → 侧目思考
            case 172: first=60; last=29; break; // 招呼介绍 · 浅笑 → 愉快
            case 175: first=48; last=32; break; // 挠头 · 迷惑 → 困扰一
            case 178: first=76; last=78; break; // 思考 · 静思 → 侧目思考
            case 286: first=73; last=58; break; // 接听 · 略惊 → 认真
            case 287: first=16; last=73; break; // 俯身拾取 · 小心观察 → 略惊
            case 289: first=47; last=29; break; // 轻点 · 疑问 → 愉快
            case 401: first=60; last=28; break; // 点头招呼 · 浅笑 → 开心
            case 402: first=32; last=61; break; // 摇头挥手 · 困扰一 → 微笑
            case 403: first=59; last=30; break; // 挠头掩口 · 害羞 → 眯眼笑
            case 404: first=16; last=17; break; // 看手握拳 · 小心观察 → 自信
            case 405: first=50; last=63; break; // 伸展点头 · 闭眼休息 → 释然
            case 406: first=76; last=22; break; // 思索指向 · 静思 → 得意
            case 407: first=82; last=32; break; // 晕眩摇头 · 眩晕 → 困扰一
            case 408: first=16; last=62; break; // 耳语挥手 · 小心观察 → 甜笑
            case 501: first=36; last=61; break; // 端详法杖 · 微眯 → 微笑
            case 602: first=59; last=60; break; // 羞怯迈步 · 害羞 → 浅笑
            case 603: first=28; last=30; break; // 比耶 · 开心 → 眯眼笑
            case 605: first=73; last=29; break; // 漂浮 · 略惊 → 愉快
            case 606: first=49; last=63; break; // 落座 · 放松 → 释然
        }
    }
    internal bool Playing=>id!=0;
    internal LeisureLibrary(Gilberta p,System.Random random){
        pet=p;rng=random;
        for(int i=0;i<idleGroups.Length;i++)variants[i]=rng.Next(idleGroups[i].Length);
        // A missing nod must not block initialization of unrelated motions.
        var sample=Load(Resources.Load<TextAsset>("MotionData/Leisure/148")?148:29);
        foreach(var key in sample.tracks.Keys){
            var node=p.Bone(key);if(node)bind[node]=pet.LibraryBind(node);
        }
    }
    PetDance Load(int key){
        if(key==610){
            var full=pet.Original610;
            if(!pacing.ContainsKey(key)){
                var rates=new float[full.count];
                for(int j=0;j<rates.Length;j++)rates[j]=1;
                pacing[key]=rates;
                foreach(string name in full.tracks.Keys){
                    var node=pet.Bone(name);if(node)bind[node]=pet.LibraryBind(node);
                }
            }
            return full;
        }
        if(!cache.TryGetValue(key,out var clip)){cache[key]=clip=new PetDance("Leisure/"+key);pacing[key]=Prepare(clip,key);}
        return clip;
    }
    readonly List<int> remaining=new List<int>();
    // The Studio team idles have no entrance or recovery. Keep those
    // outside the source loop, on one clock for face, body and shaft.
    internal static bool IsTeamStaff(int key)=>key>=507&&key<=511;
    bool Team=>IsTeamStaff(id);
    float teamPeriod,teamIntro,teamBody,teamOutro,teamEnd,teamRelease;
    bool teamLast;
    const float TakeUp=1.02f,PutAway=1.10f;
    static float Quiet(float x){
        x=Mathf.Clamp01(x);
        return x*x*x*(10+x*(-15+6*x));
    }
    void SetTeamTime(){
        teamPeriod=length;
        teamIntro=id==511?2.72f:id==507?2.64f:id==510?1.72f:id==508?2.02f:1.94f;
        teamOutro=id==511?2.68f:id==507?2.72f:teamIntro+.15f;
        teamBody=teamPeriod*(HeldArc?2:1);
        teamEnd=(carried?0:TakeUp)+teamIntro+teamBody+teamOutro;
        teamRelease=1;teamLast=false;
        length=teamEnd;
    }
    float TeamClock=>age-(carried?0:TakeUp);
    // Interruptions finish the current grasp and let the arm settle
    // before fading the staff. Do not compress the entire swing into a few frames.
    float RemainingBeat=>Mathf.Clamp01(Mathf.Min(TeamClock/teamIntro,(teamEnd-age)/teamOutro));
    bool HeldArc=>id==507||id==511;
    float ReturnTime=>.69f+RemainingBeat*(id==511?1.58f:1.42f);
    float TeamPresence=>Quiet(teamRelease/(HeldArc?.67f/ReturnTime:.58f))*Mathf.Min(carried?1:Quiet(age/TakeUp),teamLast?Quiet((length-age)/PutAway):1);
    // Beat runs from rest to the start of the native motion, and back to rest.
    internal float StaffBeat {
        get {
            float x=RemainingBeat;
            if(!stopping)return x;
            if(!HeldArc)return x*Quiet((teamRelease-.12f)/.88f);
            float duration=ReturnTime;
            float u=Mathf.InverseLerp(.42f,duration,teamRelease*duration);
            // Linear travel with matched, short ease-in and ease-out ramps.
            const float edge=.16f;
            float amount=u<edge?.5f*u*u/edge:u>1-edge?1-edge-.5f*(1-u)*(1-u)/edge:u-.5f*edge;
            return x*amount/(1-edge);
        }
    }
    float TeamBlend=>id==511?StaffRamp(TeamClock<teamIntro?.12f:.18f,.895f):Mathf.SmoothStep(0,1,StaffBeat);
    float StaffRamp(float a,float b)=>Mathf.SmoothStep(0,1,Mathf.InverseLerp(a,b,StaffBeat));
    float StaffArc(float a,float b,float c)=>StaffRamp(a,b)*(1-StaffRamp(b,c));
    float TeamPart(string part,float value){
        if(!Team)return value;
        bool into=TeamClock<teamIntro;
        if(id==511){
            if(part.StartsWith("足")||part.StartsWith("ひざ")){
                bool raised=part.EndsWith(".R");
                return TeamPresence*StaffRamp(into?(raised?.255f:.32f):(raised?.265f:.18f),into?.87f:raised?.79f:.88f);
            }
            if(part=="首"||part=="頭")return TeamPresence*StaffRamp(into?.08f:.11f,into?.82f:.79f);
            if(part.EndsWith(".L"))return TeamPresence*StaffRamp(into?.09f:.04f,into?.81f:.71f);
            return value;
        }
        float lead=0;
        if(id==507&&!into&&(part.StartsWith("足")||part.StartsWith("ひざ"))&&part.EndsWith(".L"))
            return TeamPresence*StaffRamp(.254f,.947f);
        if(part=="頭"||part=="首")lead=into?.065f:-.053f;
        else if(part.EndsWith(".L")&&(part.StartsWith("手首")||part.StartsWith("ひじ")||part.StartsWith("腕")||part.StartsWith("肩")))
            lead=id==507?-.082f:id==510?.047f:-.030f;
        else if(part.StartsWith("足")||part.StartsWith("ひざ"))
            lead=id==510?-.067f:id==507?-.035f:.023f;
        else if(part=="上半身1"||part=="上半身2")lead=into?.041f:-.018f;
        if(lead==0)return value;
        float x=StaffBeat;
        return TeamPresence*Mathf.SmoothStep(0,1,x+lead*4*x*(1-x));
    }
    float PoseFrame(){
        if(!Team)return Mathf.Min(age*sampleRate,pace.Length-1);
        // Integrate a velocity ramp over the handles. Keep velocity one at
        // both cuts, even if a frame arrives late or the cycle wraps.
        float t=TeamClock-teamIntro;
        const float ramp=.40f;
        if(t<0)t=-.5f*ramp*(1-Mathf.Pow(1+Mathf.Max(-1,t/ramp),2));
        else if(t>teamBody)t=teamBody+.5f*ramp*(1-Mathf.Pow(1-Mathf.Min(1,(t-teamBody)/ramp),2));
        return Mathf.Min(Mathf.Repeat(t,teamPeriod)*sampleRate,pace.Length-1);
    }
    void StepTeam(float dt){
        if(stopping){
            nextStaff=0;pause=0;
            teamRelease=Mathf.Max(0,teamRelease-dt/(HeldArc?ReturnTime:1.45f));
            if(teamRelease<=0)Reset();
            return;
        }
        if(pause>0){
            pause-=dt;
            if(pause<=0){Start(nextStaff,true);ChooseNext();}
            return;
        }
        if(!Keeping&&!teamLast){teamLast=true;length=teamEnd+PutAway;}
        age=Mathf.Min(length,age+dt);
        if(age>=length){
            if(Keeping)pause=5f+3f*(float)rng.NextDouble();
            else Reset();
        }
    }
    int nextStaff;
    float pause,staffTime,seatLead;
    internal float StaffTime=>staffTime;
    bool carried;
    internal bool Linked=>carried||Keeping;
    bool SoloSeat=>id==506&&!carried;
    internal bool Keeping=>nextStaff!=0||SoloSeat;
    internal int PendingStaff=>nextStaff;
    internal void BeginStaff(){
        Start(504);
        // One draw per complete gesture, including the full equipment cycle.
        foreach(int key in WandIds)if(key!=504&&IsIdle(key))remaining.Add(key);
        ChooseNext();
    }
    void ChooseNext(){
        nextStaff=0;
        if(remaining.Count==0||rng.NextDouble()>(id==504?.72:.55))return;
        int k=rng.Next(remaining.Count);
        nextStaff=remaining[k];remaining.RemoveAt(k);
    }
    internal void Reset(){speechClip=null;remaining.Clear();nextStaff=0;carried=false;pause=0;pet.RestStaff();ClearFace();id=0;Blush=0;channels.Clear();}
    internal bool BackView=>pet.BackView;
    internal void Next(){
        if(bag.Count==0)for(int i=0;i<idleGroups.Length;i++)bag.Add(i);
        int k=rng.Next(bag.Count);
        if(bag.Count>1&&bag[k]==prior)k=(k+1)%bag.Count;
        prior=bag[k];bag.RemoveAt(k);
        var choices=idleGroups[prior];if(choices[0]==501){BeginStaff();return;}Start(choices[variants[prior]]);variants[prior]=(variants[prior]+1)%choices.Length;
    }
    internal void Start(int key,bool keep=false){
        speechClip=null;
        if(key==609&&!BackView)return;
        mirrorIdle=directions.Choose(key);
        if(key==627)documentSeed=rng.Next(1,int.MaxValue);
        if(key==609)initialYaw=lastYaw=pet.ViewYaw;
        if(!keep){pet.RestStaff();remaining.Clear();nextStaff=0;}
        if(!keep)staffTime=0;
        seatLead=key==506&&keep?1.27f:0;carried=keep;pause=0;id=key;age=fade=0;stopping=false;
        var clip=Load(id);pace=pacing[id];sampleRate=clip.rate;length=(clip.count-1)/sampleRate;
        if(Team)SetTeamTime();
        // Fade out of the sway before the overhead reach.
        if(id==33)length=98f/clip.rate;
        ClearFace();
        if(!faces.TryGetValue(id,out native)){
            var resource=id==610?"relaxAlphaFace":"Leisure/face"+id;
            if(MotionSource.Has(resource))native=new RelaxAlphaFace(pet,clip.count,resource);
            faces[id]=native;
        }
        MatchExpression();
        speed=.97f+.065f*(float)rng.NextDouble();
        if(id>=608&&id<=624&&native==null)throw new System.IO.InvalidDataException("Missing paired face "+id);
        speed=native!=null?1:Mathf.Min(speed,1);
        if(id==619)speed=length/3.35f;
        if(id==622)speed=length/3.95f;
        if(StudioBody)speed=1;
        if(id==223||id==224)speed=.64f;
        if(id==501||id==503||id==505)speed=id==505?.75f:.82f;
        channels.Clear();
        foreach(var pair in clip.tracks){
            var node=pet.Bone(pair.Key);
            if((id==504||StudioBody)&&node&&!bind.ContainsKey(node))bind[node]=pet.LibraryBind(node);
            if(node&&bind.TryGetValue(node,out var rest))channels.Add(new Channel{name=pair.Key,node=node,rest=rest,keys=pair.Value,influence=Influence(pair.Key)});
        }
    }
    float Influence(string bone){
        if(StudioBody||id==610||id==504)return 1;
        if(!bone.StartsWith("上半身"))return 1;
        if(id==222)return PeaceSpine(bone);
        if(id==139)return .68f;
        switch(id){
            case 603:case 614:case 609:case 606:case 605:case 286:case 287:case 28:case 85:case 88:case 91:return .42f;
            case 33:return .68f;
            case 206:case 622:case 201:case 99:case 124:case 221:case 224:return .72f;
            default:return .94f;
        }
    }
    float initialYaw,lastYaw;
    // Reuse the actual menu tracks; never substitute a fixed rear-hand path.
    internal static bool MenuArms(int key)=>key==28||key==38||key==142||key==602||key==608;
    // 059 starts unfolding near source frame 166. Release pressure before
    // the wrists travel apart, then let their rotations trail the elbows.
    internal bool ReleasingPalms=>id==59&&(stopping||length-age<1.30f);
    float Release59(float start,float finish){
        float remain=Mathf.Min((length-age-finish)/(start-finish),stopping?fade:1);
        return Mathf.SmoothStep(0,1,Mathf.Min(fade,remain));
    }
    internal float PalmOrientation=>Release59(1.14f,.28f);
    internal float Joining=>SpeechPlaying?PalmClosing:!Playing?0:id==59?Release59(1.30f,.56f):Mathf.SmoothStep(0,1,Mathf.Min(fade,Mathf.Min((Phase-.07f)/.16f,(.93f-Phase)/.16f)));
    internal float SourceTime=>age;
    int documentSeed;
    internal float DocumentWeight=>PoseWeight;
    internal void Seek(float fraction){age=length*fraction;fade=1;}
    internal void Step(float dt,bool cancel){
        if(!Playing)return;
        stopping|=cancel||(id==609&&Mathf.Abs(Mathf.DeltaAngle(lastYaw,pet.ViewYaw))>1);
        if(id>=501&&id<=511)staffTime+=dt;
        if(Team){StepTeam(dt);return;}
        if(stopping&&pause>0){
            fade=Mathf.MoveTowards(fade,0,dt*(id==506?.97f:1.42f));
            if(fade<=0)Reset();
            return;
        }
        if(stopping){nextStaff=0;pause=0;}
        if(pause>0){
            pause-=dt;
            if(pause<=0){
                if(SoloSeat){pause=.01f;stopping=true;}
                else{Start(nextStaff,true);ChooseNext();}
            }
            return;
        }
        if(id==506&&seatLead>0&&age==0&&!stopping){
            seatLead=Mathf.Max(0,seatLead-dt);
            return;
        }
        float frame=age*sampleRate;int ix=Mathf.Min((int)frame,pace.Length-2);
        float rate=Mathf.Lerp(pace[ix],pace[ix+1],frame-ix);
        if(id==504){
            // Keep room to catch the shaft, speed up the long display and recovery.
            float spin=Mathf.SmoothStep(0,1,(frame-110)/12)*Mathf.SmoothStep(0,1,(166-frame)/12);
            float catchBeat=Mathf.SmoothStep(0,1,(frame-180)/12);
            rate*=Mathf.Lerp(1.32f,1.09f,Mathf.Max(spin,catchBeat));
            if(Keeping)rate=Mathf.Lerp(rate,.48f,Mathf.SmoothStep(0,1,(frame-201)/6));
        }
        age+=dt*speed*rate*(stopping?Mathf.SmoothStep(0,1,fade):1);
        if(id==609&&!stopping){
            var turn=Load(609).face["yaw"];
            float f=Mathf.Min(age*sampleRate,turn.Length-1);
            int j=Mathf.Min((int)f,turn.Length-2);
            lastYaw=initialYaw-Mathf.Repeat(initialYaw,360)*Mathf.Lerp(turn[j],turn[j+1],f-j);
            pet.TurnToViewer(lastYaw);
        }
        fade=Mathf.MoveTowards(fade,stopping?0:1,dt*(stopping?1.54f:id==506?2.05f:id==609?2.65f:carried?.70f:1.34f));
        if(age>=length&&Keeping){
            age=length;pause=SoloSeat?5.5f:5f+3f*(float)rng.NextDouble();return;
        }
        if(age>=length||stopping&&fade<=0)Reset();
    }
    // Sample exactly the envelope used by Pose, including interrupted
    // actions. A staff pause is still occupied even when the clip has ended.
    float PoseWeight {
        get {
            if(Team)return TeamPresence*TeamBlend;
            float exit=Keeping?(id==504?.69f:1.19f):id==627?1.17f:id==222?1.02f:.95f;
            if(id==619)exit=Mathf.Max(exit,.87f*speed);
            float onset=id==222?Mathf.Min(fade,age/.91f):fade;
            return Mathf.SmoothStep(0,1,Mathf.Min(onset,(length-age)/Mathf.Min(exit,length*.41f)));
        }
    }
    internal float RestShare {
        get {
            if(!Playing||SpeechPlaying)return 1;
            if(Team)return 1-TeamPresence;
            float use=PoseWeight;
            if(id>=501&&id<=511){
                if(pause>0&&stopping)use=Mathf.SmoothStep(0,1,fade);
                else if(!stopping&&(carried||Keeping)){
                    float exit=id==504?.69f:1.19f;
                    float bridge=Mathf.Max(carried?1-Mathf.SmoothStep(0,1,fade):0,Keeping?1-Mathf.SmoothStep(0,1,(length-age)/exit):0);
                    use=Mathf.Clamp01(use+bridge);
                }
            }
            return 1-use;
        }
    }
    internal void Pose(PetIdle idle){
        if(!Playing)return;
        if(SpeechPlaying){PoseSpeech(idle);return;}
        float t=age/length;
        float exit=Keeping?(id==504?.69f:1.19f):id==627?1.17f:id==222?1.02f:.95f;
        float weight=PoseWeight;
        Vector3 support=Team?pet.Bone("足首D.R").position:Vector3.zero;
        float frame=PoseFrame();int i=Mathf.Min((int)frame,pace.Length-2);
        // Spread 059's short drop over the tail using its own shoulder, elbow
        // and wrist endpoints. Keep a small share of the original curved path.
        float lower=id==59?Mathf.Clamp01(1-(length-age)/1.32f):0;
        int clasp=Mathf.Max(0,pace.Length-1-Mathf.RoundToInt(1.32f*sampleRate));
        foreach(var c in channels){
            var q=Quaternion.Slerp(c.keys[i],c.keys[Mathf.Min(i+1,c.keys.Length-1)],frame-i);
            if(lower>0&&(c.name.StartsWith("腕")||c.name.StartsWith("ひじ")||c.name.StartsWith("手首")||c.name.StartsWith("肩"))){
                // Settle into the live, outfit-specific arm pose instead of
                // passing through a wider coat pose then pulling back in.
                var rest=c.node.localRotation;
                float r=c.name.StartsWith("手首")?Mathf.Clamp01((lower-.045f)/.955f):lower;
                var release=Quaternion.Slerp(c.rest*c.keys[clasp],rest,Mathf.SmoothStep(0,1,r));
                var source=Quaternion.Slerp(rest,c.rest*q,weight);
                float shape=Mathf.SmoothStep(0,1,lower/.14f)*.86f;
                c.node.localRotation=Quaternion.Slerp(source,release,shape*Mathf.SmoothStep(0,1,fade));
                continue;
            }
            if(id==504&&pet.WearsKnit&&c.name.StartsWith("足D.")){
                // Ease high hip flexion under the short skirt, retaining the pelvis turn.
                float lift=Mathf.SmoothStep(0,1,(frame-6)/20f)*Mathf.SmoothStep(0,1,(145-frame)/23f);
                q=Quaternion.Slerp(q,Quaternion.identity,.34f*lift);
            }
            c.node.localRotation=Quaternion.Slerp(c.node.localRotation,c.rest*q,TeamPart(c.name,weight)*c.influence);
        }
        float Beat(float center,float width){float x=(t-center)/width;return Mathf.Exp(-x*x)*weight;}
        idle.Attention=.8f*weight;
        float peak=Beat(.49f,.29f);
        if(StudioBody){
            var source=Load(id).root;
            var shift=Vector3.Lerp(source[i],source[i+1],frame-i);
            // Keep the Studio pelvis height and its complete vertical cycle.
            // Only the entry and landing receive an extra lift envelope.
            pet.Model.localPosition=Vector3.Lerp(pet.Model.localPosition,pet.Model.localRotation*shift,weight);
            if(Team){
                bool rise=TeamClock<teamIntro;
                void Move(float dx,float dy,float dz){
                    pet.Model.localPosition+=pet.Model.localRotation*new Vector3(dx,dy,dz)*TeamPresence;
                }
                void Tip(string name,float pitch,float yaw,float roll){
                    var b=pet.Bone(name);
                    if(!b)return;
                    b.Rotate(pet.Model.right,pitch*TeamPresence,Space.World);
                    b.Rotate(pet.Model.up,yaw*TeamPresence,Space.World);
                    b.Rotate(pet.Model.forward,roll*TeamPresence,Space.World);
                }
                if(id==507){
                    // Pass the weight through the standing foot, then look back at the viewer.
                    float load=rise?StaffArc(0,.175f,.398f):StaffArc(0,.191f,.385f);
                    Tip("足D.R",7.4f*load,0,0);
                    Tip("ひざD.R",-14.5f*load,0,0);
                    Tip("足首D.R",6.8f*load,0,0);
                    Tip("足D.L",5*load,0,0);
                    Tip("ひざD.L",-10*load,0,0);
                    float turn=rise?StaffArc(.07f,.475f,.93f):StaffArc(.11f,.52f,.95f);
                    float reach=rise?StaffArc(.25f,.57f,.92f):StaffArc(.03f,.29f,.72f);
                    Move(-.023f*load+(rise?.014f:-.028f)*turn,-.016f*load+(rise?.046f:.037f)*reach,-.008f*turn);
                    Tip("上半身",3.2f*turn,(rise?9f:5f)*turn,(rise?-2.4f:3f)*reach);
                    Tip("上半身2",0,-2.5f*reach,0);
                    Tip("頭",rise?-3.6f*reach:3.2f*load,(rise?-7f:3f)*turn,(rise?-5f:5f)*turn);
                    Tip("肩.L",0,0,3.3f*reach);
                    // Give the passing ferrule space below the brush, leaving its base
                    // on the original attachment. The tip follows through the springs.
                    float clear=rise?StaffArc(.225f,.559f,.939f):StaffArc(.138f,.449f,.827f);
                    Tip("tail_base_M_a__jnt2",-7*clear,0,0);
                    Tip("tail_base_M_a__jnt3",-8*clear,0,0);
                    Tip("tail_base_M_a__jnt4",-6*clear,0,0);
                    // The two locks fall on opposite sides of the shaft. Lead their tips
                    // with the shoulder turn, letting the existing hair simulation settle.
                    float trail=rise?StaffArc(.246f,.542f,.948f):StaffArc(.042f,.486f,.953f);
                    Tip("hair_base_R_a__jnt2",-7*trail,5*trail,-2*trail);
                    Tip("hair_base_R_a__jnt3",-6*trail,3*trail,-2*trail);
                    Tip("hair_base_L_a__jnt2",-6*trail,-2*trail,2*trail);
                    Tip("hair_base_L_a__jnt3",-4*trail,-2*trail,2*trail);
                    if(!rise){
                        // Left hand lets go first. Balance briefly, then gather the wrist by the skirt.
                        float open=StaffArc(.24f,.526f,.872f);
                        float lag=StaffArc(.14f,.422f,.741f);
                        float land=StaffArc(.132f,.31f,.522f);
                        Tip("ひざD.R",-7*land,0,0);
                        Tip("足D.R",3.6f*land,0,0);
                        Tip("上半身",4*land,-10*open,2.6f*lag);
                        Tip("肩.R",0,-6.8f*open,-3.2f*lag);
                        Tip("腕.L",9*open,-8*open,15*open);
                        Tip("ひじ.L",14*lag,4*open,-6*lag);
                        Tip("手首.L",-9*lag,0,10*lag);
                        Tip("頭",-4.3f*open,-7*lag,2.5f*open);
                        
                    }
                }
                if(id==511){
                    // Launch with a shallow dip and a buoyant overshoot. On descent
                    // step off the seat, trail the lifted boot and absorb the landing.
                    float push=rise?StaffArc(.005f,.16f,.31f):StaffArc(.028f,.186f,.358f);
                    float leap=rise?StaffArc(.235f,.595f,.937f):StaffArc(.455f,.755f,.986f);
                    float wave=rise?StaffArc(.13f,.403f,.813f):StaffArc(.055f,.34f,.865f);
                    float follow=rise?StaffArc(.41f,.7f,.97f):StaffArc(.27f,.51f,.86f);
                    Move((rise?.026f:-.037f)*wave-.022f*push,(rise?.126f:.087f)*leap-.019f*push,(rise?-.041f:-.067f)*follow);
                    Tip("上半身",3.7f*push-4*leap, (rise?7f:-5f)*wave,(rise?-4.5f:3.7f)*wave);
                    Tip("上半身2",2.5f*follow,2*push,0);
                    if(pet.WearsKnit){
                        // A little weight on the gripping side lets the shaft clear the pleats.
                        float lean=rise?StaffArc(.477f,.724f,.968f):StaffArc(.362f,.652f,.975f);
                        Tip("上半身",0,0,4.4f*lean);
                        Tip("肩.R",0,0,5.5f*lean);
                        Tip("頭",0,0,-3.1f*lean);
                    }
                    Tip("頭",5.2f*push-5f*leap,(rise?9f:5.5f)*wave-6*follow,(rise?-6:4)*wave);
                    Tip("腕.L",0,-4*follow, (rise?9:5)*wave);
                    Tip("手首.L",3*wave,-6*follow,-5*wave);
                    Tip("足D.R",(rise?10:8)*wave,0,-1.7f*wave);
                    Tip("ひざD.R",(rise?-20:-17)*wave,0,0);
                    Tip("足D.L",6*follow,0,2.4f*follow);
                    Tip("ひざD.L",-11*follow,0,0);
                    if(!rise){
                        float settle=StaffArc(.041f,.197f,.414f);
                        Tip("足D.L",6.4f*settle,0,0);
                        Tip("ひざD.L",-12*settle,0,0);
                        Tip("足首D.L",5.2f*settle,0,0);
                        Tip("肩.R",0,6*follow,4*settle);
                        float clear=StaffArc(.171f,.407f,.714f);
                        Tip("tail_base_M_a__jnt2",-5*clear,0,0);
                        Tip("tail_base_M_a__jnt3",-6*clear,0,0);
                        Tip("頭",2.7f*StaffArc(0,.121f,.349f),0,-3.7f*settle);
                    }
                    if(rise){
                        float clear=StaffArc(.17f,.467f,.793f);
                        Tip("tail_base_M_a__jnt2",-5*clear,0,0);
                        Tip("tail_base_M_a__jnt3",-6*clear,0,0);
                        
                    }
                }
            }
            if(id==627&&frame>265&&frame<475){
                float phase=(frame-265)/210f;
                var arc=SpeechStages.DocumentArc(phase,1,documentSeed);
                var delayed=SpeechStages.DocumentArc(phase-.023f,1,documentSeed);
                idle.DocumentHand(arc,delayed.fold,.96f*weight);
            }
        }
        if(id>=501&&id<=511){
            if(id==504){
                var path=Load(504).root;
                var offset=Vector3.Lerp(path[i],path[i+1],frame-i);
                if(pet.WearsKnit)offset.y+=.11f*Mathf.SmoothStep(0,1,(frame-6)/20f)*Mathf.SmoothStep(0,1,(145-frame)/23f);
                pet.Model.localPosition+=pet.Model.localRotation*offset*weight;
            }
            if(id==503)idle.LibraryStep(id==503?-1:1,Beat(.48f,.32f),Beat(.56f,.23f),.042f,.004f);
            if(id==501||id==503||id==505){
                // Borrow only the free arm. Face and staff hand stay on the source clock.
                var donor=Load(id==501?49:id==503?152:29);
                float gesture=id==501?Beat(.48f,.31f):id==503?Beat(.63f,.19f):Beat(.37f,.21f);
                float sample=(donor.count-1)*Mathf.SmoothStep(.24f,.72f,t);
                int k=(int)sample;
                foreach(var c in channels){
                    if(!c.name.EndsWith(".L")||!donor.tracks.TryGetValue(c.name,out var keys))continue;
                    if(c.name.Contains("足")||c.name.Contains("ひざ")||c.name.Contains("つま先"))continue;
                    var pose=Quaternion.Slerp(keys[k],keys[Mathf.Min(k+1,keys.Length-1)],sample-k);
                    c.node.localRotation=Quaternion.Slerp(c.node.localRotation,c.rest*pose,gesture*.91f);
                }
                void Tilt(string bone,float x,float y,float z){
                    var node=pet.Bone(bone);if(node)node.Rotate(x,y,z,Space.Self);
                }
                if(id==501){
                    float study=Beat(.36f,.19f),answer=Beat(.71f,.13f);
                    idle.LibraryStep(1,peak,Beat(.49f,.22f),.046f,.009f);
                    Tilt("上半身2",-6*peak,8*study,4*peak);
                    Tilt("頭",-13*study+4*answer,18*study-6*answer,-9*peak);
                    Tilt("腕.R",0,5*peak,-9*peak);
                    idle.Look+=new Vector2(-3,-3)*study;
                    idle.Lids+=.88f*Beat(.57f,.045f);idle.Smile+=.46f*answer;
                }else if(id==503){
                    float scan=Beat(.28f,.16f)-Beat(.64f,.18f);
                    Tilt("上半身2",4*peak,11*scan,-4*gesture);
                    Tilt("頭",7*peak,17*scan,6*gesture);
                    Tilt("手首.L",6*gesture,0,12*gesture);
                }else{
                    float rest=Beat(.62f,.23f);
                    idle.LibraryStep(-1,peak,Beat(.42f,.19f),-.053f,.024f*rest);
                    Tilt("上半身2",-5*rest,-8*gesture,-7*rest);
                    Tilt("頭",-8*rest+4*gesture,11*gesture,12*rest);
                    Tilt("腕.R",0,-6*gesture,6*rest);
                }
            }
            float bridge=stopping?0:Mathf.Max(carried?1-Mathf.SmoothStep(0,1,fade):0,Keeping?1-Mathf.SmoothStep(0,1,(length-age)/exit):0);
            bool raising=carried&&fade<1&&!stopping;
            if(pause>0&&stopping)bridge=Mathf.SmoothStep(0,1,fade);
            if(Team){
                bridge=TeamPresence*(1-TeamBlend);
                raising=TeamClock<teamIntro;
            }
            float load=bridge+(raising?-1:1)*.40f*bridge*(1-bridge);
            if(id==506&&carried&&seatLead>0){
                float release=1-Mathf.SmoothStep(0,1,seatLead/1.27f);
                float reach=Mathf.Sin(Mathf.PI*release);reach*=reach;
                pet.Bone("上半身2").Rotate(2*reach,6*reach,-2*reach);
                pet.Bone("頭").Rotate(6*reach,-7*reach,2*reach);
            }
            if(id==506&&Keeping&&!stopping){
                float glance=Mathf.SmoothStep(0,1,(age-8.38f)/.72f)*(1-Mathf.SmoothStep(0,1,(age-9.96f)/.79f));
                float reach=Mathf.SmoothStep(0,1,(age-9.03f)/.86f)*(1-Mathf.SmoothStep(0,1,(age-10.12f)/.8f));
                pet.Bone("頭").Rotate(4*glance,8*glance,-2*glance);
                pet.Bone("上半身2").Rotate(1.4f*reach,4*reach,-2.4f*reach);
                pet.Bone("肩.R").Rotate(0,-3*reach,2*reach);
            }
            if(bridge>0){
                float breath=Mathf.Sin(staffTime*1.65f);
                float sway=Mathf.Sin(staffTime*1.12f);
                float bend=4*bridge*(1-bridge);
                idle.LibraryStep(-1,load*(.37f+.23f*sway)+.16f*bend,0,0,.003f+.018f*bend,Team?Quiet((1-bridge)/.8f):0);
                pet.Bone("上半身1").Rotate(-2.5f*bend,0,-1.8f*bend);
                pet.Bone("肩.R").Rotate(0,0,(raising?3f:-2f)*bend);
                pet.Bone("上半身2").Rotate(0,4*bridge,bridge*(1.5f+.6f*breath+1.7f*sway));
                pet.Bone("頭").Rotate(bridge*breath,-3*bridge,-2*bridge);
            }
            if(Team){
                pet.TeamFloor(id,id==511?TeamPresence*Mathf.SmoothStep(0,1,StaffBeat):weight,support);
                pet.DisplayStaff(id,frame,weight,bridge,raising);
                NativeWeight=native!=null?weight:0;
                Blush=0;
                return;
            }
            if(id==506)pet.EquipStaff(frame,seatLead,weight,bridge,carried,Keeping,stopping?Mathf.SmoothStep(0,1,fade):1);
            else pet.DisplayStaff(id,frame,weight,bridge,raising);
        }
        NativeWeight=native!=null?Mathf.SmoothStep(0,1,Mathf.Min(fade*1.13f,(length-age)/Mathf.Min(.76f,length*.31f))):0;
        int side=(id==88||id==40||id==139||id==99||id==175)?1:-1;
        if(first>=0){
            PairWeight=weight;
            float cue=id==501?.56f:id==37||id==105||id==111?.64f:id==39?.39f:.5f;
            if(id>=401&&id<=408)cue=id==401?.55f:id==403?.62f:id==402?.66f:id==406?.68f:.72f;
            Reaction=Mathf.SmoothStep(0,1,Mathf.InverseLerp(cue-.14f,cue+.14f,t));
        }
        float step=Beat(.54f,.245f);
        if(id==108)Reaction=Mathf.SmoothStep(0,1,(t-.035f)/.115f)*Mathf.SmoothStep(0,1,(.92f-t)/.13f);
        if(id==142){
            Reaction=Mathf.SmoothStep(0,1,(t-.14f)/.22f);
            idle.Alert+=.46f*Beat(.26f,.14f);idle.Raise+=.65f*peak;
            pet.Bone("頭").Rotate(0,0,-7*peak);
        }
        if(id==190){
            float settle=Beat(.48f,.34f);
            idle.LibraryStep(-1,settle,Beat(.31f,.21f),.024f,.012f);
        }
        if(id==62){
            float lift=Beat(.36f,.069f)+.78f*Beat(.51f,.065f)+.38f*Beat(.65f,.085f);
            float cover=Beat(.46f,.35f);
            Reaction=Mathf.Clamp01(.24f*cover+.83f*lift);
            pet.Bone("上半身2").Rotate(-3.6f*lift,0,2*cover);
            pet.Bone("頭").Rotate(-3*lift+2*Beat(.76f,.16f),0,-4*cover);
            foreach(var suffix in new[]{".L",".R"}){
                var sign=suffix==".L"?1:-1;
                pet.Bone("肩"+suffix).Rotate(0,0,sign*2.2f*lift);
            }
        }
        if(id==28)idle.SupportTurn(weight);
        else if(id==139||id==222)idle.SupportedPose(id,age,length,weight);
        else if(id==144||id==289||id==99||id==88||id==91||id==40||id==41||id==224||id==72)
            idle.LibraryStep(side,Beat(.46f,.32f),step,.049f,0);
        if(id==124||id==136||id==62||id==105||id==52||id==55)
            idle.LibraryStep(side,peak,Beat(.44f,.21f),-.026f,.032f);
        if(id==39||id==287||id==142)
            idle.LibraryStep(side,peak,0,0,.058f);
        if(id==610){
            var take=pet.Original610;
            var src=Vector3.Lerp(take.root[i],take.root[i+1],frame-i);
            pet.Model.localPosition=Vector3.Lerp(pet.Model.localPosition,pet.Model.localRotation*src,weight);
            Blush=0;return;
        }
        if(id==506||id==627){Blush=0;return;}
        if(id>=601){
            float settle=Beat(.51f,.32f),toe=Beat(.53f,.205f);
            switch(id){
                case 601:case 602:case 604:
                    idle.LibraryStep(id==602?1:-1,settle,toe,-.034f,.033f);
                    Blush=.51f*settle;idle.Look+=new Vector2(1,-1.7f)*peak;
                    idle.Lids=.81f*Beat(.32f,.05f);idle.Smile+=.32f*Beat(.68f,.2f);break;
                case 603:case 605:
                    idle.LibraryStep(1,settle,toe,.063f,.008f);idle.Close+=.65f*Beat(.57f,.13f);
                    idle.Smile+=.55f*peak;idle.Raise+=.19f*Beat(.27f,.13f);break;
                case 606:case 607:
                    idle.LibraryStep(-1,settle,toe,.032f,.045f);idle.Look+=Vector2.down*peak;idle.Smile+=.22f*peak;break;
                case 608:case 611:case 619:
                    idle.LibraryStep(-1,settle,Beat(.45f,.19f),-.019f,.009f);break;
                case 609:case 625:case 626:break;
                case 622:
                    // The shoulder starts the gesture, then the head follows the settling wrist.
                    float lead=Beat(.32f,.20f),release=Beat(.72f,.20f);
                    idle.LibraryStep(-1,.76f*lead+.41f*release,0,0,.008f);
                    pet.Bone("上半身2").Rotate(-3*lead,6*lead-3*release,-3*lead+2*release);
                    pet.Bone("肩.L").Rotate(0,-4*lead,3*Beat(.39f,.18f));
                    pet.Bone("頭").Rotate(3*Beat(.46f,.16f)-2*release,-4*lead,5*Beat(.54f,.22f));
                    break;
                case 616:break;
                case 612:case 614:case 618:case 621:case 624:
                    idle.LibraryStep(1,settle,toe,.054f,.012f);break;
                default:idle.LibraryStep(-1,settle,toe,.036f,.003f);break;
            }
            return;
        }
        if(native!=null){Blush=0;return;}
        if(id>=401&&id<=408){
            float second=id==401?.65f:id==402?.76f:id==403?.72f:id==404?.81f:id==405?.87f:id==406?.78f:id==407?.89f:.86f;
            float answer=Beat(second,.115f);
            float lead=Beat(second-.13f,.105f);
            idle.Raise+=.32f*lead;
            idle.Smile+=answer*(id==407?.08f:.49f);
            idle.Look+=new Vector2(id==406?2:-1,-.6f)*lead;
            idle.Lids=.84f*Beat(second-.15f,.024f);
            if(id==403){Blush=.48f*answer;idle.Close+=.54f*answer;}
            if(id==407)idle.Round+=.18f*lead;
            if(id==405)idle.Close+=.7f*Beat(.29f,.13f);
            idle.LibraryStep(id%2==0?1:-1,Beat(second-.05f,.18f),answer,id==403?-.021f:.031f,id==403?.021f:.004f);
        }
        Blush=(id==124||id==136?.62f:id==62||id==186?.31f:0)*peak;
        idle.Smile+=.15f*peak;
        switch(id){
            case 40:case 41:case 99:case 186:case 33:
                idle.Smile+=.51f*peak;idle.Raise+=.34f*Beat(.29f,.15f);
                idle.Close+=.63f*Beat(.59f,.105f);idle.Open+=.12f*Beat(.38f,.12f);break;
            case 62:
                idle.Smile+=.72f*peak;idle.Soft+=.34f*peak;
                idle.Open+=.15f*Beat(.4f,.16f);
                Blush=.49f*Beat(.5f,.31f);
                break;
            case 114:case 124:case 136:case 175:
                idle.Smile+=.33f*peak;idle.Soft+=.32f*peak;idle.Look+=new Vector2(1.6f,-1.1f)*peak;
                idle.Lids=.8f*Beat(.42f,.055f);break;
            case 108:
                idle.Close+=Reaction*weight;idle.Smile+=.17f*peak;break;
            case 37:case 111:case 105:
                idle.Close+=.87f*Beat(.48f,.19f);idle.Smile+=.23f*Beat(.7f,.19f);break;
            case 68:
                Reaction=Mathf.SmoothStep(0,1,(t-.48f)/.32f);
                idle.Alert+=.46f*Beat(.29f,.15f);
                idle.Round+=.11f*Beat(.24f,.12f);Blush=.28f*peak;break;
            case 94:case 117:case 178:case 27:
                idle.Look+=new Vector2(-1,-1.8f)*peak;idle.Raise+=.24f*Beat(.62f,.16f);break;
            case 52:case 55:case 38:
                idle.Look+=new Vector2(1,-2)*peak;idle.Lids=.8f*Beat(.28f,.062f);idle.Smile+=.28f*Beat(.74f,.13f);break;
            case 72:case 139:case 144:case 289:
                idle.Smile+=.44f*peak;idle.Raise+=.38f*Beat(.36f,.12f);break;
            case 39:case 287:case 603:case 614:case 609:case 606:case 605:case 286:
                idle.Alert+=.48f*Beat(.35f,.11f);idle.Round+=.14f*peak;break;
            default:idle.Raise+=.14f*peak;break;
        }
    }
}





