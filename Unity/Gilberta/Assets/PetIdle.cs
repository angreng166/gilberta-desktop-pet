using UnityEngine;
using System;
using System.Collections.Generic;

// Authored in the model's standing frame (+X anatomical left, -Z forward).
// The leading glance, arm path, expression and release have separate timings.
public sealed partial class PetIdle {
    public static readonly string[] Titles={"侧耳听风","看看手心","轻理鬓发","伸个懒腰","掩口轻笑","悠闲轻晃","掩口哈欠","信使来信","指尖凝雨","重力轻跃","待机1 · 轻舞","待机2 · 张望"};
    static readonly float[] Lengths={5.8f,6.4f,6.2f,7.2f,5.1f,6.8f,6.1f,7.4f,7.1f,7.6f,9.6f,23.4f};
    readonly Transform root,body,chest,head,pelvis,midSpine;
    readonly Transform[] ears;
    readonly Hand[] hands;
    readonly Leg[] legs;
    readonly System.Random random;
    readonly int[] bag=System.Array.FindAll(new[]{0,1,2,3,4,5,6,7,8,9},i=>LeisureLibrary.IsIdle(i+1));
    int count,last=-1,action=-1,queued=-1;
    float clock,age,wait,phase,weight,shift,from,to,shiftAge,shiftLength,shiftWait,side,tempo,headWeight;
    bool cancelling,requested;
    public float TurnWeight {get;private set;}
    public float Turn {get;private set;}
    public float Flight {get;private set;}
    public float Smile,Soft,Close,Raise,Open,Attention;
    readonly MessengerProps props;
    readonly Gilberta owner;
    public void IncludeProps(ref Rect bounds,Quaternion view)=>props.IncludeBounds(ref bounds,view);
    public float PropClearance(Quaternion view)=>props.Clearance(view);
    public float Lids,Drowsy,Round,Alert,Grin;
    float fxTime,fx;
    internal void ProtectHands(){
        foreach(var hand in hands)hand.GuardFace();
    }
    public void Present(){
        // FitArms can change the palm position after the authored gesture.
        
        props.Show(action,side,fxTime,fx,owner.PetView);
    }
    public Vector2 Look;
    public int Current=>action; public float WebTime=>action<0?0:age/Lengths[action];
    internal int PreviewSide {get;set;}
    internal readonly LeisureLibrary library;
    int ordinary;
    float quietBlend,transfer;
    internal float QuietHands=>Ease(quietBlend);
    internal float RestShare {get;private set;}=1;
    internal void HoldForHandReview(){wait=60;}
    bool wasBack,backCooldown;
    public PetIdle(Gilberta pet,System.Random rng){
        library=new LeisureLibrary(pet,rng);
        owner=pet;random=rng;pelvis=pet.Bone("下半身");midSpine=pet.Bone("上半身1");props=new MessengerProps(pet);
        root=pet.Model;body=pet.Bone("上半身");chest=pet.Bone("上半身2");head=pet.Bone("頭");
        hands=new[]{new Hand(pet,".L",1),new Hand(pet,".R",-1)};
        ears=new[]{pet.Bone("ear_base_L_a_01_jnt"),pet.Bone("ear_base_R_a_01_jnt")};
        legs=new[]{new Leg(pet,".L",1),new Leg(pet,".R",-1),
                   new Leg(pet,"D.L",1),new Leg(pet,"D.R",-1)};
        Reset();
    }
    float Rand(float a,float b)=>Mathf.Lerp(a,b,(float)random.NextDouble());
    static float Ease(float t){t=Mathf.Clamp01(t);return t*t*t*(10+t*(6*t-15));}
    static float Span(float t,float a,float b,float c,float d)=>Ease((t-a)/(b-a))*Ease((d-t)/(d-c));
    public void Reset(){
        ClearReflection();ResetSpeech();quietBlend=transfer=0;RestShare=1;
        library.Reset();ordinary=0;wasBack=backCooldown=false;props.Hide();TurnWeight=Turn=Flight=fx=Lids=Drowsy=Round=Alert=Grin=0;queued=action=-1;wait=Rand(2.4f,4.2f);clock=age=phase=weight=shift=from=to=shiftAge=0;
        headWeight=0;shiftWait=1.2f;shiftLength=1;requested=cancelling=false;
        Smile=Soft=Close=Raise=Open=Attention=0;Look=Vector2.zero;
    }
    public void Request(int i){if(i>=0&&i<Titles.Length+LeisureLibrary.MenuIds.Length)queued=i;}
    int Next(){
        if(count==0){
            for(int i=bag.Length-1;i>0;i--){
                int k=random.Next(i+1),temp=bag[k];bag[k]=bag[i];bag[i]=temp;
            }
            if(bag[bag.Length-1]==last){bag[bag.Length-1]=bag[0];bag[0]=last;}
            count=bag.Length;
        }
        // A preview can change the last action mid-bag.
        if(count>1 && bag[count-1]==last){bag[count-1]=bag[0];bag[0]=last;}
        return bag[--count];
    }
    void Start(int id,bool manual){
        action=last=id;requested=manual;age=0;weight=0;cancelling=false;
        side=random.Next(2)==0?1:-1;
        // Procedural motions already solve each side using its own joints.
        // The same hand drives the prop, wrist, gaze and shoulder throughout.
        if(GestureSides.Available(id+1))side=library.directions.Choose(id+1)?-1:1;
        if((id==3||id==9) && PreviewSide!=0)side=PreviewSide;
        tempo=manual||id>=10?1:Rand(.94f,1f);
    }
    public void Apply(float dt,bool enabled,bool engaged,bool sway){
        dt=Mathf.Min(dt,.05f);clock+=dt;
        bool talking=speech!=null&&(speech.Active||speech.Preparing);
        engaged|=talking;
        bool back=library.BackView;
        if(!back)backCooldown=false;
        if(back&&!wasBack&&enabled&&action<0&&!library.Playing)wait=Mathf.Min(wait,1.2f);
        wasBack=back;
        bool interrupt=engaged||(!enabled&&!requested);
        if(action>=0&&(interrupt||queued>=0))cancelling=true;
        if(action>=0){
            if(cancelling){
                weight=Mathf.MoveTowards(weight,0,dt*(talking&&action<7?2.2f:queued>=0?1.65f:1.42f));
                age+=dt*tempo*Ease(weight);
            }
            else{age+=dt*tempo;weight=Mathf.Min(1,weight+dt*1.85f);}
            if((cancelling&&weight<=0)||age>=Lengths[action]){
                action=-1;weight=0;requested=false;wait=Rand(5.5f,12.5f);
            }
        }
        if(library.Playing&&!library.SpeechPlaying){
            library.Step(dt,engaged||queued>=0||(!enabled&&!requested));
            if(!library.Playing){requested=false;wait=Rand(6,13);}
        }
        if(action<0&&!engaged&&!library.Playing){
            if(queued>=Titles.Length){int choice=LeisureLibrary.MenuIds[queued-Titles.Length];queued=-1;
                if(choice!=609||back){requested=true;if(choice==504)library.BeginStaff();else library.Start(choice);backCooldown=choice==609;}}else if(queued>=0){Start(queued,true);queued=-1;}
            else if(enabled&&(wait-=dt)<=0){
                if(back&&!backCooldown&&LeisureLibrary.IsIdle(609)&&random.NextDouble()<.75){library.Start(609);backCooldown=true;ordinary=0;}
                else if(ordinary>=2||ordinary>0&&random.NextDouble()<.64){backCooldown=false;ordinary=0;Start(Next(),false);}
                else{backCooldown=false;ordinary++;library.Next();}
            }
        }else if(engaged)wait=Mathf.Max(wait,2.5f);
        UpdateSpeech(dt);
        // A gradual change of supporting foot is independent of the gesture.
        phase=Mathf.MoveTowards(phase,enabled?1:0,dt*.95f);
        if((shiftWait-=dt)<=0 && (action!=3 && action!=5 && action<9)){
            from=shift;to=(to>0?-1:to<0?1:random.Next(2)==0?-1:1)*Rand(.64f,1);
            shiftAge=0;shiftLength=Rand(1.65f,2.6f);shiftWait=Rand(7.2f,13.5f);
        }
        shiftAge+=dt;
        shift=Mathf.Lerp(from,to,Ease(shiftAge/shiftLength));
        // A small lag behind a change of supporting foot. Fade before authored poses take over.
        // Carry the resting silhouette back in as the source releases.
        // Neither the menu queue nor Playing changes the arm in a single tick.
        float localGain=action<0?0:Ease(weight)*Ease((Lengths[action]-age)/.68f);
        RestShare=action>=0?1-localGain:library.RestShare;
        float quietTarget=engaged?0:RestShare;
        quietBlend=Mathf.MoveTowards(quietBlend,quietTarget,dt*(quietTarget>quietBlend?1.42f:2.65f));
        float progress=Mathf.Clamp01(shiftAge/shiftLength);
        float velocity=(to-from)*30f*progress*progress*(1-progress)*(1-progress)/shiftLength;
        transfer=Mathf.Lerp(transfer,velocity,1-Mathf.Exp(-dt*6f));
        float natural=Ease(phase), t=action<0?0:age/Lengths[action], gain=localGain;
        float breath=Mathf.Sin(clock*1.43f+.22f*Mathf.Sin(.54f*clock));
        float hips=shift*natural;
        int poseId=action;
        if(speechMicro>0){
            // Keep the resting hands shaped. Only attenuate the breathing and
            // lateral transfer, not the entire garment-specific resting pose.
            hips*=Mathf.Lerp(1,.36f*speechRest,speechMicro);
            breath*=Mathf.Lerp(1,speechRest,speechMicro);
        }
        if(speechLocal>=1&&speechLocal<=7){
            poseId=speechLocal-1;
            gain=speechGain;
            t=speechT;
        }
        float upper=0,lower=0,roll=0,curl=0,twist=0,perk=0,arc=0;
        float smile=0,soft=0,closed=0,raise=0,open=0;
        Vector3 pose=Vector3.zero,chin=Vector3.zero,waist=Vector3.zero;
        Vector2 eyes=Vector2.zero;
        float glance=Span(t,.01f,.115f,.63f,.775f);
        float settle=Span(t,.06f,.34f,.63f,.95f);
        float hand=Span(t,.095f,.415f,.595f,.963f);
        float lift=Span(t,.055f,.31f,.69f,.985f);
        float after=Span(t,.52f,.71f,.81f,1);
        float airborne=0;
        fxTime=t;Flight=fx=Lids=Drowsy=Round=Alert=Grin=0;
        TurnWeight=Turn=0;
        if(action>=10){
            ReferencePose(action==10,age,gain,natural,breath,hips,dt,sway);
            return;
        }
        switch(poseId){
            case 0: // A sound, a second little ear turn, then an answering smile.
                eyes=new Vector2(-side*6,2.5f)*glance;
                perk=Span(t,.04f,.12f,.18f,.36f)+.55f*Span(t,.31f,.39f,.44f,.6f);
                chin=new Vector3(4,-side*19,side*7)*settle;
                pose=new Vector3(0,-side*6,-side*1.8f)*lift;
                float follow=Span(t,.34f,.46f,.51f,.70f);
                chin+=new Vector3(-3,side*4,side*2)*follow;
                eyes+=new Vector2(side*2,-3)*Span(t,.29f,.37f,.49f,.61f);
                raise=.22f*glance;smile=.44f*after;soft=.35f*after;break;
            case 1: // Turn a gloved hand palm-up and inspect the fingertips.
                upper=lift;lower=hand;twist=Span(t,.28f,.49f,.59f,.78f);
                roll=twist*36;curl=Span(t,.4f,.50f,.53f,.67f);
                eyes=new Vector2(-side*3,-5)*Span(t,.19f,.30f,.64f,.79f);
                chin=new Vector3(-15,-side*13,-side*5)*Span(t,.18f,.39f,.61f,.86f);
                chin.z+=side*3*Span(t,.41f,.54f,.6f,.8f);
                pose=new Vector3(-3,-side*4,side*1.5f)*lift;
                smile=.31f*settle;raise=.18f*twist;break;
            case 2: // Sweep past the temple, then trail down and out.
                upper=Span(t,.034f,.34f,.61f,.94f);lower=Span(t,.076f,.413f,.59f,.983f);arc=Span(t,.36f,.625f,.695f,.89f);
                chin=new Vector3(-4,side*7,-side*6)*settle;
                pose.z=side*2*lift;eyes=new Vector2(side*3,-2)*glance;
                if(speechLocal==3){
                    chin.x+=hairBeat.nod;chin.z+=side*hairBeat.lean*.84f;
                }
                Lids=.94f*gain*Span(t,.375f,.422f,.449f,.52f);
                smile=.45f*Span(t,.31f,.54f,.68f,.94f);soft=.46f*smile;break;
            case 3:
                // The weight shift leads the rib cage. Let the head settle last.
                float gather=Span(t,.012f,.132f,.151f,.305f);
                float inhale=Span(t,.155f,.385f,.43f,.699f);
                float arch=Span(t,.246f,.467f,.506f,.732f);
                float lean=Span(t,.302f,.527f,.542f,.80f);
                float release=Span(t,.532f,.743f,.763f,.948f);
                float settleHead=Span(t,.605f,.783f,.797f,.984f);
                float finish=Span(t,.737f,.865f,.89f,.999f);
                float load=Span(t,.052f,.37f,.59f,.979f);
                hips=Mathf.Lerp(hips,side*(.41f+.70f*lean-.54f*release),gain*load);
                upper=Span(t,.104f,.441f,.55f,.874f);
                lower=Span(t,.038f,.369f,.56f,.946f);
                waist=new Vector3(-1.6f*gather+2.9f*inhale-1.8f*release,
                    side*(3.4f*inhale-2.2f*release),side*(5.3f*Span(t,.218f,.477f,.516f,.747f)-1.4f*release));
                pose=new Vector3(-3.2f*gather+4.6f*arch-2.2f*release,
                    side*(8.3f*arch-2.5f*release),side*(9.5f*lean-2.1f*gather-1.4f*release));
                chin=new Vector3(-7*gather+8.6f*inhale-2.6f*lean-6.2f*settleHead+2.2f*finish,
                    side*(-15*inhale+4*lean+6*settleHead),side*(-4*gather+4.5f*lean+3.9f*finish));
                eyes=new Vector2(side*(-5*Span(t,.116f,.21f,.30f,.53f)+2*release),
                    -3*gather+4*inhale-3*settleHead);
                // Sleepy lids, a long contented squint, then a quiet breath out.
                Drowsy=gain*(.78f*Span(t,.012f,.115f,.144f,.226f)+.33f*release);
                closed=.986f*Span(t,.249f,.337f,.557f,.701f);
                Lids=gain*Span(t,.755f,.781f,.792f,.837f);
                float sigh=Span(t,.51f,.616f,.649f,.766f);
                Round=gain*(.075f*Span(t,.154f,.241f,.28f,.391f)+.125f*sigh);
                open=.122f*inhale+.148f*sigh;
                smile=.44f*arch+.54f*Span(t,.656f,.808f,.85f,.997f);
                soft=.39f*lean+.32f*finish;
                raise=.135f*Span(t,.134f,.226f,.24f,.35f)+.095f*finish;
                perk=-.42f*gather-.62f*arch+.55f*Span(t,.625f,.72f,.732f,.874f);break;
            case 4: // Quiet laugh with two smaller shoulder accents.
                upper=lift;lower=hand;
                float laugh=Span(t,.30f,.38f,.41f,.5f)+.65f*Span(t,.48f,.55f,.58f,.66f);
                pose.x=-4*settle-1.6f*laugh;
                lower-=.024f*laugh;
                chin=new Vector3(-5*settle-2*laugh,side*6*settle,side*7*settle);
                closed=.98f*Span(t,.23f,.33f,.55f,.71f);smile=.69f*lift;soft=.6f*settle;open=.13f*laugh;break;
            case 5:
                float rockPhase=speechLocal==6?rockTime:t*10.4f;
                float rock=side*Mathf.Sin(rockPhase)*Span(t,0,.26f,.69f,1)*(speechLocal==6?rockSize:1);
                hips+=gain*(.55f*rock-.35f*hips*settle);
                pose.z=3.2f*rock;chin.z=3*side*Mathf.Sin(rockPhase-.57f)*lift*(speechLocal==6?rockTilt:1);
                chin.x=3*settle;eyes.y=2*glance;
                closed=.96f*Span(t,.23f,.31f,.49f,.61f);
                smile=.5f*lift;soft=.41f*settle;break;
            case 6:
                upper=Span(t,.05f,.32f,.60f,.93f);lower=Span(t,.072f,.35f,.58f,.94f)*(1-.047f*after);
                Drowsy=gain*Span(t,.02f,.21f,.66f,.96f);
                Lids=gain*(Span(t,.22f,.35f,.51f,.73f)+.61f*Span(t,.754f,.777f,.79f,.831f));
                float jaw=Span(t,.19f,.41f,.47f,.67f);
                Round=gain*.21f*Span(t,.16f,.33f,.5f,.69f);
                open=.32f*jaw;smile=.19f*after;
                chin=new Vector3(7*jaw-5*after,side*4*lift,-side*5*settle);
                pose.x=3*jaw-4*after;eyes.y=-4*lift;break;
            case 7:
            case 8:
                bool letter=action==7;
                upper=lift;lower=hand;roll=(letter?28:35)*settle;
                fx=gain*Span(t,.285f,.405f,.61f,.738f);
                float trace=Mathf.Sin((t-.34f)*14)*settle;
                var palmAxis=root.TransformDirection(.27f*side,0,-.4f);
                float space=Mathf.Abs(Vector3.Dot(owner.PetView*Vector3.right,palmAxis));
                float dip=Ease((.405f-space)/.34f);
                // A low viewing angle projects the near hand higher on screen.
                float pitchLift=Mathf.Clamp01(2.6f*(owner.PetView*Vector3.forward).y);
                lower*=.975f+.025f*trace-(.26f+.20f*pitchLift)*dip;
                chin.x=-7*settle*dip;
                roll+=trace*6;
                curl=.48f*Span(t,.55f,.695f,.73f,.86f)+.27f*Span(t,.15f,.255f,.28f,.405f);
                if(!letter){
                    float waterFollow=Span(t,.33f,.42f,.58f,.67f);
                    roll+=8*waterFollow*Mathf.Sin(t*13+.4f);
                    curl+=.22f*waterFollow*(.5f+.5f*Mathf.Cos(t*18));
                }
                chin+=new Vector3(-8*settle+2*trace,-side*(letter?24:19)*settle,side*5*lift);
                eyes=new Vector2(-side*(letter?6:5)*glance,-4*glance+2*trace);
                pose.y=-side*6*lift;perk=Span(t,.32f,.42f,.46f,.64f);
                smile=.42f*Span(t,.39f,.59f,.73f,.91f);raise=.20f*perk;
                soft=.42f*smile;
                open=(letter?.06f:.10f)*Span(t,.31f,.4f,.455f,.556f);
                Lids=gain*Span(t,.699f,.723f,.731f,.765f);break;
            case 9:
                // Let the body drift through a shallow trough without resetting its pose.
                float push=Span(t,.009f,.099f,.103f,.206f);
                float land=Span(t,.777f,.882f,.885f,.998f);
                float rise=Mathf.SmoothStep(0,1,Mathf.InverseLerp(.14f,.337f,t));
                float sink=Mathf.SmoothStep(0,1,Mathf.InverseLerp(.337f,.517f,t));
                float drift=Mathf.SmoothStep(0,1,Mathf.InverseLerp(.517f,.666f,t));
                float fall=Mathf.SmoothStep(0,1,Mathf.InverseLerp(.666f,.86f,t));
                airborne=gain*rise*(1-fall);
                Flight=airborne*(.201f-.074f*sink+.046f*drift);
                float balance=Span(t,.132f,.351f,.376f,.744f);
                float easeBack=Span(t,.38f,.657f,.699f,.91f);
                float buoy=Span(t,.17f,.37f,.65f,.888f);
                fx=gain*Span(t,.058f,.245f,.755f,.954f);
                hips=Mathf.Lerp(hips,side*(.15f*balance-.07f*easeBack),gain*lift);
                upper=Span(t,.047f,.36f,.696f,.972f)*(.82f+.18f*balance);
                lower=Span(t,.113f,.395f,.711f,.977f)*(.84f+.16f*Span(t,.221f,.409f,.44f,.673f));
                waist=new Vector3(1.7f*settle-.46f*(push+land),side*2.7f*settle,side*(1.9f*balance-1.2f*easeBack));
                pose=new Vector3(3.3f*buoy-2.35f*push-2*land,side*(6*balance+1.8f*easeBack),side*(3.6f*balance-1.5f*easeBack));
                float lookUp=Span(t,.103f,.325f,.413f,.699f);
                float nod=Span(t,.703f,.872f,.884f,.995f);
                chin=new Vector3(-4*push+6*lookUp+1.4f*easeBack-5*nod,side*(-8*lookUp+2*easeBack),side*(3.6f*Span(t,.18f,.407f,.456f,.746f)-1.6f*nod));
                eyes=new Vector2(side*(-3*lookUp+2*easeBack),3*lookUp-5*Span(t,.638f,.78f,.836f,.932f));
                raise=.185f*lookUp;
                float intake=Span(t,.085f,.213f,.233f,.333f);
                float exhale=Span(t,.606f,.724f,.743f,.837f);
                float delight=Span(t,.243f,.382f,.425f,.601f);
                open=.137f*intake+.18f*delight+.094f*exhale;
                Round=gain*(.14f*intake+.115f*exhale);
                closed=.986f*Span(t,.311f,.388f,.467f,.562f);
                Lids=gain*Span(t,.83f,.854f,.861f,.893f);
                curl=.21f*push+.26f*land;
                smile=.57f*Span(t,.239f,.394f,.511f,.731f)+.36f*Span(t,.731f,.863f,.907f,.999f);
                soft=.34f*lift;perk=.57f*lookUp+.26f*easeBack-.34f*(push+land);break;
        }
        if(speechLocal>=1&&speechLocal<=7){
            // No programmed squint or smile on top of the speaking face.
            if(speech.Speaking)smile=soft=closed=raise=open=Lids=0;
            if(speech.HeadControl)chin*=.6f;
        }
        Smile=(.075f*natural+smile*gain)*(1-Drowsy);Soft=(.06f*natural+soft*gain)*(1-Drowsy);Close=closed*gain;
        Raise=raise*gain;Open=open*gain;Look=eyes*gain;Attention=lift*gain;
        foreach(var leg in legs)leg.Anchor();
        float drop=.0025f*natural+.004f*hips*hips;
        if(poseId==3)drop+=gain*(.018f*Span(t,.01f,.131f,.15f,.34f)+.014f*Span(t,.585f,.739f,.76f,.946f));
        if(action==9)drop+=gain*(.021f*Span(t,.008f,.104f,.107f,.19f)+.016f*Span(t,.813f,.881f,.886f,.998f));
        root.position+=root.TransformDirection(.036f*hips,-drop,.004f*hips);
        if(natural>0||hips!=0)foreach(var leg in legs)leg.Plant(root);
        if(airborne>0){
            root.position+=root.up*Flight+root.right*(.023f*side*airborne*Mathf.Sin(6.4f*t-.75f));
            // Stagger the knees, then reach down with the supporting foot first.
            float tuck=Span(t,.16f,.368f,.409f,.763f);
            float trailLeg=Span(t,.329f,.606f,.632f,.816f);
            float point=Span(t,.193f,.355f,.644f,.835f);
            foreach(var leg in legs)leg.Float(root,side,airborne,tuck,trailLeg,point);
        }
        body.Rotate(waist*gain+new Vector3(0,2.2f*hips,-1.55f*hips));
        chest.Rotate(pose*gain+new Vector3(.64f*breath*natural,-3.4f*hips,2.15f*hips));
        headWeight=Mathf.MoveTowards(headWeight,sway?1:0,dt*2.6f);
        head.Rotate((chin*gain+new Vector3(0,1.8f*hips,-2.3f*hips))*Ease(headWeight));
        for(int i=0;i<2;i++){
            float sign=i==0?1:-1;
            bool active=poseId==3||action==9||side==sign;
            float arm=active?upper*gain:0, fore=active?lower*gain:0;
            if(action==9&&sign!=side){
                arm=Span(t,.073f,.389f,.713f,.951f)*gain*(.78f+.14f*Span(t,.32f,.587f,.609f,.822f));
                fore=Span(t,.146f,.431f,.727f,.962f)*gain*(.79f+.13f*Span(t,.354f,.631f,.654f,.848f));
            }
            if(poseId==3&&sign!=side){
                arm=Span(t,.094f,.37f,.515f,.786f)*gain;
                fore=Span(t,.082f,.345f,.544f,.844f)*gain;
            }
            // Keep a resting arm relaxed during listening, blinks and one-handed actions.
            float armRest=enabled?Mathf.Max(natural,QuietHands):1;
            // Ease the knit resting wrist only once. The arm already has a
            // curved lift and Pose blends the wrist in local time.
            float openArm=Mathf.Max(arm,fore);
            float freeArm=owner.WearsKnit?armRest*(speechLocal==3||speechLocal==5||speechLocal==7?
                1-Mathf.Clamp01(openArm*1.23f):1-Ease(openArm*2.25f)):0;
            hands[i].Pose(root,poseId,arm,fore,active?arc*gain:0,roll*gain,active?curl*gain:0,armRest,breath,hips,t,side==sign,freeArm,clock);
            // The coat's resting width belongs to the arm, not to the
            // quiet-finger layer. Let the actual lift or the library's
            // bone blend take it over, including during speech preparation.
            float hanging=natural*(1-Ease(openArm*2.25f));
            hands[i].Quiet(root,clock,QuietHands*(1-Ease(openArm)),transfer*natural,owner.WearsKnit,armRest,hanging);
            if(speechLocal==3&&sign==side){
                hands[i].Guide(root,sign*hairBeat.depth,hairBeat.height,gain,2.4f);
                hands[i].Wave(root,sign*hairBeat.roll,0,0,gain);
                hands[i].Fan(0,hairBeat.fold,0,hairBeat.fold*.76f,gain);
                if(owner.WearsKnit){
                    // The little finger follows the outside of the lock.
                    // Preserve the stroke by rolling only the last finger,
                    // with about 1.7 mm of clearance near the temple.
                    float load=Span(t,.40f,.50f,.61f,.68f)*gain;
                    if(load>.001f){
                        var first=owner.Bone(sign>0?"小指１.L":"小指１.R");
                        var tip=owner.Bone(sign>0?"小指先.L":"小指先.R");
                        if(first&&tip){
                            var ray=tip.position-first.position;
                            var away=head.TransformDirection(sign*.0008f,.0002f,-.0019f);
                            if(ray.sqrMagnitude>.000001f)
                                first.rotation=Quaternion.FromToRotation(ray,ray+away*load)*first.rotation;
                        }
                    }
                }
            }
            if(ears[i])ears[i].Rotate(0,0,sign*((sign==side?9:3)*perk*gain-4*Close+natural*1.3f*breath),Space.Self);
        }
    }

