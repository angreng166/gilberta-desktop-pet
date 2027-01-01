using System;
using System.Collections.Generic;
using UnityEngine;

// The director owns the speech clock. Neither the idle shuffle nor a preview
// speed change may advance these samples. A queued manual action takes over
// only after the directed gesture has returned to its underlying pose.
public sealed partial class PetIdle {
    internal float CoverGain(out string arm){
        arm=side>0?".L":".R";
        if(speechLocal!=5&&speechLocal!=7)return 0;
        return speechGain*Span(speechT,.12f,.38f,.53f,.81f);
    }
    internal float IndexContact {get; private set;}
    internal Vector2 IndexBeat {get; private set;}
    SpeechDirector speech;
    int speechSerial, speechLocal;
    SpeechStages.Presentation hairBeat;
    Vector3 phraseAngles;
    float rockTime,rockSize,rockTilt;
    bool speechBlocked;
    float speechT, speechGain, speechMicro, speechRest, speechAdmission, speechYield, wordLift, wordFollow, liftSpeed, followSpeed;

    internal void SetSpeech(SpeechDirector d,bool blocked=false){
        if(d!=null&&speech!=d)speechSerial=-1;
        speech=d;
        speechBlocked=blocked;
    }
    void ResetSpeech(){
        speech=null;IndexContact=0;wordLift=wordFollow=liftSpeed=followSpeed=0;
        speechSerial=-1;speechLocal=0;speechBlocked=false;
        speechT=speechGain=speechMicro=speechAdmission=0;
        speechRest=1;
        speechYield=1;
    }
    void UpdateSpeech(float dt){
        ContactStep=dt;
        library.DirectedMirror=false;
        var d=speech;
        bool directed=d!=null&&(d.Active||d.Preparing);
        speechMicro=Mathf.MoveTowards(speechMicro,directed?1:0,dt*2.1f);
        speechRest=Mathf.MoveTowards(speechRest,directed?d.MicroWeight:1,dt*3.6f);
        speechLocal=0;IndexContact=0;phraseAngles=Vector3.zero;
        hairBeat=default;
        bool available=action<0&&(!library.Playing||library.SpeechPlaying);
        // The spine carries a single phrase accent. Never displace contact
        // targets, hand IK, or an authored nod with a syllable oscillator.
        bool supported=available&&directed&&!speechBlocked&&d.Active;
        int pose=supported?d.ActionId:-1;
        bool open=pose<1||pose==6||pose==28||pose==139||pose==24||pose==25||
            pose==627||pose==29||pose==31||pose==38||pose==144||pose==150||pose==152||pose==154||pose==208||pose==35;
        float free=supported&&open?1-.46f*d.ActionWeight:0;
        // Shift the accent, never the grip. The head follows a settled chest.
        float inflection=free>0?1+.13f*d.Affect(2)+.08f*d.Affect(6)-.23f*d.Affect(1)-.31f*d.Affect(4)-.09f*d.Affect(0):1;
        wordLift=PhraseDamping.Step(wordLift,ref liftSpeed,free>0?free*inflection*d.StressWeight(-.035f):0,27,dt);
        wordFollow=PhraseDamping.Step(wordFollow,ref followSpeed,free>0?free*inflection*d.StressWeight(.052f):0,25,dt);
        if(!available||d==null||d.ActionId<1||d.ActionDuration<=0){
            if(library.SpeechPlaying)library.Reset();
            speechAdmission=-1;
            return;
        }
        float speed=Mathf.Max(.01f,d.MotionRate);
        float duration=d.ActionDuration;
        float elapsed=Mathf.Clamp(d.ActionTime/speed,0,duration);
        int key=d.ActionId;
        if(speechSerial!=d.ActionSerial){
            speechSerial=d.ActionSerial;
            mirrorSpeech=library.directions.ChooseForSpeech(key,d.PointSide);
            speechAdmission=-1;
            speechYield=1;
            if(library.SpeechPlaying)library.Reset();
        }
        if(speechBlocked||speechYield<1){
            // A user gesture can arrive on the next frame after speech starts.
            // Release instead of snapping to idle or re-entering mid-gesture.
            speechYield=speechAdmission<0?0:Mathf.MoveTowards(speechYield,0,dt/.17f);
            if(speechYield<=0){
                if(library.SpeechPlaying)library.Reset();
                return;
            }
        }
        // If a manual/staff/airborne pose ran long, don't pop to the middle
        // of a gesture. Keep cached pose sampling tied to wall time.
        if(speechAdmission<0){
            if(elapsed>duration*.52f)return;
            speechAdmission=elapsed<=.06f?0:elapsed;
        }
        bool small=key==148||key==149;
        bool reach=key==13||key==24||key==40||key==49||key==59||key==99||key==222||key==602;
        bool high=key==38||key==49||key==59||key==62||key==68||key==82||key==99||key==117||key==124||key==147||key==178||key==208;
        float ramp=Mathf.Min(duration*.34f,small?.22f:key==40?.59f:high?.68f:reach?.615f:.505f);
        float exit=Mathf.Min(duration*.38f,small?.28f:key==12?.62f:key==40?.65f:key==41?.71f:high?.72f:reach?.665f:.585f);
        switch(key){ case 3: case 62: case 149: case 605: exit+=.145f; break; }
        if(ramp+exit>duration*.72f){
            float fit=duration*.72f/(ramp+exit);
            ramp*=fit;exit*=fit;
        }
        float trim=Mathf.SmoothStep(0,1,Mathf.Min((elapsed-speechAdmission)/ramp,(duration-elapsed)/exit));
        // Keep hand trajectories independent of syllable volume.
        library.DirectedMirror=mirrorSpeech;
        speechGain=Mathf.Clamp01(SpeechStages.Admission(key,Mathf.Min(d.ActionWeight,trim))*(key==59||key==105||key==136||key==124||key==178||key==82||key==114||key==117||key==287||key==289||key==175||key==49||key==28||key==38||key==62||key==147||key==3||key==5||key==7||key==11||key==12||key==142||key==602||key==608||key==65||key==37||key==627?1f:Mathf.Clamp01(d.MotionScale))*Ease(speechYield));
        speechT=elapsed/duration;
        if(!d.Segmented&&key!=6)
            speechT=SpeechStages.SingleBeat(key,d.LoopSeed,speechT,out phraseAngles);
        if(key<=7||key>=11&&key<=13){
            speechLocal=key;
            if(key<=7){
                side=GestureSides.Available(key)?(mirrorSpeech?-1:1):((speechSerial&1)==0?1:-1);
                // Sample the listening / inspection / hair stroke beat of
                // the same long procedural pose without squeezing its clock.
                if(key==3&&d.Segmented){
                    float f=SpeechStages.For(key).Sample(key,elapsed,duration,out var phase,out var pass,d.LoopSeed,out var brush);
                    hairBeat=brush.palm;
                    speechT=f/186f;
                    d.Sampled(phase,pass,f,elapsed,30);
                }else if(key==6){
                    speechT=elapsed/duration;
                    rockTime=SpeechStages.Sway(elapsed,d.LoopSeed,out rockSize,out rockTilt);
                    float cycles=rockTime/(2*Mathf.PI);
                    float fade=Mathf.Min(.64f,duration*.21f),release=Mathf.Min(.68f,duration*.22f);
                float middle=Mathf.Max(0,elapsed-fade);
                float hz=SpeechStages.SwayRate(d.LoopSeed)/(Mathf.PI*2);
                d.Sampled(elapsed<fade?"起势":elapsed>=duration-release?"收势":"轻晃",Mathf.Min(2,1+(int)(middle*hz)),cycles*75f,elapsed,hz*75f);
                }
                else if(key<4){
                float pivot=key==1?.28f:key==2?.465f:.50f;
                speechT=Mathf.Clamp01(pivot+(d.ActionTime-.5f*speed*duration)/Lengths[key-1]);
                if(key==1)speechGain*=.75f;
                }
            }
            if(key!=6&&!(key==3&&d.Segmented))
                d.Sampled(SpeechStages.For(key).WholePhase(speechT),1,speechT*duration*30f,elapsed,30f);
        }else library.SampleSpeech(key,d.Segmented?d.ActionTime:speechT*duration*speed,duration*speed,speechGain,d.HeadControl,d.PeakFraction,d);
    }
    internal void DocumentGesture(SpeechStages.Presentation p,Vector2 tips,float w,float frame){
        // Relaxed carry: wrist follows the elbow. Keep the support arm and
        // thumb/index grip untouched. Mirror the finished pose once.
        float reach=Mathf.SmoothStep(0,1,(frame-10)/88)*Mathf.SmoothStep(0,1,(300-frame)/115);
        float turn=w*(.028f*reach-.005f+.0055f*p.lean);
        foreach(var leg in legs)leg.Anchor();
        root.position+=root.TransformDirection(turn,-.005f*w-.004f*reach*w,0);
        pelvis.Rotate(root.up,turn*134f,Space.World);
        foreach(var leg in legs)leg.PlantTransfer(root);
        DocumentHand(p,tips.y,w);
    }
    internal void DocumentHand(SpeechStages.Presentation p,float tip,float w){
        if(w<=0)return;
        chest.Rotate(root.up,w*p.lean,Space.World);
        head.Rotate(root.right,w*p.nod,Space.World);
        var elbow=owner.Bone("ひじ.R");
        var wrist=owner.Bone("手首.R");
        var arm=owner.Bone("腕.R");
        if(!arm||!elbow||!wrist)return;
        float room=Mathf.SmoothStep(0,1,(-root.InverseTransformPoint(wrist.position).z-.115f)/.13f);
        float limit=w*room;
        if(limit<=0)return;
        // Turn about the shoulder rather than translating the hand. Both
        // bone lengths and the initial forearm twist stay in the source pose.
        Vector3 line=(wrist.position-arm.position).normalized;
        Vector3 side=Vector3.Cross(root.up,line).normalized;
        if(side.sqrMagnitude<.01f)return;
        var up=Vector3.Cross(line,side);
        arm.rotation=Quaternion.AngleAxis(p.depth*limit,up)
            *Quaternion.AngleAxis(-p.height*limit,side)*arm.rotation;
        var hinge=Vector3.Cross(elbow.position-arm.position,wrist.position-elbow.position);
        if(hinge.sqrMagnitude>.00001f)elbow.Rotate(hinge.normalized,p.reach*limit,Space.World);
        Vector3 forearm=(wrist.position-elbow.position).normalized;
        Vector3 flex=Vector3.Cross(forearm,root.up).normalized;
        wrist.rotation=Quaternion.AngleAxis(limit*p.open,flex)
            *Quaternion.AngleAxis(limit*p.roll,forearm)*wrist.rotation;
        hands[1].DocumentCurl(p.fold,tip,limit);
    }
    // The bend axis is perpendicular to the actual shoulder-to-hand line.
    // Its full tangent circle is available; the distance to the body limits reach.
    internal void ShapeStroke(int key,Vector3 swing,Vector3 trail,float weight){
        bool left=key==25||key==29||key==152;
        if(!(left||key==24||key==31||key==154||key==40||key==41||key==605))return;
        var hand=hands[left?0:1];
        var shoulder=hand.Shoulder;
        var elbow=owner.Bone(left?"ひじ.L":"ひじ.R");
        var wrist=owner.Bone(left?"手首.L":"手首.R");
        if(!elbow||!wrist)return;
        Vector3 line=wrist.position-shoulder;
        if(line.sqrMagnitude<.018f)return;
        Vector3 dir=line.normalized;
        Vector3 axis=Vector3.Cross(dir,root.forward);
        // Fade the perturbation out before the tangent basis can degenerate.
        float side=Mathf.Abs(root.InverseTransformPoint(wrist.position).x);
        float face=root.InverseTransformVector(wrist.position-head.position).magnitude;
        weight*=Ease((axis.magnitude-.25f)/.35f)*Ease((side-.125f)/.105f)*Ease((face-.17f)/.095f);
        if(weight<=.0001f)return;
        axis.Normalize();
        Vector3 bend=axis*swing.x+Vector3.Cross(dir,axis)*swing.y;
        // Keep the forearm behind the upper arm, and roll the palm last.
        var arm=owner.Bone(left?"腕.L":"腕.R");
        if(arm&&bend.sqrMagnitude>1e-8f)arm.Rotate(bend.normalized,Mathf.Min(3.15f,bend.magnitude)*weight,Space.World);
        Vector3 hinge=Vector3.Cross(elbow.position-shoulder,wrist.position-elbow.position);
        if(hinge.sqrMagnitude>.00001f)elbow.Rotate(hinge.normalized,trail.y*.25f*weight,Space.World);
        wrist.Rotate((wrist.position-elbow.position).normalized,trail.z*.86f*weight,Space.World);
    }
    internal void Present(int key,SpeechStages.Presentation p,Vector2 tips,float weight){
        bool left=key==25||key==29||key==152;
        int side=left?1:-1;
        var hand=hands[left?0:1];
        float lean=weight*p.lean;
        // Lead with the rib cage; let the head counterbalance the arm.
        body.Rotate(root.forward,-side*lean*.82f,Space.World);
        chest.Rotate(root.up,side*lean*1.55f,Space.World);
        chest.Rotate(root.right,-lean*.84f,Space.World);
        head.Rotate(root.forward,side*lean*1.46f,Space.World);
        head.Rotate(root.right,weight*p.nod,Space.World);
        // 038 keeps its source elbow path. Vary the wrist and fingers only.
        if(key==38)hand.Wave(root,p.roll,0,0,weight);
        else hand.Present(root,p,weight);
        hand.Fan(p.open,p.fold,tips.x,tips.y,weight);
        if(key==150){
            // Open both palms with a small stagger. Preserve the original asymmetry.
            p.height*=.81f;p.depth*=-.52f;p.roll*=-.75f;p.reach*=.77f;
            hands[0].Present(root,p,weight);
            hands[0].Fan(tips.x,tips.y,tips.x,tips.y,weight*.86f);
        }
    }
    internal void SpeechAccent(int key,SpeechStages.Presentation p,Vector2 tips,float w,float fingerContact=1){
        if(key==136){
            chest.Rotate(root.forward,p.lean*w,Space.World);
            head.Rotate(root.right,p.nod*w,Space.World);
            IndexContact=Ease((w-.45f)/.43f)*fingerContact;
            IndexBeat=new Vector2(p.open,p.height);
            return;
        }
        if(key==114||key==175){
            head.Rotate(root.right,w*p.nod,Space.World);
            // Finger pad travel is solved after sleeve motion in FitSpeechContact.
            hands[1].Wave(root,key==175?p.roll*.38f:p.roll*.65f,0,0,w);
            hands[1].Rub((p.fold*.62f+tips.y*.38f)*w*(key==175?.78f:.66f));
            return;
        }
        if(key==117){
            chest.Rotate(root.forward,p.lean*w,Space.World);
            hands[1].TurnWrist(root,p,w);
            // Relax the off-hand fingers individually while the other
            // glove supports the wrist. Don't offset the grip.
            hands[1].Fan(.95f,-.55f,.91f,-.64f,w);
            hands[0].Fan(.11f,0,.10f,0,w);
            return;
        }
        if(key==287||key==289){
            chest.Rotate(root.right,-p.lean*w*(key==287?1.55f:1),Space.World);
            head.Rotate(root.right,p.nod*w,Space.World);
            hands[0].Present(root,p,w);
            hands[0].Fan(p.open,p.fold,tips.x,tips.y,w);
            if(key==287)hands[0].StrokePalm(root,Mathf.Clamp01(p.open/.54f)*w);
            return;
        }
        if(key==602||SpeechStages.For(key).Mode==SpeechStages.Kind.Hold){
            // Preserve relative hand positions for contact and near-face holds.
            chest.Rotate(root.forward,p.lean*w*(key==142?1.56f:1.17f),Space.World);
            chest.Rotate(root.right,p.roll*w*(key==49?.53f:.78f),Space.World);
            float faceFreedom=key==62||key==124||key==147||key==178?.15f:1;
            head.Rotate(root.forward,-.78f*p.lean*w*faceFreedom,Space.World);
            head.Rotate(root.right,p.nod*w*faceFreedom,Space.World);
            if(key==82)hands[0].Fan(.34f,.56f,.32f,.58f,w);
            if(key==178)hands[1].Fan(.22f,-.82f,.26f,-.95f,w);
            if(key==68){
                hands[0].Guide(root,0,p.height,w,1.5f);
                hands[1].Guide(root,0,p.height*.82f,w,1.5f);
            }else if(key==99||key==102||key==208||key==147){
                hands[1].Guide(root,p.depth,p.height,w,2.9f);
                hands[1].Wave(root,p.roll,0,0,w);
                if(key==147)hands[1].Fan(0,p.fold,0,tips.y,w);
            }
            return;
        }
        // Rotate a common parent for linked hands. No separate IK solves.
        if(key==28){
            
            chest.Rotate(root.forward,p.lean*w*1.65f,Space.World);
            chest.Rotate(root.up,p.roll*w,Space.World);
            head.Rotate(root.forward,-p.lean*w*1.12f,Space.World);
            head.Rotate(root.right,p.nod*w,Space.World);
            return;
        }
        chest.Rotate(root.up,p.lean*w*2.1f,Space.World);
        head.Rotate(root.forward,-p.lean*w*1.6f,Space.World);
        head.Rotate(root.right,p.nod*w,Space.World);
        if(key==35){
            // Both palms move out from the face. The quieter hand follows
            // with less reach, and the thumbs remain on opposite sides.
            var push=p;push.roll=0;
            hands[0].Present(root,push,w);
            push.reach*=.72f;push.height*=-.46f;
            hands[1].Present(root,push,w);
            hands[0].Wave(root,p.roll,p.open,tips.x,w);
            hands[1].Wave(root,-p.roll*.76f,p.open*.82f,tips.x*.82f,w);
        }else if(key==605){
            // In the desktop front view the measuring hand crosses both eyes.
            // Keep its pointing arc but frame the face from the outer cheek.
            hands[0].Guide(root,.152f,-.108f,w,23f);
            hands[1].Present(root,p,w);
            hands[1].Fan(p.open,0,tips.x,0,w);
        }else{
            hands[1].Guide(root,-p.depth,p.height,w,4.8f);
            hands[1].Wave(root,p.roll,p.open,tips.x,w);
        }
    }
    internal void SpeechPose(){
        if(speech!=null&&speech.Active&&!speechBlocked&&action<0&&(!library.Playing||library.SpeechPlaying)){
            if(phraseAngles.sqrMagnitude>0)chest.Rotate(phraseAngles*speechGain);
            if(wordLift+wordFollow>.001f){
                chest.Rotate(root.right,1.16f*wordLift,Space.World);
                head.Rotate(root.right,.85f*wordFollow-.46f*wordLift,Space.World);
            }
            float shift=speech.Transfer(0),lift=speech.Transfer(.064f);
            float lag=speech.Transfer(.128f),trail=speech.Transfer(.19f);
            // The inter-phrase transfer lives in the viewer's frame. An
            // incoming or outgoing clip can start/stop mirroring at weight
            // zero while this independent transfer is still at its peak.
            if(Reflected){shift=-shift;lift=-lift;lag=-lag;trail=-trail;}
            if(Mathf.Abs(shift)+Mathf.Abs(lift)+Mathf.Abs(lag)+Mathf.Abs(trail)>.0001f){
                body.Rotate(root.forward,-.78f*shift,Space.World);
                chest.Rotate(root.up,2.35f*lift,Space.World);
                chest.Rotate(root.right,-1.08f*Mathf.Abs(lift),Space.World);
                float carry=LeisureLibrary.MenuArms(library.Key)?1-Mathf.SmoothStep(0,1,speechGain/.62f):1;
                if(carry>0)for(int i=0;i<2;i++)hands[i].SpeechCarry(root,lift*carry,lag*carry,trail*carry);
            }
        }
        if(speechLocal<11||speechGain<=0)return;
        float t=speechT,w=speechGain;
        switch(speechLocal){
            case 11:
                // Allow the full hide and flutter only with a dedicated silent interval.
                // A short blush still has to uncover the face before fading.
            float shyBeat=t;
            if(speech.ActionDuration<3.5f)
                shyBeat=.276f*Mathf.SmoothStep(0,1,Mathf.Min(t/.43f,(1-t)/.48f));
            Emote(true,shyBeat,w);
                break;
            case 12:
                // Gather the hands first; the waist leads the ribs and head.
                float Bow(float lag)=>Span(t,.105f+lag,.455f+lag,.53f+lag,.905f+lag)*w;
                float bow=Bow(0);
                body.Rotate(root.right,-12f*bow,Space.World);
                midSpine.Rotate(root.right,-3.5f*Bow(.018f),Space.World);
                chest.Rotate(root.right,-3*Bow(.035f),Space.World);
                head.Rotate(root.right,-5*Bow(.048f),Space.World);
                Courtesy(t,bow,w);
                break;
            case 13:
                // A conversational hop has less travel than the manual cheer.
                // Keep takeoff and landing inside the playable interval.
                Emote(false,.093f+.697f*t,w,.38f);
                break;
        }
    }
}

