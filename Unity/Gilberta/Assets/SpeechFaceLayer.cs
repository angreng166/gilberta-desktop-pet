using UnityEngine;

// Morph channels and small face joints must share the same blend history.
internal sealed class SpeechFaceLayer {
    public bool Active,Voiced,Interrupted,DelayBlink;
    public float NativeGain=1, LipGain=1, MotionGain=1, HeadGain=1, Blush;
    public Vector2 Eyes, Head;
    int current=-1,turn=-1,actionSerial=-1;
    readonly int[] sourceId=new int[5];
    readonly float[] sourceWeight=new float[5];
    int sources;
    // If an emotion arrives while the previous preset is still fading in,
    // preserve the visible mixture, not the previous target. No per-frame allocation.
    internal void Transition(int target,float blend){
        if(current!=target){
            if(current<0||fade>=.9999f){
                sources=1;sourceId[0]=current<0?target:current;sourceWeight[0]=1;
            }else{
                int n=0;
                float total=fade;
                for(int i=0;i<sources;i++){
                    float w=sourceWeight[i]*(1-fade);
                    if(w<.0001f||n==sourceId.Length-1)continue;
                    sourceId[n]=sourceId[i];sourceWeight[n++]=w;total+=w;
                }
                sourceId[n]=current;sourceWeight[n++]=fade;
                for(int i=0;i<n;i++)sourceWeight[i]/=total;
                sources=n;
            }
            current=target;
        }
        fade=Mathf.Clamp01(blend);
    }
    float fade,weight,quiet,permission=1,expressionEyePeak,lookStart;
    float modulation,blendNative=1,voicedRelease,eyeXSpeed,eyeYSpeed,joySpeed,concernSpeed,browSpeed,smileSpeed;
    float pauseGain=1,pauseVelocity,cornerEnvelope,cornerVelocity;
    internal float Strength=>weight;
    internal float CornerDrive {get;private set;}
    float warmth,brightEyes,lift,cheek,wordArc;
    static float SmileAmount(int id){
        switch(id){
            case 27:case 34:case 35:return .99f;
            case 28:case 30:case 62:return .89f;
            case 29:case 61:return .72f;
            case 25:case 63:case 22:return .63f;
            case 14:case 15:return .61f;
            case 59:case 60:return .49f;
            case 17:return .32f;
            default:return 0;
        }
    }
    float MixedSmile(){
        float from=0;
        for(int i=0;i<sources;i++)from+=SmileAmount(sourceId[i])*sourceWeight[i];
        return Mathf.Lerp(from,SmileAmount(current),fade);
    }
    internal float CheerGain=1;
    internal float EyeClosure {get;private set;}
    float browLift,concern,joy,focus,softness;
    float lastLevel,stressAt=-10,stressSize,average,upperGain=.12f;
    Vector2 headTarget;
    bool blinkHeld;

    static float Ease(float t)=>Mathf.SmoothStep(0,1,Mathf.Clamp01(t));
    static float Follow(float dt,float hz)=>1-Mathf.Exp(-dt*hz);
    static float Accent(float seconds,float end)=>Ease(seconds/.16f)*Ease((end-seconds)/.32f);
    public void Reset(){
        Active=Voiced=Interrupted=DelayBlink=blinkHeld=false;
        Eyes=Head=headTarget=Vector2.zero;
        eyeXSpeed=eyeYSpeed=joySpeed=concernSpeed=browSpeed=smileSpeed=0;
        turn=actionSerial=current=-1;sources=0;fade=1;
        browLift=concern=joy=focus=softness=0;
        weight=quiet=Blush=lastLevel=0;
        pauseGain=1;pauseVelocity=cornerEnvelope=cornerVelocity=0;
        warmth=brightEyes=lift=cheek=wordArc=CornerDrive=0;
        modulation=expressionEyePeak=voicedRelease=EyeClosure=0;blendNative=CheerGain=1;
        NativeGain=LipGain=MotionGain=HeadGain=permission=1;
    }

