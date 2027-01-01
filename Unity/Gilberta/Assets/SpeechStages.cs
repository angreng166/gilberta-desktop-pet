using UnityEngine;
using System.Collections.Generic;

// Local 30 Hz frames. Only verified speech gestures use pose bridges.
internal struct SpeechStages {
    internal enum Kind { Whole, Stroke, Hold, Sway }
    internal Kind Mode;
    internal int First,Left,Right,Last;
    internal float Enter,Exit,Period;
    internal SpeechStages(Kind kind,int a,int b,int c,int d,float rise,float fall,float period=0,bool offer=false){
        Mode=kind; First=a;Left=b;Right=c;Last=d; Enter=rise;Exit=fall;Period=period;ShortOffer=offer;
    }
    static readonly Dictionary<int,SpeechStages> All=new Dictionary<int,SpeechStages>();
    static void Add(SpeechStages s,params int[] ids){foreach(int k in ids)All.Add(k,s);}
    static void Stroke(int a,int b,int c,int d,float x,float y,float p,params int[] ids){
        Add(new SpeechStages(Kind.Stroke,a,b,c,d,x,y,p),ids);
    }
    static void Hold(int a,int b,int c,int d,float x,float y,params int[] ids){
        Add(new SpeechStages(Kind.Hold,a,b,c,d,x,y),ids);
    }
    static void Whole(int id,float seconds,float mark,float settle){
        // Library excerpts are mapped back to the actual source frame in SampleSpeech.
        // Procedural beats use their own 30 Hz display time.
        int n=Mathf.RoundToInt(seconds*30);
        Add(new SpeechStages(Kind.Whole,0,Mathf.RoundToInt(n*mark),Mathf.RoundToInt(n*settle),n,seconds*mark,seconds*(1-settle)),id);
    }
    static SpeechStages(){
        Stroke(0,78,111,186,1.99f,2.03f,1.06f,3);      // One continuous brush, one or two finger sweeps.
        Whole(4,5.6f,.355f,.742f);
        Whole(5,2.90f,.32f,.67f);
        Add(new SpeechStages(Kind.Sway,0,19,94,114,.64f,.68f,2.5f),6);
        Whole(7,3.80f,.329f,.662f);
        Whole(11,3.85f,.249f,.774f);
        Whole(12,2.30f,.43f,.577f);
        Whole(13,2.22f,.255f,.734f);
        // Give the elbow time to clear the waist. Both palms pass through 66–80.
        Stroke(34,60,99,125,1.14f,1.34f,1.68f,24);
        Stroke(34,59,98,125,1.17f,1.37f,1.72f,25);
        Stroke(4,79,142,181,2.06f,1.52f,2.12f,28);
        Add(new SpeechStages(Kind.Stroke,21,46,67,91,1.14f,1.12f,1.15f,true),29);
        Add(new SpeechStages(Kind.Stroke,21,45,66,91,1.16f,1.15f,1.18f,true),31);
        Stroke(8,19,34,78,1.12f,1.83f,1.07f,35);
        Whole(37,5.73f,.308f,.716f);
        Stroke(12,45,59,99,1.37f,1.34f,1.09f,38);
        Stroke(28,44,53,64,1.15f,1.10f,1.08f,40);
        // Forward greeting. F18 and F28 are the same wrist reversal.
        // F38 still has a bent elbow. Let the source lower it to rest.
        Stroke(0,18,28,55,.91f,1.15f,.88f,41);
        Hold(5,44,158,204,1.25f,1.48f,49);
        Hold(0,37,155,204,1.34f,1.59f,59);
        Hold(0,36,168,219,1.39f,1.55f,62);
        Hold(4,58,190,252,1.72f,1.84f,65);
        Hold(0,38,146,200,1.27f,1.62f,68);
        Hold(0,41,103,148,1.34f,1.43f,72);
        Hold(0,38,122,171,1.31f,1.58f,82);
        Hold(0,52,106,166,1.53f,1.37f,99);
        Hold(0,46,162,204,1.41f,1.43f,102);
        Hold(0,53,186,254,1.61f,1.96f,105);
        // Only speech playback overlaps held keys on two advancing tracks.
        // 114: 109–129 over 179–199. 136: 62–78 over 155–171.
        // The final poses remain source 264 and 217, respectively.
        Stroke(10,58,109,264-70,1.54f,1.94f,1.22f,114);
        // The outer hold is one-way. Only the unweighted wrist turn may repeat.
        Hold(13,64,325,395,1.99f,2.12f,117);
        Hold(0,43,182,234,1.45f,1.62f,124);
        // Finger minima 36/49/61 delimit two openings. Exclude the dead band after 65.
        Stroke(5,36,62,217-93,1.21f,1.46f,1.18f,136);
        Hold(0,54,220,287,1.39f,1.55f,139);
        Hold(0,74,186,270,2.14f,2.27f,142);
        Stroke(9,70,124,231,1.59f,1.36f,1.61f,144);
        Hold(0,41,145,210,1.32f,1.85f,147);
        Stroke(0,6,35,40,.23f,.26f,.91f,148);
        Stroke(0,6,48,70,.26f,.51f,1.23f,149);
        Stroke(0,57,82,133,1.73f,1.58f,1.34f,150);
        Stroke(0,23,80,147,1.08f,2.14f,2.21f,152);
        Stroke(0,24,79,147,1.12f,2.16f,2.16f,154);
        Stroke(9,63,82,161,1.95f,2.04f,1.08f,175);
        Hold(0,47,175,232,1.63f,1.81f,178);
        Hold(0,38,50,65,1.54f,1.08f,208);
        Whole(222,2.74f,.35f,.66f);
        Whole(223,2.17f,.35f,.65f);
        // 287 uses a breathing, additive palm stroke over the fixed contact frame.
        Stroke(0,18,23,54,1.09f,1.29f,1.44f,287);
        Hold(0,16,21,45,.93f,1.16f,289);
        Stroke(0,13,108,126,1.04f,1.10f,2.54f,602);
        Stroke(20,81,122,158,2.22f,1.73f,1.82f,605);
        Whole(608,3.06f,.387f,.635f);
        Stroke(0,265,475,597,265f/60,122f/60,3.5f,627);
        Whole(616,2.65f,.279f,.717f);
    }
    internal string WholePhase(float u){
        return u*Last<Left?"起势":u*Last>=Right?"收势":"主动作";
    }
    internal static int LimitOf(int k)=>k==117?3:k==6?2:For(k).Mode!=Kind.Stroke?1:Limit(k);
    internal static float JoinTime(int k)=>k==117?.20f:Recovery(k);
    internal static float HoldBeat(int k){
        switch(k){
            case 49:return 1.98f; // one stern look
            case 59:return 2.12f; // wait for the reply
            case 62:return 1.74f;
            case 65:return 2.06f;
            case 68:return 1.83f;
            case 72:return 1.42f; // do not leave the hand out
            case 82:return 1.67f;
            case 99:return 1.53f;
            case 102:return 1.71f;
            case 105:return 2.36f;
            case 117:return 2.30f;
            case 124:return 2.22f;
            case 139:return 2.16f;
            case 142:return 1.96f;
            case 147:return 2.12f;
            case 178:return 2.21f;
            case 208:return 1.14f; // a point, not a long command
            case 289:return .79f;
            default:return 1.20f;
        }
    }