    // Source intervals begin at 13s and 23s. The measured lateral drift
    // drives the weight transfer, while each foot retains a world-space anchor.
    void ReferencePose(bool dance,float s,float gain,float natural,float breath,float baseHips,float dt,bool sway){
        float mix=gain*(dance?Span(s,0,.73f,8.85f,9.6f):Span(s,0,.85f,22.45f,23.4f));
        var twistCurve=dance?IdleChoreography.Twist:IdleChoreography.Turn;
        // The pelvis anticipates the turn. Each vertebral section samples its
        // own phase so inertia is preserved when the torso reverses.
        float turnScale=dance?1.37f:1.18f;
        float yaw=twistCurve.Evaluate(s)*turnScale;
        float arc=dance?IdleChoreography.Arc.Evaluate(s):0;
        float compression=dance?IdleChoreography.Bounce.Evaluate(s):0;
        float rib=dance?IdleChoreography.RibPitch.Evaluate(s):0;
        float follow=twistCurve.Evaluate(s-.096f)*turnScale;
        float travel=(dance?IdleChoreography.Travel1:IdleChoreography.Travel2).Evaluate(s);
        float kick=dance?IdleChoreography.Kick.Evaluate(s):0;
        float fold=dance?IdleChoreography.Fold.Evaluate(s):0;
        float toe=(dance?IdleChoreography.Point1:IdleChoreography.Toe).Evaluate(s);
        float support=dance?Span(s,4.02f,4.93f,6.91f,7.42f):Span(s,3.2f,4.22f,8.58f,9.72f);
        int foot=dance?-1:1;
        float shiftTarget=(dance?1.56f:1.13f)*travel-(dance?.44f:.68f)*foot*support;
        float excess=Mathf.Max(0,Mathf.Abs(shiftTarget)-1.54f);
        float hips=Mathf.Lerp(baseHips,shiftTarget-Mathf.Sign(shiftTarget)*excess*excess/(.33f+excess),mix);
        float lateral=0,settle=0;
        if(!dance){
            float previous=hips;
            hips=Mathf.Lerp(baseHips,IdleChoreography.HipSway.Evaluate(s),mix);
            // The shoulder follows the planted hip. Retain some counter-motion
            // rather than dragging the face across with the full pelvis shift.
            lateral=(.036f*(hips-previous)-mix*IdleChoreography.LookOffset.Evaluate(s))*91f;
            settle=mix*IdleChoreography.Settle.Evaluate(s);
        }
        float lift=dance?IdleChoreography.OpenArms.Evaluate(s):Span(s,8.73f,10.68f,11.51f,13.39f)*.32f;
        float chin=(dance?IdleChoreography.Tilt:IdleChoreography.Chin).Evaluate(s);
        float bow=Mathf.SmoothStep(0,1,Mathf.InverseLerp(2,-11,chin));
        float rock=dance?IdleChoreography.Rock.Evaluate(s):.14f*yaw-2.8f*travel;
        float spring=dance?Span(s,4.94f,5.31f,5.4f,5.83f)+Span(s,6.36f,6.62f,6.76f,7.33f):
            Span(s,1.01f,1.67f,1.81f,2.48f)+.53f*Span(s,5.93f,6.54f,6.7f,7.23f);
        foreach(var leg in legs)leg.Anchor();
        float pivot=twistCurve.Evaluate(s+(dance?.105f:.055f))*mix*(dance?.81f:.42f);
        if(pelvis){
            pelvis.Rotate(root.up,pivot,Space.World);
            if(dance)pelvis.Rotate(root.forward,-.66f*IdleChoreography.Arc.Evaluate(s+.09f)*mix,Space.World);
        }
        float dip=.0025f*natural+.004f*hips*hips+mix*(.011f*spring+.009f*bow)+.00026f*(Mathf.Sqrt(pivot*pivot+4)-2);
        if(dance)dip+=mix*(.021f*compression+.006f-.006f*spring);
        else dip+=.016f*settle;
        // Forward bend is independent of the chin. Both takes begin in the
        // smiling pose, while the dance carries the lean through each reversal.
        float greeting=dance?Span(s,0,.67f,1.03f,1.83f):Span(s,0,.81f,1.62f,2.58f);
        float turning=dance?Span(s,1.06f,1.92f,3.94f,4.86f):0;
        float returnBow=dance?Span(s,7.47f,8.11f,9.12f,9.6f):0;
        float secondSmile=dance?0:Span(s,3.44f,4.71f,5.42f,6.47f);
        float lean=mix*((dance?23:27)*greeting+turning*(17+3*compression)
            +24*returnBow+12*secondSmile);
        // Counterbalance over planted ankles before bending the lumbar spine.
        dip+=.00063f*lean;
        float swayArc=dance?Span(s,1.06f,1.69f,4.14f,4.86f):0;
        root.position+=root.TransformDirection(.036f*hips,-dip,.004f*hips+.0028f*rib*mix+.00185f*lean);
        foreach(var leg in legs){
            leg.Plant(root);
            if(dance)leg.StepOut(root,foot,kick,fold,toe,mix,s);
            else leg.LookStep(root,foot,toe,mix,s);
        }
        TurnWeight=mix;
        float glance=IdleChoreography.Gaze.Evaluate(s);
        float profile=Span(s,9.57f,11.19f,11.41f,12.35f);
        float gaze=dance?.47f*twistCurve.Evaluate(s+.064f):glance*(1.18f+.58f*profile);
        float lumbar=.32f*(dance?turnScale*twistCurve.Evaluate(s+.069f):yaw);
        float middle=midSpine?.21f*(dance?turnScale*twistCurve.Evaluate(s+.012f):follow):0;
        float thoracic=dance?(midSpine?.47f:.68f)*turnScale*twistCurve.Evaluate(s-.043f):.68f*yaw-middle;
        if(!dance){
            lumbar=.35f*turnScale*twistCurve.Evaluate(s+.092f);
            middle=midSpine?.23f*yaw:0;
            thoracic=(midSpine?.42f:.65f)*turnScale*twistCurve.Evaluate(s-.054f);
        }
        float shoulderYaw=lumbar+middle+thoracic;
        Turn=mix*(shoulderYaw*.84f+.36f*gaze);
        body.Rotate((.57f*rib-2.7f*bow)*mix,lumbar*mix+2.2f*hips,-1.55f*hips+(.09f*rock-.66f*arc)*mix);
        if(midSpine)midSpine.Rotate((.8f*breath+.18f*rib)*mix,middle*mix,(.14f*rock+.44f*arc)*mix);
        chest.Rotate(.64f*natural*breath+mix*(1.8f*lift-2.4f*bow+.25f*rib),thoracic*mix-3.4f*hips,2.15f*hips+(.33f*rock+1.1f*arc)*mix);
        if(dance)body.Rotate(root.forward,-1.23f*arc*mix*swayArc,Space.World);
        else {
            body.Rotate(root.forward,lateral,Space.World);
            chest.Rotate(root.forward,-.21f*lateral,Space.World);
            chest.Rotate(root.right,-2.7f*settle,Space.World);
        }
        // Apply after axial twist so the bend stays toward the viewer.
        body.Rotate(root.right,-.82f*lean,Space.World);
        chest.Rotate(root.right,-.18f*lean,Space.World);
        headWeight=Mathf.MoveTowards(headWeight,sway?1:0,dt*2.6f);
        float bank=(dance?IdleChoreography.HeadRoll:IdleChoreography.GlanceRoll).Evaluate(s);
        float pitch=dance?chin+1.38f*IdleChoreography.NodAccent.Evaluate(s)-4*lift:
            chin-6*profile+2*Span(s,16,17.35f,21.44f,22.15f)+3*Span(s,1.86f,2.4f,3.33f,4.25f)+3*Span(s,11.8f,12.6f,12.9f,13.5f);
        if(!dance){
            bank+=IdleChoreography.LookTilt.Evaluate(s);
            pitch+=4.5f*Span(s,1.81f,2.55f,2.98f,3.92f)
                -3.8f*Span(s,6.42f,7.22f,8.38f,9.19f)
                +5.2f*Span(s,12.8f,13.57f,14.02f,14.96f)
                +3.2f*Span(s,18.96f,19.58f,20.93f,21.74f);
        }
        float headMix=mix*Ease(headWeight);
        head.Rotate(new Vector3(pitch-.68f*rib,gaze-shoulderYaw,0)*headMix+new Vector3(0,1.8f*hips,-2.3f*hips)*((1-mix)*Ease(headWeight)));
        head.Rotate(root.forward,(bank-.53f*rock-.77f*arc+1.23f*arc*swayArc)*headMix,Space.World);
        head.Rotate(root.right,lean*(.73f+.17f*greeting)*Ease(headWeight),Space.World);
        if(!dance)head.Rotate(root.forward,-.62f*lateral*Ease(headWeight),Space.World);
        // The eyes pick out the next target before the chin changes course.
        float ahead=dance?.47f*twistCurve.Evaluate(s+.15f):1.22f*IdleChoreography.Gaze.Evaluate(s+.17f);
        Attention=mix;
        Look=new Vector2(.085f*gaze+.32f*(ahead-gaze),.11f*pitch)*mix;
        float faceMix=gain*(dance?Span(s,0,.35f,9.16f,9.6f):Span(s,0,.35f,22.85f,23.4f));
        float laugh,flourish;
        if(dance){
            // Smile eyes have an upward crescent. Use relaxed lids through the spin.
            Close=faceMix*(Span(s,0,.25f,1.10f,1.305f)+Span(s,7.17f,7.32f,9.35f,9.6f));
            float spin=Span(s,1.47f,1.66f,4.69f,4.97f);
            float dipBlink=Span(s,5.25f,5.39f,5.48f,5.68f)+Span(s,6.25f,6.41f,6.5f,6.71f);
            Lids=faceMix*(spin+dipBlink+.17f*Span(s,4.97f,5.04f,5.22f,5.34f)*(1-dipBlink));
            laugh=Span(s,1.18f,1.40f,1.61f,2.02f)+.79f*Span(s,7.23f,7.44f,7.68f,8.01f);
            flourish=Span(s,5.56f,5.82f,6.21f,6.4f);
            float part=IdleChoreography.Lilt.Evaluate(s);
            Grin=.075f*faceMix*Span(s,7.21f,7.43f,7.66f,7.99f);
            Open=faceMix*.355f*part;
            Round=faceMix*.058f*part;
            Alert=faceMix*(.27f*flourish+.13f*Span(s,1.18f,1.31f,1.43f,1.6f));
            Look+=faceMix*new Vector2(-2.6f*Span(s,4.71f,4.98f,5.21f,5.41f)+2*Span(s,6.48f,6.76f,6.97f,7.28f),-1.7f*lift);
        }else{
            Close=faceMix*(Span(s,0,.26f,1.94f,2.18f)+Span(s,3.43f,3.68f,5.37f,5.71f)
                +Span(s,13.75f,13.96f,15.69f,15.94f));
            Lids=faceMix*(Span(s,8.60f,8.73f,8.79f,8.95f)+Span(s,9.58f,9.71f,9.77f,9.94f)
                +Span(s,11.42f,11.56f,11.63f,11.78f)+.41f*Span(s,12.83f,12.97f,13,13.15f)
                +Span(s,18.84f,18.97f,19.02f,19.18f)+.86f*Span(s,21.43f,21.54f,21.6f,21.76f));
            laugh=Span(s,.8f,1.19f,1.97f,2.36f)+.79f*Span(s,6.54f,7.08f,8.46f,8.76f);
            float part=Span(s,1.98f,2.29f,2.46f,2.8f)+.74f*Span(s,13.05f,13.31f,13.7f,14.04f);
            flourish=Span(s,2.26f,2.73f,3.32f,3.56f)+Span(s,8.83f,9.2f,11.21f,11.58f)
                +Span(s,11.8f,12.12f,13.55f,13.85f)+Span(s,15.85f,16.15f,22.9f,23.36f);
            Grin=.73f*faceMix*laugh;
            Open=faceMix*(.025f*laugh+.21f*part);
            Round=.04f*part*faceMix;
            Alert=.38f*faceMix*flourish;
        }
        Drowsy=.34f*bow*faceMix*(1-Close);
        Smile=.07f*natural+faceMix*(.10f+.55f*Close+.21f*laugh+.19f*flourish);
        Soft=.055f*natural+faceMix*(.11f+.36f*Close+.19f*laugh);
        Raise=faceMix*(.13f*flourish+.095f*laugh);
        if(!dance){
            float warm=faceMix*(greeting+.55f*secondSmile);
            Smile+=.12f*warm;
            Soft+=.16f*warm;
            Grin+=.09f*warm*(1-laugh);
            Look.y+=1.8f*warm;
        }
        if(dance){
            Smile+=faceMix*(.21f*Lids-.28f*laugh+.18f*Span(s,7.71f,8.06f,8.62f,9.22f));
            Raise+=faceMix*(.12f*laugh+.07f*Span(s,1.66f,2.09f,3.49f,4.66f));
            Soft+=faceMix*.24f*Lids;
        }
        for(int i=0;i<2;i++){
            float sign=i==0?1:-1;
            hands[i].Pose(root,-1,0,0,0,0,(.27f-.2f*lift)*mix,natural,breath,hips,0,false,owner.WearsKnit?natural*(1-mix):0,clock);
            hands[i].Quiet(root,clock,QuietHands*(1-mix),transfer*natural,owner.WearsKnit,natural,natural*(1-mix));
            hands[i].Balance(root,mix,shoulderYaw,follow,lift,dance,s,lean);
            if(ears[i])ears[i].Rotate(0,0,sign*(mix*(5*lift-3*bow+.083f*follow)+Mathf.Lerp(natural,1,mix)*1.3f*breath));
        }
    }