    public void Evaluate(SpeechDirector d,StudioFaces presets,LeisureLibrary act,
                         bool manual,float dt,float level){
        if(d==null||!d.Active){
            if(Active)Reset();
            return;
        }
        Active=true;
        Interrupted=d.Interrupted;
        Voiced=d.Speaking&&!Interrupted;
        if(d.Turn!=turn){
            turn=d.Turn;actionSerial=-1;lookStart=0;quiet=.4f;stressAt=-10;average=0;
        }
        if(d.ActionId>0&&actionSerial!=d.ActionSerial){
            actionSerial=d.ActionSerial;
            // One glance per change. A queued arm movement must not restart it.
            if(d.TurnTime-d.BeatStart>2.8f && d.TurnTime-lookStart>3.6f)lookStart=d.TurnTime;
        }
        bool valid=SpeechPortrait.Safe(d.FaceId)&&d.FaceId<presets.names.Count;
        Transition(valid?d.FaceId:37,d.FaceBlend);
        permission=Mathf.MoveTowards(permission,manual?0:1,dt*8);
        float free=permission*(1-presets.ManualWeight);
        // A long arm recovery must not pin a peak expression on the face.
        voicedRelease=Voiced||d.Elapsed<0?0:voicedRelease+dt;
        float tail=1-.48f*Ease((voicedRelease-.36f)/1.18f);
        // Returning speech used to restore up to 48% of the face in one
        // frame after a pause. Preserve velocity, without delaying vowels.
        pauseGain=PhraseDamping.Step(pauseGain,ref pauseVelocity,tail,tail>pauseGain?19:24,dt);
        weight=valid?Ease(d.FaceWeight)*free*Mathf.Clamp01(pauseGain):0;
        upperGain=Mathf.Lerp(upperGain,d.Intensity=="strong"?.44f:d.Intensity=="light"?.22f:.32f,Follow(dt,6));
        // Speech-safe expression envelope. Leave the jaw and lip targets to audio.
        float ageBeat=Mathf.Max(0,d.TurnTime-d.BeatStart);
        // Rise slightly before the acoustic cue to account for facial smoothing.
        float portraitAge=d.TurnTime-d.PortraitAt+d.PortraitLift+.065f;
        float cue=Ease(portraitAge/d.PortraitLift)*Ease((d.PortraitSpan-portraitAge)/d.PortraitFall);
        if(float.IsInfinity(level)||float.IsNaN(level))level=0;
        // Phrase accents lead the voice slightly. The measured envelope
        // supplies a smaller response if no word timing was available.
        float word=d.PhrasePulse(-.12f);
        float stressed=Mathf.Max(word,Mathf.Max(cue,d.StressWeight(-.095f)));
        float emphasis=Voiced?Mathf.Clamp01((level-average)*2.2f):0;
        float aimEnergy=Mathf.Clamp01(Mathf.Max(stressed,Mathf.Max(.56f*Accent(ageBeat,1.14f),emphasis*.57f)));
        modulation=Mathf.Lerp(modulation,aimEnergy,Follow(dt,aimEnergy>modulation?13:5));
        float pulse=.63f+.37f*modulation;
        float energy=(d.Intensity=="strong"?1.12f:d.Intensity=="light"?.82f:1)*pulse;
        // Let the brows react first and the cheeks settle more slowly.
        float k=Follow(dt,d.Intensity=="strong"?7.4f:5.6f);
        string tone=d.Emotion;
        // Keep a literal reaction (e.g. "我不生气") from receiving the
        // opposite procedural brow accent from a coarse model label.
        if(current>=51&&current<=57)tone="sad_soft";
        else if(current==0||current==1||current==12||current==13||current==39||current==40||current==83)tone="nervous";
        else if(current==63||current==60||current==49||current==44||current==19||current==20)tone="calm";
        else if(current==17||current==22)tone="proud";
        else if(current==18||current==21||current==23||current==26||current==41)tone="serious";
        else if(current==34||current==35||current==27||current==28||current==29||current==30)tone="happy";
        else if(current==61||current==62||current==14||current==15)tone="happy";
        else if(current>=2&&current<=9||current==79)tone="angry";
        else if(current>=66&&current<=74)tone="surprised";
        else if(current==59)tone="shy";
        else if(current==47||current==48)tone="confused";
        else if(current==32||current==33)tone="nervous";
        else if(current==82||current==46)tone="dizzy";
        // One smile gesture. Brows anticipate the vowel, cheeks follow
        // the eye crease, corners keep moving across inter-word silence.
        bool protect=tone=="serious"||current==19||current==20||current==58||tone=="angry"||tone=="sad"||tone=="sad_soft"||tone=="nervous"||
            tone=="sleepy"||tone=="dizzy"||tone=="surprised"||tone=="jealous";
        wordArc=Mathf.Lerp(wordArc,Mathf.Max(word,d.PhrasePulse(-.075f,true)),Follow(dt,11));
        float local=protect?0:d.PhrasePulse(-.09f,true);
        float baseSmile=MixedSmile();
        float dynamicSmile=baseSmile*(.78f+.21f*modulation)+(1-baseSmile)*.57f*local;
        // Clause affect is a continuous modifier, not a second preset selector.
        // Never turn a distressed reply into a grin or an accusation.
        float care=d.Affect(1,.065f),sad=d.Affect(4,.065f),plain=d.Affect(0);
        float happy=protect?0:d.Affect(2);
        float curiosity=protect?0:d.Affect(5,.09f);
        float surprise=tone=="surprised"||!protect?d.Affect(6,.09f):0;
        float firm=tone=="angry"?Mathf.Max(d.Affect(3),d.Affect(7)):0;
        float attentive=Mathf.Max(care,sad);
        float tender=d.Reading.StartsWith("安慰")||tone=="shy"?.63f:1;
        dynamicSmile+=(1-dynamicSmile)*happy*tender*(.33f+.28f*modulation);
        dynamicSmile*=1-.52f*sad-.30f*care-.19f*plain-.15f*curiosity;
        float goal=Interrupted?0:Mathf.Clamp01(dynamicSmile);
        warmth=Mathf.Clamp01(PhraseDamping.Step(warmth,ref smileSpeed,goal,goal>warmth?21:13,dt));
        lift=Mathf.Lerp(lift,goal*(.19f+.81f*stressed),Follow(dt,12));
        brightEyes=Mathf.Lerp(brightEyes,goal*(.48f+.52f*modulation),Follow(dt,9));
        cheek=Mathf.Lerp(cheek,warmth,Follow(dt,7));
        float audible=Voiced?1:Ease((.30f-quiet)/.25f);
        cornerEnvelope=PhraseDamping.Step(cornerEnvelope,ref cornerVelocity,audible,31,dt);
        CornerDrive=weight*warmth*Mathf.Clamp01(cornerEnvelope);
        float good=tone=="excited"?1:tone=="happy"?.77f:tone=="shy"?.52f:0;
        joy=PhraseDamping.Step(joy,ref joySpeed,energy*Mathf.Max(good*(1-.44f*attentive-.18f*plain),happy*.67f*tender),13,dt);
        float worried=tone=="sad"||tone=="sad_soft"||tone=="nervous"?1:tone=="shy"?.48f:0;
        if(tone!="angry"&&tone!="excited"&&tone!="surprised")worried=Mathf.Max(worried,.52f*care+.78f*sad);
        concern=PhraseDamping.Step(concern,ref concernSpeed,energy*worried*(1-.42f*happy),13,dt);
        browLift=PhraseDamping.Step(browLift,ref browSpeed,energy*Mathf.Max(tone=="surprised"?1:tone=="confused"?.67f:tone=="thinking"?.42f:0,.58f*curiosity+.76f*surprise),19,dt);
        focus=Mathf.Lerp(focus,energy*(tone=="angry"?1+.12f*firm:tone=="serious"?.51f:tone=="proud"?.58f:d.Reading.StartsWith("解释")?.23f:0),k);
        softness=Mathf.Lerp(softness,energy*(tone=="sleepy"?1:tone=="sad_soft"?.43f:0),k);
        // Preserve the authored timing, letting the spoken affect through
        // on the same action (e.g. 208 can explain OR celebrate).
        bool cheer=tone=="excited"||tone=="happy"&&(current==27||current==28||current==30||current==34||current==35||current==62);
        CheerGain=Mathf.Lerp(CheerGain,cheer?1:0,Follow(dt,9));
        bool aligned=(act.Key==608&&tone=="shy")||
            ((act.Key==616||act.Key==208||act.Key==222||act.Key==223)&&cheer);
        float keep=aligned?.73f:act.Key==208?.24f:tone=="calm"?.44f:.31f;
        blendNative=Mathf.Lerp(blendNative,Mathf.Lerp(1,keep,weight),Follow(dt,7));
        NativeGain=act.SpeechNative?free*blendNative:1;
        LipGain=Mathf.Clamp(d.MouthScale,.65f,1);
        HeadGain=Mathf.Clamp01(d.HeadWeight);
        MotionGain=Mathf.Clamp01(d.MicroWeight);
        quiet=Voiced?0:quiet+dt;
        expressionEyePeak=Mathf.Lerp(expressionEyePeak,Mathf.Max(.65f*Accent(ageBeat,.76f),modulation),Follow(dt,12));
        // Convert closed-eye presets to a single finite blink or squint,
        // rather than keeping the eyes shut for every syllable.
        float closure=presets.Channel(current,0)*.01f;
        float closedAt=Mathf.Clamp(d.PortraitAt-d.BeatStart,.33f,.78f);
        float window=Accent(ageBeat-closedAt+.14f,current==50?.68f:.49f);
        float close=Interrupted?0:closure*window*weight*fade*(1-act.NativeWeight*NativeGain);
        // Do not carry a full blink across a portrait change.
        EyeClosure=Mathf.Lerp(EyeClosure,close,Follow(dt,close>EyeClosure?24:18));
        Blush=Mathf.Lerp(Blush,Mathf.Max(tone=="shy"?.65f:tone=="excited"?.23f:0,.21f*cheek)*weight,Follow(dt,4));
        DelayBlink=Voiced&&!blinkHeld&&((d.Elapsed>=0&&d.Elapsed<.15f)||level>lastLevel+.12f);
        lastLevel=level;

        // Give the eyes a short lead. Larger offsets are brief, not held for
        // the whole response. Angles are anatomical degrees, never screen pixels.
        float sign=(turn&1)==0?1:-1;
        int key=d.ActionId;
        bool shy=key==59||key==117||key==136||key==201||key==124||d.Emotion=="shy";
        bool think=current==75||current==77||current==78||d.Emotion=="thinking";
        float t=Mathf.Max(0,d.TurnTime-Mathf.Max(lookStart,d.BeatStart));
        Vector2 aim=Vector2.zero;
        if(key==136)aim=new Vector2(sign*2.2f,-2.8f)*Accent(Mathf.Max(0,t-.26f),1.35f);
        else if(shy)aim=new Vector2(sign*(d.Emotion=="shy"?5.2f:2.6f),-2)*Accent(t,1.18f);
        else if(think)aim=new Vector2(current==77?4:current==78?-4:sign*4.6f,2.3f)*Accent(t,1.38f);
        else if(key==88||key==91)aim=new Vector2(key==88?-12:12,0)*d.ActionWeight;
        else if(key==148||key==149)aim=Vector2.zero;
        else if(d.Emotion=="sad_soft"||d.Emotion=="sad"||d.Emotion=="nervous")
            aim=new Vector2(sign*1.8f,-2.6f)*Accent(t,1.08f);
        else aim=new Vector2(sign*2.6f,.8f)*Accent(t,.92f);
        // Derive lateral intent in source space, then reflect it exactly once.
        // No extra look on paired hands or while the character blinks.
        if(key==102&&d.ActionWeight>.01f)
            aim.x=Mathf.Lerp(aim.x,-3.6f,d.ActionWeight*Accent(t,1.64f));
        if(act!=null&&act.DirectedMirror)aim.x=-aim.x;
        if(Interrupted)aim=Vector2.zero;
        aim*=weight;
        var tracked=new Vector2(PhraseDamping.Step(Eyes.x,ref eyeXSpeed,aim.x,31,dt),
            PhraseDamping.Step(Eyes.y,ref eyeYSpeed,aim.y,31,dt));
        Eyes=Vector2.MoveTowards(Eyes,tracked,52*dt);
        headTarget=Vector2.Lerp(headTarget,aim,Follow(dt,11));
        // The head follows the first saccade after the eyes have already shifted.
        // Pick isolated syllable attacks. Do not map every volume change
        // to the head, or double a nod already present in an authored clip.
        average=Mathf.Lerp(average,level,Follow(dt,4));
        if(Voiced&&d.Elapsed>.24f&&d.TurnTime-stressAt>2.1f&&level>.34f&&stressed<.45f&&
           level-average>.16f&&!manual&&!d.HeadControl&&!d.AccentReserved&&d.ActionWeight<.45f){
            stressAt=d.TurnTime;
            stressSize=d.Emotion=="excited"?2.8f:d.Emotion=="sad_soft"?1.25f:1.9f;
        }
        float age=d.TurnTime-stressAt;
        float beat=(Accent(age,.41f)-.27f*Accent(age-.25f,.37f))*stressSize;
        Vector2 follow=headTarget*(.24f*HeadGain*Ease((t-.09f)/.13f));
        if(!Interrupted){
            if(!manual)follow+=d.HeadAccent*(HeadGain*weight);
            follow.y-=beat*HeadGain*MotionGain*weight;
        }
        Head=Vector2.Lerp(Head,follow,Follow(dt,11));
    }
    public void BlinkWaited(bool held){blinkHeld=held;}
    public float NativeWeight(LeisureLibrary act)=>act.NativeWeight*NativeGain;