    internal static SpeechStages For(int k)=>All.TryGetValue(k,out var s)?s:default;
    internal static bool Known(int k)=>All.ContainsKey(k);
    readonly bool ShortOffer;
    internal bool Fits(float duration)=>Mode!=Kind.Whole&&duration>=(ShortOffer?2.56f:
        (Enter+Exit)+Mathf.Max(.40f,Mode==Kind.Hold?(Right-Left)/220f:Period*.78f));
    // Integrate a smooth velocity ramp, keeping both edge tangents.
    static float Glide(float u,float start,float end,float up,float down){
        u=Mathf.Clamp01(u);
        float cruise=(1-.5f*(start*up+end*down))/(1-.5f*(up+down));
        if(u<up){
            float a=u/up;
            return start*u+(cruise-start)*up*a*a*a*(1-.5f*a);
        }
        if(u>1-down){
            float b=(1-u)/down;
            return 1-end*(1-u)-(cruise-end)*down*b*b*b*(1-.5f*b);
        }
        return cruise*u+.5f*up*(start-cruise);
    }
    static float Ease(float u){
        u=Mathf.Clamp01(u);
        // Smooth velocity and acceleration into the cruise portion.
        float t=Mathf.Min(u,1-u);
        float x=t/.23f;
        float p=t<.23f?.23f*x*x*x*(1-.5f*x):t-.115f;
        return u<=.5f?p/.77f:1-p/.77f;
    }
    // Include time for the shoulder/head return even with fixed hands.
    static float Recovery(int key){
        switch(key){
            case 38:return .34f;
            case 114:return .33f;
            case 136:return .265f;
            case 144:return .41f;
            case 148:return .21f;
            case 149:return .24f;
            case 150:return .47f;
            case 175:return .34f;
            case 602:return .49f;
            case 29:return .64f;
        case 31:return .66f;
            case 35:return .48f;
            case 40:return .35f;
            case 41:return .22f;
            case 605:return .62f;
            case 24:return .61f;
        case 25:return .59f;
            case 28:return .37f;
            case 287:return .39f;
            case 152:return .63f;
        case 154:return .66f;
            default:return 0;
        }
    }
    // One choice per utterance, shared by planning and sampling.
    internal static bool StillOffer(int key,int seed)=>key==38&&seed!=0&&((seed>>5)&3)==0;
    static int Limit(int key){
        switch(key){
            case 627:return 3;
            case 24:case 25:return 4;
            case 29:case 31:case 28:case 136:case 287:return 3;
            default:return 2;
        }
    }
    static int Passes(float length,float period,float recovery,int cap)=>
        Mathf.Clamp(Mathf.FloorToInt((length+recovery)/(period*.89f+recovery)),1,cap);

    // Only a completed stroke can be repeated. Unused speech time is quiet time.
    internal int Pace(int key,int room,bool extend,int tail,int seed=0,int maxPasses=0){
        if(key==627)return DocumentSpan(room,tail,extend,maxPasses);
        float target=room*.001f,limit=(room+tail)*.001f;
        if(Mode==Kind.Sway)return Mathf.RoundToInt(1000*Mathf.Min(limit,Mathf.Clamp(target,2.72f,extend&&maxPasses!=1?6.37f:3.82f)));
        // A short "step one" still has time for a full offer at native speed.
        // Leave the next clause free rather than spilling a long fade into it.
        if(ShortOffer&&target<3.22f)return Mathf.Min(room+tail,Mathf.Max(room,2600));
        float ends=Enter+Exit;
        float mid=target-ends;
        if(StillOffer(key,seed)){
            mid=Mathf.Clamp(mid,.98f,extend?2.86f:1.30f);
        }else if(Mode==Kind.Stroke){
            float back=Recovery(key);
            int cap=maxPasses>0?Mathf.Min(maxPasses,Limit(key)):Limit(key);
            // A linked two-beat explanation may finish the last part of its
            // recovery just after speech. Do not accelerate the arm, repeat an
            // incomplete stroke or borrow the next clause's preparation.
            float allowance=key==41?.44f:key==287?.46f:key==136?.44f:key==38?.375f:
                    key==152||key==154?.38f:key==175?.32f:
                key==24||key==25||key==28||key==35||key==605?.22f:0;
            float release=extend?Mathf.Min(allowance,tail*.001f):0;
            int count=extend&&back>0?Passes(mid+release,Period,back,cap):1;
            while(count>1&&release>0&&Period*.935f*count+back*(count-1)>mid+release)count--;
            float gaps=back*(count-1);
            float span=Mathf.Clamp((mid-gaps)/count,Period*.935f,Period*1.115f);
            if(count>1&&span*count+gaps>limit-ends+.02f){
                --count;gaps=back*(count-1);
                span=Mathf.Clamp((mid-gaps)/count,Period*.935f,Period*1.115f);
            }
            if(count==1&&mid>=Period*.81f&&mid<span&&span-mid<.08f)span=mid;
            mid=span*count+gaps;
            // The sampler reconstructs the count from duration. Rounding a slow
            // final pass must never turn an intentional pause into another loop.
            if(maxPasses>0&&back>0&&count<Limit(key))
                mid=Mathf.Min(mid,(count+1)*(.89f*Period+back)-back-.004f);
            // Only a second fingertip brush. The arm never rewinds.
            if(key==3&&extend&&maxPasses!=1&&target+Mathf.Min(.38f,tail*.001f)>=ends+1.97f)mid=Mathf.Clamp(target-ends,1.97f,2.34f);
        }else if(Mode==Kind.Hold){
            float natural=HoldBeat(key);
            mid=key==117&&extend&&mid>2.55f?Mathf.Min(mid,maxPasses==1?4.48f:maxPasses==2?6.72f:7.42f):
                Mathf.Clamp(mid,natural*.79f,natural*(extend?1.17f:1f));
        }
        return Mathf.RoundToInt(1000*Mathf.Min(limit,ends+mid));
    }
    internal int PreparationMs(int key,int typical){
        if(key==627)return 1580;
        if(Mode==Kind.Whole||Mode==Kind.Sway)return Mathf.Clamp(typical/3,280,850);
        if(key==24||key==25)return Mathf.RoundToInt(1000*(Enter+Period*(key==24?.196f:.181f)));
        float attack=key==29||key==31?.43f:key==152||key==154?.30f:.32f;
        return Mathf.RoundToInt(1000*(Enter+.09f+(Mode==Kind.Stroke?Period*attack:0)));
    }
    // Time and space are sampled on the speech clock. A pass gets one stable
    // set of parameters, independent of the render rate or skipped frames.
    internal struct Presentation {
        public float reach,height,depth,roll,open,lean,nod,fold;
    }
    internal struct StrokeSample {
        internal Presentation palm;
        internal bool documentLoop;
        internal int releaseSkip;
        internal float releaseMix;
        internal float documentBlend,documentTarget;
        internal int from,to;
        internal float join,outFrames,inFrames;
        internal Vector3 offset; // swing in two tangent axes, forearm roll (degrees)
        internal bool Bridge=>from>to;
    }
    // Limits are per gesture. The optional angles belong to the common
    // torso only, so the coupled hands travel in a single coordinate frame.
    internal readonly struct Variation {
        internal readonly float tempo,spread;
        internal readonly Vector3 torso;
        internal Variation(int permille,int percent,int pitch,int yaw,int tilt){
            tempo=permille*.001f;spread=percent*.01f;
            torso=new Vector3(pitch,yaw,tilt)*.01f;
        }
    }
    internal static Variation Limits(int key){
        switch(key){
            case 3:return new Variation(19,45,0,0,0); // 梳发保留路径，变化指弯和梳理节拍
            case 4:return new Variation(23,64,105,0,95); // 伸展时胸廓上提和轻侧弯
            case 5:return new Variation(27,63,90,0,58); // 笑时肩胸轻俯
            case 6:return new Variation(28,83,0,0,0); // 左右重心及头部跟随
            case 7:return new Variation(16,51,74,0,35); // 呵欠时伸展呼吸
            case 11:return new Variation(15,41,52,0,38); // 掩面双手和头部共同微倾
            case 12:return new Variation(18,74,138,0,0); // 鞠躬深浅，不改变搭手位置
            case 13:return new Variation(12,56,48,0,65); // 起跳节奏与上身侧倾
            case 24:case 25:return new Variation(32,100,0,0,0); // 讲解侧伸距、掌心开合、重心和回腕
            case 28:return new Variation(19,63,0,0,0); // 双手背后整体转肩
            case 29:case 31:return new Variation(30,84,0,0,0); // 掌心翻转和水平伸距
            case 35:return new Variation(28,71,0,0,0); // 双手错峰摆动，保留面前空间
            case 37:return new Variation(21,66,80,0,112); // 伸展角度与侧弯
            case 38:return new Variation(23,71,0,0,0); // 抬腕、指尖张开和肘部高度
            case 40:return new Variation(32,76,0,0,0); // 高挥手角度与前后弧度
            case 41:return new Variation(32,78,0,0,0); // 前挥手以腕部摆幅为主，肘高与掌指开合跟随
            case 49:return new Variation(20,72,0,0,0); // 叉腰保持手位，变化躯干倾角
            case 59:return new Variation(16,45,0,0,0); // 双掌随呼吸整体抬落
            case 62:return new Variation(15,47,0,0,0); // 掩笑随肩胸轻颤
            case 65:return new Variation(18,51,0,0,0); // 限制头部额外偏摆
            case 68:return new Variation(22,67,0,0,0); // 胸前双拳轻微错位起伏
            case 72:return new Variation(24,73,0,0,0); // 伸手索取的高度和翻腕
            case 82:return new Variation(14,42,0,0,0); // 保持手贴胸，改变呼吸
            case 99:return new Variation(23,66,0,0,0); // 保留手势，改变挥腕幅度
            case 102:return new Variation(19,58,0,0,0); // 侧指方向稳定，轻微抬腕
            case 105:return new Variation(14,41,0,0,0); // 合掌随上身微俯
            case 114:return new Variation(15,41,0,0,0); // 挠鼻手指轻屈和节拍
            case 117:return new Variation(16,48,0,0,0); // 固定腕托点，共同转肩、移重心
            case 124:return new Variation(13,40,0,0,0); // 托脸时掌颊一起随呼吸微动
            case 136:return new Variation(21,77,0,0,0); // 两次对指分开幅度与节拍
            case 139:return new Variation(23,82,0,0,0); // 换重心的幅度和呼吸相位
            case 142:return new Variation(21,64,0,0,0); // 背手前倾深浅
            case 144:return new Variation(27,82,0,0,0); // 平举伸距和回腕
            case 147:return new Variation(14,38,0,0,0); // 耳语轻收指，控制手脸间距
            case 148:return new Variation(21,64,0,0,0); // 点头深度与回正节拍
            case 149:return new Variation(19,54,0,0,0); // 摇头幅度和回正节拍
            case 150:return new Variation(24,74,0,0,0); // 双掌同拍，重心左右轻移
            case 152:case 154:return new Variation(28,81,0,0,0); // 连续讲解两拍强弱和回手弧线
            case 175:return new Variation(15,56,0,0,0); // 手指沿耳缘滑动，控制法向距离
            case 178:return new Variation(14,38,0,0,0); // 保持托臂点，躯干轻微呼吸
            case 208:return new Variation(18,56,0,0,0); // 保持指向，轻微送腕
            case 222:return new Variation(18,68,28,59,74); // 比耶手型固定，变化转肩侧倾
            case 223:return new Variation(18,70,43,52,124); // 疑问时侧身角度
            case 287:return new Variation(23,78,89,97,32); // 伸手由肩带动
            case 289:return new Variation(13,43,35,27,0); // 轻触时限制肩部前送
            case 602:return new Variation(19,61,0,0,0); // 背手不分离，侧倾幅度变化
            case 605:return new Variation(21,57,0,0,0); // 右手弧线和手指开度，左手避眼
            case 608:return new Variation(17,61,113,0,52); // 背手微笑前倾深浅
            case 627:return new Variation(29,78,0,0,0); // 托手叙述。按整圈控制手腕、指弯和胸颈，避开移手接点
            case 616:return new Variation(24,73,94,0,78); // 笑时上身轻俯与回正
            default:return default;
        }
    }
    internal static float SingleBeat(int key,int seed,float u,out Vector3 angles){
        return SingleBeat(key,seed,u,out angles,out _);
    }
    // Expose the random phase for verification before the fixed timing
    // correction used by the four authored whole-body gestures.
    internal static float SingleBeat(int key,int seed,float u,out Vector3 angles,out float variedPhase){
        var style=Style.Pick(key,0,seed);
        // Whole poses retain their authored footfalls, contact and mouth clock.
        // Vary only the small chest accent, not the silhouette or jump time.
        float t=Warp(u,style.timing),chest=style.DetailTime(t,For(key).Mode==Kind.Whole?For(key).Last/30f:3f),s=chest*(1-chest);
        var dir=new Vector3(2*style.emphasis-1,2*style.arc-1,2*style.beat-1);
        angles=Vector3.Scale(Limits(key).torso,dir)*(16*s*s);
        variedPhase=t;
        if(key==4||key==5||key==11||key==13){
            float at=key==4?.153f:key==5?.322f:key==11?.176f:.303f;
            float x=(t-at)/(key==4?.15f:key==11?.165f:.208f);
            float gate=Mathf.Max(0,1-x*x);
            t-=(key==4?.084f:key==13?.069f:.132f)*(t-at)*gate*gate*gate;
        }
        // Allow the folded wrist to round the last corner into the cheek.
        // No time shift at the turn or outside the approach window.
        if(key==11){
            float d=t-.270f;
            float gate=Mathf.Max(0,1-d*d/(.157f*.157f));
            t-=.195f*d*gate*gate*gate;
        }
        return t;
    }
    // Retime only the contribution of a speech pose. Preserve its midpoint,
    // full contact, smooth starts and stops, mirrored geometry and source frame.
    internal static float Admission(int key,float weight){
        float q=weight*(1-weight);
        // Fit both outfits and both directions with the same curve.
        // The maximum change in contribution is below 2.8 percentage points.
        switch(key){
            case 38: case 82: case 102: case 142: case 144: return weight+(1.55f*q)*q*(1-2*weight);
            case 5: case 25: case 31: case 37: case 59: case 99: case 152: case 154: case 178: case 287: return weight+(-.95f*q)*q*(1-2*weight);
            case 11: case 13: case 29: case 65: case 68: case 150: case 208: return weight+(.22f)*q*(1-2*weight);
            default:return weight;
        }
    }