sealed partial class LeisureLibrary {
    struct SpeechJoint {
        public Transform bone;
        public Quaternion rest;
        public Quaternion[] keys,documentReturn;
        public float gain;
        public bool head;
        public float lag;
    }
    sealed class SpeechClip {
        internal SpeechJoint[] joints;
        internal RelaxAlphaFace face;
        internal float[] seconds;
        internal float[] energy;
        internal float[] phaseMap;
        internal float[] rest;
        internal float rate;
        internal float peak;
        internal Quaternion[] follow,soft;
        internal float lastClock=-1;
        internal Vector3 swing,trail;
        internal SpeechStages.Presentation palm;
        internal Vector2 fingertips;
        internal void TrackPalm(SpeechStages.Presentation target,float dt,bool reset,bool quick,bool tap){
            float lead=reset?1:1-Mathf.Exp(-dt/.05f);
            float arm=reset?1:1-Mathf.Exp(-dt/.093f);
            float wrist=reset?1:1-Mathf.Exp(-dt/(quick?.077f:.118f));
            palm.reach=Mathf.Lerp(palm.reach,target.reach,arm);
            palm.height=Mathf.Lerp(palm.height,target.height,arm);
            palm.depth=Mathf.Lerp(palm.depth,target.depth,arm);
            palm.lean=Mathf.Lerp(palm.lean,target.lean,lead);
            palm.nod=Mathf.Lerp(palm.nod,target.nod,wrist);
            palm.roll=Mathf.Lerp(palm.roll,target.roll,wrist);
            palm.open=Mathf.Lerp(palm.open,target.open,tap&&!reset?1-Mathf.Exp(-dt/.029f):wrist);
            palm.fold=Mathf.Lerp(palm.fold,target.fold,tap?wrist:reset?1:1-Mathf.Exp(-dt/(quick?.09f:.135f)));
            fingertips=Vector2.Lerp(fingertips,new Vector2(palm.open,palm.fold),
                reset?1:1-Mathf.Exp(-dt/.078f));
        }
        // Sampled window boundaries should land on quiet frames, not in the
        // middle of a swing. energy is already lightly smoothed.
        internal float Quiet(float s){
            int n=seconds.Length;
            if(n<2||s<=seconds[0]||s>=seconds[n-1])return 0;
            int lo=0,hi=n-1;
            while(lo+1<hi){int mid=(lo+hi)/2;if(seconds[mid]<=s)lo=mid;else hi=mid;}
            float w=Mathf.InverseLerp(seconds[lo],seconds[hi],s);
            return Mathf.Lerp(energy[lo],energy[hi],w);
        }
        // 0 = at the neutral/rest pose, 1 = the furthest pose in this clip.
        internal float Rest(float s){
            int n=seconds.Length;
            if(n<2||s<=seconds[0]||s>=seconds[n-1])return 0;
            int lo=0,hi=n-1;
            while(lo+1<hi){int mid=(lo+hi)/2;if(seconds[mid]<=s)lo=mid;else hi=mid;}
            float w=Mathf.InverseLerp(seconds[lo],seconds[hi],s);
            return Mathf.Lerp(rest[lo],rest[hi],w);
        }
        internal float Snap(float desired,float duration){
            float last=seconds[seconds.Length-1];
            float maxStart=Mathf.Max(0,last-duration);
            float best=Mathf.Clamp(desired,0,maxStart),bestCost=float.PositiveInfinity;
            for(float offset=-.20f;offset<=.2001f;offset+=1f/60f){
                float s=Mathf.Clamp(desired+offset,0,maxStart);
                // Prefer a quiet window, and especially an end pose close to
                // idle so the fade back cannot look like a half-finished move.
                float cost=Quiet(s)+Quiet(s+duration)*.8f
                          +(Rest(s)+Rest(s+duration)*1.5f)*26f
                          +Mathf.Abs(offset)*.8f;
                if(cost<bestCost){bestCost=cost;best=s;}
            }
            return best;
        }
    }
    readonly Dictionary<int,SpeechClip> speechClips=new Dictionary<int,SpeechClip>();
    SpeechClip speechClip;
    internal bool SpeechPlaying=>speechClip!=null;
    internal bool SpeechNative=>speechClip!=null&&native!=null;
    float speechWeight, speechFrame;
    internal bool ReleasingContact {get; private set;}
    internal float ContactReleaseAge {get; private set;}
    internal float SpeechClock {get;private set;}
    internal float SpeechSpan {get;private set;}
    bool speechHead;