    // Both the skin and the leg collision proxies must keep the same ankle anchors.
    internal void LibraryStep(int side,float shift,float step,float stride,float dip,float sourceBend=0){
        foreach(var leg in legs)leg.Anchor();
        root.position+=root.TransformDirection(-side*.024f*shift,-(.009f+dip)*shift,0);
        foreach(var leg in legs)leg.Place(root,side,step,stride,shift,dip,sourceBend);
    }
    // Upper and lower body are siblings in this rig. Pass the load through
    // the pelvis and bend both sets of leg bones against the same ankle anchors.
    internal void SupportTurn(float weight){
        if(!pelvis||weight<=0)return;
        // The source has no pelvis track. Read the actual rib-cage turn,
        // including time remapping, so the hips follow both directions.
        var lateral=Vector3.ProjectOnPlane(chest.right,root.up);
        float angle=Vector3.SignedAngle(root.right,lateral,root.up);
        float turn=weight*Mathf.Sin(angle*Mathf.Deg2Rad);
        float load=turn*turn;
        foreach(var leg in legs)leg.Anchor();
        root.position+=root.TransformDirection(-.023f*turn,-.0032f*weight-.008f*load,-.0035f*load);
        pelvis.Rotate(root.up,15f*turn,Space.World);
        pelvis.Rotate(root.forward,-1.35f*turn,Space.World);
        foreach(var leg in legs)leg.PlantTransfer(root);
    }
    internal void SupportedPose(int key,float t,float span,float weight,float breath=0){
        bool peace=key==222;
        float side=peace?1:-1;
        float duration=Mathf.Max(.01f,span);
        float ramp=Mathf.Min(duration*.39f,peace?.86f:1.15f);
        float tail=Mathf.Min(duration*.41f,peace?.96f:1.31f);
        float u=Mathf.Clamp01(t/ramp),v=Mathf.Clamp01((duration-t)/tail);
        float rise=Mathf.SmoothStep(0,1,u),fall=Mathf.SmoothStep(0,1,v);
        float load=weight*(.38f+.62f*rise*fall);
        float settle=Mathf.Sin(Mathf.PI*u),release=Mathf.Sin(Mathf.PI*v);
        float weightShift=load*(peace?.021f:.019f)+.0025f*breath*load;
        // A small bend absorbs the start and release. Both pulses are
        // flat at their endpoints, including when interrupted mid-beat.
        float dip=load*((peace?.0052f:.0046f)+.0033f*settle*settle+.0022f*release*release);
        foreach(var leg in legs)leg.Anchor();
        root.position+=root.TransformDirection(side*weightShift,-dip,-.003f*load);
        if(pelvis){
            pelvis.Rotate(root.up,-side*(peace?3.4f:4.25f)*load,Space.World);
            pelvis.Rotate(root.forward,side*(peace?1.42f:1.06f)*load,Space.World);
        }
        foreach(var leg in legs)leg.PlantTransfer(root);
        // Slightly delay the shoulders and let the eyes stay level.
        float counter=load*(settle*settle-release*release);
        chest.Rotate(root.forward,side*(.64f*counter+.32f*load),Space.World);
        head.Rotate(root.forward,-side*.39f*counter,Space.World);
    }
    sealed class Leg {
        public void Place(Transform root,int chosen,float k,float stride,float shift,float dip,float sourceBend){
            float travel=side==chosen?k:0;
            float lift=4*travel*(1-travel)*Mathf.Min(.026f,Mathf.Abs(stride)*.34f);
            var target=foot+root.TransformDirection(side*stride*.42f*travel,lift,-Mathf.Abs(stride)*travel);
            Solve(root,target,side*(.12f-4*dip*shift),sourceBend>0,sourceBend);
            ankle.Rotate(root.up,side*travel*(stride<0?-9:7),Space.World);
        }
        readonly Transform hip,knee,ankle;
        readonly float side;
        Vector3 foot;
        Quaternion rotation;
        public Leg(Gilberta pet,string suffix,float sign){
            hip=pet.Bone("足"+suffix);knee=pet.Bone("ひざ"+suffix);ankle=pet.Bone("足首"+suffix);side=sign;
        }
        public void Float(Transform root,float lead,float w,float tuck,float trail,float point){
            bool front=lead==side;
            float lift=front?11+23*tuck+5*trail:3+9*trail;
            float bend=front?24+39*tuck+12*trail:7+22*trail;
            float spread=front?2+5*tuck:1+3*trail;
            hip.Rotate(root.right,lift*w,Space.World);
            hip.Rotate(root.forward,side*spread*w,Space.World);
            knee.Rotate(root.right,-bend*w,Space.World);
            // The shin already pitches the foot. Limit the extra plantar flexion.
            ankle.Rotate(root.right,-(front?4+5*point:6+10*point)*w,Space.World);
        }
        public void StepOut(Transform root,int chosen,float k,float fold,float toe,float mix,float s){
            if(side!=chosen)return;
            // Set the thigh first, then let the shin catch up. Aim the shoe
            // relative to its planted rotation so a bent knee cannot double the pitch.
            float lead=IdleChoreography.Kick.Evaluate(s+.045f);
            float reach=37*k+9*lead+2*fold;
            float flex=10*k+57*fold;
            hip.Rotate(root.right,reach*mix,Space.World);
            knee.Rotate(root.right,-flex*mix,Space.World);
            float sweep=IdleChoreography.Sweep1.Evaluate(s);
            Vector3 line=ankle.position-hip.position;
            float x=Vector3.Dot(line,root.right);
            float y=-Vector3.Dot(line,root.up);
            float goal=Vector3.Dot(foot-hip.position,root.right)+sweep*mix;
            float shift=Mathf.Asin(Mathf.Clamp(goal/Mathf.Max(.1f,Mathf.Sqrt(x*x+y*y)),-.85f,.85f))-Mathf.Atan2(x,y);
            hip.Rotate(root.forward,shift*Mathf.Rad2Deg,Space.World);
            float swivel=-9*k+12*fold;
            ankle.rotation=rotation;
            ankle.Rotate(root.right,toe*mix,Space.World);
            ankle.Rotate(root.up,swivel*mix,Space.World);
        }
        public void LookStep(Transform root,int chosen,float pitch,float mix,float s){
            if(side!=chosen || s<=3.32f || s>=9.5f)return;
            float turn=IdleChoreography.ToeTurn.Evaluate(s);
            Vector3 goal=foot+root.TransformDirection(IdleChoreography.Sweep2.Evaluate(s),
                IdleChoreography.AnkleLift.Evaluate(s),-IdleChoreography.AnkleReach.Evaluate(s))*mix;
            // The knee initiates the inward sweep; the boot finishes it.
            float lead=IdleChoreography.ToeTurn.Evaluate(s+.075f);
            float pole=.12f*side+mix*(.23f*Span(s,3.58f,4.34f,4.85f,5.51f)-.008f*lead);
            Solve(root,goal,pole);
            ankle.Rotate(root.right,pitch*mix,Space.World);
            ankle.Rotate(root.up,turn*mix,Space.World);
        }
        public void Brace(Transform root,float inward){Solve(root,foot,side*inward);}
        public void Spring(Transform root,float kick,float air){
            hip.Rotate(root.right,(side>0?13:6)*kick,Space.World);
            hip.Rotate(root.forward,side*6*kick,Space.World);
            knee.Rotate(root.right,-(side>0?72:27)*kick,Space.World);
            ankle.Rotate(root.right,-12*air,Space.World);
        }
        public void Anchor(){foot=ankle.position;rotation=ankle.rotation;}
        public void Plant(Transform root)=>Solve(root,foot,.12f*side);
        public void DocumentFoot(Transform root,float pivot){
            Vector3 target=foot+root.TransformDirection(side*.027f*pivot,.010f*pivot,-.026f*pivot);
            Solve(root,target,.12f*side,true);
            ankle.Rotate(root.up,-side*10*pivot,Space.World);
            ankle.Rotate(root.right,-5*pivot,Space.World);
        }
        public void PlantTransfer(Transform root){
            Solve(root,foot,.12f*side,true);
        }
        // FromToRotation rounds small angles to identity near the idle pose.
        // Use the half-angle quaternion for the last millimetre of a transfer.
        static Quaternion Align(Vector3 a,Vector3 b,bool precise){
            if(!precise)return Quaternion.FromToRotation(a,b);
            Vector3 cross=Vector3.Cross(a,b);
            float w=Mathf.Sqrt(a.sqrMagnitude*b.sqrMagnitude)+Vector3.Dot(a,b);
            if(w<1e-8f)return Quaternion.FromToRotation(a,b);
            return new Quaternion(cross.x,cross.y,cross.z,w).normalized;
        }
        void Solve(Transform root,Vector3 target,float poleX,bool precise=false,float sourceBend=0){
            Vector3 line=target-hip.position;
            float a=(knee.position-hip.position).magnitude,b=(ankle.position-knee.position).magnitude;
            float d=Mathf.Max(.01f,line.magnitude),h=(a*a-b*b+d*d)/(2*d);
            Vector3 pole=Vector3.ProjectOnPlane(root.TransformDirection(poleX,0,-1),line).normalized;
            // A raised foot must keep the authored knee direction. A world-forward
            // pole would snap the knee sideways on the last frame of a transfer.
            if(sourceBend>0){
                var bend=Vector3.ProjectOnPlane(knee.position-hip.position,line);
                if(bend.sqrMagnitude>1e-8f)pole=Vector3.Slerp(pole,bend.normalized,sourceBend);
            }
            Vector3 joint=hip.position+line*(h/d)+pole*Mathf.Sqrt(Mathf.Max(0,a*a-h*h));
            hip.rotation=Align(knee.position-hip.position,joint-hip.position,precise)*hip.rotation;
            knee.rotation=Align(ankle.position-knee.position,target-knee.position,precise)*knee.rotation;
            ankle.rotation=rotation;
        }
    }
    public void Emote(bool shy,float k,float weight,float springScale=1f){
        float enter=Span(k,0,.155f,.802f,1)*weight;
        float hide=shy?Span(k,.09f,.24f,.324f,.493f)*weight:0;
        float flutter=shy?Span(k,.384f,.515f,.714f,.86f)*weight:0;
        float shake=flutter*Mathf.Sin(47*k+.25f*Mathf.Sin(19*k));
        float squat=shy?0:Span(k,.045f,.184f,.189f,.286f);
        float impact=shy?0:Span(k,.532f,.606f,.615f,.779f);
        float air=shy?0:Mathf.Clamp01((k-.277f)/.265f);
        float flight=4*air*(1-air)*weight*springScale;
        float kick=shy?0:Span(k,.276f,.414f,.424f,.537f)*weight*springScale;
        float dip=shy?.018f*enter+.037f*hide+.009f*flutter:weight*springScale*(.083f*squat+.059f*impact);
        foreach(var leg in legs)leg.Anchor();
        root.position+=root.TransformDirection(shy?.023f*enter-.011f*shake:0,-dip,.29f*dip);
        if(dip>.00001f)foreach(var leg in legs)leg.Brace(root,shy?-.18f:.14f);
        root.position+=root.up*(.223f*flight);
        if(flight>0)foreach(var leg in legs)leg.Spring(root,kick,flight);
        float nod=shy?4*enter+9*hide+2*flutter:weight*(11*squat+7*impact)-4*flight;
        body.Rotate(root.right,-nod,Space.World);
        chest.Rotate(root.up,shy?9*hide-4*shake:7*enter,Space.World);
        head.Rotate(root.right,shy?-5*enter-7*hide+3*flutter:4*flight,Space.World);
        head.Rotate(root.up,shy?10*enter-8*flutter+3*shake:-5*enter,Space.World);
        head.Rotate(root.forward,shy?6*enter-5*hide+2*shake:-9*enter,Space.World);
        for(int i=0;i<2;i++){
            hands[i].Express(root,head,k,shy,weight,hide,flutter,speechLocal==11||speechLocal==13);
            if(ears[i])ears[i].Rotate(0,0,(i==0?1:-1)*(shy?-8*hide+3*shake:6*flight-4*impact*(springScale<1?weight*springScale:1)));
        }
    }
    public void Courtesy(float k,float bend,float weight){
        var center=(hands[0].Shoulder+hands[1].Shoulder)*.5f;
        for(int i=0;i<2;i++){
            float delay=.025f*i;
            float mix=weight*Mathf.SmoothStep(0,1,(k-delay)/.244f)*Mathf.SmoothStep(0,1,(1-delay-k)/.241f);
            if(speechLocal==12)mix=weight*Mathf.SmoothStep(0,1,(k-delay)/.277f)*Mathf.SmoothStep(0,1,(1-delay-k)/.278f);
            hands[i].Fold(root,center,bend,mix);
        }
    }
    sealed class Hand {
        public Vector3 Shoulder=>arm.position;
        public void Express(Transform root,Transform head,float k,bool shy,float weight,float hide,float flutter,bool talking){
            bool lead=sign<0;
            float delay=lead?0:.027f;
            float reach=weight*(shy?Mathf.SmoothStep(0,1,(k-.018f-delay)/.238f)*Mathf.SmoothStep(0,1,(.985f-delay-k)/.222f):
                Span(k,.042f+delay,.376f+delay,lead?.69f:.516f,.961f-delay));
            if(reach<=0||fingers.Count!=12)return;
            float wave=flutter*Mathf.Sin(47*k+(lead?0:.77f)+.25f*Mathf.Sin(19*k));
            if(talking&&shy)wave*=.87f*Mathf.SmoothStep(0,1,(k-.419f)/.145f);
            if(talking&&!shy){
                float path=Mathf.SmoothStep(0,1,(k-.093f-delay)/.299f)
                    *Mathf.SmoothStep(0,1,(.790f-k)/(lead?.301f:.348f));
                reach=Mathf.Min(path,weight);
            }
            var a=arm.position;
            var target=a+root.TransformDirection(sign*(lead?.086f:.205f),lead?.089f:.013f,-.172f);
            if(shy){
                var cheek=head.position+root.TransformDirection(sign*.068f,-.084f,-.152f);
                var stop=a+root.TransformDirection(sign*(.068f+.042f*wave),-.006f+.014f*wave,-.255f);
                target=Vector3.Lerp(cheek,stop,Mathf.SmoothStep(0,1,(k-.345f)/.19f));
            }
            var end=Vector3.Lerp(wrist.position,target,reach)+root.TransformDirection(.058f*sign,0,talking&&!shy?-.098f:-.132f)*(4*reach*(1-reach));
            float u=(elbow.position-a).magnitude,l=(wrist.position-elbow.position).magnitude;
            var axis=(end-a).normalized;
            float d=Mathf.Clamp((end-a).magnitude,Mathf.Abs(u-l)+.008f,u+l-.002f);
            if(talking){
                var start=wrist.position-a;
                float AngleAt(float radius)=>Mathf.Acos(Mathf.Clamp((radius*radius-u*u-l*l)/(2*u*l),-1,1));
                float angle=Mathf.Lerp(AngleAt(start.magnitude),AngleAt((target-a).magnitude),reach);
                float guided=Mathf.Sqrt(Mathf.Max(.0001f,u*u+l*l+2*u*l*Mathf.Cos(angle)));
                d=Mathf.Lerp(d,guided,shy?.51f:.88f);
                end=a+axis*d;
            }
            float along=(u*u-l*l+d*d)/(2*d);
            var pole=Vector3.ProjectOnPlane(root.TransformDirection(sign*(shy?.43f:.61f),-1,-.26f),axis).normalized;
            if(talking){
                var baseAxis=wrist.position-a;
                var moving=Quaternion.FromToRotation(baseAxis,axis)*Vector3.ProjectOnPlane(elbow.position-a,baseAxis).normalized;
                if(moving.sqrMagnitude>.5f){
                    // Parallel transport a fixed endpoint plane. Projecting a
                    // downward pole onto the passing forearm would flip the elbow.
                    var finalAxis=target-a;
                    var finalHint=root.TransformDirection(sign*(shy?.43f:.61f),-1,-.26f);
                    var endPole=Vector3.ProjectOnPlane(finalHint,finalAxis);
                    if(endPole.sqrMagnitude>.001f)
                        pole=Quaternion.FromToRotation(finalAxis,axis)*endPole.normalized;
                    float turnArm=shy?Mathf.SmoothStep(0,1,reach):reach;
                    var lateral=Vector3.ProjectOnPlane(root.right*sign,axis).normalized;
                    if(!shy&&Vector3.Dot(moving,pole)>-.998f)
                        pole=Vector3.Slerp(moving,pole,turnArm).normalized;
                    else pole=(Vector3.Lerp(moving,pole,turnArm)+lateral*(1.01f*turnArm*(1-turnArm))).normalized;
                }
            }
            var joint=axis*along+pole*Mathf.Sqrt(Mathf.Max(0,u*u-along*along));
            var old=wrist.rotation;
            var palm=Quaternion.LookRotation(fingers[3].position-wrist.position,fingers[0].position-fingers[9].position);
            float turn=shy?Mathf.SmoothStep(0,1,(k-.326f-delay)/.227f):1;
            if(shy&&talking)turn=Mathf.SmoothStep(0,1,(k-.299f-delay)/.29f);
            var up=root.TransformDirection(sign*(shy?-.21f+.38f*wave:lead?-.18f:.23f),1,-.1f);
            var index=root.TransformDirection(sign*Mathf.Cos(turn*Mathf.PI),0,-Mathf.Sin(turn*Mathf.PI));
            var aim=Quaternion.LookRotation(up,index)*Quaternion.Inverse(palm)*old;
            arm.rotation=Quaternion.Slerp(Quaternion.identity,Quaternion.FromToRotation(elbow.position-a,joint),talking?1:1-(1-reach)*(1-reach))*arm.rotation;
            elbow.rotation=Quaternion.FromToRotation(wrist.position-elbow.position,end-elbow.position)*elbow.rotation;
            // Route the fingers through forward before lifting. A direct
            // interpolation between up and down flips when the rest pose sways.
            var midway=Quaternion.LookRotation(-root.forward,root.up+root.right*(sign*(.55f-turn*1.10f)))
                *Quaternion.Inverse(palm)*old;
            var leadIn=Quaternion.Slerp(old,midway,reach);
            var leadOut=Quaternion.Slerp(midway,aim,reach);
            wrist.rotation=Quaternion.Slerp(leadIn,leadOut,reach);
            for(int j=0;j<12;j++){
                int digit=j/3,bone=j%3;
                float curl=shy?(-6-1.1f*digit+2*hide+1.6f*wave):
                    (lead&&digit<2?-9:bone==0?43:bone==1?56:32);
                if(talking&&!shy&&curl>0)curl*=bone==0?.88f:bone==1?.78f:.75f;
                fingers[j].localRotation*=Quaternion.AngleAxis(curl*reach,curlAxis[j]);
                if(bone==0){
                    float spread=shy?(1.5f-digit)*(1.3f+flutter*2.6f):lead?(digit==0?16:digit==1?-14:0):0;
                    fingers[j].localRotation*=Quaternion.AngleAxis(spread*reach,closeAxis[digit]);
                }
            }
            if(!shy&&thumb&&thumb.childCount>0){
                var fold=Quaternion.FromToRotation(thumb.GetChild(0).position-thumb.position,fingers[6].position-thumb.position);
                thumb.rotation=Quaternion.Slerp(Quaternion.identity,fold,(talking?(lead?.14f:.21f):.64f)*reach)*thumb.rotation;
            }
        }
        public void Fold(Transform root,Vector3 center,float bend,float mix){
            if(mix<=0||fingers.Count!=12)return;
            bool outer=sign<0;
            var target=center+root.TransformDirection(sign*.069f,-.379f+.021f*bend+(outer?.014f:0),
                -.177f+.071f*bend-(outer?.044f:0));
            // Bring both cuffs forward before crossing the skirt silhouette.
            var end=Vector3.Lerp(wrist.position,target,mix)-(root.forward*.044f-root.up*.012f)*(4*mix*(1-mix));
            var a=arm.position;
            float u=Vector3.Distance(a,elbow.position),l=Vector3.Distance(elbow.position,wrist.position);
            var axis=(end-a).normalized;
            float d=Mathf.Clamp((end-a).magnitude,Mathf.Abs(u-l)+.001f,u+l-.001f);
            float along=(u*u-l*l+d*d)/(2*d);
            var pole=Vector3.ProjectOnPlane(root.TransformDirection(sign*.9f,-.45f,.43f),axis).normalized;
            var e=a+along*axis+pole*Mathf.Sqrt(Mathf.Max(0,u*u-along*along));
            var old=wrist.rotation;
            var desired=Quaternion.LookRotation(root.TransformDirection(-sign,-.49f-.12f*bend,outer?.06f:-.06f),root.up);
            var palm=Quaternion.LookRotation(fingers[3].position-wrist.position,fingers[0].position-fingers[9].position);
            var handRot=desired*Quaternion.Inverse(palm)*old;
            arm.rotation=Quaternion.Slerp(Quaternion.identity,Quaternion.FromToRotation(elbow.position-a,e-a),(1-(1-mix)*(1-mix)))*arm.rotation;
            elbow.rotation=Quaternion.FromToRotation(wrist.position-elbow.position,end-elbow.position)*elbow.rotation;
            wrist.rotation=Quaternion.Slerp(old,handRot,mix*(.79f+.21f*mix));
            for(int i=0;i<12;i++)fingers[i].localRotation*=Quaternion.AngleAxis((i%3==1?5f:2f)*mix*(.82f+.18f*bend+.42f*(1-mix)),curlAxis[i]);
        }
        readonly Transform arm,elbow,wrist,temple,middle,clavicle,thumb;
        readonly Vector3[] closeAxis=new Vector3[4];
        readonly List<Transform> fingers=new List<Transform>();
        readonly List<Vector3> curlAxis=new List<Vector3>();
        readonly float sign;
        // Solve against the live skeleton: preserve both segment lengths,
        // the authored elbow plane and world palm orientation.
        public void StrokePalm(Transform root,float w){
            if(!wrist||w<=0||fingers.Count!=12)return;
            // Turn the low palm slightly across the screen. Straighten the
            // middle phalanx progressively, retaining the fingertip curl.
            wrist.Rotate(root.up,18*w,Space.World);
            for(int i=0;i<4;i++){
                var a=fingers[3*i];var b=fingers[3*i+1];var c=fingers[3*i+2];
                var bend=Quaternion.FromToRotation(c.position-b.position,b.position-a.position);
                b.rotation=Quaternion.Slerp(Quaternion.identity,bend,w*(.65f-.063f*i))*b.rotation;
            }
        }
        public void TurnWrist(Transform root,SpeechStages.Presentation cue,float weight){
            if(!wrist||!elbow)return;
            var axis=(wrist.position-elbow.position).normalized;
            var flex=Vector3.Cross(axis,root.up).normalized;
            wrist.rotation=Quaternion.AngleAxis(weight*cue.height*11,flex)
                *Quaternion.AngleAxis(weight*cue.roll*2.2f,axis)*wrist.rotation;
            Fan(0,cue.fold,0,cue.fold*.72f,weight);
        }
        public void Present(Transform root,SpeechStages.Presentation cue,float weight){
            if(!arm||!elbow||!wrist||weight<=0||Mathf.Abs(cue.reach)+Mathf.Abs(cue.height)+Mathf.Abs(cue.depth)<.000001f)return;
            var origin=arm.position;
            var line=wrist.position-origin;
            var reach=line.normalized;
            // Bias the reach laterally so it also reads in the front view.
            var outward=(reach+root.right*(sign*.75f)).normalized;
            var dest=line+weight*(cue.reach*outward+cue.height*root.up+cue.depth*root.forward);
            float a=(elbow.position-origin).magnitude,b=(wrist.position-elbow.position).magnitude;
            if(a<.01f||b<.01f||dest.sqrMagnitude<.012f)return;
            float r=Mathf.Clamp(line.magnitude+weight*cue.reach,Mathf.Abs(a-b)+.025f,Mathf.Max(line.magnitude,(a+b)*.944f));
            Vector3 axis=dest.normalized;
            Vector3 pole=Vector3.ProjectOnPlane(elbow.position-origin,axis);
            if(pole.sqrMagnitude<.00001f)return;
            var palm=wrist.rotation;
            float x=(a*a+r*r-b*b)/(2*r);
            var joint=origin+x*axis+pole.normalized*Mathf.Sqrt(Mathf.Max(0,a*a-x*x));
            arm.rotation=Quaternion.FromToRotation(elbow.position-origin,joint-origin)*arm.rotation;
            elbow.rotation=Quaternion.FromToRotation(wrist.position-elbow.position,origin+axis*r-elbow.position)*elbow.rotation;
            wrist.rotation=Quaternion.AngleAxis(weight*sign*cue.roll,(wrist.position-elbow.position).normalized)*palm;
        }
        // Move the arm in the image plane without changing forearm length,
        // elbow bend or the authored direction of the palm.
        public void Rub(float amount){
            if(fingers.Count!=12)return;
            for(int i=0;i<3;i++)fingers[i].localRotation*=Quaternion.AngleAxis(amount*(i==1?6f:3f),curlAxis[i]);
        }
        public void Guide(Transform root,float dx,float dy,float weight,float limit){
            if(!wrist||!arm||weight<=0)return;
            var line=wrist.position-arm.position;
            if(line.sqrMagnitude<.025f)return;
            var rot=wrist.rotation;
            var delta=Quaternion.FromToRotation(line,line+root.right*dx+root.up*dy);
            arm.rotation=Quaternion.Slerp(Quaternion.identity,
                Quaternion.RotateTowards(Quaternion.identity,delta,limit),weight)*arm.rotation;
            wrist.rotation=rot;
        }
        public void Wave(Transform root,float roll,float open,float tips,float weight){
            if(wrist)wrist.Rotate(root.forward,roll*weight,Space.World);
            Fan(open,0,tips,0,weight);
        }
        // Keep index and thumb close to the authored grip. The middle and
        // ring fingers take most of the motion and the last joints arrive later.
        public void DocumentCurl(float proximal,float tip,float weight){
            if(fingers.Count!=12||weight<=0)return;
            for(int i=0;i<12;i++){
                int finger=i/3,joint=i%3;
                float amount=Mathf.Lerp(proximal,tip,joint*.39f+finger*.07f);
                float digit=finger==0?.34f:finger==1?.80f:finger==2?1f:.88f;
                float bend=amount*digit*(joint==0?.74f:joint==1?.94f:.43f);
                fingers[i].localRotation*=Quaternion.AngleAxis(bend*weight,curlAxis[i]);
                if(joint==0)fingers[i].localRotation*=Quaternion.AngleAxis(
                    (1.5f-finger)*amount*-.092f*weight,closeAxis[finger]);
            }
        }
        public void Fan(float open,float fold,float tipOpen,float tipFold,float weight){
            if(fingers.Count!=12)return;
            for(int i=0;i<12;i++){
                int finger=i/3,joint=i%3;
                float lag=(joint*.36f+finger*.08f);
                float spread=Mathf.Lerp(open,tipOpen,lag);
                float cup=Mathf.Lerp(fold,tipFold,lag);
                float flex=(joint==0?1f:joint==1?.78f:.43f)*(1+.10f*finger)
                    *(cup*5.6f-spread*11.3f);
                fingers[i].localRotation*=Quaternion.AngleAxis(flex*weight,curlAxis[i]);
                if(joint==0)fingers[i].localRotation*=Quaternion.AngleAxis(
                    (1.5f-finger)*weight*(spread*5.6f-cup*.42f),closeAxis[finger]);
            }
            if(thumb&&thumb.childCount>0){
                var thumbBend=Quaternion.FromToRotation(thumb.GetChild(0).position-thumb.position,fingers[0].position-thumb.position);
                float amount=weight*(fold*2.5f-open*4.6f);
                thumb.rotation=Quaternion.RotateTowards(Quaternion.identity,amount<0?Quaternion.Inverse(thumbBend):thumbBend,Mathf.Abs(amount))*thumb.rotation;
            }
        }
        public void SpeechCarry(Transform root,float lift,float lag,float trail){
            if(!arm||!elbow||!wrist)return;
            // Flex slightly forward and away from the hem, with the wrist trailing.
            float reach=Mathf.Abs(lift)*.76f+lift*sign*.24f;
            arm.Rotate(root.right,2.0f*reach,Space.World);
            arm.Rotate(root.forward,sign*1.65f*reach,Space.World);
            elbow.Rotate(root.right,4.2f*Mathf.Abs(lag),Space.World);
            wrist.Rotate(root.right,-2.8f*Mathf.Abs(trail),Space.World);
            wrist.Rotate(root.forward,1.9f*trail,Space.World);
        }
        public Hand(Gilberta pet,string suffix,float side){
            sign=side;arm=pet.Bone("腕"+suffix);elbow=pet.Bone("ひじ"+suffix);wrist=pet.Bone("手首"+suffix);
            temple=pet.Bone("頭");middle=pet.Bone("中指先"+suffix)??pet.Bone("中指３"+suffix);
            clavicle=pet.Bone("肩"+suffix);thumb=pet.Bone("親指０"+suffix);
            var index=pet.Bone("人指１"+suffix);var pinky=pet.Bone("小指１"+suffix);
            Vector3 across=(index.position-pinky.position).normalized*side;
            foreach(string part in new[]{"人指","中指","薬指","小指"})
                foreach(char n in "１２３"){
                    var finger=pet.Bone(part+n+suffix);
                    if(finger){fingers.Add(finger);curlAxis.Add(finger.InverseTransformDirection(across));}
                }
            if(fingers.Count==12){
                for(int i=0;i<4;i++){
                    var knuckle=fingers[i*3];
                    Vector3 length=fingers[i*3+2].position-knuckle.position;
                    closeAxis[i]=knuckle.InverseTransformDirection(Vector3.Cross(length,across*side).normalized);
                }
            }
        }
        public void GuardFace(){
            if((wrist.position-temple.position).sqrMagnitude>.103f)return;
            // Ellipsoid around the cheeks and temples, including glove thickness.
            for(int pass=0;pass<3;pass++){
                Vector3 move=Vector3.zero,lever=Vector3.zero;
                float deepest=0;
                foreach(var finger in fingers){
                    var q=temple.InverseTransformPoint(finger.position)-new Vector3(0,.067f,-.013f);
                    var unit=new Vector3(q.x/.119f,q.y/.154f,q.z/.124f);
                    float depth=1-unit.magnitude;
                    if(depth<=deepest)continue;
                    deepest=depth;
                    move=temple.TransformDirection(new Vector3(unit.x/.119f,unit.y/.154f,unit.z/.124f).normalized)*(.126f*depth);
                    lever=finger.position-wrist.position;
                }
                if(deepest<.001f)break;
                var delta=Quaternion.FromToRotation(lever,lever+move);
                wrist.rotation=Quaternion.RotateTowards(Quaternion.identity,delta,6)*wrist.rotation;
            }
        }
        struct Gesture {
            public Vector3 upper,lower;
            public Quaternion basis;
            public float clock,bias,reach,distal,back,palms,flutter,bend,retreat;
            public void Sample(Transform root,float sign,float turn,float trail,float lift,bool dance,float s){
                if(dance){
                    const float scale=1.37f;
                    var twist=IdleChoreography.Twist;
                    turn=scale*(.32f*twist.Evaluate(s+.069f)+.21f*twist.Evaluate(s+.012f)+.47f*twist.Evaluate(s-.043f));
                    trail=scale*twist.Evaluate(s-.096f);
                }
                float delay=sign>0?.022f:-.017f;
                // Anticipate with the shoulder, then elbow, wrist and individual fingers.
                clock=s-delay;
                float opening=dance?IdleChoreography.OpenArms.Evaluate(clock+.066f):lift;
                bias=dance?sign*IdleChoreography.Asymmetry.Evaluate(clock):0;
                reach=opening*(1+.45f*bias);
                distal=dance?IdleChoreography.OpenArms.Evaluate(clock+.012f):lift;
                back=dance?1-Span(s,3.65f,4.74f,6.91f,7.56f):
                    1-Span(s,8.54f,9.82f,12.08f,13.47f);
                float lag=Mathf.Sin(Mathf.Clamp((trail-turn)/26,-1.57f,1.57f));
                float sweep=dance?Span(s,3.64f,4.34f,4.48f,5.21f)+.8f*Span(s,5.13f,5.8f,6.05f,6.79f):0;
                float wing=dance?Span(s,4.67f,5.12f,5.47f,5.92f)+Span(s,6.29f,6.7f,7.03f,7.46f):0;
                float trailing=dance?Span(s,3.92f,4.60f,4.7f,5.21f)+Span(s,5.22f,5.76f,6.08f,6.7f):0;
                float release=dance?Span(s,3.55f,4.28f,4.56f,5.11f):0;
                bend=sign>0?release:0;
                float floatBack=dance?Span(s,5.15f,5.72f,6.05f,6.69f):0;
                float free=dance?Span(s,3.72f,4.48f,7.1f,7.75f):0;
                flutter=dance?IdleChoreography.HandFan.Evaluate(clock-.041f):0;
                float trailDepth=dance?IdleChoreography.PalmDepth.Evaluate(clock):0;
                float first=dance?Span(s,4.51f,5.03f,5.36f,5.92f):0;
                float second=dance?Span(s,6.14f,6.73f,6.99f,7.5f):0;
                retreat=sign>0?first:second;
                float lead=dance?IdleChoreography.Twist.Evaluate(s-.081f)*1.17f:turn*.92f;
                basis=root.rotation*Quaternion.Euler(0,dance?.64f*lead+.28f*turn:lead+5*lag,0);

                float upperAngle=30+(dance?44:6)*reach+1.5f*back+9*bias-4*trailing;
                upper=basis*Quaternion.Euler(0,0,sign*upperAngle)*new Vector3(0,-1,-.14f+.355f*back+sign*lag*.034f+.48f*sweep+.34f*wing+.14f*trailing+.20f*floatBack);
                palms=dance?IdleChoreography.OpenArms.Evaluate(clock-.072f):lift;
                float arc=dance?21*bias+6*distal*distal:0;
                float elbowAngle=12+(dance?84:43)*distal+arc-27*back+3*floatBack;
                lower=basis*Quaternion.Euler(0,0,sign*elbowAngle)*new Vector3(0,-1,-.09f+.64f*back+.25f*sweep-.105f*distal+.24f*trailing-.61f*bend+.41f*floatBack);
                if(dance){
                    // The far glove describes a smaller projected arc. Fold at the
                    // elbow instead of scaling both segments of a straight arm.
                    float hide=sign<0?floatBack:0;
                    upper=Quaternion.AngleAxis(-sign*(3*free+5*retreat+9*hide),root.up)*upper;
                    lower=Quaternion.AngleAxis(sign*(4*free+2*retreat-.63f*trailDepth-11*hide),root.up)*lower;
                    lower=Quaternion.AngleAxis(sign*(.31f*flutter-4*retreat+5*bias),basis*Vector3.forward)*lower;
                }
                upper.Normalize();
                lower.Normalize();
            }
        }
        public void Balance(Transform root,float mix,float turn,float trail,float lift,bool dance,float s,float lean){
            var g=new Gesture();
            g.Sample(root,sign,turn,trail,lift,dance,s);
            Vector3 upper=g.upper,lower=g.lower;
            // Symmetric taps keep the hand on the musical beat regardless of frame rate.
            if(dance){
                var tap=new Gesture();
                for(int n=-2;n<=2;n++){
                    if(n==0)continue;
                    tap.Sample(root,sign,turn,trail,lift,dance,s+n*.071f);
                    float w=Mathf.Abs(n)==1?.73f:.24f;
                    upper+=tap.upper*w;
                    lower+=tap.lower*w;
                }
                upper.Normalize();
                lower.Normalize();
            }
            // Let the elbows trail the torso while the hands stay behind the waist.
            float room=dance?Span(s,1.31f,1.92f,3.88f,4.53f):0;
            var outside=sign<0?Span(s,1.4f,2.04f,2.33f,2.92f)+Span(s,2.96f,3.47f,3.72f,4.35f):0;
            var carry=Quaternion.AngleAxis(-lean*g.back*(1-outside),root.right)*Quaternion.AngleAxis(sign*(room*4f+outside*9f),g.basis*Vector3.forward);
            upper=carry*upper;
            lower=carry*lower;
            float clock=g.clock,bias=g.bias,reach=g.reach,distal=g.distal,back=g.back,palms=g.palms;
            float flutter=g.flutter,bend=g.bend,retreat=g.retreat;
            var basis=g.basis;
            if(clavicle)clavicle.Rotate(root.forward,sign*mix*(9*reach-1.8f*back+2.3f*bias),Space.World);
            arm.rotation=Quaternion.Slerp(Quaternion.identity,Quaternion.FromToRotation(elbow.position-arm.position,upper),mix)*arm.rotation;
            elbow.rotation=Quaternion.Slerp(Quaternion.identity,Quaternion.FromToRotation(wrist.position-elbow.position,lower),mix)*elbow.rotation;
            wrist.Rotate((wrist.position-elbow.position).normalized,sign*mix*(14+3*distal+9*palms-17*back+11*bend+.78f*flutter+8*retreat),Space.World);
            wrist.Rotate(basis*Vector3.forward,sign*mix*(5*palms+16*(palms-reach)+12*bias+.86f*flutter),Space.World);
            for(int i=0;i<fingers.Count;i++){
                float unfurl=dance?IdleChoreography.OpenArms.Evaluate(clock-.064f-.011f*(i/3)):distal;
                float wave=dance?IdleChoreography.HandFan.Evaluate(clock-.087f-.012f*(i/3)):0;
                float curl=back*6-unfurl*(4+.28f*i)+4*(palms-unfurl)-wave*(.22f+.04f*(i/3));
                fingers[i].localRotation*=Quaternion.AngleAxis(mix*curl,curlAxis[i]);
                if(i%3==0&&fingers.Count==12)
                    fingers[i].localRotation*=Quaternion.AngleAxis(mix*(1.5f-i/3)*(1.9f*palms-1.3f*back),closeAxis[i/3]);
            }
        }
        // Quiet ends absorb phase wrap without a state reset on gesture transitions.
        // Only layered onto unoccupied hands. All offsets start from this frame's pose.
        public void Quiet(Transform root,float time,float weight,float shiftSpeed,bool knit,float natural,float hanging){
            if(!arm||!elbow||!wrist||(weight<=.0001f&&(knit||hanging<=.0001f)))return;
            float phase=time*(sign>0?1.77f:1.61f)+sign*1.09f+.32f*Mathf.Sin(time*.71f+.47f*sign);
            float swell=.81f+.19f*Mathf.Sin(.66f*time-.8f*sign);
            float arc=Mathf.Sin(phase)*swell;
            float lag=Mathf.Sin(phase-.34f)*swell;
            float trail=Mathf.Sin(phase-.62f)*swell;
            float floatOut=Mathf.Sin(phase*.73f+sign*1.16f);
            float sideWeight=weight*(knit?.72f:1f);
            float balance=Mathf.Clamp(shiftSpeed,-1,1);
            float upper=(1.95f*arc+.60f*sign*balance+.38f*Mathf.Sin(phase*1.53f))*sideWeight;
            arm.Rotate(root.right,upper,Space.World);
            float lateral=knit?sideWeight:hanging;
            arm.Rotate(root.forward,sign*lateral*((knit?.48f:1.85f)+1.46f*floatOut)-.85f*balance*weight,Space.World);
            elbow.Rotate(root.right,sideWeight*(1.44f*lag+.60f*balance*sign),Space.World);
            elbow.Rotate(root.forward,sign*lateral*(.68f*Mathf.Sin(phase*.73f+sign*1.16f-.34f)),Space.World);
            if(weight<=.0001f)return;

            // The palm follows the forearm, with a small counter-rotation at each turn.
            wrist.Rotate(root.right,(2.35f*trail-1.36f*arc)*sideWeight,Space.World);
            wrist.Rotate(root.forward,sign*sideWeight*(2.05f*trail-.71f*floatOut),Space.World);
            wrist.Rotate((wrist.position-elbow.position).normalized,sign*sideWeight*(3.4f*trail+1.36f*floatOut),Space.World);
            if(fingers.Count!=12)return;
            // A loose curl, never a fist. Let the pinky lead and the fingertips follow.
            float cycle=Mathf.Repeat(time+(sign>0?.42f:3.37f),sign>0?6.37f:7.21f);
            float gripScale=weight*Mathf.Lerp(1f,knit?.60f:1f,natural);
            for(int i=0;i<12;i++){
                int digit=i/3,joint=i%3;
                float close=.063f*(3-digit)+.052f*joint;
                float open=.053f*digit+.043f*joint;
                float grip=Span(cycle,.31f+close,1.29f+close,1.62f+open,3.04f+open);
                float ripple=Mathf.Sin(phase-.73f-.12f*joint+.14f*digit);
                float curve=(joint==1?1f:joint==0?.74f:.45f);
                float flex=curve*((5.3f+digit*.99f)*grip+1.78f*ripple+1.2f);
                fingers[i].localRotation*=Quaternion.AngleAxis(gripScale*flex+weight*(1-natural)*(8+i*.68f),curlAxis[i]);
                if(joint==0)fingers[i].localRotation*=Quaternion.AngleAxis(
                    gripScale*(digit-1.5f)*(.44f*ripple-.56f*grip),closeAxis[digit]);
            }
            if(thumb&&thumb.childCount>0){
                float draw=Span(cycle,.61f,1.58f,1.83f,3.17f);
                var q=Quaternion.FromToRotation(thumb.GetChild(0).position-thumb.position,fingers[0].position-thumb.position);
                thumb.rotation=Quaternion.RotateTowards(Quaternion.identity,q,gripScale*(.95f+.83f*trail+3.5f*draw))*thumb.rotation;
            }
        }
        static float RestGrip(float seconds){
            return Span(seconds,.18f,1.04f,1.10f,2.25f)
                -.46f*Span(seconds,1.51f,2.46f,2.54f,3.72f);
        }
        public void Pose(Transform root,int id,float a,float b,float trail,float turn,float curl,float natural,float breath,float hips,float t,bool leading,float ease,float clock){
            float strength=Mathf.Max(natural,Mathf.Max(a,b));
            if(strength<=0)return;
            // Let one hand rest a little forward of the bag, the other near the skirt.
            float inhale=Mathf.Sin(1.43f*clock-.38f+.18f*sign);
            float drift=Mathf.Sin(.84f*clock+sign*.66f+.22f*Mathf.Sin(clock*.53f));
            float softness=ease*ease*(3-2*ease);
            // The wrist trails the rib cage. Let gravity set its orientation
            // independently of elbow flexion and the imported glove pose.
            float lag=Mathf.Sin(.84f*clock+sign*.66f+.22f*Mathf.Sin(clock*.53f)-.32f);
            float cycle=Mathf.Repeat(clock+(sign>0?5.4f:0f),sign>0?10.8f:9.6f);
            float pressure=softness>0?RestGrip(cycle)*(.86f+.14f*lag):0;
            if(clavicle&&softness>0){
                float sink=3.25f+sign*(1.05f+1.4f*hips)-.67f*breath;
                clavicle.Rotate(root.forward,-sign*sink*softness,Space.World);
            }
            float x=.23f*natural+sign*hips*.05f;
            var oldArm=arm.localRotation;var oldElbow=elbow.localRotation;
            float outAngle=0, bend=0, inward=0, wristFlex=0, spin=0;
            switch(id){
                case 7:case 8:outAngle=16;bend=95;inward=-9;wristFlex=12;spin=39+turn;break;
                case 1:outAngle=8;bend=95;inward=11;wristFlex=17;spin=39+turn;break;
                case 2:outAngle=12;bend=169;inward=15;wristFlex=5;spin=32;break;
                case 3:
                    if(clavicle)clavicle.Rotate(root.forward,sign*(leading?18:5)*a,Space.World);
                    outAngle=leading?127:33;
                    wristFlex=leading?-12:9;
                    spin=leading?52:28;
                    break;
                case 6:outAngle=4;bend=124;inward=41;wristFlex=10;spin=56;break;
                case 9:
                    outAngle=leading?34:31;
                    float palm=Span(t,leading?.215f:.32f,leading?.418f:.558f,.618f,.833f);
                    wristFlex=-11+17*palm-4*Span(t,.69f,.784f,.801f,.938f);
                    spin=15+(leading?28:18)*palm;break;
                case 4:outAngle=3;bend=127;inward=45;wristFlex=11;spin=50;break;
            }
            // Swing the upper arm, then bend the elbow through the front of
            // the body. Separating elevation and azimuth avoids a wrist flip.
            Vector3 upDir=root.TransformDirection(sign*(.52f+.03f*hips*sign+.012f*natural*breath),-1,-.1f);
            var hanging=root.TransformDirection(sign*(.446f+.014f*drift+.009f*hips*sign),-1,
                -.138f-.068f*sign+.016f*hips+.016f*inhale);
            upDir=Vector3.Lerp(upDir,hanging,softness);
            Vector3 target=Quaternion.AngleAxis(sign*outAngle*a,root.forward)*upDir;
            target+=root.forward*((id==3?-.185f:id==2?-.27f:-.46f)*a);
            if(id==3){
                float sweep=Mathf.Sin(a*Mathf.PI);
                // Sweep the lower elbow out before folding it forward, clearing the shoulder band.
                target-=root.forward*(leading?.60f*sweep+.06f*a:.025f*sweep+.94f*a*a);
                if(leading)target-=root.right*(sign*.13f*a*Span(t,.35f,.536f,.58f,.72f));
            }
            target+=root.forward*(.024f*breath*sign*natural*(1-a));
            arm.rotation=Quaternion.FromToRotation(elbow.position-arm.position,target)*arm.rotation;
            float angle=5+7*natural+bend*b+2*trail+1.7f*breath*natural*sign*(1-b);
            float bendRest=24.2f+1.65f*pressure+6.1f*sign+2.55f*lag-1.35f*hips+1.1f*inhale*sign;
            angle=Mathf.Lerp(angle,bendRest,softness);
            float lateral=sign*Mathf.Lerp(.44f-x-.025f*trail,
                .148f-.056f*sign+.014f*lag-.020f*hips*sign,softness);
            var dir=new Vector3(lateral*Mathf.Cos(angle*Mathf.Deg2Rad),-Mathf.Cos(angle*Mathf.Deg2Rad),-Mathf.Sin(angle*Mathf.Deg2Rad));

            var from=root.InverseTransformDirection(wrist.position-elbow.position);
            var hinge=Quaternion.AngleAxis(angle,Vector3.right);
            var rest=new Vector3(lateral,-1,0);
            Quaternion delta=Quaternion.Euler(0,sign*inward*b,0)*Quaternion.FromToRotation(hinge*rest,dir)*hinge*Quaternion.FromToRotation(from,rest);
            if(id==3){
                float unfold=Span(t,.25f,.451f,.558f,.769f);
                float sweep=Span(t,.537f,.718f,.74f,.924f);
                float angleRad=b*(leading?2.75f:2.13f);
                float across=.20f-(leading?.24f:.38f)*b;
                if(leading)across+=b*(-.17f*unfold+.78f*sweep);
                float depth=leading?.20f+.67f*Mathf.Sin(angleRad)-.33f*unfold:
                                    .20f+.72f*Mathf.Sin(angleRad)-.22f*b;
                var aim=new Vector3(sign*across,-Mathf.Cos(angleRad),-depth).normalized;
                // Keep the inside of the elbow open through the upward sweep.
                var humerus=root.InverseTransformDirection(target).normalized;
                float bendLimit=leading?48:74;
                float desiredAngle=Vector3.Angle(humerus,aim);
                float excess=desiredAngle-bendLimit;
                if(excess>-9){
                    float trim=excess>=9?excess:(9+excess)*(9+excess)/36;
                    aim=Vector3.Slerp(aim,humerus,trim/desiredAngle);
                }
                delta=Quaternion.Slerp(delta,Quaternion.FromToRotation(from,aim),Ease(b/.18f));
            }
            if(id==9){
                // Lift the forearm out of the hanging pose and let the wrist trail the elbow.
                float reach=leading?Span(t,.187f,.398f,.415f,.702f):Span(t,.287f,.581f,.638f,.835f);
                float cradle=leading?Span(t,.222f,.419f,.48f,.745f):0;
                var glide=new Vector3(sign*(.81f+.09f*reach-.32f*cradle),
                    -.61f+.34f*reach+.27f*cradle,-.51f-.16f*reach-.31f*cradle);
                var aim=Vector3.Slerp(dir,glide,b);
                delta=Quaternion.Slerp(delta,Quaternion.FromToRotation(from,aim),Ease(b/.20f));
            }
            elbow.rotation=root.rotation*delta*Quaternion.Inverse(root.rotation)*elbow.rotation;
            arm.localRotation=Quaternion.Slerp(oldArm,arm.localRotation,strength);
            elbow.localRotation=Quaternion.Slerp(oldElbow,elbow.localRotation,strength);
            var axis=(wrist.position-elbow.position).normalized;
            wrist.rotation=Quaternion.AngleAxis(sign*spin*b,axis)*Quaternion.AngleAxis((wristFlex-3*trail)*b,root.right)*wrist.rotation;
            if(softness>0&&fingers.Count==12){
                // Point the index side forward and let the palm face the thigh.
                var palm=Quaternion.LookRotation(fingers[3].position-wrist.position,
                    fingers[0].position-fingers[9].position);
                var down=root.TransformDirection(sign*(-.052f-.081f*sign+.039f*lag-.047f*pressure),-1,
                    -.152f-.062f*sign-.056f*lag+.027f*hips);
                var indexSide=root.TransformDirection(-sign*(.39f+.15f*sign+.082f*inhale+.062f*pressure),0,-1);
                var restPalm=Quaternion.LookRotation(down,indexSide);
                wrist.rotation=Quaternion.Slerp(Quaternion.identity,restPalm*Quaternion.Inverse(palm),softness)*wrist.rotation;
                if(thumb&&thumb.childCount>0){
                    var gather=Quaternion.FromToRotation(thumb.GetChild(0).position-thumb.position,fingers[0].position-thumb.position);
                    thumb.rotation=Quaternion.Slerp(Quaternion.identity,gather,softness*(.21f+.073f*RestGrip(cycle-.21f)+.017f*lag))*thumb.rotation;
                }
            }
            for(int i=0;i<fingers.Count;i++){
                int digit=i/3,joint=i%3;
                float relax=natural*(8+i*.68f);
                float arc=(joint==1?1.28f:joint==2?.58f:.74f)*(12+digit*3.9f+1.3f*lag+.9f*inhale);
                if(softness>0){
                    // Ulnar fingers lead closing, index leads opening.
                    float lead=.066f*(3-digit),follow=.052f*joint;
                    float phaseOffset=Mathf.Lerp(lead,.198f-lead,Ease((cycle-1.17f)/.58f));
                    float grip=RestGrip(cycle-.105f-phaseOffset-follow);
                    float trailWave=Mathf.Sin(.84f*(clock-follow-lead)+sign*.66f-.63f);
                    arc+=(joint==1?1.19f:joint==2?.57f:.82f)*
                        ((5.4f+.84f*digit)*grip+1.45f*trailWave);
                    if(joint==0)fingers[i].localRotation*=Quaternion.AngleAxis(
                        (digit-1.4f)*(1.45f-.85f*grip-.25f*trailWave)*softness,closeAxis[digit]);
                }
                relax=Mathf.Lerp(relax,arc,softness);

                // The little finger gathers first. The fingertip follows the knuckle.
                float delay=.012f*(3-digit)+.008f*joint;
                float gather=curl*(9+i*.6f);
                float flex=relax+(id==4||id==6?9+i*.6f:id==2?-5+i*.26f:id==3?-5:0)*b+gather;
                if(id==3){
                    float closeHand=Span(t-delay,.051f,.229f,.535f,.738f);
                    float reach=Span(t-delay,.322f,.481f,.553f,.704f);
                    float knuckle=joint==0?1.07f:joint==1?1.4f:.84f;
                    flex+=knuckle*b*closeHand*((leading?37:45)+digit*.8f-(leading?33-digit*.60f:0)*reach);
                }else if(id==9){
                    float unfurl=Span(t-.013f*digit-.006f*joint,leading?.166f:.245f,leading?.364f:.467f,.606f,.877f);
                    float foldBack=Span(t-delay,.575f,.768f,.814f,.962f);
                    float jointMix=joint==0?.86f:joint==1?1.24f:.57f;
                    flex+=b*jointMix*((3+digit*1.6f)*foldBack-(8-.89f*digit)*unfurl);
                    if(joint==0&&fingers.Count==12)
                        fingers[i].localRotation*=Quaternion.AngleAxis((digit-1.45f)*(1.7f-2.85f*unfurl)*b,closeAxis[digit]);
                }else if(id==1||id==7||id==8){
                    float fold=Span(t-delay,.115f,.218f,.244f,.375f)+
                               Span(t-delay,.564f,.69f,.754f,.90f);
                    float jointWeight=joint==1?1.25f:joint==2?.48f:.84f;
                    float lead=id==8&&digit==0?-6:0;
                    float spread=digit*2-5+lead;
                    flex+=b*jointWeight*((5+2*digit)*fold+spread);
                    flex=Mathf.Max(-2,flex);
                }else if(id==6||id==4){
                    flex+=b*(digit-1.5f)*(joint==1?3.6f:1.8f);
                }
                if(id==2){
                    // Index and middle finger glide together. Ring and little finger
                    // fold into the palm first and relax after the wrist clears the hair.
                    float tuck=Span(t-delay,.125f,.31f,.694f,.88f)*b;
                    float slide=Span(t-delay,.368f,.552f,.60f,.735f)*b;
                    float foldAngle=digit<2?3+4*slide:digit==2?10:15;
                    flex+=tuck*foldAngle*(joint==0?.62f:joint==1?1:.43f);
                }
                if(joint==0&&(id==2||id==3)){
                    float close=(digit==0?-5.5f:digit==1?-1:digit==2?4:6);
                    fingers[i].localRotation*=Quaternion.AngleAxis(close*b,closeAxis[digit]);
                }
                fingers[i].localRotation*=Quaternion.AngleAxis(flex,curlAxis[i]);
            }
            if(thumb&&thumb.childCount>0&&fingers.Count==12&&b>0&&(id==2||id==3||id==9)){
                var knuckle=fingers[0];
                var end=thumb.GetChild(0);
                var tuck=Quaternion.FromToRotation(end.position-thumb.position,knuckle.position-thumb.position);
                thumb.rotation=Quaternion.Slerp(Quaternion.identity,tuck,b*(id==9?.25f-.15f*Span(t,.21f,.41f,.62f,.844f):id==2?.32f:leading?.41f:.47f))*thumb.rotation;
            }
            if(id==2&&b>0&&middle){
                // Track the moving temple; ease the wrist out before the
                // elbow descends so the glove does not cross the cheek.
                Vector3 tip=temple.TransformPoint(.115f*sign,.108f-.063f*trail,-.077f+.025f*trail);
                var aim=Quaternion.FromToRotation(middle.position-wrist.position,tip-wrist.position);
                float reach=Ease((b-.43f)/.55f);
                wrist.rotation=Quaternion.Slerp(Quaternion.identity,Quaternion.RotateTowards(Quaternion.identity,aim,42),reach)*wrist.rotation;
            }
        }
    }
}