    internal static float RateLimit(int key){
        switch(key){
            case 3:case 11:case 59:case 62:case 82:case 105:case 114:
            case 117:case 124:case 136:case 147:case 175:case 178:case 289:
                return Mathf.Min(.026f,1.48f*Limits(key).tempo);
            case 7:case 12:case 13:case 65:case 148:case 149:case 287:
                return .025f;
            case 24:case 25:case 29:case 31:case 38:case 40:case 41:
            case 144:case 150:case 152:case 154:case 627:
                return 2.15f*Limits(key).tempo;
            default:return 1.76f*Limits(key).tempo;
        }
    }
    struct Style {
        public Vector3 offset;
        public float timing,spacing,pulse;
        // Local rate contrast, sampled once per stroke. The added curve has
        // zero displacement, speed and acceleration at either boundary and
        // leaves the middle of the timed stroke fixed. |d(curve)/dt| <= 1.
        public float Clock(float u,float headroom=1f){
            return DetailTime(Warp(u,timing),1f,headroom);
        }
        // Bound the phase offset to 18 ms even on long holds. At the
        // fixed accent the source and all details are in phase again.
        public float DetailTime(float t,float seconds,float room=1){
            float q=t*(1-t);
            float speed=pulse*Mathf.Clamp01(room)*Mathf.Min(1f,2f/Mathf.Max(.01f,seconds));
            return t+speed*32f*q*q*q*(2*t-1);
        }
        // The selected channels are resampled, never integrated. A hand
        // contact uses one common time for the complete supporting chain.
        public Presentation Local(int key,Presentation basePose,Presentation accent){
            switch(key){
                case 35:case 40:case 41:case 99:case 102:case 147:case 208:
                    basePose.roll=accent.roll;basePose.open=accent.open;basePose.fold=accent.fold;
                    if(key==147)basePose.height=accent.height;
                    break;
                case 24:case 25:case 29:case 31:case 38:case 72:case 144:
                case 150:case 152:case 154:case 605:case 627:case 68:
                    // The arm starts the phrase, the existing delayed wrist
                    // and finger envelopes follow it. No added head bob.
                    accent.lean=basePose.lean;accent.nod=basePose.nod;
                    return accent;
                case 28:case 49:case 59:case 62:case 65:case 82:case 105:
                case 124:case 139:case 142:case 178:case 602:
                    basePose.lean=accent.lean;basePose.nod=accent.nod;basePose.roll=accent.roll;
                    break;
                case 148:case 149:basePose.nod=accent.nod;break;
                case 3:case 114:case 117:case 136:case 175:case 287:case 289:
                    return accent;
            }
            return basePose;
        }
        internal float emphasis,arc,beat;
        float height,opening;
        public float WaveReturnHeight(Style next)=>(height+next.height)*.0012f;
        // A second statement is either a quieter echo or a stronger accent.
        // Reach drives the gesture; the wrist, chest and fingers settle later.
        public Presentation Present(float t,bool returning){
            float push=Blend(t/.37f)*Blend((1-t)/.39f);
            float hand=Blend((t-.045f)/.43f)*Blend((1-t)/.39f);
            float lead=Blend(t/.34f)*Blend((1-t)/.58f);
            float sway=Mathf.Sin(2*Mathf.PI*(t-.07f-.21f*beat));
            return new Presentation{
                reach=(.004f+.054f*emphasis)*push,
                height=(height*.026f+sway*(.009f+.010f*arc))*push,
                depth=(.006f*offset.y-.012f*emphasis)*push,
                roll=(1.78f*offset.z+2.25f*sway)*hand,
                open=(returning?.33f*Blend((1-t)/.39f):0)*(1-hand)+opening*hand,
                lean=(.34f+.54f*emphasis+.12f*arc)*lead,
                nod=(.85f+1.55f*beat)*hand
            };
        }
        // A hold keeps the source clock moving. Independent smooth
        // breathing, wrist and finger envelopes vanish at both ends.
        public Presentation Rest(int key,float t,float length){
            float env=Blend(t/.26f)*Blend((1-t)/.28f);
            float a=2*Mathf.PI*(length*t*(.32f+.09f*beat)+arc);
            float breath=Mathf.Sin(a);
            float sway=Mathf.Sin(a*.81f+height);
            float arm=Mathf.Sin(a*1.36f-.39f);
            float finger=Mathf.Sin(a*1.36f-.82f);
            var p=new Presentation{
                lean=env*(.37f+.36f*emphasis)*sway,
                nod=env*(.48f+.64f*beat)*Mathf.Sin(a-.42f),
                roll=env*(.62f+.35f*opening)*breath
            };
            switch(key){
                case 38:case 72:case 99:case 102:case 208:
                    bool ask=key==72;
                    p.height=env*(ask?.021f:.012f)*arm;
                    p.depth=env*(.009f+.007f*arc)*sway;
                    p.reach=env*(ask?.016f:.008f)*breath;
                    p.roll=env*(ask?3.8f:2.1f)*Mathf.Sin(a*1.36f-.67f);
                    if(ask||key==38){
                        p.open=env*(.18f+.14f*opening)*(.5f+.5f*finger);
                        p.fold=env*.38f*(.5f-.5f*finger);
                    }
                    break;
                case 139:
                    p.lean=env*(.22f+.34f*emphasis)*sway;
                    p.roll=env*.37f*breath;
                    p.nod=env*(.32f+.27f*beat)*Mathf.Sin(a-.58f);
                    break;
                case 142:p.lean*=1.65f;break;
                case 68:p.height=.007f*arm*env;break;
                case 147:p.height=.005f*arm*env;p.fold=.13f*(1+finger)*env;break;
                case 117:
                    p=Gesture(key,t);
                    // A brief line gets a single smaller turn.
                    p.roll*=Mathf.Clamp01(length/1.72f);
                    p.height*=Mathf.Clamp01(length/1.72f);
                    break;
                case 289:
                    p.lean=.53f*env;
                    p.nod=.42f*env;
                    p.height=(.008f+.006f*arc)*env;
                    p.depth=-.018f*env;
                    p.roll=(2.7f+1.2f*beat)*env;
                    p.fold=.48f*env;
                    break;
                case 59:case 105:case 62:
                    p.roll=env*(.55f+.44f*breath);p.lean*=.63f;break;
                case 124:case 65:case 178:p.nod*=.28f;p.lean*=.62f;break;
            }
            return p;
        }
        public Presentation Gesture(int key,float t){
            float bell=16*t*t*(1-t)*(1-t);
            float lift=Blend(t/.36f)*Blend((1-t)/.44f);
            float turn=Mathf.Sin(2*Mathf.PI*t);
            float intensity=.39f+.61f*emphasis;
            var p=new Presentation();
            switch(key){
                case 38: // High hand: roll the wrist, keep the elbow below its limit.
                    p.height=(.006f*intensity+.010f*turn)*lift;
                    p.depth=.012f*height*lift;p.reach=(.005f+.014f*emphasis)*bell;
                    p.roll=(5.6f*turn+3.8f*height)*lift;p.open=(.29f+.25f*opening)*bell;
                    p.lean=.35f*bell;p.nod=.75f*turn*lift;break;
                case 144: // One palm travels outward; the wrist turns after the reach.
                    float extend=Blend(t/.40f)*Blend((1-t)/.46f);
                    p.height=(.014f*height+.018f*turn)*lift;
                    p.depth=(.012f*height+.016f*turn)*lift;
                    p.reach=(.014f+.038f*emphasis)*extend;
                    p.roll=(5.5f*turn+3.8f*height)*lift;
                    p.open=(.28f+.42f*opening)*Blend(t/.49f)*Blend((1-t)/.36f);
                    p.lean=(.45f+.4f*beat)*extend;p.nod=1.2f*turn*lift;break;
                case 150: // Two palms share the beat, with a slight side-to-side weight shift.
                    p.height=(.012f*intensity+.013f*turn)*lift;
                    p.depth=.008f*height*lift;p.reach=(.012f+.017f*emphasis)*bell;
                    p.roll=(2.3f*turn+2.8f*height)*lift;p.open=(.30f+.31f*opening)*bell;
                    p.lean=.52f*height*turn*lift;p.nod=(.48f+.44f*beat)*bell;break;
                case 114:case 175:
                    // Each stroke has a longer outward movement and a lighter return.
                    float rub=Mathf.Sin(4*Mathf.PI*Warp(t,(beat-.5f)*.18f))*lift;
                    if(key==114)p.depth=(.0055f+.004f*arc)*rub;
                    p.roll=rub*(key==114?2.8f:4.2f)*intensity;
                    p.height=rub*(key==114?.0038f:.006f+.005f*emphasis);
                    p.fold=lift*(.42f+.32f*rub)*intensity;
                    p.nod=(key==175?.46f:.27f)*bell;p.lean=.16f*height*lift;
                    break;
                case 136:
                    p.lean=.45f*height*lift;p.nod=(.56f+.85f*beat)*bell;
                    p.height=(.004f+.006f*emphasis)*turn*lift;
                    // The second opening is smaller, with independent travel and dwell.
                    float tapAt=.49f+.045f*(beat-.5f);
                    float open1=Blend(t/(.21f+.03f*arc))*Blend((tapAt-t)/.25f);
                    float open2=Blend((t-tapAt-.036f)/.21f)*Blend((1-t)/.255f);
                    p.open=(.033f+.014f*opening)*open1+(.018f+.012f*arc)*open2;
                    break;
                case 148:case 149:
                    p.nod=(emphasis-.45f)*.37f*lift;break;
                case 602:
                    p.lean=(.85f+.69f*emphasis)*turn*lift;
                    p.roll=(.75f+.65f*beat)*bell;
                    p.nod=height*1.2f*bell;break;
                case 29:case 31:
                    // Give the palm distance before opening the fingers.
                    float offer=Blend(t/.43f)*Blend((1-t)/.48f);
                    p.reach=(.004f+.041f*emphasis)*offer;
                    p.height=(.019f*height-.012f*turn)*offer;
                    p.depth=.012f*(2*arc-1)*offer;
                    p.roll=(3+4*beat)*lift;
                    p.open=(.20f+.53f*opening)*Blend(t/.48f)*Blend((1-t)/.34f);
                    p.lean=.68f*intensity*lift;p.nod=(.5f+1.25f*beat)*bell;
                    break;
                case 152:case 154:
                    // Two sweeps. Reverse which one carries the emphasis.
                    float beat1=Blend(t/.26f)*Blend((.55f-t)/.24f);
                    float beat2=Blend((t-.47f)/.26f)*Blend((1-t)/.23f);
                    float accent=beat1*intensity+beat2*(1.22f-.72f*emphasis);
                    p.reach=.026f*accent;
                    p.height=.029f*accent+(.016f*height-.008f*turn)*lift;
                    p.depth=.022f*(2*arc-1)*lift;
                    p.roll=(beat1-beat2)*(3+3*beat);
                    p.open=(.34f+.28f*opening)*accent;
                    p.lean=(.28f+.38f*intensity)*lift;p.nod=1.37f*accent;
                    break;
                case 28: // Hands behind the back. Keep their separation fixed.
                    p.lean=lift*(turn*(.56f+.59f*arc)+.28f*height);
                    p.nod=bell*(.87f*height+.62f*turn);
                    p.roll=(1.1f+beat)*turn*lift;
                    break;
                case 117:
                    // Pronation and flexion trace an ellipse about the fixed wrist.
                    float envelope=Blend(t/.25f)*Blend((1-t)/.25f);
                    p.roll=(6.9f+2.9f*emphasis)*turn*envelope;
                    p.height=(.68f+.29f*arc)*bell;
                    p.fold=.42f*bell;
                    p.lean=.16f*bell;
                    break;
                case 287:
                    // Light contact on the way down, curve back above the surface.
                    p.lean=(.81f+.57f*emphasis)*bell;
                    p.nod=-.46f*bell;
                    p.height=-(.040f+.022f*arc)*bell;
                    p.depth=(.015f+.011f*beat)*turn*lift;
                    p.reach=-(.020f+.009f*emphasis)*bell;
                    p.roll=-(4.2f+2.2f*opening)*bell;
                    p.fold=.73f*bell;
                    break;
                case 35: // Palms face out. Keep changes away from the cheeks.
                    p.roll=(2.2f+4.1f*emphasis)*lift*Mathf.Sin(4*Mathf.PI*t);
                    p.reach=(.002f+.017f*emphasis)*bell;
                    p.height=.013f*height*lift;
                    p.open=(.11f+.24f*opening)*lift;
                    p.lean=.28f*height*bell;p.nod=(.36f+.58f*beat)*turn*lift;
                    break;
                case 40:
                    p.depth=.034f*(emphasis-.36f)*lift;
                    p.height=.013f*height*lift;
                    p.roll=7.3f*intensity*bell;
                    p.open=.30f*opening*lift;
                    p.lean=height*bell*.44f;
                    p.nod=turn*lift*1.12f;
                    break;
                case 41:
                    // An open palm, not a straight-arm reach. Let the elbow
                    // carry a shallow arc, then let the fingers follow the wrist.
                    float elbow=Blend(t/.32f)*Blend((1-t)/.48f);
                    float lag=Warp(t,-.15f);
                    float palm=16*lag*lag*(1-lag)*(1-lag);
                    p.depth=(.007f*height+.012f*(emphasis-.5f))*elbow;
                    p.height=(.012f*height+.004f*turn)*elbow;
                    p.roll=((emphasis-.47f)*9.6f+1.2f*(arc-.5f))*palm;
                    p.open=(.07f+.18f*opening)*palm;
                    p.lean=(.20f*height+.13f*turn)*elbow;
                    p.nod=(.19f+.32f*beat)*turn*lift;
                    break;
                case 605: // The right hand traces the arc. The other stays near the face.
                    p.lean=.55f*height*lift;
                    p.reach=(.002f+.022f*emphasis)*lift;
                    p.height=(.022f*height-.016f*turn)*lift;
                    p.depth=.022f*(1-2*emphasis)*lift;
                    p.roll=(2*arc-1)*4*bell;
                    p.open=.24f*opening*lift;
                    p.nod=(.75f+.79f*beat)*bell;
                    break;
                case 3:
                    p.height=-(.009f+.009f*emphasis)*bell;
                    p.depth=(.004f+.006f*arc)*bell;
                    p.roll=(2+5*emphasis)*turn*bell;
                    p.fold=(.44f+.43f*emphasis)*bell;
                    p.lean=height*bell;p.nod=(.36f+arc)*bell;
                    break;
            }
            return p;
        }
        public static Style Pick(int key,int pass,int seed){
            if(seed==0)return new Style{emphasis=.5f,arc=.5f,beat=.5f,opening=.5f};
            var range=Limits(key);
            uint state=unchecked((uint)seed+0x9e3779b9u*(uint)(pass+1)+0x85ebca6bu*(uint)key);
            float Unit(){
                state^=state<<13;state^=state>>17;state^=state<<5;
                return (state>>8)*(1f/16777216f);
            }
            float angle=Unit()*2*Mathf.PI;
            float z=Unit()*2-1;
            float r=Mathf.Sqrt(1-z*z);
            float limit=key==24||key==25?2.78f:key==29||key==31?1.62f:
                key==152||key==154?2.25f:key==40?1.7f:key==41?1.52f:
                        key==605?1.54f:0;
            float amount=limit>0&&Unit()<.86f?.44f+.56f*Unit():0;
            bool present=key==24||key==25;
            bool strong=((pass^(seed>>9))&1)!=0;
            float energy=strong?.74f+.26f*Unit():.04f+.23f*Unit();
            // Limit jitter under contact. Allow lateral waves and presentations
            // to vary their turn time without changing the audio deadline.
            float tempo=range.tempo;
            if(key==114||key==136||key==175||key==178||key==117)tempo*=.74f;
            else if(key==35||key==40||key==41||key==605)tempo*=.83f;
            if(pass>0&&!present){
                // Quiet echoes for self-touch, more distinct beats for presenting.
                if(key==136||key==114||key==175||key==117||key==3||key==287)energy=.16f+.53f*Unit();
                else if(key==29||key==31||key==152||key==154)energy=.12f+.79f*Unit();
                else if(key==40||key==41)energy*=.76f;
            }
            // Keep successive presentation strokes distinct. Soft, linked
            // or face-adjacent actions use a much narrower continuous range.
            float spread=range.spread;
            if(!present)energy=.5f+spread*(.60f*(energy-.5f)+.40f*(Unit()-.5f));
            // Successive phrases share a baseline, not a hard strong/weak alternation.
            // Sustained contact keeps more of that baseline than an open hand.
            bool touch=key==3||key==59||key==62||key==105||key==114||key==117||
                key==124||key==136||key==147||key==175||key==178||key==289;
            float shared=(((uint)seed*2654435761u+(uint)key*2246822519u)>>8)*(1f/16777216f);
            float center=.5f+(shared-.5f)*spread*.46f;
            energy=Mathf.Lerp(energy,center,touch?.33f:present?.15f:.19f);
            // Do not combine a large angular reach and a strong change of speed.
            tempo*=1f-(touch?.19f:.11f)*Mathf.Abs(energy*2-1);
            float budget=.81f*tempo*(1-.42f*Mathf.Max(amount,energy));
            var result=new Style{
                offset=new Vector3(r*Mathf.Cos(angle),r*Mathf.Sin(angle),z)*limit*amount*spread,
                timing=(2*Unit()-1)*budget, spacing=(2*Unit()-1)*budget*.48f,
                emphasis=energy,height=(2*Unit()-1)*spread,
                opening=.77f*energy+.23f*(.5f+(Unit()-.5f)*spread),
                arc=.5f+(Unit()-.5f)*spread,beat=.5f+(Unit()-.5f)*spread
            };
            // Last draw keeps the original arc, finger and spacing seeds intact.
            result.pulse=(2*Unit()-1)*RateLimit(key)*(1-.40f*Mathf.Max(amount,energy))*(touch?.82f:.95f);
            result.spacing*=1f-.28f*Mathf.Abs(result.timing)/Mathf.Max(.001f,tempo);
            // Share the stroke's speed allowance across all three perturbations.
            // Use the same seed on either side. Adjacent periods share one
            // boundary, so changing the spacing cannot extend the sentence.
            float used=(Mathf.Abs(result.timing)+Mathf.Abs(result.spacing))/Mathf.Max(.001f,range.tempo);
            float load=Mathf.SmoothStep(0,1,Mathf.Clamp01(used));
            result.pulse*=1f-load*(touch?.46f:.26f);
            result.spacing*=1f-load*(touch?.25f:.15f);
            return result;
        }
    }
    // Bounded phase warp. Endpoints, endpoint velocities and total time
    // do not change. The derivative of 18.45 u³(1-u)³ stays below one.
    static float Warp(float u,float timing){
        u=Mathf.Clamp01(u);
        float v=u*(1-u);
        return u+18.45f*timing*v*v*v;
    }
    // Sample the sway analytically with continuous velocity at the zero
    // crossings. The same half-cycle is used for the delayed head tilt.
    internal static float SwayRate(int seed)=>Mathf.Lerp(2.38f,2.65f,Style.Pick(6,0,seed).arc);
    internal static float Sway(float elapsed,int seed,out float size,out float tilt){
        float rate=SwayRate(seed);
        float phase=elapsed*rate/Mathf.PI;
        int i=Mathf.FloorToInt(phase);
        float u=phase-i;
        var a=Style.Pick(6,i,seed);var b=Style.Pick(6,i+1,seed);
        float blend=Blend(u);
        size=.84f+.33f*Mathf.Lerp(a.emphasis,b.emphasis,blend);
        tilt=.68f+Mathf.Lerp(a.beat,b.beat,blend)*.56f;
        return Mathf.PI*(i+a.Clock(u));
    }
    static float Cubic(float u,float startSlope,float endSlope){
        u=Mathf.Clamp01(u);
        return u*u*(3-2*u)+u*(1-u)*((1-u)*startSlope-u*endSlope);
    }
    // Reserve more clock time for the fast part of a reach. The two
    // interior knots share the same tangent on both sides of the seam.
    static float Sweep(float u,float start,float end,float ta,float fa,float tb,float fb,float slope){
        if(u<ta)return fa*Cubic(u/ta,start*ta/fa,slope*ta/fa);
        if(u<tb){
            float v=slope*(tb-ta)/(fb-fa);
            return fa+(fb-fa)*Cubic((u-ta)/(tb-ta),v,v);
        }
        float s=(1-tb)/(1-fb);
        return fb+(1-fb)*Cubic((u-tb)/(1-tb),slope*s,end*s);
    }
    static float Blend(float t){
        t=Mathf.Clamp01(t);
        return t*t*t*(10+t*(6*t-15));
    }
    internal float EdgeScale(int key,float duration){
        // Compact shifts still pass through entry, a living hold and release.
        if(key==139)return Mathf.Min(1,duration*.74f/(Enter+Exit));
        float floor=ShortOffer?.90f:key==136?1.02f:key==41?.805f:key==40?.87f:.4f;
        return Mathf.Min(1,(duration-floor)/(Enter+Exit));
    }
    // The library has two different takes called "handdocument". Only the
    // first approach uses the transfer from 01. Later cycles read take 077
    // directly, so neither the shoulder transfer nor the step is repeated.
    internal static int DocumentSpan(int room,int tail,bool repeat,int limit){
        int n=repeat?Mathf.Clamp(limit,1,3):0;
        while(n>0&&room+tail<9550+3500*(n-1))n--;
        int original=n==0?7550:9950+3500*(n-1);
        int low=n==0?6900:original-400;
        if(room+tail<low)return 0;
        return Mathf.Clamp(room+330,low,Mathf.Min(room+tail,original+550));
    }
    // Sample angles in the shoulder plane. All pass-specific channels start
    // and finish with zero speed and acceleration. The source keeps moving.
    internal static Presentation DocumentArc(float u,int pass,int seed){
        var style=Style.Pick(627,pass,seed);
        float Ease(float t){
            t=Mathf.Clamp01(t);
            return t*t*t*(10+t*(-15+6*t));
        }
        float Gate(float t){
            return Ease(t/.30f)*Ease((1-t)/.27f);
        }
        float pi=2*Mathf.PI;
        float angle=pi*(.5f+(style.arc-.5f)/.78f);
        float lead=style.beat-.5f;
        float power=style.emphasis;
        float theta=pi*(u*(1.04f+.36f*lead)+.34f*lead);
        float envelope=Gate(u);
        float a=(3.15f+1.9f*power)*Mathf.Sin(theta);
        float b=(2.55f+.7f*style.arc)*Mathf.Cos(theta);
        float lateral=a*Mathf.Cos(angle)-b*Mathf.Sin(angle);
        float lift=a*Mathf.Sin(angle)+b*Mathf.Cos(angle);
        float lag=theta-.27f;
        float wrist=Gate((u-.018f)/.982f);
        float finger=Gate((u-.048f)/.952f);
        float curl=.5f+.5f*Mathf.Sin(theta-.72f+lead);
        float pulse=curl*curl*(3-2*curl);
        return new Presentation{
            height=lift*envelope,depth=lateral*envelope,
            reach=(1.48f*Mathf.Sin(theta-.18f)+.67f*lead)*envelope,
            roll=((5.15f+3.35f*power)*Mathf.Sin(lag)+1.95f*(style.arc-.5f))*wrist,
            open=(4.1f*Mathf.Cos(lag)+1.32f*lead)*wrist,
            fold=(-1.45f+(10.5f+7.4f*power)*pulse)*finger,
            lean=(.22f*lateral+.11f*lift)*envelope,
            nod=(.31f*lift+.45f*Mathf.Sin(lag))*wrist
        };
    }
    static float DocumentFrame(float clock,float duration,int seed,out string phase,out int pass,out StrokeSample detail){
        detail=default;
        int loops=duration<8.6f?0:duration<11.7f?1:duration<15.2f?2:3;
        // Start and exit keep the authored pace. A short sentence resolves
        // directly into the lowering pose at the end of the transfer.
        float natural=loops==0?7.55f:6.45f+3.5f*loops;
        float scale=duration/natural;
        float t=Mathf.Clamp(clock/scale,0,natural);
        float exit=natural-122f/60;
        float entry=265f/60;
        float f;
        float u;
        pass=1;
        if(t<entry){
            phase="起手";
            u=t/entry;
            f=265*Warp(u,Style.Pick(627,0,seed).timing*.54f);
        }else if(t>=exit){
            phase="收势";
            pass=Mathf.Max(1,loops);
            f=475+(t-exit)*60;
        }else if(loops==0){
            phase="转腕";
            f=265+60*(t-entry);
            // Both endpoints are on the native low-energy loop. Crossfade
            // positions while both continue forward. Never skip the 01 join.
            detail.documentBlend=Mathf.SmoothStep(0,1,(f-307)/24);
            detail.documentTarget=475+(t-exit)*60;
        }else{
            phase="原生循环";
            pass=Mathf.Clamp(1+(int)((t-entry)/3.5f),1,loops);
            u=Mathf.Clamp01((t-entry)/3.5f-(pass-1));
            var style=Style.Pick(627,pass,seed);
            float v=Warp(u,style.timing);
            f=265+210*v;
            detail.documentLoop=pass>1;
            detail.palm=style.Local(627,DocumentArc(v,pass,seed),DocumentArc(style.DetailTime(v,3.5f),pass,seed));
        }
        // A separate, subtler accent for the extended hand. No extra bend
        // along the 01 -> 077 seam or during either foot transfer.
        if(t<entry){
            var entryStyle=Style.Pick(627,0,seed);
            float beat=Mathf.SmoothStep(0,1,(t-.58f)/.93f)*Mathf.SmoothStep(0,1,(3.64f-t)/1.31f);
            detail.palm.roll=2.6f*(entryStyle.beat-.5f)*beat;
            detail.palm.nod=1.2f*(entryStyle.emphasis-.5f)*beat;
            detail.palm.fold=(1.8f+2f*(entryStyle.arc-.5f))*beat;
        }
        return Mathf.Clamp(f,0,597);
    }