    // Anchor the conversational window around the main wrist/head excursion.
    // These are normalized locations on the original take, not playback rates.
    static float Accent(int key){
        switch(key){
            case 24:case 25:return .66f;
            case 29:case 31:return .575f;
            case 35:case 38:case 40:case 68:return .33f;
            case 41:case 99:case 287:return .245f;
            case 49:case 59:case 62:case 72:case 82:return .35f;
            case 65:case 102:case 105:case 117:return .31f;
            case 114:case 124:case 142:case 178:return .29f;
            case 136:return .43f;
            case 139:return .22f;
            case 147:case 150:case 289:case 605:case 616:return .34f;
            case 148:return .52f;
            case 149:return .345f;
            case 152:case 154:return .45f;
            case 208:return .43f;
            case 608:return .56f;
            default:return .5f;
        }
    }
    internal bool PrepareSpeech(int key){
        if(!SpeechData.Cues.TryGetValue(key,out var cue)||!cue.Available)return false;
        if(key>=1&&key<=7||key>=11&&key<=13)return true;
        if(speechClips.TryGetValue(key,out var saved))return saved!=null;
        if(Array.IndexOf(MenuIds,key)<0)return false;
        try{
            if(!MotionSource.Has("Leisure/"+key))throw new System.IO.FileNotFoundException();
            var clip=Load(key);
            var second=key==627?new PetDance("Leisure/loop627"):null;
            if(second!=null&&(clip.count!=598||second.count!=211||clip.rate!=60||second.rate!=60))
                throw new System.IO.InvalidDataException("627 source interval");
            if(clip.count<2||clip.rate<=0)throw new System.IO.InvalidDataException();
            var joints=new List<SpeechJoint>();
            bool small=key==148||key==149;
            var times=new float[clip.count];
            var curve=pacing[key];
            for(int i=1;i<times.Length;i++){
                // Keep source speed or slow sharp joints. Never use the faster
                // idle-only pacing of long holds such as 114 and 117.
                times[i]=times[i-1]+1/(clip.rate*Mathf.Clamp(curve[i-1],.28f,1));
            }
            foreach(var pair in clip.tracks){
                string name=pair.Key;
                bool neck=name=="首"||name=="頭",torso=name.StartsWith("上半身");
                if(small&&!neck&&!torso)continue;
                // The waist is supported procedurally on planted feet in speech.
                // Do not let a prior full-body menu preview change the loaded set.
                if(key==627&&(name=="下半身"||name.StartsWith("足")||name.StartsWith("ひざ")))continue;
                var node=pet.Bone(name);
                // bind is the whitelisted body rig. No facial keys or root
                // translations are played through this path.
                if(!node||!bind.TryGetValue(node,out Quaternion rest))continue;
                var keys=pair.Value;
                for(int j=0;j<keys.Length;j++)
                    if(!(Quaternion.Dot(keys[j],keys[j])>.9f))throw new System.IO.InvalidDataException();
                // Smooth only the speech copy; the manual and idle tracks are shared.
                if(!small&&key!=627&&!MenuArms(key)){
                    var src=(Quaternion[])keys.Clone();
                    var dst=new Quaternion[keys.Length];
                    // Preserve the two wrist reversals in the ten-frame forward wave.
                int passes=key==41&&name=="手首.R"?2:key==40||key==41?5:SpeechStages.For(key).Mode==SpeechStages.Kind.Stroke?4:2;
                    for(int p=0;p<passes;p++){
                        dst[0]=src[0];dst[src.Length-1]=src[src.Length-1];
                        for(int i=1;i<src.Length-1;i++)
                            dst[i]=Quaternion.Slerp(src[i],Quaternion.Slerp(src[i-1],src[i+1],.5f),.5f);
                        var tmp=dst;dst=src;src=tmp;
                    }
                    keys=src;
                }
                joints.Add(new SpeechJoint{bone=node,rest=rest,keys=keys,documentReturn=second==null?null:second.tracks[name],head=neck,
                    lag=key==627?(neck?.034f:name.Contains("手")?.042f:.031f):small?.018f:neck?.042f:torso?.035f:name.Contains("手")?(key==35||key==40||key==41?.055f:.068f):.052f,
                    gain=small?1:torso?(key==222?PeaceSpine(name):SpeechSpine(key)):neck?SpeechNeck(key):1});
            }
            if(joints.Count==0)throw new System.IO.InvalidDataException();
            if(!faces.TryGetValue(key,out var facial)){
                string file="Leisure/face"+key;
                if(Resources.Load<TextAsset>("MotionData/"+file))facial=new RelaxAlphaFace(pet,clip.count,file);
                faces[key]=facial;
            }
            int peak=Mathf.RoundToInt((times.Length-1)*Accent(key));
            int frames=times.Length;
            var energy=new float[frames];
            for(int i=1;i<frames;i++){
                float sum=0;
                foreach(var joint in joints)sum+=Quaternion.Angle(joint.keys[i-1],joint.keys[i]);
                energy[i]=sum;
            }
            for(int pass=0;pass<2;pass++){
                var smooth=new float[frames];
                for(int i=0;i<frames;i++){
                    float a=energy[i>0?i-1:0],b=energy[i],c=energy[i<frames-1?i+1:frames-1];
                    smooth[i]=(a+b+c)/3f;
                }
                energy=smooth;
            }
            var restDist=new float[frames];
            float maxRest=.001f;
            for(int i=0;i<frames;i++){
                float d=0;
                foreach(var joint in joints)d+=Quaternion.Angle(joint.keys[i],joint.rest);
                restDist[i]=d;
                if(d>maxRest)maxRest=d;
            }
            for(int i=0;i<frames;i++)restDist[i]/=maxRest;
            speechClips[key]=new SpeechClip{joints=joints.ToArray(),face=facial,seconds=times,
                energy=energy,phaseMap=SpeechPhaseMap(key,energy),rest=restDist,rate=clip.rate,peak=times[peak],follow=new Quaternion[joints.Count],soft=new Quaternion[joints.Count]};
            return true;
        }catch(Exception ex){
            Debug.LogWarning("Speech motion unavailable "+key+" "+ex.GetType().Name);
            speechClips[key]=null;
            return false;
        }
    }
    // Redistribute time within a phase by smoothed joint travel. Both
    // boundaries and their neighbouring frames stay fixed for the join.
    static float[] SpeechPhaseMap(int key,float[] energy){
        if(key==627)return null;
        var spec=SpeechStages.For(key);
        if(spec.Mode!=SpeechStages.Kind.Hold&&spec.Mode!=SpeechStages.Kind.Stroke)return null;
        if(spec.Last>=energy.Length)return null;
        var map=new float[energy.Length];
        for(int j=0;j<map.Length;j++)map[j]=j;
        void Segment(int first,int last,float strength=1){
            int n=last-first;
            if(n<12)return;
            float total=0;
            for(int j=first+1;j<=last;j++)total+=energy[j];
            if(total<1)return;
            float mean=total/n;
            float[] time=new float[n+1];
            for(int j=1;j<=n;j++){
                float dist=energy[first+j]/mean;
                time[j]=time[j-1]+Mathf.Clamp(1+.38f*(dist-1),.77f,1.55f);
            }
            int hi=1;
            for(int j=1;j<n;j++){
                float target=time[n]*j/n;
                while(hi<n&&time[hi]<target)hi++;
                float source=hi-1+Mathf.InverseLerp(time[hi-1],time[hi],target);
                float fade=Mathf.SmoothStep(0,1,(Mathf.Min(j,n-j)-1)/(.22f*n));
                map[first+j]+=strength*fade*Mathf.Clamp(source-j,-n*.052f,n*.052f);
            }
        }
        Segment(spec.First,spec.Left);
        // Redistribute the fastest beats within a forward stroke only;
        // fixed endpoints retain the outgoing wrist velocity at the seam.
        if(key==40||key==41||key==35||key==605||key==28||key==602)
            Segment(spec.Left,spec.Right);
        if(spec.Mode==SpeechStages.Kind.Hold&&key!=117){
            float strength=key==62?.075f:key==65?.33f:key==102?.46f:key==105?.39f:
                key==124?.26f:key==139?.22f:1;
            Segment(spec.Left,spec.Right,strength);
        }
        // The overlapped releases use the two source windows, not the old energy curve.
        if(key!=114&&key!=136)Segment(spec.Right,spec.Last,key==144?.064f:1);
        return map;
    }
    static float SpeechNeck(int key){
        // Preserve the counter-turn between thorax and neck for a frontal audience.
        switch(key){
            case 35:return .74f;
            case 124:return .76f;
            case 117:return .43f;
            case 287:return .5f;
            case 28:return .52f;
            case 114:return .74f;
            case 208:return .58f;
            case 289:case 139:case 175:return .72f;
            case 59:case 99:case 605:return .84f;
            default:return 1;
        }
    }
    // 222 starts with a posed lumbar bend. Preserve the rib-cage
    // counterturn and share the lower bend with the supporting hip.
    static float PeaceSpine(string name)=>name=="上半身"?.62f:name=="上半身1"?.72f:.85f;
    static float SpeechSpine(int key){
        switch(key){
            case 28:return .42f;
            case 114:return .68f;
            case 605:case 287:return .44f;
            case 208:return .53f;
            case 289:return .65f;
            case 139:return .68f;
            case 99:return .59f;
            case 124:return .72f;
            default:return .94f;
        }
    }
    internal void SampleSpeech(int key,float clock,float duration,float weight,bool headControl,float peakFraction,SpeechDirector director=null){
        if(!SpeechPlaying||id!=key){
            if(!PrepareSpeech(key))return;
            ClearFace();
            id=key;speechClip=speechClips[key];native=speechClip.face;speechClip.lastClock=-1;
            sampleRate=speechClip.rate;
            length=(speechClip.seconds.Length-1)/sampleRate;
            stopping=false;pause=0;nextStaff=0;carried=false;
        }
        var times=speechClip.seconds;
        int end=times.Length-1;
        SpeechStages.StrokeSample detail=default;
        if(director!=null&&director.Segmented){
            var spec=SpeechStages.For(key);
            float poseTime=clock;
            if(director.ReleasedPalmLead>0){
                float enter=spec.Enter*spec.EdgeScale(key,duration);
                if(enter>.55f&&clock<enter){
                    // Start past the neutral keys while weight is zero.
                    // The monotone curve rejoins the original clip at full
                    // speed before the first stroke, preserving all loops.
                    float lead=Mathf.Min(enter*.25f,director.ReleasedPalmLead);
                    poseTime+=lead*(1-Mathf.SmoothStep(0,1,(clock/enter-.27f)/.73f));
                }
            }
            speechFrame=Mathf.Clamp(spec.Sample(key,poseTime,duration,out var part,out var pass,director.LoopSeed,out detail),0,end);
            if(!detail.Bridge&&speechClip.phaseMap!=null){
                int lo=Mathf.Min((int)speechFrame,end-1);
                speechFrame=Mathf.Lerp(speechClip.phaseMap[lo],speechClip.phaseMap[lo+1],speechFrame-lo);
            }
            director.Sampled(part,pass,speechFrame,clock,sampleRate);
        }else{
        float desired=speechClip.peak-duration*Mathf.Clamp(peakFraction,.22f,.78f);
        float start=key==37?0:speechClip.Snap(desired,duration);
        float t=Mathf.Min(start+clock,times[end]);
        if(duration>times[end]){
            float u=Mathf.Clamp01(clock/duration);
            t=times[end]*(u+.014f*Mathf.Sin(2*Mathf.PI*u));
        }
        int lo=0,hi=end;
        while(lo+1<hi){int mid=(lo+hi)/2;if(times[mid]<=t)lo=mid;else hi=mid;}
        speechFrame=lo+Mathf.InverseLerp(times[lo],times[hi],t);
        if(director!=null){
            float u=clock/duration;
            director.Sampled(SpeechStages.For(key).WholePhase(u),1,speechFrame,clock/Mathf.Max(.01f,director.MotionRate),sampleRate);
        }
        }
        // Two causal low-pass stages remain live across every change of direction.
        float realClock=clock/Mathf.Max(.01f,director==null?1:director.MotionRate);
        float delta=Mathf.Clamp(realClock-speechClip.lastClock,0,.070f);
        bool reset=speechClip.lastClock<0||realClock<speechClip.lastClock;
        // Sample the approach and release once. While touching, articulate
        // from a common pose so the source head turn cannot replay at a seam.
        float hold=0,reachPhase=0;
        int anchor=0,restFrame=0;
        if(director!=null&&director.Segmented&&(key==117||key==287||key==289)){
            var clip=SpeechStages.For(key);
            anchor=Mathf.Min(end,key==117?180:key==287?19:17);
            float lead=key==117?17:5,tail=key==117?16:5;
            hold=Mathf.SmoothStep(0,1,(speechFrame-clip.Left+lead)/lead)
                *Mathf.SmoothStep(0,1,(clip.Right+tail-speechFrame)/tail);
            if(key!=117){
                bool enter=clock<clip.Enter;
                restFrame=enter?clip.First:Mathf.Min(end,clip.Last);
                float u=Mathf.Clamp01(enter?clock/clip.Enter:(duration-clock)/clip.Exit);
                reachPhase=Mathf.SmoothStep(0,1,u);
                // Release the reach across the whole beat. The source has a
                // fast recoil in just a handful of elbow keys.
                hold=reachPhase;
            }
        }
        if(key==287&&hold>0){
            // Keep a soft, open palm above the sweep rather than pointing down.
            detail.palm.height+=.095f*hold;
            detail.palm.open+=.54f*hold;
            detail.palm.fold-=2.4f*hold;
        }
        if(director!=null&&HasAccent(key)){
            // Accents are in the voice clock, before reflection and the existing
            // joint lags. Never displace a contact or resample the audio clock.
            float emphasis=Mathf.Clamp01(director.StressWeight(-.079f));
            float freedom=key==24||key==25||key==29||key==31||key==38||key==72||key==144||
                key==150||key==152||key==154||key==605||key==627?1:
                key==35||key==40||key==41||key==99||key==102||key==208?.64f:0;
            float flow=(emphasis-.41f)*freedom;
            detail.palm.reach*=1+.19f*flow;
            detail.palm.height*=1+.13f*flow;
            detail.palm.roll*=1+.23f*flow;
            detail.palm.open*=1+.15f*flow;
            detail.offset*=1+.12f*flow;
            detail.palm.nod*=1+(emphasis-.45f)*(key==148||key==149?.15f:.095f);
            // The shoulder leads the wrist, then the fingers fan out. Feed
            // the existing dampers before mirroring and collision clearance.
            // 038 retains its authored high elbow and only articulates the hand.
            float accent=director.HandWord(key,.112f);
            if(accent>0||director.HandWord(key,.046f)>0){
                float wrist=director.HandWord(key,.077f);
                float spread=director.HandWord(key,.046f);
                if(key!=38){
                    float room=key==150?.68f:key==24||key==25?.93f:1f;
                    detail.palm.reach+=.012f*room*accent;
                    detail.palm.height+=.016f*room*accent;
                }
                detail.palm.roll+=(key==38?4.8f:3.1f)*wrist;
                detail.palm.open+=.16f*spread;
            }
        }
        if(HasAccent(key))speechClip.TrackPalm(detail.palm,delta,reset,key==35||key==40||key==41||key==29||key==31||key==114||key==175||key==148||key==149,key==136);
        speechClip.swing=reset?detail.offset:Vector3.Lerp(speechClip.swing,detail.offset,1-Mathf.Exp(-delta/.058f));
        speechClip.trail=reset?detail.offset:Vector3.Lerp(speechClip.trail,speechClip.swing,1-Mathf.Exp(-delta/.069f));
        // Cover the approach/release with the whole interval, not just the
        // fast keys at the centre of a raise. The authored path still leads.
        int from=-1,to=-1;
        float progress=0,pathBlend=0;
        if(director!=null&&director.Segmented&&
            (key==41||key==49||key==59||key==62||key==65||key==68||key==82||key==150||key==208||key==99||key==105||key==114||key==124||key==136||key==147||key==175||key==178)){
            var spec=SpeechStages.For(key);
            float edgeScale=spec.EdgeScale(key,duration);
            float up=spec.Enter*edgeScale,down=spec.Exit*edgeScale;
            bool rise=clock<up;
            if(rise||clock>duration-down){
                from=rise?spec.First:spec.Right;
                to=rise?spec.Left:spec.Last+detail.releaseSkip;
                float u=Mathf.Clamp01(rise?clock/up:1-(duration-clock)/down);
                progress=Mathf.SmoothStep(0,1,u);
                pathBlend=(key==150?.32f:key==208?.30f:key==41?.74f:key==49?.31f:key==68?.38f:key==82?.27f:key==136?.15f:key==59?.72f:key==105?.67f:key==99?.59f:key==178?.69f:key==124?.57f:.48f)
                    *Mathf.SmoothStep(0,1,Mathf.Min(u,1-u)*(key==41?4.8f:key==59||key==105||key==99?3.65f:key==114?6f:5.3f));
            }
        }
        if(key==139&&director!=null&&director.Segmented){
            var spec=SpeechStages.For(139);
            float durationScale=spec.EdgeScale(139,duration);
            float a=spec.Enter*durationScale,b=spec.Exit*durationScale;
            float span=duration-a-b;
            // Do not race through all 166 breathing frames on a short line.
            // Keep the same endpoint poses. Blend out the small source
            // oscillations and let the breathing layer carry the quiet part.
            if(clock<a||clock>duration-b){
                bool rise=clock<a;
                from=rise?spec.First:spec.Right;to=rise?spec.Left:spec.Last;
                float u=Mathf.Clamp01(rise?clock/a:1-(duration-clock)/b);
                progress=Mathf.SmoothStep(0,1,u);
                pathBlend=Mathf.Lerp(.84f,.57f,durationScale)*Mathf.SmoothStep(0,1,Mathf.Min(u,1-u)*6);
            }else{
                from=spec.Left;to=spec.Right;
                progress=Mathf.SmoothStep(0,1,(clock-a)/span);
                pathBlend=1-Mathf.SmoothStep(0,.71f,(span-.60f)/1.48f);
            }
        }
        int idx=Mathf.Min((int)speechFrame,end-1);
        for(int k=0;k<speechClip.joints.Length;k++){
            var joint=speechClip.joints[k];
            Quaternion target=detail.Bridge&&detail.from<=end&&detail.to>=0
                ? JoinStroke(joint.keys,detail)
                : Quaternion.Slerp(joint.keys[idx],joint.keys[idx+1],speechFrame-idx);
            if(detail.releaseSkip>0){
                int j=Mathf.Min(idx+detail.releaseSkip,end-1);
                Quaternion incoming=Quaternion.Slerp(joint.keys[j],joint.keys[j+1],speechFrame-idx);
                target=Quaternion.Slerp(target,incoming,detail.releaseMix);
            }
            if(key==627&&detail.documentLoop){
                // Only take 077 is periodic. 075's borrowed wrist trajectory
                // must never be replayed when the steady pose loops.
                float ff=Mathf.Clamp(speechFrame-265,0,210);
                int a=Mathf.Min((int)ff,209);
                var cycle=joint.documentReturn;
                target=Quaternion.Slerp(cycle[a],cycle[a+1],ff-a);
            }else if(key==627&&detail.documentBlend>0){
                float ff=detail.documentTarget;
                int a=Mathf.Clamp((int)ff,0,end-1);
                var restEnd=Quaternion.Slerp(joint.keys[a],joint.keys[a+1],ff-a);
                target=Quaternion.Slerp(target,restEnd,detail.documentBlend);
            }
            if(pathBlend>0&&to<=end&&(!joint.head||key==139)){
                var smooth=Quaternion.Slerp(joint.keys[from],joint.keys[to],progress);
                target=Quaternion.Slerp(target,smooth,pathBlend);
            }
            if(anchor!=0&&key!=117){
                var line=Quaternion.Slerp(joint.keys[restFrame],joint.keys[anchor],reachPhase);
                target=Quaternion.Slerp(line,target,(key==289?.27f:.43f)*(1-hold*hold));
            }else if(hold>0)target=Quaternion.Slerp(target,joint.keys[anchor],hold);
            if(reset){
                speechClip.soft[k]=speechClip.follow[k]=target;
            }else{
                float followTime=joint.lag;
                if(key==37&&followTime>=.05f)followTime+=.017f;
                if((key==175||key==289)&&followTime>=.05f)followTime+=.009f;
                if((key==99||key==208)&&followTime>=.05f)followTime+=.012f;
                float gain=1-Mathf.Exp(-delta/followTime);
                speechClip.follow[k]=Quaternion.Slerp(speechClip.follow[k],target,gain);
                speechClip.soft[k]=Quaternion.Slerp(speechClip.soft[k],speechClip.follow[k],gain);
            }
        }
        speechClip.lastClock=realClock;
        expressionJoin=detail;
        age=speechFrame/sampleRate;
        speechHead=headControl;
        speechWeight=Mathf.Clamp01(weight);
        ReleasingContact=director!=null&&director.Releasing;
        ContactReleaseAge=director==null?0:director.ReleaseAge;
        SpeechClock=realClock;
        SpeechSpan=duration/Mathf.Max(.01f,director==null?1:director.MotionRate);
        if(key==59||key==105){
            var spec=SpeechStages.For(key);
            float reach=director!=null&&director.Segmented?spec.Enter:duration*.43f;
            float lower=director!=null&&director.Segmented?spec.Exit:duration*.44f;
            float u=Mathf.Clamp01(clock/reach);
            float v=Mathf.Clamp01((duration-clock)/lower);
            float pressure=Mathf.Min(u,v);
            palmAlignment=Mathf.SmoothStep(0,1,(pressure-.10f)/.67f);
            palmClosing=Mathf.SmoothStep(0,1,(pressure-(key==59?.32f:.29f))/(key==59?.49f:.46f));
        }
        NativeWeight=SpeechNative?speechWeight:0;
        Blush=(id==136||id==602||id==608?.42f:0)*speechWeight;
    }
    // Spherical cubic with tangents from adjacent authored frames. A plain
    // slerp between two still poses stops the hand twice per repetition.
    static Quaternion JoinStroke(Quaternion[] keys,SpeechStages.StrokeSample s){
        Quaternion a=keys[s.from],d=keys[s.to];
        Quaternion b=Quaternion.SlerpUnclamped(a,keys[s.from-1],-s.outFrames);
        Quaternion c=Quaternion.SlerpUnclamped(d,keys[s.to+1],-s.inFrames);
        float t=s.join;
        var ab=Quaternion.Slerp(a,b,t);
        var bc=Quaternion.Slerp(b,c,t);
        var cd=Quaternion.Slerp(c,d,t);
        return Quaternion.Slerp(Quaternion.Slerp(ab,bc,t),Quaternion.Slerp(bc,cd,t),t);
    }
    static bool HasAccent(int key){
        var mode=SpeechStages.For(key).Mode;
        return mode==SpeechStages.Kind.Hold||mode==SpeechStages.Kind.Stroke;
    }
    // Palm alignment follows arm travel, not the short compositor fade.
    // Both envelopes live in source seconds, so they also work on a cut-down clause.
    float palmAlignment,palmClosing;
    internal float PalmAlignment=>Mathf.Min(palmAlignment,Mathf.SmoothStep(0,1,speechWeight/.72f));
    internal float PalmClosing=>Mathf.Min(palmClosing,Mathf.SmoothStep(0,1,speechWeight/.83f));
    internal float TouchWeight(int key){
        if(!SpeechPlaying||id!=key||speechWeight<=.01f)return 0;
        float Smooth(float t)=>Mathf.SmoothStep(0,1,Mathf.Clamp01(t));
        float a,b,c,d;
        switch(key){
            // Keep both palms seated until after the final 142→79 bridge.
            // Releasing at 139 relaxed the clasp by almost a centimetre
            // and immediately tightened it again on every repeat.
            case 28:a=32;b=74;c=144;d=172;break;
            case 142:a=21;b=62;c=189;d=248;break;
            case 602:a=3;b=13;c=108;d=122;break;
            case 62:a=4;b=29;c=180;d=211;break;
            case 82:a=10;b=36;c=125;d=163;break;
        case 114:a=10;b=56;c=116;d=expressionJoin.releaseSkip>0?140:202;break;
            case 65:a=12;b=49;c=191;d=230;break;
            case 124:a=9;b=37;c=186;d=230;break;
            case 147:a=7;b=33;c=148;d=199;break;
            case 117:a=21;b=56;c=330;d=380;break;
            case 175:a=23;b=56;c=87;d=124;break;
            case 178:a=10;b=44;c=178;d=226;break;
            default:return 0;
        }
        float release=Smooth((speechWeight-.24f)/.68f);
        if(ReleasingContact){
            float unweight=Smooth((1-speechWeight)/.15f);
            if(key==114)release=Smooth((speechWeight-.4f)/.60f)*speechWeight*speechWeight;
            if(key==62||key==117||key==178){
                // Unload both hands together. The old hand-off changed
                // curvature twice in the same 150 ms around a wrist clasp.
                release=Smooth((speechWeight-.23f)/.77f);
            }else if(key!=114)release=Mathf.Lerp(release,speechWeight*Smooth(speechWeight),unweight);
        }
        return Smooth((speechFrame-a)/(b-a))*Smooth((d-speechFrame)/(d-c))*release;
    }
    internal float TouchSweep=>speechClip==null?0:speechClip.palm.depth;
    internal float TouchSlide=>speechClip==null?0:speechClip.palm.height;
    void PoseSpeech(PetIdle idle){
        float w=speechWeight;
        if(w<=0)return;
        int k=0;
        bool small=id==148||id==149;
        foreach(var j in speechClip.joints){
            Quaternion q=speechClip.soft[k++];
            float gain=w*j.gain*(speechHead&&j.head?.6f:1);
            var current=j.bone.localRotation;
            // A small reply is relative to her current head direction. Keep the
            // resting arm pose, hand contact and breathing untouched.
            var target=small?current*(Quaternion.Inverse(j.keys[0])*q):j.rest*q;
            if(small){
                float amplitude=1+speechClip.palm.nod;
                target=Quaternion.SlerpUnclamped(current,target,amplitude);
            }
            j.bone.localRotation=Quaternion.Slerp(current,target,gain);
        }
        if(speechClip.swing.sqrMagnitude+speechClip.trail.sqrMagnitude>.00001f)
            idle.ShapeStroke(id,speechClip.swing,speechClip.trail,w);
        bool present=id==24||id==25||id==29||id==31||id==152||id==154||id==38||id==144||id==150||id==72;
        if(id==627){
            idle.Attention=.74f*w;
            idle.DocumentGesture(speechClip.palm,speechClip.fingertips,w,expressionJoin.documentLoop?475:speechFrame);
            return;
        }
        if(present)idle.Present(id,speechClip.palm,speechClip.fingertips,w);
        else if(!small&&HasAccent(id)){
            // Release the fingertip constraint before the wrists separate.
            float contact=id==136&&expressionJoin.releaseSkip>0?
                1-Mathf.SmoothStep(0,1,(speechFrame-72)/19):1;
            idle.SpeechAccent(id,speechClip.palm,speechClip.fingertips,w,contact);
        }
        idle.Attention=(small?.55f:.85f)*w;
        if(id==28){
            idle.SupportTurn(w);
        }else if(id==139||id==222){
            idle.SupportedPose(id,SpeechClock,SpeechSpan,w,speechClip.palm.lean);
        }else if(!small){
            int side=id==40||id==99||id==175?1:-1;
            float dip=id==39||id==142||id==287?.019f:.005f;
            // Move the weight over one leg without sliding either sole.
            if(present){
                // LibraryStep pins the feet. Transfer up to 5.8 mm toward the presenting side.
                float transfer=(id==24||id==31||id==154?-1:1)*speechClip.palm.lean*.24f;
                idle.LibraryStep(side,w*(.47f+transfer),0,0,dip);
            }else{
                float shift=id==117?.12f:id==287?.095f:id==605?.18f:id==602?.35f:id==49||id==142?.21f:0;
                idle.LibraryStep(side,w*(.47f+shift*speechClip.palm.lean),0,0,dip);
            }
        }
    }
}