    float LayerWeight(bool lower){
        if(!lower)return weight*(.83f+.17f*modulation);
        // In a pause we let the mouth corners return gently. Never allow a
        // static preset to drive the lips between adjacent audio buffers.
        return Voiced||Interrupted?0:weight*Ease((quiet-.24f)/.14f);
    }
    public Vector3 Detail(Vector3 original,Vector3[] presets,bool lower){
        if(weight==0)return original;
        var target=MixedDetail(presets);
        return Vector3.Lerp(original,target,LayerWeight(lower));
    }
    internal Vector3 MixedDetail(Vector3[] presets){
        Vector3 from=Vector3.zero;
        if(fade<1)for(int i=0;i<sources;i++)from+=presets[sourceId[i]]*sourceWeight[i];
        return Vector3.Lerp(from,presets[current],fade);
    }
    float Target(StudioFaces presets,int id,int channel){
        // Presets 050/075 contain a baked complete blink. A prolonged closure
        // during speech looks frozen; translate it to a soft droop instead.
        float value=presets.Channel(id,channel);
        if(channel==8)value=Mathf.Max(value,presets.Channel(id,0)*.36f);
        // Audio owns the lips. Carry the missing smile of the mouth-only
        // presets into the outer eyelid and the cheek instead of
        // suppressing vowels or adding a second mouth shape.
        bool sly=id==14||id==15;
        if(sly&&(channel==8||channel==9||channel==29))value*=.35f;
        if(sly&&channel==26)value*=.5f;
        if(sly&&channel==28)value=Mathf.Max(25,value);
        if(channel==1){
            float arc=.71f+.29f*expressionEyePeak;
            if(sly)value=Mathf.Max(value,arc*24);
            if(id==60||id==61)value=Mathf.Max(value,arc*(id==60?24:30));
        }
        if(channel==1&&value>38)value=Mathf.Lerp(24,Mathf.Min(value,68),expressionEyePeak);
        if(channel==7&&value>40)value=Mathf.Lerp(35,value,expressionEyePeak);
        if(channel>=11&&channel<=21)return 0;
        return value;
    }
    public float Morph(StudioFaces presets,int i,float original,float blink,float native){
        if(weight==0||i==0)return original;
        float from=0;
        if(fade<1)for(int j=0;j<sources;j++)from+=Target(presets,sourceId[j],i)*sourceWeight[j];
        float value=Mathf.Lerp(from,Target(presets,current,i),fade);
        // The authored presets are intentionally mild; lift the upper face a
        // little so a smile or a worried brow still reads at desktop size.
        if(i<11||i>=26)value=Mathf.Min(i==1?81:100f,value*(1+upperGain));
        float accent=i==1?joy*21:i==7?browLift*32:i==8?softness*38:i==27?concern*43:i==28?joy*36:i==29?focus*40:i==30?browLift*38:0;
        value+=accent*(1-Mathf.Clamp01(value/100));
        // Keep the iris visible on sustained smiles and lift the brow
        // only briefly. A full laugh may narrow further than a grin.
        if(i==1){
            float ceiling=Mathf.Lerp(41,72,Mathf.Max(wordArc,expressionEyePeak*.65f));
            value=Mathf.Min(ceiling,value+brightEyes*30*(1-Mathf.Clamp01(value/65)));
        }else if(i==28)value+=cheek*43*(1-Mathf.Clamp01(value/88));
        else if(i==30)value+=lift*35*(1-Mathf.Clamp01(value/76));
        else if(i==8)value*=1-.72f*brightEyes;
        if(i<11)value*=1-blink;
        float gain=LayerWeight(i>=11&&i<=25)*(1-native);
        if(i==1||i==28||i==30)gain=Mathf.Lerp(gain,weight*(1-.48f*native),brightEyes);
        return Mathf.Lerp(original,value,gain);
    }
}

// Exact critically damped response. Retain velocity when a phrase changes.
internal static class PhraseDamping {
    internal static float Step(float value,ref float velocity,float target,float omega,float dt){
        float offset=value-target;
        float j=velocity+omega*offset;
        float decay=Mathf.Exp(-omega*dt);
        velocity=(velocity-omega*j*dt)*decay;
        return target+(offset+j*dt)*decay;
    }
}