    internal float Sample(int key,float elapsed,float duration,out string phase,out int pass){
        return Sample(key,elapsed,duration,out phase,out pass,0,out _);
    }
    internal float Sample(int key,float elapsed,float duration,out string phase,out int pass,int seed,out StrokeSample detail){
        if(key==627)return DocumentFrame(elapsed,duration,seed,out phase,out pass,out detail);
        detail=default;
        pass=1;
        float scale=EdgeScale(key,duration);
        float a=Enter*scale,b=Exit*scale,mid=duration-a-b;
        bool still=StillOffer(key,seed);
        float recovery=still?0:Recovery(key);
        bool wave=key==40||key==41;
        float slope=key==28?.8f:key==152||key==154?.84f:key==29||key==31?.53f:.61f;
        bool present=key==24||key==25;
        if(present)slope=.31f;
        if(key==35)slope=.68f;
        if(key==605)slope=.58f;
        if(wave)slope=key==40?.46f:.76f;
        float endSpeed=present?.84f:slope;
        float headSlope=0,tailSlope=0;
        if(recovery>0){
            int n=Passes(mid,Period,recovery,Limit(key));
            float rate=slope*(Right-Left)*n/(mid-(n-1)*recovery);
            headSlope=Mathf.Min(1.55f,rate*a/(Left-First));
            tailSlope=Mathf.Min(1.55f,rate*(endSpeed/slope)*b/(Last-Right));
        }
        // These clips already ease the elbow at both ends. A second long
        // ease there spends the time on still frames and rushes the wrist.
        float limbRamp=key==62?.102f:key==65?.158f:key==102?.137f:
            key==105?.141f:key==124?.116f:0;
        if(elapsed<a){
            phase="起手";
            float rise=elapsed/a;
            if(limbRamp>0)return Mathf.Lerp(First,Left,Glide(rise,0,0,limbRamp,limbRamp+.024f));
            if(key==41)return Mathf.Lerp(First,Left,Sweep(rise,0,headSlope,.30f,.30f,.74f,.69f,.94f));
            if(key==175)return Mathf.Lerp(First,Left,Sweep(rise,0,headSlope,.17f,.09f,.69f,.48f,.72f));
            if(key==208)return Mathf.Lerp(First,Left,Sweep(rise,0,0,.18f,.14f,.78f,.75f,.94f));
            if(key==136)return Mathf.Lerp(First,Left,Sweep(rise,0,headSlope,.21f,.21f,.76f,.74f,.94f));
            if(key==3)return Mathf.Lerp(First,Left,Sweep(rise,0,0,.22f,.33f,.85f,.78f,.76f));
            if(key==28)return Mathf.Lerp(First,Left,Sweep(rise,0,headSlope,.20f,.22f,.62f,.50f,.74f));
            if(key==117)return Mathf.Lerp(First,Left,Sweep(rise,0,0,.17f,.13f,.71f,.54f,.84f));
            return Mathf.Lerp(First,Left,recovery>0?Cubic(rise,0,headSlope):Ease(rise));
        }
        if(elapsed>=duration-b){
            phase="收势";
            float exit=(elapsed-duration+b)/b;
            if(present){
                // The source drops almost the entire forearm in frames 103–115.
                // Give that interval room while the pose fades into idle.
                float span=Last-Right;
                if(exit<.25f)return Mathf.Lerp(Right,105,Cubic(exit/.25f,tailSlope*span*.25f/(105-Right),.67f*span*.25f/(105-Right)));
                if(exit<.76f)return Mathf.Lerp(105,113,Cubic((exit-.25f)/.51f,.67f*span*.51f/8,1.04f*span*.51f/8));
                return Mathf.Lerp(113,Last,Cubic((exit-.76f)/.24f,1.04f*span*.24f/12,0));
            }
            if(limbRamp>0)return Mathf.Lerp(Right,Last,Glide(exit,0,0,limbRamp+.015f,limbRamp));
            if(key==114||key==136){
                bool nose=key==114;
                detail.releaseSkip=nose?70:93;
                float tangent=tailSlope;
                // Settle the fingertip before the larger elbow travel.
                float q=nose?Sweep(exit,tangent,0,.31f,.425f,.65f,.733f,.86f)
                            :Sweep(exit,tangent,0,.30f,.306f,.77f,.70f,1.07f);
                float travel=(Last-Right)*q;
                detail.releaseMix=Blend(travel/(nose?20f:16f));
                return Right+travel;
            }
            if(key==144)return Mathf.Lerp(Right,Last,Glide(exit,tailSlope,0,.094f,.114f));
            if(key==175)return Mathf.Lerp(Right,Last,Sweep(exit,tailSlope,0,.43f,.58f,.92f,.92f,.77f));
            if(key==3)return Mathf.Lerp(Right,Last,Sweep(exit,0,0,.17f,.24f,.81f,.77f,.90f));
            if(key==41)return Mathf.Lerp(Right,Last,Sweep(exit,tailSlope,0,.29f,.20f,.72f,.69f,1.11f));
            if(key==35)return Mathf.Lerp(Right,Last,Sweep(exit,tailSlope,0,.24f,.31f,.83f,.81f,.89f));
            if(key==605)return Mathf.Lerp(Right,Last,Sweep(exit,tailSlope,0,.14f,.17f,.77f,.70f,.83f));
            if(key==117)return Mathf.Lerp(Right,Last,Sweep(exit,0,0,.22f,.28f,.83f,.80f,.94f));
            return Mathf.Lerp(Right,Last,recovery>0?Cubic(exit,tailSlope,0):Ease(exit));
        }
        float u=Mathf.Clamp01((elapsed-a)/mid);
        if(Mode==Kind.Hold||still){
            phase="维持";
            if(key!=117||mid<4.65f){
                var rest=Style.Pick(key,0,seed);
                float beatTime=Warp(u,rest.timing);
                detail.palm=rest.Local(key,rest.Rest(key,beatTime,mid),rest.Rest(key,rest.DetailTime(beatTime,mid),mid));
                // A close hand/face contact needs more settling than a small shoulder lift.
                float ramp=key==62?.105f:key==65?.157f:key==102?.19f:key==105?.184f:
                    key==124?.15f:key==139?.139f:0;
                if(ramp>0)return Mathf.Lerp(Left,Right,Glide(beatTime,0,0,ramp,ramp));
                return Mathf.Lerp(Left,Right,Ease(beatTime));
            }
            // Carry the two hands as one; only vary phrasing, never their contact.
            float edge=Mathf.Min(1.47f,mid*.18f);
            float t=elapsed-a;
            float length=mid-2*edge;
            int count=Passes(length,1.58f,.20f,3);
            float edgeSpeed=.58f*68*count/(length-(count-1)*.20f);
            if(t<edge)return Mathf.Lerp(Left,163,Glide(t/edge,0,edgeSpeed*edge/(163-Left),.146f,.175f));
            if(t>mid-edge)return Mathf.Lerp(231,Right,Glide(1-(mid-t)/edge,edgeSpeed*edge/(Right-231),0,.20f,.16f));
            return Forward(key,163,231,t-edge,length,1.58f,.20f,3,.58f,seed,
                out phase,out pass,out detail);
        }
        if(key==3){
            // Progress through the authored temple-to-ear path only once.
            // Each contact is a local finger motion on that path.
            int strokes=mid>=1.92f?2:1;
            int index=Mathf.Min(strokes-1,(int)(u*strokes));
            var brush=Style.Pick(key,index,seed);
            pass=index+1;phase=strokes==1?"轻捋":"顺发";
            float unit=Warp(u*strokes-index,brush.timing);
            detail.palm=brush.Gesture(key,brush.DetailTime(unit,mid/strokes));
            return Mathf.Lerp(Left,Right,Ease((index+unit)/strokes));
        }
        if(recovery==0){phase="手势";return Mathf.Lerp(Left,Right,Ease(u));}
        float sample=Forward(key,Left,Right,elapsed-a,mid,Period,recovery,Limit(key),slope,seed,
            out phase,out pass,out detail);
        // One soft finger fan spans both passes, including the seam.
        if(key==41)detail.palm.open+=.075f*Blend((elapsed-a)/.24f)*Blend((duration-b-elapsed)/.26f);
        return sample;
    }
    // On 152/154 the first sweep traverses up to 19 mm per source frame.
    // Spend more time there and less on the almost still part near frame 72.
    // Each knot shares its derivative with both neighbours.
    static float Travel(int key,float u,float s0,float s1){
        if(key==24||key==25){
            // Progress slowly into the palm turn. Carry velocity through
            // full extension and start retracting before the next pass.
            if(u<.32f)return .24f*Cubic(u/.32f,s0*.32f/.24f,.97f*.32f/.24f);
            if(u<.60f)return .24f+.31f*Cubic((u-.32f)/.28f,.97f*.28f/.31f,1.24f*.28f/.31f);
            return .55f+.45f*Cubic((u-.60f)/.40f,1.24f*.40f/.45f,s1*.40f/.45f);
        }
        if(key==29||key==31){
            // Allow the forearm to unfurl, then pass through the apex.
            if(u<.42f)return .36f*Cubic(u/.42f,s0*.42f/.36f,1.15f*.42f/.36f);
            return .36f+.64f*Cubic((u-.42f)/.58f,1.15f*.58f/.64f,s1*.58f/.64f);
        }
        if(key==136)return Sweep(u,s0,s1,.22f,.20f,.73f,.72f,.97f);
        // Keep the high wave open for the crest, while a forward wave
        // takes its time going out and has a smaller reverse arc.
        if(key==40)return Sweep(u,s0,s1,.31f,.34f,.73f,.69f,.98f);
        if(key==41)return Sweep(u,s0,s1,.24f,.24f,.73f,.73f,1.02f);
        if(key==35)return Sweep(u,s0,s1,.25f,.23f,.69f,.68f,1.02f);
        if(key==28)return Sweep(u,s0,s1,.30f,.33f,.74f,.715f,.92f);
        if(key==605)return Sweep(u,s0,s1,.27f,.23f,.68f,.69f,1.02f);
        if(key==602)return Sweep(u,s0,s1,.29f,.31f,.73f,.73f,.98f);
        if(key==175)return Sweep(u,s0,s1,.25f,.23f,.78f,.79f,1.07f);
        if(key==148)return Sweep(u,s0,s1,.37f,.41f,.64f,.63f,.89f);
        if(key==149)return Sweep(u,s0,s1,.26f,.29f,.76f,.74f,.94f);
        if(key!=152&&key!=154)return Cubic(u,s0,s1);
        if(u<.26f)return .21f*Cubic(u/.26f,s0*.26f/.21f,.9f*.26f/.21f);
        if(u<.53f)return .21f+.29f*Cubic((u-.26f)/.27f,.9f*.27f/.29f,1.17f*.27f/.29f);
        if(u<.76f)return .50f+.23f*Cubic((u-.53f)/.23f,1.17f,.94f);
        return .73f+.27f*Cubic((u-.76f)/.24f,.94f*.24f/.27f,s1*.24f/.27f);
    }
    // Match the outgoing and incoming joint velocities at both sides of
    // the join. The returned scalar is the continuous UI/face cursor.
    static float Forward(int key,int left,int right,float time,float length,float period,float recovery,int cap,
        float slope,int seed,out string phase,out int pass,out StrokeSample detail){
        detail=default;pass=1;phase="手势";
        int count=Passes(length,period,recovery,cap);
        float stroke=(length-(count-1)*recovery)/count;
        bool present=key==24||key==25;
        float endSpeed=present?.84f:slope;
        float previous=0;
        for(int i=0;i<count;i++){
            pass=i+1;
            var style=Style.Pick(key,i,seed);
            // Move internal beat boundaries only. Offsets telescope to zero,
            // so neither the recovery nor the final audio deadline can drift.
            float boundary=i==count-1?0:style.spacing;
            float ratio=1+boundary-previous;
            float span=stroke*ratio;
            previous=boundary;
            if(time<=span||i==count-1){
                phase=count==1?"手势":"正向循环";
                float t=Mathf.Clamp01(time/span);
                float gain=(i==0?Blend(t/.5f):1)*(i==count-1?Blend((1-t)/.5f):1);
                detail.offset=style.offset*gain;
                float timeAt=Warp(t,style.timing);
                    float local=style.DetailTime(timeAt,span,period>0?(span/period-.80f)/.18f:1f);
                detail.palm=style.Local(key,
                        present?style.Present(timeAt,i>0):style.Gesture(key,timeAt),
                        present?style.Present(local,i>0):style.Gesture(key,local));
                return Mathf.Lerp(left,right,Travel(key,timeAt,slope*ratio,endSpeed*ratio));
            }
            time-=span;
            if(time<recovery){
                phase="回接";
                float t=time/recovery;
                // Vary the release within a fixed beat. The warp has unit
                // slope at both seams, so it cannot shift the next gesture.
                t=Warp(t,(present?.038f:Limits(key).tempo)*(2*style.beat-1));
                detail.from=right;detail.to=left;detail.join=t;
                var upcoming=Style.Pick(key,i+1,seed);
                    // Flexion follows the elbow. Both envelopes have zero seam velocities.
                    float lag=Warp(t,-.14f);
                    float fingers=16*lag*lag*(1-lag)*(1-lag);
                fingers*=.78f+.22f*4*lag*(1-lag);
                    if(present){
                    // Keep the palm cupped through the return. Ease through a
                    // shallow inward arc rather than sliding between two poses.
                    float arc=16*t*t*(1-t)*(1-t);
                    detail.palm.reach=-(.009f+.005f*style.emphasis)*arc;
                    detail.palm.height=(.004f+.012f*style.arc)*arc;
                    detail.palm.depth=-(.004f+.009f*style.beat)*arc;
                    detail.palm.roll=(2.1f-4.2f*style.arc)*arc;
                    // Leave a little air between the fingers. The next pass
                    // inherits that opening until the new accent takes over.
                    detail.palm.fold=fingers*(.08f+.12f*style.emphasis);
                    detail.palm.open=.33f*Blend(t/.84f);
                    detail.palm.nod=-.46f*arc;
                }
                else if(key==41){
                    // The palm remains open at the wrist reversal; no second lift.
                    detail.palm.height=style.WaveReturnHeight(upcoming)*fingers;
                    detail.palm.roll=(style.arc-.5f)*1.3f*fingers;
                }
                else if(key==40){
                    // Keep the fingers softly extended as the elbow changes direction.
                    detail.palm.height=-.006f*fingers;
                    detail.palm.open=(.093f+.075f*style.emphasis)*fingers;
                    detail.palm.roll=-1.8f*fingers;
                }
                else if(key==35||key==605){
                    detail.palm.open=.075f*fingers;
                    detail.palm.height=(key==35?.004f:-.005f)*fingers;
                    detail.palm.roll=(key==35?1.1f:-.75f)*fingers;
                }
                else if(key==114||key==175){
                    detail.palm.fold=.14f*fingers;
                    detail.palm.height=(key==175?.0016f:-.001f)*fingers;
                }
                else if(key==136){
                    // Release finger pressure instead of holding both tips still through the seam.
                    detail.palm.open=.005f*fingers;
                }
                else if(key==287){
                    detail.palm.height=.005f*fingers;
                    detail.palm.depth=-.006f*fingers;
                    detail.palm.roll=.8f*fingers;
                }
                else if(key==38||key==144||key==150){
                    float arc=16*t*t*(1-t)*(1-t);
                    detail.palm.height=-(key==38?.003f:key==150?.012f:.008f)*arc;
                    detail.palm.reach=-(key==38?.004f:.009f)*arc;
                    detail.palm.fold=(.12f+.12f*style.arc)*fingers;
                    detail.palm.roll=fingers*(style.beat-.5f)*(key==150?1.9f:2.8f);
                }
                else if(key==29||key==31||key==152||key==154){
                    float arc=16*t*t*(1-t)*(1-t);
                    bool offering=key==29||key==31;
                    detail.palm.reach=-(offering?.017f:.010f)*arc*(.86f+.28f*upcoming.emphasis);
                    detail.palm.height=(offering?-.021f:-.013f)*arc;
                    detail.palm.depth=(.005f+.008f*style.beat)*arc;
                    detail.palm.fold=(.21f+.23f*style.arc)*fingers;
                    detail.palm.nod=-.39f*arc;
                }
                detail.offset=Vector3.Lerp(style.offset,upcoming.offset,Blend(t));
                detail.outFrames=Mathf.Min(6f,endSpeed*(right-left)/stroke*recovery/3);
                detail.inFrames=Mathf.Min(6f,slope*(right-left)/stroke*recovery/3);
                return Mathf.Lerp(right,left,t*t*(3-2*t));
            }
            time-=recovery;
        }
        return right;
    }
}
