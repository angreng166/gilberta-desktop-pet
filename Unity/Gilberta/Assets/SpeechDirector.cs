using System;
using System.Collections.Generic;
using UnityEngine;
using Newtonsoft.Json.Linq;

internal struct SpeechFrame {
    internal int OffsetMs;
    internal JArray WordClock;
    public int Turn,Seq,Elapsed,Duration;
    public bool Speaking,Done,Interrupted,SpeechContinues;
    public string Text,Mood,Beat,Gesture;
    public int Lead,Pick,ExpressionId,Phase,Anchor,Stress,StressNext,ChangeAnchor,FinalAnchor,Pickup;
    // Absolute from audible onset. Convert once, then add the same early
    // preparation as the segment clock. Legacy plans have a single anchor.
    internal int PhraseAnchor(int point,int start,int stop){
        if(point<=0)point=Anchor;
        return point>0&&point>=start&&point<stop?Mathf.Max(1,point-start):0;
    }
    internal JArray FaceCues,EmotionTrack,ExtraGestures,PortraitCues;
    // One-based on the wire so absent legacy fields are not the fear preset.
    internal int VoiceFace,ChangeVoiceFace,FinalVoiceFace;
    public int ChangeMs,ChangePick,ChangeFace,LoopLimit,ChangeLimit;
    public bool ChangeHold;
    public string ChangeBeat,ChangeText;
    public int FinalMs,FinalPick,FinalFace,FinalLimit;
    public string FinalBeat,FinalText;
    public bool Scripted,Hold,Live,Reaction;
    public double Stamp;
    internal static SpeechFrame Parse(JObject o,double now){
        if(o==null)return default;
        return new SpeechFrame{
            SpeechContinues=(bool?)o["speechContinues"]??false,
            LoopLimit=Mathf.Clamp((int?)o["loopLimit"]??0,0,4),ChangeLimit=Mathf.Clamp((int?)o["changeLimit"]??0,0,4),
            VoiceFace=(int?)o["voiceFace"]??0,ChangeVoiceFace=(int?)o["changeVoiceFace"]??0,FinalVoiceFace=(int?)o["finalVoiceFace"]??0,
            WordClock=o["wordClock"] as JArray,PortraitCues=o["portraitCues"] as JArray,ExtraGestures=o["extraGestures"] as JArray,FaceCues=o["faceCues"] as JArray,EmotionTrack=o["emotionTrack"] as JArray,
            Stress=(int?)o["stressMs"]??0,StressNext=(int?)o["stressNextMs"]??0,
            ChangeHold=(bool?)o["changeHold"]??false,
            FinalMs=(int?)o["finalMs"]??0,FinalPick=(int?)o["finalPick"]??0,
            FinalFace=(int?)o["finalFace"]??-1,FinalLimit=Mathf.Clamp((int?)o["finalLimit"]??0,0,4),
            FinalBeat=(string)o["finalBeat"],FinalText=(string)o["finalText"],
            Pickup=(int?)o["pickupMs"]??-1,ChangeAnchor=(int?)o["changeAnchorMs"]??0,FinalAnchor=(int?)o["finalAnchorMs"]??0,
            ChangeMs=(int?)o["changeMs"]??0,ChangePick=(int?)o["changePick"]??0,
            ChangeFace=(int?)o["changeFace"]??-1,ChangeBeat=(string)o["changeBeat"],ChangeText=(string)o["changeText"],
            Turn=(int?)o["turn"]??0, Seq=(int?)o["seq"]??0,
            Elapsed=(int?)o["elapsedMs"]??0,Duration=(int?)o["durationMs"]??0,
            Speaking=(bool?)o["speaking"]??false,Done=(bool?)o["done"]??false,
            Interrupted=(bool?)o["interrupted"]??false,Text=(string)o["text"]??"",
            Mood=(string)o["emotion"]??"",Beat=(string)o["beat"],Gesture=(string)o["gesture"],Live=true,Reaction=(bool?)o["reaction"]??false,Anchor=(int?)o["anchorMs"]??0,Scripted=o["pick"]!=null,Pick=(int?)o["pick"]??0,ExpressionId=(int?)o["expression"]??-1,Phase=(int?)o["phase"]??1,Hold=(bool?)o["hold"]??false,Lead=Mathf.Clamp((int?)o["leadMs"]??0,0,6200),Stamp=now};
    }
}

// One decision per audio segment, one continuous real-time clock per reply.
// Deadlines never depend on the animation speed slider, frame count or polling rate.
internal sealed partial class SpeechDirector {
    internal bool Active,Preparing,Speaking,Interrupted,HeadControl,Conflict;
    internal int ActionId=-1,PointSide,ActionSerial,FaceId=-1,PreviousFaceId=-1,Turn,Seq;
    internal string Reading="";
    internal float BeatStart,AccentAt;
    // Independent onset gates, following motion-engine's Director.apply.
    // Full upper-body clips still own both arms until release.
    double lastHands=-100,lastHead=-100;
    // Independently admit an explicit nod/shake on an occupied hand track.
    // Keep a single stroke peg in speech time and never advance the arm clock.
    double headStroke=-100;
    int headSignal;
    float headScale;
    internal bool AccentReserved=>now>=headStroke-.34&&now<=headStroke+.53;
    internal Vector2 HeadAccent {
        get {
            if(!AccentReserved||!Active||Interrupted||HeadControl||running&&!SpeechTransitions.FreeForHead(ActionId))return Vector2.zero;
            double t=now-headStroke;
            float a=Smooth((t+.24)/.24)*(1-Smooth(t/.29));
            float b=Smooth((t-.035)/.215)*(1-Smooth((t-.25)/.25));
            return headSignal==148?new Vector2(0,-headScale*(a-.19f*b)):
                new Vector2(headScale*(a-.78f*b),0);
        }
    }
    bool JoinHead(int key,int span,double ready){
        if(!running||closing||HeadControl||!SpeechTransitions.HeadOnly(key)||
            !SpeechTransitions.FreeForHead(ActionId)||now<ChannelFree(key)||
            serial-lastNod<2&&lastSignal==key||Recent(lastAction,key,now,3))return false;
        // Do not queue a full nod after the affirmation has passed.
        double stop=onset+span*.001;
        if(stop-now<.64)return false;
        double target=onset+(anchor>0?anchor*.001:Math.Min(.48,span*.00037));
        if(ready<target+.065||target<now-.095)return false;
        headStroke=Math.Min(stop-.40,Math.Max(now+.21,target))-.045;
        headSignal=lastSignal=key;lastNod=serial;lastHead=now;lastAction[key]=now;
        headScale=(key==148?2.35f:3.0f)*(Intensity=="light"?.78f:Intensity=="strong"?1.12f:1);
        Trace("头部轻应 "+key+" @"+Math.Round((headStroke-onset)*1000)+"ms");
        return true;
    }
    double stressAt=-100,stressNextAt=-100;
    double handWordAt=-100;
    internal float ReleasedPalmLead {get;private set;}
    // Freeze the selected gesture's own cue. Portrait changes, a later
    // clause and the audio energy peaks must not overwrite it.
    internal float HandWord(int key,float advance){
        if(key!=ActionId||!running||closing||Interrupted||!Active||handWordAt<0)return 0;
        double t=now-handWordAt+advance;
        if(t<=-.34||t>=.51)return 0;
        // A lift already in motion is its own accent. Only add a small
        // follow-through to hands which are on display when the word lands.
        float ready=Smooth((handWordAt-actionAt-.65)/.48);
        float release=Smooth((actionAt+ActionDuration-handWordAt-.43)/.45);
        return ready*release*Smooth((t+.34)/.34)*(1-Smooth(t/.51));
    }
    // Compact events from the existing Mandarin aligner. Use absolute
    // audio time even when a gesture crosses a clause or a loop boundary.
    readonly Vector3[] wordsAt=new Vector3[10];
    int wordsCount;
    double speechAt;
    // Same audio clock as the word marks. Adjacent clauses share a fade,
    // so that a repeated mood across punctuation never goes through neutral.
    readonly Vector4[] affectAt=new Vector4[7];
    int affectCount;
    internal float Affect(int label,float lead=0){
        if(!Active||Interrupted||!Speaking)return 0;
        double t=now-speechAt+lead;
        float total=0;
        for(int i=0;i<affectCount;i++){
            var q=affectAt[i];
            if(q.z!=label||t<q.x-.27||t>q.y+.22)continue;
            total+=q.w*(Smooth((t-q.x+.27)/.49)-Smooth((t-q.y+.27)/.49));
        }
        return Mathf.Clamp01(total);
    }
    void LoadProsody(SpeechFrame f){
        affectCount=0;
        int lastEnd=0;
        if(f.EmotionTrack!=null)foreach(var token in f.EmotionTrack){
            if(affectCount>=affectAt.Length)break;
            if(!(token is JArray row)||row.Count!=4||row[0].Type!=JTokenType.Integer||
               row[1].Type!=JTokenType.Integer||row[2].Type!=JTokenType.Integer||row[3].Type!=JTokenType.Integer)continue;
            float start=(float)row[0],end=(float)row[1],label=(float)row[2],strength=(float)row[3];
            if(!(start>=lastEnd&&end>=start+150&&end<=f.Duration+25&&label>=0&&label<=7&&strength>=43&&strength<=100))continue;
            affectAt[affectCount++]=new Vector4(start*.001f,end*.001f,label,strength*.01f);
            lastEnd=(int)end;
        }
        wordsCount=0;
        if(f.FaceCues==null)return;
        foreach(var token in f.FaceCues){
            if(wordsCount==wordsAt.Length)break;
            if(!(token is JArray row)||row.Count!=3||row[0].Type!=JTokenType.Integer||
                row[1].Type!=JTokenType.Integer||row[2].Type!=JTokenType.Integer)continue;
            float at=(float)row[0];
            if(at<0||at>=f.Duration||(wordsCount>0&&at<wordsAt[wordsCount-1].x*1000+600))continue;
            wordsAt[wordsCount++]=new Vector3(.001f*at,Mathf.Clamp01(.01f*(float)row[1]),Mathf.Clamp01(.01f*(float)row[2]));
        }
    }
    internal float PhrasePulse(float lag,bool warm=false){
        if(!Active||Interrupted||!Speaking)return 0;
        float peak=0;
        for(int i=0;i<wordsCount;i++){
            var w=wordsAt[i];
            double t=now-speechAt-w.x-lag;
            float arc=Smooth(1+t/(warm?.35:.235))*(1-Smooth(t/(warm?.58:.36)));
            peak=Mathf.Max(peak,arc*(warm?w.z:w.y));
        }
        return peak;
    }
    // The pulse is on the audio clock, independent of clip stretching,
    // same-buffer emotion changes and the previous gesture's recovery.
    internal float StressWeight(float lag){
        if(!Active||Interrupted)return 0;
        float Arc(double at){
            double t=now-at-lag;
            if(t<-.36||t>.54)return 0;
            return Smooth((t+.36)/.36)*(1-Smooth(t/.54));
        }
        float strength=Intensity=="strong"?1f:Intensity=="light"?.54f:.78f;
        if(Reading.StartsWith("倾听")||Reading.StartsWith("安慰")||Reading.StartsWith("难过"))strength*=.6f;
        float primary=Mathf.Max(Arc(stressAt),.75f*Arc(stressNextAt));
        // No extra motion on constrained gestures. Only the existing
        // free-hand accent is allowed to follow a clearly stressed word.
        float warm=PhrasePulse(lag,true);
        float spoken=PhrasePulse(lag);
        // Keep secondary stresses below the main stroke, even with no smile.
        return Mathf.Max(primary,Mathf.Max(.58f*warm,.38f*spoken))*strength;
    }
    bool deferred,shifted,finishedPhrase,postQueued,delayedLead;
    bool scriptedBeat;
    int playedSerial=-1;
    int lastReleased=-1;
    float fadeClock;
    bool naturalRelease;
    // Anchors live on the original audio timeline, including after a handoff.
    double RestUntil(int to,int span,bool first){
        int from=running?ActionId:lastReleased;
        if(from<1)return now;
        double end=running?(closing?stopAt:actionAt+ActionDuration):lastEnd;
        var spacing=SpeechTransitions.Between(from,to);
        bool opposed=SpeechTransitions.Opposed(from,to);
        int wait=spacing.Select(span<2500,Intensity=="light",opposed);
        if(scriptedBeat&&!opposed&&GestureTiming.TryGet(from,out var outgoing)&&GestureTiming.TryGet(to,out var incoming)){
            int adjust=Mathf.Clamp(Mathf.RoundToInt(((outgoing.Cross+incoming.Cross)*.5f-wait)*.25f),-32,32);
            if(span<2500)adjust=Math.Min(0,adjust);
            wait=Mathf.Clamp(wait+adjust,spacing.Min,spacing.Max);
        }
        // With a tight early word after the two-hand wrist hold,
        // keep the complete exit and the authored minimum between arms.
        if(live&&!first&&from==117&&(to==29||to==31)&&anchor>0&&anchor<=1250&&
           spacing.Path==SpeechTransitions.Route.Hands)
            wait=Mathf.Min(wait,spacing.Min+16);
        // A near word can spend the optional rest, never the authored
        // minimum or an active hand/neck channel. Keep the full release.
        if(live&&!first&&linkedEntry&&from!=to&&anchor>0&&
           (SpeechReach(to)||to==99||SpeechTransitions.HeadOnly(to))){
            double room=onset+anchor*.001-end;
            int prepare=to==99?390:SpeechTransitions.HeadOnly(to)?210:355;
            int slack=(int)Math.Floor(room*1000)-prepare;
            wait=Mathf.Min(wait,Mathf.Max(spacing.Min+12,slack));
        }
        double ready=end+wait*.001;
        if(live&&!first&&from!=to)ready=Math.Max(ready,ChannelFree(to));
        return ready;
    }
    double joinAt=-100;
    int joinSide;
    internal float Transfer(float lag){
        float age=(float)(now-joinAt)-lag;
        if(age<0||age>=1.43f||!Active)return 0;
        float w=Smooth(age/.49f)*(1-Smooth((age-.49f)/.94f));
        return joinSide*w*(1-Mathf.SmoothStep(0,1,ActionWeight))*FaceWeight;
    }
    double ChannelFree(int key)=>key==148||key==149?lastHead+1.45:lastHands+2.05;
    internal string Emotion="calm",Intensity="normal",LastEvent="等候对话";
    internal float ActionTime,ActionDuration,ActionWeight,MotionScale=1,MicroWeight=1,HeadWeight=1,
        FaceWeight,FaceBlend,MouthScale=1,Elapsed,TurnTime,PeakFraction=.48f,Loudness=1f;
    internal static readonly int[] Warm={24,25,29,148,149,136,178,616,99,222,117,13};
    readonly Func<int,bool> prepare;
    readonly Action<string> log;
    readonly Dictionary<int,double> lastAction=new Dictionary<int,double>();
    readonly Dictionary<string,double> lastTag=new Dictionary<string,double>(),lastGroup=new Dictionary<string,double>();
    readonly Dictionary<int,Queue<double>> repeats=new Dictionary<int,Queue<double>>();
    readonly Dictionary<string,int> cursor=new Dictionary<string,int>();
    internal SpeechDirector(Func<int,bool> ready,Action<string> record=null){prepare=ready;log=record;}
    int prevCount,count,segments,serial,lastNod=-100,lastSignal,faceAt,blockedTurn=-1;
    double now,lastTick=-1,onset,begin,finish=double.PositiveInfinity,actionAt,
           lastEnd=-1000,faceStart,release=double.PositiveInfinity,stopAt,fadeAt;
    double segOnset,followAt=-1;
    int segLength;
    SpeechIntent followIntent;
    string followWords;
    float mouthTarget=1,releaseFace,faceDuration=.2f,fadeFrom,faceRamp;
    int nextFace=-1;
    double upgrade;
    string lastTone="";
    bool running,closing,live,extend,post,hasFollow,reaction;
    int requested,loopLimit;
    SpeechPlan motion;
    int anchor,stagePass;
    bool linkedEntry,spokenContinuation,earlyPalm;
    static bool SpeechReach(int k)=>k==24||k==25||k==29||k==31||k==38||k==102||k==144||k==150||k==208;
    // A cue can prepare before its word only if its predecessor has
    // actually released. Never move the vowel, emphasis or cutoff clock.
    static int PhrasePrep(int key,int distance,int fallback){
        if(distance<0||distance>480||!SpeechReach(key))return fallback;
        int advance=key==150?535:key==144?490:key==25?465:key==102?350:365;
        return Mathf.Max(fallback,advance-distance);
    }
    string stage="";
    internal string Timing="说中";
    internal string StageName=>stage+(stagePass>1?" "+stagePass:"");
    internal float SampleRate;
    internal bool Segmented;
    // Use a separate stream so conversational variation doesn't alter idle choices.
    readonly System.Random gestureSeeds=new System.Random();
    internal int LoopSeed {get;private set;}
    // When an authored exit can finish on its own it must keep the
    // original contact path, especially the cuffs and linked hands.
    internal bool Releasing=>closing&&!naturalRelease;
    internal float ReleaseAge=>Releasing?Mathf.Max(0,(float)(now-fadeAt)):0;
    float prevFrame,prevClock;
    internal void Sampled(string part,int pass,float frame,float clock,float fps){
        if(!running||clock<=0)return;
        if(closing){stage="打断收势";prevFrame=frame;prevClock=clock;return;}
        float dt=clock-prevClock;
        if(dt>.0001f&&prevClock>0){
            // A pose bridge samples two endpoints. The backwards face cursor
            // is not an animation speed and should never show up as a spike.
            float rate=ActionId==627&&(pass!=stagePass||part=="收势"&&stage=="转腕")?SampleRate:part=="回接"||stage=="回接"?SampleRate:Mathf.Abs(frame-prevFrame)/(dt*fps);
            SampleRate=Mathf.Lerp(SampleRate,rate,Mathf.Min(1,dt*12));
        }
        prevFrame=frame;prevClock=clock;
        if(stage==part&&stagePass==pass)return;
        stage=part;stagePass=pass;
        Trace($"{ActionId:D3} {Timing} {StageName} +{clock:F2}s 帧{frame:F1} {SampleRate:F2}x");
    }
    SpeechIntent delayed;
    bool pending;
    internal int Played=>count;
    internal float MotionRate=>running?motion.Speed:1f;
    internal string LastDrop {get; private set;}
    static float Smooth(double x)=>Mathf.SmoothStep(0,1,Mathf.Clamp01((float)x));
    void Trace(string s){LastEvent=s;log?.Invoke("SPEECH "+Turn+"/"+Seq+" "+s);}
    void Drop(string tag,string why){LastDrop=why;Trace((tag??"-")+" · "+why);}
    static bool Recent<T>(Dictionary<T,double> dict,T key,double now,double limit)=>dict.TryGetValue(key,out var v)&&now-v<limit;
    static bool Negative(string tone)=>tone=="angry"||tone=="sad"||tone=="sad_soft"||tone=="jealous";
    static bool Clash(SpeechCue c,string t){
        switch(c.Id){
            case 11:case 136:case 602:case 608:return t=="angry"||t=="jealous"||t=="excited";
            case 222:return Negative(t)||t=="sleepy";
            case 49:return t=="happy"||t=="excited";
            case 68:return t=="happy"||t=="calm";
        }
        return c.Tone=="unknown"&&t!="calm"&&t!=c.Group&&!(c.Group=="laugh"&&(t=="excited"||t=="happy"));
    }
    void BeginFace(int id,float blend){
        if(FaceId==id&&FaceWeight>.01f)return;
        PreviousFaceId=FaceWeight>.01f?FaceId:-1;
        faceAttack=.36f;faceRelease=.52f;keepUntil=now;
        if(scriptedBeat&&PortraitTiming.TryGet(id,out var timing)){
            faceAttack=Mathf.Clamp(timing.Attack*.001f,.10f,.48f);
            if(faceAttack<.245f)faceAttack=.245f-(.245f-faceAttack)*.45f;
            faceRelease=Mathf.Clamp(timing.Release*.001f,.31f,.72f);
            float cross=timing.Cross*.001f;
            if(PortraitTiming.TryGet(PreviousFaceId,out var previous))
                cross=.66f*cross+.34f*previous.Cross*.001f;
            blend=PreviousFaceId<0?faceAttack:Mathf.Clamp(.45f*blend+.55f*cross,.24f,.79f);
            keepUntil=now+blend+timing.Hold*.001;
        }
        FaceId=id;faceStart=now;faceDuration=blend;FaceBlend=0;
    }
    // A face-only sync mark is not a new arm segment. Keep the pending
    // gesture, recovery, serial, loop limit and hand anchor intact.
    void PortraitChange(SpeechFrame frame,int late,int early){
        var intent=SpeechIntent.Interpret(frame.Text,frame.Mood,frame.Beat,out Reading,out _);
        TurnTime=(float)(now-begin);
        AccentAt=TurnTime+.001f*((frame.Anchor>0?frame.Anchor:Mathf.Min(480,frame.Duration/3))-late);
        nextFace=-1;
        int priorHand=goalWord,source=handSource;
        PhraseClock(frame,early);
        goalWord=priorHand;handSource=source;
        Expression(intent,frame.Duration,frame.ExpressionId,frame.Text,0,StaggerPortrait(frame),true);
        ShapePortrait(FaceId,frame.Duration);
        Trace("表情接续 "+Reading+" face="+FaceId);
    }
    void Expression(SpeechIntent intent,int duration,int plannedFace,string words,int pick,int voiceFace,bool portrait=false){
        // One decision per semantic beat. Never shuffle on a TTS split.
        int prior=segments==1&&!portrait?FaceId:-1;
        bool matched=voiceFace>0&&SpeechPortrait.Safe(voiceFace-1);
        plannedFace=matched?voiceFace-1:SpeechPortrait.Select(words,Reading,intent,pick,plannedFace,prior);
        if(!SpeechPortrait.Safe(plannedFace))plannedFace=-1;
        // A short breath may keep the same expression. A new voiced face
        // still owns its own beat even if the narrator stays in a calm tone.
        if(segments>1||portrait){
            if(scriptedBeat&&plannedFace>=0&&(matched||pick>0))nextFace=-1;
            if(intent.Tone==Emotion&&(plannedFace<0||plannedFace==FaceId)&&(!portrait||intent.Intensity==Intensity))return;
            // A short opening reaction can be over before the debounce expires.
            // Do not hold its raised brows for the entire following sentence.
            bool leavingReaction=segments==2 && matched && plannedFace!=FaceId &&
                duration>=2200 && TurnTime>=.38f && TurnTime<.80f &&
                (FaceId==67||FaceId==68||FaceId==69||FaceId==70||FaceId==35||FaceId==34);
            float settle=scriptedBeat&&PortraitTiming.TryGet(FaceId,out var currentTiming)?
            Mathf.Clamp(.54f+currentTiming.Hold*.00038f,.66f,.96f):.80f;
        if(!portrait&&!leavingReaction && TurnTime-BeatStart<(matched?settle:1.1f)&&intent.Intensity!="strong"&&(plannedFace<0||intent.Tone==Emotion||TurnTime-BeatStart<.66))return;
            if(!portrait&&!leavingReaction&&intent.Tone==Emotion&&intent.Intensity==Intensity&&TurnTime-BeatStart<(matched?settle:1.85f))return;
            if(!portrait&&Reading==""&&!(scriptedBeat&&matched)){
                if((segments-faceAt<2&&Emotion!="calm"&&intent.Intensity!="strong")||intent.Tone==Emotion||intent.Tone=="calm")return;
            }else if(intent.Tone==Emotion&&intent.Intensity==Intensity&&(plannedFace<0||plannedFace==FaceId)&&now-faceStart<2.2f)return;
        }
        BeatStart=TurnTime;
        string tone=SpeechData.Tones.ContainsKey(intent.Tone??"")?intent.Tone:"calm";
        string level=intent.Intensity??"normal";
        int[] choices=SpeechData.Tones[tone];
        int slot=level=="strong"?2:level=="light"?0:1;
        int target=choices[slot];
        if(plannedFace>=0)target=plannedFace;
        bool reversal=Negative(Emotion)!=Negative(tone);
        if(matched&&FaceWeight>.1f&&FaceId!=target){
            bool IsTense(int id)=>id>=0&&id<=13||id==18||id==20||id==21||id==23||id==39||id==40||id>=51&&id<=57||id==79||id==83;
            reversal|=IsTense(FaceId)!=IsTense(target);
        }
        float durationBlend=FaceWeight<.1f?.38f:reversal?.69f:
            tone=="excited"||tone=="surprised"?.46f:tone=="sad_soft"||tone=="shy"?.68f:.56f;
        Emotion=tone;Intensity=level;faceAt=segments;nextFace=-1;
        mouthTarget=tone=="happy"||tone=="excited"?.85f:Negative(tone)?.9f:1;
        bool rise=plannedFace<0&&duration>=1600&&level=="strong"&&choices[1]!=target&&choices[1]!=FaceId;
        if(rise){nextFace=target;upgrade=now+.68;target=choices[1];}
        // Let concern ease into a small reassuring smile. For a blush
        // restore eye contact before she relaxes the cheeks.
        if(!rise&&duration>=1900){
            if(Reading.StartsWith("安慰",StringComparison.Ordinal)&&target!=63&&(!matched||target==57||target==60))nextFace=60;
            else if((target==68||target==69||target==70||target==67)&&duration>2200)nextFace=73;
            else if((target==35||target==34||target==27||target==30)&&duration>2200)nextFace=61;
            else if((target==75||target==76)&&duration>2500)nextFace=58;
            else if((target==0||target==12||target==13)&&duration>2100)nextFace=83;
            else if((target==54||target==55)&&duration>2500)nextFace=52;
            else if((target==3||target==7)&&duration>2200)nextFace=4;
            else if(tone=="shy"&&target==59)nextFace=25;
            else if(tone=="excited"&&target==28)nextFace=29;
            else if(Reading.StartsWith("道歉",StringComparison.Ordinal))nextFace=57;
            double start=portrait?now:onset;
            if(nextFace>=0)upgrade=Math.Max(start+Math.Min(2.7,duration*.00066),
                Math.Min(begin+AccentAt+.20,start+duration*.001-.65));
            // Settle on a real secondary syllable, letting the brow prepare it.
            // Keep automatic follow-ups inside this phrase, never in the next.
            if(nextFace>=0&&wordsCount>0&&duration>=2300){
                double proposed=upgrade, distance=.49;
                for(int i=0;i<wordsCount;i++){
                    var cue=wordsAt[i];
                    double at=speechAt+cue.x-.22;
                    if(cue.y<.57f||at<start+1.16||at>start+duration*.001-.74)continue;
                    double cost=Math.Abs(proposed-at)+.13*(1-cue.y);
                    if(cost<distance){distance=cost;upgrade=at;}
                }
            }
        }
        BeginFace(target,Mathf.Min(durationBlend,Mathf.Clamp(duration*.00043f,.34f,.76f)));
    }
    internal void ReviewVariant(SpeechCue cue){
        cursor[cue.Tag]=Array.IndexOf(SpeechData.Tags[cue.Tag],cue.Id);
    }
    // Semantically adjacent performances. They are only tried when the primary
    // tag is unavailable (cooldown, too long for the clause), so the gesture
    // stays appropriate while the visible repertoire grows.
    static readonly Dictionary<string,string[]> Variants=new Dictionary<string,string[]>{
        {"check_palm",new[]{"check_hand"}},{"check_hand",new[]{"check_palm"}},
        {"shy_cover",new[]{"shy","shy_soft"}},
        {"bow_thanks",new[]{"bow_deep","nod"}},
        {"hop_happy",new[]{"excited","peace_happy"}},
        {"explain",new[]{"explain_emph","point_aside","gesture"}},
        {"explain_emph",new[]{"explain","point"}},
        {"explain_long",new[]{"explain","gesture"}},
        {"shake",new[]{"refuse"}},{"refuse",new[]{"shake"}},
        {"serious",new[]{"tsundere"}},
        {"expect",new[]{"pray","ask"}},{"pray",new[]{"expect","comfort"}},
        {"laugh_soft",new[]{"laugh","shy_smile"}},
        {"ask",new[]{"expect","point_aside"}},
        {"intro",new[]{"wave_hello","nod"}},
        {"surprise_turn",new[]{"lookaround","curious"}},
        {"peace",new[]{"peace_happy","gesture"}},
        {"point_aside",new[]{"point","explain"}},
        {"awkward",new[]{"awkward2"}},
        {"shy_soft",new[]{"shy","comfort"}},
        {"thinking_cozy",new[]{"think"}},
        {"shy",new[]{"shy_soft","shy_smile"}},
        {"bow_deep",new[]{"bow_thanks"}},
        {"shy_smile",new[]{"shy","laugh_soft"}},
        {"tsundere",new[]{"serious"}},
        {"think",new[]{"thinking_cozy","listen","shift"}},
        {"excited",new[]{"hop_happy","peace_happy","laugh_big"}},
        {"lean_relax",new[]{"shift","sleepy"}},
        {"point",new[]{"point_aside","explain"}},
        {"peace_happy",new[]{"peace","excited"}},
        {"look_far",new[]{"curious"}},
        {"comfort",new[]{"listen","shift"}},
        {"touch",new[]{"listen","shift"}},
        {"gesture",new[]{"point_aside"}},
        {"curious",new[]{"curious_soft","lookaround"}},
        {"curious_soft",new[]{"curious","lookaround"}},
        {"listen",new[]{"shift"}},
        {"nod",new[]{"listen","shift"}},
        {"preen",new[]{"check_hand","nod"}},
        {"whisper",new[]{"shy_cover","nod"}},
        {"shift",new[]{"lean_relax","nod"}},
        {"nervous",new[]{"listen","nod"}},
        {"dizzy",new[]{"lean_relax","nod"}},
        {"laugh",new[]{"nod","laugh_soft","laugh_big"}},
        {"laugh_big",new[]{"nod","laugh","excited"}},
        {"lookaround",new[]{"nod","curious","surprise_turn"}},
        {"sleepy",new[]{"nod","lean_relax"}},
        {"wave_hello",new[]{"nod","intro","bow_thanks"}},
        {"wave_bye",new[]{"nod","bow_thanks","wave_hello"}}
    };
    static bool AcceptsNod(string tag)=>tag=="wave_hello"||tag=="bow_thanks"||tag=="intro"||tag=="wave_bye"||tag=="listen"||
        tag=="think"||tag=="thinking_cozy"||tag=="curious"||tag=="curious_soft"||
        tag=="explain"||tag=="explain_emph"||tag=="explain_long";
    // Keep fallback semantics narrower than the general idle tag lists.
    // In particular, explaining something does not imply pointing at it,
    // and listening does not imply agreement or offering a hug.
    static bool Related(int a,int b){
        if(a==b||b==6)return true;
        bool Explain(int k)=>k==24||k==25||k==29||k==31||k==38||k==144||k==150||k==152||k==154;
        bool Shy(int k)=>k==11||k==136||k==602;
        bool Cheer(int k)=>k==13||k==99||k==222;
        return Explain(a)&&Explain(b)||Shy(a)&&Shy(b)||Cheer(a)&&Cheer(b)||
            (a==35||a==149)&&(b==35||b==149)||
            (a==40||a==41)&&(b==40||b==41)||
            (a==40||a==41||a==12||a==82||a==148||a==208)&&b==148||
            (a==178||a==124)&&(b==178||b==124)||
            (a==5||a==62||a==616)&&(b==5||b==62||b==616);
    }
    bool Attempt(SpeechIntent intent,string tag,string words,int length,int late,bool after,bool near,bool scheduled){
        if(!SpeechData.Tags.TryGetValue(tag,out var ids)){LastDrop="invalid_tag";return false;}
        cursor.TryGetValue(tag,out int index);
        string why="no_candidate";
        bool mouthOK=false;
        for(int j=0;j<ids.Length;j++){
            int at=(index+j)%ids.Length;
            if(requested>0&&System.Array.IndexOf(ids,requested)>=0)at=(System.Array.IndexOf(ids,requested)+j)%ids.Length;
            int key=ids[at];
            if(live&&requested>0&&!Related(requested,key))continue;
            if(key==139&&requested!=139&&(near||tag!="shift"||requested>0))continue;
            if(!SpeechData.Cues.TryGetValue(key,out var cue))continue;
            if(!after&&key==13&&!(reaction&&requested==13)&&!System.Text.RegularExpressions.Regex.IsMatch(words??"", @"^\s*(?:好|呀|啊)?耶+[！!。～~，,\s]*$"))continue;
            if(cue.MouthOK)mouthOK=true;
                if(live&&requested>0&&!after&&segments>1){
                    if(now<ChannelFree(key)){why="channel_busy";continue;}
                }
            if((key==148||key==149)&&serial-lastNod<2&&(requested!=key||lastSignal==key)){why="nod_gap";continue;}
            if((requested!=key&&Recent(lastGroup,cue.Group,now,near?5:8))||Recent(lastAction,key,now,requested==key?3:near?7:10)){why="cooldown";continue;}
            if(repeats.TryGetValue(key,out var uses)){
                while(uses.Count>0&&now-uses.Peek()>=600)uses.Dequeue();
                // A planned explanatory beat is part of the sentence. Avoid
                // substituting the next clause's key because of the idle cap.
                bool ordered=live&&scriptedBeat&&requested==key&&(hasFollow||linkedEntry)&&uses.Count<6;
                int reuse=ordered?(key==148?18:SpeechReach(key)?48:120):120;
                if(uses.Count>=4&&Recent(lastAction,key,now,reuse)){why="repeat";continue;}
            }
            if(!after&&key==105&&tag=="pray"){why="no_gap";break;}
            bool wave=(key==40||key==41)&&(requested==key||live);
            // Only give a requested, final held pose some silent recovery.
            // Never borrow time from the next spoken clause or speed up the rise.
            int releaseRoom=0;
            if(live&&!after&&!hasFollow&&requested==key){
                if(key==68&&length-late>=2370)releaseRoom=1100;
                // 2.30 s of the wrist cue is release. Keep the whole turn in
                    // voice and allow at most 1.67 s of the return after speech.
                    if(key==117&&length-late>=3720)releaseRoom=1670;
            }
            // A recorded pickup has a measured time. Allow one complete motion
   // to release past the voice, never borrow a following gesture's time.
   bool pickup=reaction&&requested==key&&!after&&!hasFollow&&(key==13||key==223);
   int recovery=key==13?2220:2170;
   // Use the actual syllable clock for the face. A laugh or intake
   // does not have a lexical speaking rate. The body needs just one
   // authored swing, with enough time to come back to neutral.
   bool accent=reaction&&requested==key&&!after&&!hasFollow;
   int fit=wave?Mathf.Max(2600,length):length;
   if(pickup&&length-late>=1000){
    // Reserve at most the natural tail. The speech clock and mouth
    // track stay on the unpadded waveform.
    fit=Mathf.Max(length,Mathf.Min(length+1200,recovery+120));
   }
   // Omit the text-rate heuristic only for an explicitly measured
   // whole-body reaction. The plan still checks availability and fit.
   string timingWords=pickup&&length-late>=1000?"":words;
   if(accent&&key==68&&length-late>=1450){fit=Mathf.Max(fit,2050);timingWords="";}
   if(accent&&key==616&&length-late>=1160){fit=Mathf.Max(fit,2050);timingWords="";}
   var plan=SpeechPlan.Make(intent,cue,timingWords,fit,late,after,scheduled,releaseRoom);
            if(plan.Cue==null){
                // A mouth-cover alternate later in the tag must not hide the
                // fact that another candidate was simply too short for this
                // clause; the short-clause nod fallback still needs to run.
                if(!(plan.Drop=="no_gap"&&mouthOK))why=plan.Drop;
                continue;
            }
            if(!prepare(key)){Drop(tag,"missing_file");return false;}
            var spec=SpeechStages.For(key);
            bool selected=requested==key;
            int gestureSeed=gestureSeeds.Next(1,int.MaxValue);
            if(key==38&&extend&&loopLimit>=2&&SpeechStages.StillOffer(key,gestureSeed))gestureSeed|=32;
            bool laugh=!after&&SpeechPlan.LaughOnly(key,words,length);
            if(selected&&!after&&(key==4||key==37))anchor=0;
            if(selected&&!after&&key==627){
                int reserve=extend?(loopLimit>=3?15800:loopLimit==2?12300:8800):5800;
                int latest=Mathf.Min(1200,Mathf.Max(0,length-reserve));
                plan.Start=Mathf.Max(late,Mathf.Clamp(anchor>0?anchor-1580:60,0,latest));
                plan.Alignment=anchor>0?"讲述重音":"自然讲述";
            }else if(selected&&!after&&anchor>0&&!laugh){
                int windup=spec.PreparationMs(key,cue.Typical);
                if(live&&key==222&&anchor>=540)windup+=75;
                if(linkedEntry&&anchor<=745){
                    if(key==150)windup+=155;
                    else if(key==144||key==25)windup+=90;
                }
                // Reserve enough time after the anchor to finish the visible stroke.
                int reserve=key==136?2960:key==24||key==25?3380:key==150||key==144?3300:
                    key==152||key==154?4750:Mathf.Max(1000,cue.Min);
                // Do not let a late stressed syllable consume the complete second sweep.
                // The aligned torso accent still marks that syllable.
                if((key==152||key==154)&&extend&&loopLimit!=1&&length>=7920)reserve=7700;
                if(key==287)reserve=extend&&loopLimit!=1?Mathf.Min(length-60,7450):3510;
                if(key==289)reserve=2630;
                if(key==117&&extend&&loopLimit!=1)reserve=8630;
                if(key==222&&live&&!hasFollow&&!spokenContinuation)reserve=Mathf.Max(reserve,1730);
                if(key==68)reserve=Mathf.Max(reserve,2790);
                if(key==3)reserve=Mathf.Max(reserve,4330);
                if(key==142)reserve=Mathf.Max(reserve,4590);
                if(key==147)reserve=Mathf.Max(reserve,3380);
                if(key==59||key==62||key==82||key==102)reserve=Mathf.Max(reserve,2750);
                if(extend&&loopLimit>=2&&spec.Mode==SpeechStages.Kind.Stroke){
                    // A late spoken keyword may move the accent but cannot
                    // spend the time already allotted to a full second pass.
                    int span=spec.Pace(key,Mathf.Max(0,length-60),true,320,gestureSeed,loopLimit);
                    reserve=Mathf.Max(reserve,Mathf.Min(length-60,span));
                }
                int latest=length-reserve;
                int floor=live&&((key==139&&anchor<=390)||
                    (linkedEntry&&SpeechReach(key)&&anchor<=350))?0:60;
                plan.Start=Mathf.Max(late,Mathf.Clamp(anchor-windup,floor,Mathf.Max(floor,latest)));
                plan.Alignment="关键词";
            }
            // An unanchored chuckle is a response to the previous line. Don't
            // wait for a quarter of a long reply after the body has settled.
            if(selected&&key==616&&!after&&!laugh&&anchor<=0)
                plan.Start=Mathf.Max(late,scheduled?110:195);
            if(wave){
                plan.Start=Mathf.Max(late,after?70:40);
                if(key==41&&selected&&!after&&anchor>0){
                    // Align the first wrist turn with a late goodbye. If the
                    // sentence ends soon, give up the echo, not the release.
                    int wind=Mathf.RoundToInt(spec.Enter*1000);
                    plan.Start=Mathf.Max(late,Mathf.Clamp(anchor-wind,40,Mathf.Max(40,length-1450)));
                }
            }
            // A second aligned breath may use only the lowering part
            // after the last voiced syllable. Start the preparation early.
            if(live&&selected&&!after&&!hasFollow&&extend&&loopLimit>=2&&
               (key==3||key==136||key==287||key==38)){
                int generous=key==3?6140:key==136?5340:key==287?5670:5320;
                plan.Start=Mathf.Min(plan.Start,Mathf.Max(late,Mathf.Clamp(length-generous,60,520)));
            }
            if(selected&&extend&&!after&&anchor<=0&&(key==24||key==25)&&loopLimit!=1){
                // Leave a complete first retraction in a two-part explanation.
                float needs=spec.Enter+spec.Exit+spec.Period*1.87f+SpeechStages.JoinTime(key);
                int second=length+(live?200:0)-Mathf.CeilToInt(needs*1000)-8;
                if(second>=late&&plan.Start-second<370)plan.Start=Mathf.Min(plan.Start,second);
            }
            int room=length-plan.Start;
            // Only a recovery may outlive the audio. A pre-speech action must
            // release the mouth before speech. Explicit interruptions still fade.
            int tail=after?(post?1300:0):live?(cue.Head?460:720):0;
   if(live&&selected&&key==602&&!after&&!hasFollow&&room>=2250)
                    tail=Mathf.Max(tail,3030-room);
                if(pickup&&room>=930)tail=Mathf.Max(tail,Mathf.Min(1250,recovery-room));
   if(accent&&room>=1000){
    int envelope=key==608?3060:key==616?2650:key==59||key==49?3110:
     key==68?3250:key==99?2880:key==147?3310:key==82?3080:key==6?2720:key==178?4050:0;
    if(envelope>0)tail=Mathf.Max(tail,Mathf.Min(1850,envelope-room));
   }
            // Keep the last recovery free, but reserve the next phrase's
            // preparation when both gestures share the same voice buffer.
            if(spokenContinuation&&live&&!after&&!hasFollow&&selected&&key==144&&length>=3350&&
               !reaction&&(!extend||loopLimit==1)&&room>=3030&&!spec.Fits(room*.001f)){
                // The full sweeping loop needs a longer window. Use the
                // library's short single sweep, then release before the next voice.
                tail=0;
                room=Mathf.Max(2820,length-plan.Start-210);
            }
            if(live&&hasFollow&&selected&&!after){
                tail=0;
                plan.Start=Mathf.Max(late,Mathf.Min(plan.Start,Mathf.Max(90,length-2950)));
                // Keep the full authored comfort stroke. A small start
                // delay near its fit threshold would select the 2.2 s
                // fallback and leave a conspicuous pause before the lift.
                if(key==287&&length-late>=3510&&anchor==0&&!reaction&&loopLimit==1)
                    plan.Start=Mathf.Clamp(plan.Start,late,Mathf.Max(late,length-3550));
                if(key==82&&length>=3100&&anchor==0)
                    plan.Start=Mathf.Max(plan.Start,Mathf.Min(390,length-2750));
                room=length-plan.Start;
            }
            if(releaseRoom>0&&key==68&&room+tail<3490){
                plan.Start=Mathf.Min(plan.Start,Mathf.Max(late,length+releaseRoom-3490));
                room=length-plan.Start;
                tail=Mathf.Max(tail,Mathf.Min(releaseRoom,3490-room));
            }
            // Shorten only the sustained middle of a single 117 if it
            // continues into another spoken segment. Leave the recorded
            // 1.99 s approach and 2.12 s exit unchanged.
            bool wristLink=key==117&&spokenContinuation&&selected&&!after&&!hasFollow&&
                !reaction&&loopLimit==1&&length>=4380&&length<5310&&spec.Fits(5.31f);
            bool contact=key==117||key==175||key==178;
            if(contact){
                // Leave space for the reach and release. A delayed keyword
                // cannot cut off contact or turn the lift into a pose snap.
                int minimum=key==117?(wristLink?5310:5390):key==175?4900:4050;
                // The hand can finish lowering once the voice is quiet. Allocate
                // only missing recovery, never a faster approach or a longer hold.
                if(accent&&key==178&&length-late>=2360)tail=Mathf.Max(tail,Mathf.Min(1830,minimum+late-length));
    if(live&&!after&&!hasFollow&&length-late>=(key==117?4380:key==175?4185:3450))
                    tail=Mathf.Max(tail,Mathf.Min(1010,minimum+late-length));
                if(key==117&&releaseRoom>0)
                    tail=Mathf.Max(tail,Mathf.Min(releaseRoom,minimum+late-length));
                int latest=length+tail-minimum;
                if(latest<late){why="too_short";continue;}
                plan.Start=Mathf.Min(plan.Start,latest);
                room=length-plan.Start;
                selected=true;
            }
            if(room<420&&!after){why="late";continue;}
            if(laugh){
                plan.Duration=room;
            }else if(key==139){
                // Always sample the entire transfer, even on a short reply.
                // Let brief replies reduce displacement instead of cropping.
                int extra=live&&!after&&!hasFollow&&!spokenContinuation?Mathf.Min(420,tail):0;
                plan.Duration=Mathf.Clamp(room+extra,1540,extend?5470:4540);
                if(hasFollow||after)plan.Duration=Mathf.Min(plan.Duration,room);
                if(plan.Duration<1440){why="too_short";continue;}
                plan.Scale=Mathf.Lerp(.56f,.95f,Mathf.SmoothStep(0,1,(plan.Duration-1480)/2670f));
            }else if(key==222){
                plan.Duration=Mathf.Min(2740,room+tail);
                if(plan.Duration<2260){why="too_short";continue;}
                plan.Speed=1;
            }else if(wave&&key==41){
                int single=Mathf.RoundToInt(1000*(spec.Enter+spec.Period+spec.Exit));
                bool echo=selected&&extend&&loopLimit!=1&&!after&&room>=3540&&!hasFollow;
                // The short recorded greeting has room for one complete sweep.
                    // Its release can trail the phrase by <=290 ms while
                    // the new facial expression is already taking over.
                    if(hasFollow&&room<single-160&&!(reaction&&selected&&room>=2430)){why="too_short";continue;}
                // A short standalone "嗨" can finish in silence. Never squeeze
                // a whole wave into the syllable or slow one down to fill a line.
                plan.Duration=echo?spec.Pace(key,room,true,Mathf.Min(tail,440),gestureSeed,2)
                    :Mathf.Clamp(room+tail,2720,single);
                plan.In=360;plan.Out=460;
                plan.Scale=Mathf.Max(room<1550?.91f:.95f,plan.Scale);
            }else if(wave){
                int natural=3390;
                // A greeting is one wave unless the plan explicitly sustains it.
                if(selected&&extend&&!after&&room>=4520)natural=spec.Pace(key,room,true,tail,0,loopLimit);
                plan.Duration=Mathf.Min(natural,room+tail);
                plan.In=1110;plan.Out=1080;
                plan.Scale=Mathf.Max(.93f,plan.Scale);
                if(live&&!after&&plan.Duration<2900){
                    plan.Duration=Mathf.Min(2900,room+990);
                    plan.Scale=Mathf.Min(plan.Scale,.89f);
                }
            }else if(selected&&(key>=3&&key<=7||key>=11&&key<=13)){
                int target=key==3?(extend&&!after&&room>=(loopLimit>=2?5620:5860)?spec.Pace(key,room,true,tail,0,loopLimit):4930):
                        key==6?spec.Pace(key,room,extend&&!after,tail,gestureSeed,loopLimit):
                    key==11?(after&&length>=4100?3850:2750):key==12?2300:key==13?2220:cue.Typical;
                if(room+tail<target*.81f){why="too_short";continue;}
                plan.Duration=Mathf.Min(target,room+tail);
                plan.Speed=1;
            }else if(selected&&key==627){
                // Allow only the last lowering movement to outlive the voice.
                int releaseRoom627=hasFollow?0:extend?990:1260;
                plan.Duration=SpeechStages.DocumentSpan(room,releaseRoom627,extend,loopLimit);
                if(plan.Duration<=0){why="too_short";continue;}
                plan.Speed=1;
            }else if(selected&&spec.Mode!=SpeechStages.Kind.Whole){
                plan.Duration=spec.Pace(key,room,extend&&(!after||key==114&&post),tail,gestureSeed,selected?loopLimit:0);
                if(wristLink)plan.Duration=Mathf.Min(plan.Duration,5310);
                if(key==136&&!after&&room>=2590)plan.Duration=Mathf.Max(plan.Duration,3310);
                if(!spec.Fits(plan.Duration*.001f)&&!(key==136&&plan.Duration>=3310)){
                    // Select the meaningful window from the source clip on short lines.
                    int wanted=key==178?4110:key==142?3880:key==28?3810:key==602?3590:
                        key==605?3840:key==152||key==154?4070:key==24||key==25?3420:
                        key==59||key==49||key==102?3110:cue.Typical+180;
                    plan.Duration=Mathf.Min(room+tail,Mathf.Max(2180,wanted));
                    // In a short utterance don't fast-forward past the point of contact.
                    if(plan.Duration<Mathf.Min(wanted, key==178?3910:key==142?3290:
                        key==28||key==602?3030:key==605?3180:0)){why="too_short";continue;}
                    plan.Speed=.96f;
                }
            }
            // In a short, single hands-behind listen, reserve the next
            // palm's approach. Keep the unscaled 3.03 s window, the original
            // release fade and the absolute expression and word clocks.
            if(earlyPalm&&selected&&key==28&&hasFollow&&!after&&
               plan.Duration>=3060&&!spec.Fits(plan.Duration*.001f)){
                int endAt=plan.Start+plan.Duration;
                plan.Start=Mathf.Max(late,Mathf.Min(20,plan.Start));
                plan.Duration=Mathf.Max(3060,endAt-plan.Start-300);
            }
            if(selected&&key==37){
                // The raised arms belong to the first third of the take.
                plan.Duration=Mathf.Min(room+tail,5730);
                plan.Speed=1;
            }
            if(!wave&&key>=14&&key!=148&&key!=149){
                bool reach=!cue.MouthOK||key==175||key==178||key==222||key==99;
                int minTime=key==608?3060:key==616?2650:key==222?2360:key==223?2170:reach?2240:1950;
                plan.Duration=Mathf.Max(plan.Duration,Mathf.Min(room+tail,minTime));
                int fade=Mathf.Min(reach?810:680,Mathf.RoundToInt(plan.Duration*.39f));
                plan.In=Mathf.Max(plan.In,fade);
                plan.Out=Mathf.Max(plan.Out,fade);
            }
            if(live&&plan.Duration<950&&key!=148&&key!=149){why="too_short";continue;}
            plan.Speed=Mathf.Clamp(plan.Speed,.93f,1.025f);
            stage="";stagePass=0;prevClock=prevFrame=SampleRate=0;
            Segmented=wave||key==139||key==627||(selected&&(spec.Fits(plan.Duration*.001f)||key==136&&plan.Duration>=3310));
            if(Segmented){
                plan.Speed=1;
                if(!wave&&key>=14&&key!=627){
                    var entry=SpeechStages.For(key);
                    plan.In=Mathf.Max(plan.In,Mathf.RoundToInt(1000*Mathf.Min(1.04f,entry.Enter*.83f)));
                    plan.Out=Mathf.Max(plan.Out,Mathf.RoundToInt(1000*Mathf.Min(1.08f,entry.Exit*.76f)));
                }
            }
            // The source already eases into the extended arm. Avoid applying
            // a second long fade that crowds all motion into the middle.
            if(Segmented&&(key==59||key==62||key==65||key==105||key==114||key==124||key==147||key==175||key==178)){
                plan.In=Mathf.RoundToInt(1000*Mathf.Min(.76f,spec.Enter*.52f));
                plan.Out=Mathf.RoundToInt(1000*Mathf.Min(.84f,spec.Exit*.52f));
            }
            if(Segmented&&(key==287||key==289)){
                plan.In=key==287?550:490;
                plan.Out=key==287?730:650;
            }
            if(key==139||key==222){
                int rise=key==222?940:905,fall=key==222?1000:960;
                plan.In=Mathf.Min(rise,plan.Duration*36/100);
                plan.Out=Mathf.Min(fall,plan.Duration*38/100);
            }
            if(live&&plan.Duration>length-plan.Start&&!after&&!(wave&&key==41)&&key!=139&&key!=222){
                plan.Out=Mathf.Max(plan.Out,Mathf.Min(plan.Duration*2/5,plan.Duration-(length-plan.Start)+90));
            }
            if(key==627){
                plan.In=730;plan.Out=1170;
            }
            // Keep nod / shake stroke timing intact. Ease the neck layer in
            // and out across the preparation and recovery of a voiced reply.
            if(live&&SpeechTransitions.HeadOnly(key)&&plan.Duration>=850){
                plan.In=Mathf.Max(plan.In,Mathf.Min(key==148?305:325,plan.Duration*26/100));
                plan.Out=Mathf.Max(plan.Out,Mathf.Min(key==148?340:370,plan.Duration*30/100));
            }
            // The source clip already eases in. A second full entrance fade
            // can conceal an early stroke. Scale only the blend, never the
            // source clock, contact pose, exit or subsequent word.
            if(linkedEntry&&selected&&!after&&(!reaction||anchor>0)&&SpeechReach(key)){
                int lead=anchor>0?anchor-plan.Start:0;
                if(lead<640){
                    int rise=key==102?615:key==25||key==24?590:535;
                    if(lead>0&&lead<450)rise=key==150?455:key==144?475:key==25?510:rise;
                    plan.In=Mathf.Min(plan.In,Mathf.Max(rise,lead+80));
                }
            }
            // Short attacks still ease in. Do not retime hand contact, feet or loops.
            if(live&&selected&&!after&&anchor>0){
                if(reaction&&anchor<=430&&(key==59||key==616||key==223||key==13))
                    plan.In=Mathf.Min(plan.In,key==59?680:key==616?605:530);
                if(linkedEntry&&key==99&&lastReleased==59&&anchor-plan.Start<430)
                    plan.In=Mathf.Min(plan.In,690);
                if(key==139&&anchor<=390)
                    plan.In=Mathf.Min(plan.In,660);
            }
            // Yield the next phrase its entrance. Only shorten the free
            // recovery budget, preserving the recorded reach and contact.
            if(spokenContinuation&&selected&&!after&&!hasFollow&&!reaction&&!(key==144&&tail==0)&&
                room>=3050&&(key==139||key==144||key==29||key==31||key==38||key==150)&&
                (!extend||loopLimit==1)){
                int margin=key==139?135:165;
                int until=room-margin;
                if(!Segmented||spec.Fits(until*.001f))
                    plan.Duration=Mathf.Min(plan.Duration,until);
            }
            ShapeMotion(key,ref plan,after);
        plan.Out=Mathf.Min(plan.Out,plan.Duration*46/100);
            plan.In=Mathf.Min(plan.In,plan.Duration*43/100);
            Timing=after?(post?"说后":"说前"):(anchor>0?"关键词":"说中");
            motion=plan;actionAt=now+(motion.Start-late)*.001;
            handWordAt=live&&selected&&!after&&scriptedBeat&&!reaction&&anchor>0&&
                (key==24||key==25||key==29||key==31||key==38||key==144||key==150)
                ?actionAt+(anchor-plan.Start)*.001:-100;
            // 117 already returns the wrist to neutral. If an explanation
            // follows immediately, do not play the second idle preparation
            // while the new gesture is still below its entrance fade.
            ReleasedPalmLead=linkedEntry&&selected&&lastReleased==117&&
                actionAt-lastEnd>=.11&&actionAt-lastEnd<.51&&(key==29||key==31)&&
                handWordAt>=0 ? .26f*Smooth((.67-(handWordAt-actionAt))/.38) : 0f;
            // Two hands have already completed a release. Use only neutral
            // approach keys, then rejoin the original clock before contact.
            if(Segmented&&linkedEntry&&selected&&!after&&anchor>0&&
               actionAt-lastEnd>=.09&&actionAt-lastEnd<.48){
                float lead=key==99&&lastReleased==59?.17f:
                    key==150&&(lastReleased==24||lastReleased==25)?.14f:
                    key==144&&(lastReleased==29||lastReleased==31)?.10f:0;
                if(lead>0)ReleasedPalmLead=lead*Smooth((620-(anchor-plan.Start))/300.0);
            }
            if(key==148||key==149)lastHead=actionAt;
            else{lastHands=actionAt;if(cue.Head)lastHead=actionAt;}
            PointSide=key==102?GestureSides.PointSide(words):0;
            ActionId=key;ActionSerial++;LoopSeed=gestureSeed;ActionTime=ActionWeight=0;ActionDuration=plan.Duration*.001f;
            MotionScale=plan.Scale;PeakFraction=plan.Peak;HeadControl=cue.Head;Conflict=Clash(cue,Emotion);
            running=true;closing=false;count++;playedSerial=serial;cursor[tag]=(at+1)%ids.Length;
            if(scriptedBeat)LastDrop="";
            lastTag[tag]=now;lastGroup[cue.Group]=now;lastAction[key]=now;
            if(uses==null)repeats[key]=uses=new Queue<double>();
            uses.Enqueue(now);if(key==148||key==149){lastNod=serial;lastSignal=key;}
            Trace(tag+(near?"~":"")+" → "+key.ToString("D3")+" · "+plan.Alignment+" +"+plan.Start+" p"+plan.Peak.ToString("F2")+" / "+plan.Duration+"ms"+(near?" · 近义":""));
            return true;
        }
        LastDrop=why;
        return false;
    }
    internal bool Plan(SpeechIntent intent,string words,int length,int late,bool after=false,bool scheduled=false){
        var tag=intent.Tag;
        if(string.IsNullOrEmpty(tag))return false;
        if(!SpeechData.Tags.ContainsKey(tag)){Drop(tag,"invalid_tag");return false;}
        // Limit inferred gestures per turn. The local director already
        // schedules explicit beats against the waveform, including later
        // sentences. Permit one successful launch per beat, still subject
        // to recovery, hand/head availability, source fit and repetition.
        int cap=TurnTime>12?4:TurnTime>7||finishedPhrase?3:2;
        if(scriptedBeat?playedSerial==serial:count>=cap){Drop(tag,"budget");return false;}
        if(running&&!closing&&now>=actionAt+ActionDuration){
            lastReleased=ActionId;lastEnd=actionAt+ActionDuration;running=false;ActionId=-1;ActionWeight=0;HeadControl=Conflict=false;
        }
        if(running||now-lastEnd<(requested>0?0:segments>1&&Reading!=""?.25:.94)){Drop(tag,"overlap");return false;}
        if(!scriptedBeat&&((TurnTime>15&&now-lastEnd<12)||(TurnTime>30&&lastTone==intent.Tone))){Drop(tag,"sparse");return false;}
        if(requested==0&&Recent(lastTag,tag,now,6)){Drop(tag,"cooldown");return false;}
        if(Attempt(intent,tag,words,length,late,after,false,scheduled))return true;
        if(requested>0&&after)return false;
        string primaryDrop=LastDrop==null?null:LastDrop;
        // A pose that covers the mouth has to wait for the post-roll. Do not
        // replace it with a different gesture in the middle of a sentence.
        if(LastDrop=="no_gap")return false;
        if(Variants.TryGetValue(tag,out var alt)){
            foreach(string next in alt){
                if(next==tag||Recent(lastTag,next,now,6))continue;
                if(Attempt(intent,next,words,length,late,after,true,scheduled))return true;
            }
        }
        if(primaryDrop=="missing_file"||LastDrop=="no_candidate"||LastDrop=="no_gap"&&primaryDrop=="too_short")LastDrop=primaryDrop;
        return false;
    }
    void FallbackBeat(SpeechIntent intent,string words,int length,int ms,bool scheduled=false){
        if(live&&requested>0){
            anchor=loopLimit=0;extend=false;
            int original=requested;
            bool explain=original==24||original==25||original==29||original==31||original==144||original==150||original==627;
            bool positive=original==40||original==41||original==12||original==208||original==99||original==222;
            int[] options=explain?new[]{29,31,6}:positive?new[]{148,6}:
                original==149||original==35?new[]{149}:new[]{6};
            foreach(int light in options){
                if(original==light||length-ms<(light==6?2450:light==29||light==31?2350:890))continue;
                requested=light;
                if(Plan(new SpeechIntent(SpeechData.Cues[light].Tag,intent.Tone,"light",-1),words,length,ms,false,scheduled))return;
            }
            requested=original;
            return;
        }
        if(Plan(new SpeechIntent("nod",intent.Tone,"light",intent.Accent),words,length,ms))return;
        Plan(new SpeechIntent("listen",intent.Tone,"light",intent.Accent),words,length,ms);
    }
    void PlanSpoken(SpeechIntent intent,string words,int length,int late,bool scheduled){
        if(Plan(intent,words,length,late,false,scheduled))return;
        // When a late join leaves a shorter window, use a related light
        // motion only if it can finish. A short clause keeps the face and
        // the existing transfer instead of forcing an arm lift.
        int left=length-late;
        if(left<(count==0?1200:2450)||running||count>0&&!scriptedBeat)return;
        if(LastDrop=="too_short"||LastDrop=="cooldown"||LastDrop=="repeat"||
           LastDrop=="no_candidate"||LastDrop=="nod_gap"||LastDrop=="fast")
            FallbackBeat(intent,words,length,late,scheduled);
    }
    void Segment(SpeechFrame frame,int ms,bool body,int advanceMs=0){
        bool first=Turn!=frame.Turn;
        spokenContinuation=frame.Live&&frame.Scripted&&frame.SpeechContinues;
        linkedEntry=!first&&frame.Scripted&&frame.Live&&frame.Phase==1;
        earlyPalm=frame.Live&&frame.Scripted&&frame.Phase==1&&frame.Pick==28&&
            !frame.Hold&&!frame.Reaction&&frame.Anchor<=0&&
            (frame.ChangePick==29||frame.ChangePick==31)&&frame.ChangeMs>0&&
            frame.ChangeAnchor>=frame.ChangeMs&&frame.ChangeAnchor-frame.ChangeMs<=240;
        scriptedBeat=frame.Live&&frame.Scripted;
        requested=anchor=loopLimit=0;extend=false;post=false;live=frame.Live;reaction=live&&frame.Scripted&&frame.Reaction;hasFollow=frame.ChangePick>0&&frame.ChangeMs>0;
        postQueued=false;delayedLead=false;
        if(first){
            joinAt=headStroke=-100;
            if(running&&!closing&&now>=actionAt+ActionDuration){
                lastReleased=ActionId;lastEnd=actionAt+ActionDuration;
                running=false;ActionId=-1;ActionWeight=0;HeadControl=Conflict=false;
            }else if(running&&actionAt+ActionDuration-now>.84)CloseMotion(.18);
            if(pending)Drop(delayed.Tag,"superseded");
            LastDrop="";Turn=frame.Turn;prevCount=count;count=segments=0;
            begin=now-ms*.001;pending=false;lastTone="";
        }
        onset=now-ms*.001;Seq=frame.Seq;segments++;serial++;
        Active=true;Interrupted=false;finish=release=double.PositiveInfinity;
        TurnTime=(float)(now-begin);
        int length=(frame.Duration>0?frame.Duration:SpeechPlan.Estimate(frame.Text))+frame.Lead;
        segOnset=onset;segLength=length;followAt=-1;deferred=false;
        AccentAt=(float)(onset-begin)+.001f*(frame.Lead+(frame.Anchor>0?frame.Anchor:Mathf.Min(480,frame.Duration/3)));
        PhraseClock(frame,advanceMs);
        var words=frame.Text??"";
        string prior=Reading;
        var intent=SpeechIntent.Interpret(words,frame.Mood,frame.Beat,out Reading,out int plannedFace);
        if(Reading!=""&&frame.Gesture!=null&&SpeechData.Tags.ContainsKey(frame.Gesture)&&intent.Tag!=null){
            var literal=SpeechIntent.Infer(words,frame.Mood);
            if(literal.Tag==null||literal.Tag!=intent.Tag||literal.Tag=="nod"||literal.Tag=="gesture"){
                intent.Tag=frame.Gesture;
                Trace("DirectorML "+intent.Tag+" lead="+frame.Lead);
            }
        }
        if(frame.Scripted){
            LastDrop="";
            pending=false;
            if(frame.ExpressionId>=0&&frame.ExpressionId<84)plannedFace=frame.ExpressionId;
            if(!first&&body&&frame.Phase==1&&SpeechData.Cues.ContainsKey(frame.Pick)&&frame.Pick!=ActionId&&
                (prior!=Reading||count>0)&&now-joinAt>1.45){
                joinAt=now;
                joinSide=((Turn+segments)&1)==0?1:-1;
            }
            Expression(intent,length,plannedFace,words,frame.Scripted?frame.Pick:0,frame.VoiceFace);
            ShapePortrait(FaceId,length);
            // An arm may prepare earlier than the eyes. If the hand needed
            // a long run-up, keep the expression on the spoken clause.
            if(advanceMs>290&&faceStart==now&&FaceWeight>.65f)
                faceStart+=Math.Max(0,advanceMs*.001-.5*faceDuration);
            Trace("QPlan "+Reading+" id="+frame.Pick+" face="+FaceId+" phase="+frame.Phase+" hold="+frame.Hold+" lead="+frame.Lead);
            if(!body||frame.Pick<3||!SpeechData.Cues.TryGetValue(frame.Pick,out var choice))return;
            // A clipped refusal fits one shake, never a rushed two-hand raise.
            if(choice.Id==35&&frame.Phase==1&&length<2450&&length>=1100)
                choice=SpeechData.Cues[149];
            requested=choice.Id;loopLimit=frame.LoopLimit;extend=frame.Hold;anchor=frame.Phase==1?frame.Anchor+((reaction||requested==627)&&frame.Anchor>0?frame.Lead:0):0;
            if(frame.Phase==1&&goalWord>=0&&requested==frame.Pick&&!reaction)
                anchor=Mathf.Clamp(goalWord-phraseStart+Math.Max(0,advanceMs)+(requested==627?frame.Lead:0),1,Math.Max(1,length-1));
            if(loopLimit>0&&GestureTiming.TryGet(requested,out var timing))
                loopLimit=Math.Min(loopLimit,timing.Loops);
            if(anchor>0)Trace("关键词 "+anchor+"ms");
            intent.Tag=choice.Id==41&&frame.Beat!=null&&frame.Beat.StartsWith("问候",StringComparison.Ordinal)
                ?"wave_hello":choice.Tag;
            intent.Accent=-1;
            // A full apology must lean and return. On a short sentence the
            // expression can start immediately and the bow follows the voice.
            // A stand-alone recorded interjection has no second clause.
            // Give the onset to a mouth-safe gesture, never accelerate its
            // return to squeeze it into a 200-600 ms recording.
            if(reaction&&frame.Phase==2&&frame.Pickup>=0&&frame.Pickup<length&&
               !hasFollow&&choice.MouthOK&&!running&&RestUntil(requested,length,first)<=now+.001){
                post=true;
                int span=SilentSpan(choice);
                if(Plan(intent,words,span,ms,true)){
                    AccentAt=(float)(onset-begin)+.001f*frame.Pickup;
                    Timing="短音起势";
                    return;
                }
                post=false;
            }
            bool lateBow=choice.Id==142&&frame.Phase==1&&length-ms<4520&&frame.ChangePick==0;
            if(lateBow||frame.Phase==2||(!choice.MouthOK&&frame.Lead<choice.Typical+130&&
                !(frame.Phase==1&&SpeechPlan.LaughOnly(choice.Id,words,length)))){
                // A reserved post-speech action still owns its full landing.
                    // For longer positive lines, acknowledge the stressed syllable
                    // with a single head response before the hands become free.
                    if(!reaction&&!running&&frame.Phase==2&&length>=4200&&
                       stressAt>=now+.34&&stressAt<onset+length*.001-1.30&&
                       (intent.Tone=="happy"||intent.Tone=="excited"||intent.Tone=="shy"||choice.Id==608||choice.Id==12)){
                        headSignal=148;headStroke=stressAt-.055;
                        headScale=Intensity=="light"?1.75f:2.18f;
                    }
                    post=pending=true;delayed=intent;return;
            }
            // The end of the previous pose and the channel cooldown can differ.
            // Retain one pending gesture on the original speech clock.
            if(frame.Phase==1||frame.Phase==0&&frame.Lead>0){
                int room=frame.Phase==0?frame.Lead:length;
                double ready=RestUntil(requested,room,first);
                if(running&&ActionId==requested&&ActionWeight>.2f&&!closing){
                    // An uninterrupted gesture already expresses this clause.
                    Trace("延续现有动作 "+requested);
                    return;
                }
                if(ready>now+.0001){
                    if(frame.Phase==1&&JoinHead(requested,room,ready))return;
                    int remaining=room-(int)Math.Ceiling((ready-onset)*1000);
                    int minimum=Math.Max(choice.Min,SpeechTransitions.HeadOnly(requested)?910:1210);
                    // A late word mark gives the previous hands more room to land.
                    // Plan still enforces its source minimum; do not squeeze a loop.
                    double patience=Math.Min(1.94,room*.00048);
                    if(anchor>0&&frame.Phase==1){
                        int prep=SpeechStages.For(requested).PreparationMs(requested,choice.Typical);
                        double tillStroke=onset+.001*(anchor-prep)-now;
                        patience=Math.Max(patience,Math.Min(3.2,tillStroke+.10));
                    }
                    // The original document gesture has its own minimum duration. After a
                    // long landing, let the existing speech planner consider a
                    // shorter explanation instead of dropping the entire clause.
                    if(frame.Phase==1&&requested==627&&remaining<minimum&&remaining>=3350){
                        minimum=3350;
                        patience=Math.Max(patience,Math.Min(2.45,room*.35e-3));
                    }
                    if(remaining>=minimum&&ready-now<=patience){
                        followAt=ready;followWords=words;followIntent=intent;deferred=true;
                        delayedLead=frame.Phase==0;segLength=room;
                        Trace("接续等待 "+Math.Round((ready-now)*1000)+"ms");
                    }else Drop(intent.Tag,"short_join");
                    return;
                }
            }
            if(frame.Phase==0&&frame.Lead>0)Plan(intent,words,frame.Lead,ms,true);
            else PlanSpoken(intent,words,length,ms,false);
            return;
        }
        // A soft ending or a TTS split can look like a fresh instruction to
        // the classifier. Hold the current performance through the tail.
        if(!first&&prior!=""&&Reading!=""){
            bool care=prior.StartsWith("安慰",StringComparison.Ordinal)||prior.StartsWith("倾听",StringComparison.Ordinal);
            bool extraStress=Reading.StartsWith("强调",StringComparison.Ordinal)&&
                (care||prior.StartsWith("介绍",StringComparison.Ordinal))&&
                SpeechIntent.Infer(words,frame.Mood).Tag!="explain_emph";
            bool repeat=Reading==prior&&(care||length<1600||intent.Tag=="intro");
            if(extraStress||repeat){
                Reading=prior;
                Trace("Qwen "+prior+" · 延续语气 · "+length+"ms");
                return;
            }
        }
        if(pending){
            if(!first&&intent.Tag==null&&length>=2000&&Reading=="")intent=delayed;
            else Drop(delayed.Tag,"superseded");
            pending=false;
        }
        Expression(intent,length,plannedFace,words,frame.Scripted?frame.Pick:0,frame.VoiceFace);
            ShapePortrait(FaceId,length);
        Trace((Reading==""?"本地规则 "+Emotion:"Qwen "+Reading)+" · 表情 "+FaceId+" · "+length+"ms · 延迟 "+ms+"ms"+(frame.Duration<=0?" · estimated":""));
        if(!body){
            if(intent.Tag!=null)Drop(intent.Tag,"occupied");
        }else if(intent.Tag!=null){
            bool small=intent.Tag=="nod"||intent.Tag=="shake";
            if(!Plan(intent,words,length,ms)){
                if(LastDrop=="late"||LastDrop=="no_gap"){
                    delayed=intent;pending=true;
                }else if(LastDrop=="fast"&&(intent.Tag=="hop_happy"||intent.Tag=="excited")){
                    // An enthusiastic long sentence can be brisk enough that
                    // a jump would land late. Keep a single small head beat.
                    FallbackBeat(intent,words,length,ms);
                }else if(!small&&(LastDrop=="too_short"||LastDrop=="no_candidate")&&AcceptsNod(intent.Tag)&&length>=560){
                    // Greetings and acknowledgements still get a readable beat
                    // when the source gesture is too long for this clause.
                    FallbackBeat(intent,words,length,ms);
                }else if(body&&length>=1200&&count<3&&
                         LastDrop=="cooldown"&&count==0&&
                         intent.Tone!="sad"&&intent.Tone!="angry"&&intent.Tone!="sad_soft"&&intent.Tag!="shake"&&intent.Tag!="refuse"){
                    // A repeated tag must not leave the reply motionless; use a
                    // small head beat on the same emotion instead.
                    FallbackBeat(intent,words,length,ms);
                }
            }else if(!small&&count==1&&
                     (length>5100||(length>3800&&ActionDuration*1000f<length*.46f))&&
                     intent.Tone!="sad"&&intent.Tone!="angry"){
                // A long single clause gets a second, lighter beat near its
                // tail instead of one gesture followed by a long empty pause.
                double at=actionAt+ActionDuration+1.08;
                if(at<segOnset+length*.001-.8){
                    followAt=at;followWords=words;
                    followIntent=new SpeechIntent("nod",intent.Tone,"light",-1);
                }
            }
        }else if(body&&intent.Tag==null&&count==0&&length>=1600&&!string.IsNullOrEmpty(words)&&
                 ((intent.Tone=="calm"&&Reading!="")||intent.Tone=="sad_soft"||intent.Tone=="happy"||intent.Tone=="excited"||
                  intent.Tone=="thinking"||intent.Tone=="confused"||intent.Tone=="shy"||intent.Tone=="nervous")){
            // A plain emotional tone with no keyword still deserves one small
            // readable beat per turn; a light nod reads as "I'm here".
            FallbackBeat(intent,words,length,ms);
        }
        lastTone=intent.Tone;
    }
    void CloseMotion(double seconds){
        if(!running||closing)return;
        fadeClock=Mathf.Clamp(ActionTime/Mathf.Max(.01f,motion.Speed),0,ActionDuration);
        float releaseSpan=SpeechTransitions.Recovery(ActionId,ActionWeight,ActionDuration,fadeClock);
        float left=ActionDuration-fadeClock;
        // Finish an authored landing or an exit already in progress.
        // Multiplying the release by a second fade creates a visible brake.
        naturalRelease=ActionId==13&&fadeClock>=ActionDuration*.14f||
            !SpeechTransitions.HeadOnly(ActionId)&&left<=releaseSpan+.050f&&fadeClock>=ActionDuration*.60f;
        if(naturalRelease)releaseSpan=left;
        // Interrupt may arrive between two render ticks. Carry that
        // fraction of a frame into the brake instead of repeating the pose.
        double step=Math.Max(0,Math.Min(.0667,now-actionAt-fadeClock));
        closing=true;fadeAt=now-step;fadeFrom=ActionWeight;stopAt=fadeAt+Math.Max(seconds,releaseSpan);
    }
    internal void Interrupt(double time,int turn){
        now=time;blockedTurn=turn;headStroke=-100;
        if(pending)Drop(delayed.Tag,"interrupt");
        pending=postQueued=deferred=false;joinAt=-100;nextFace=-1;followAt=-1;
        if(!Active||Interrupted)return;
        Interrupted=true;Speaking=false;release=now;releaseFace=FaceWeight;
        CloseMotion(.19);
        finish=closing?Math.Max(now+.2,stopAt+.004):now+.2;Trace("interrupt");
    }
    int SilentSpan(SpeechCue c){
        int span=Mathf.Max(c.Max+150,c.Id==40||c.Id==41?3800:0);
        // Reserve complete approach, contact and release, including 065 and 105.
        span=SpeechTransitions.SilentRoom(c.Id,span,extend&&loopLimit!=1);
        if(reaction&&post){
            if(c.Id==117)span=Mathf.Max(span,5500);
            if(c.Id==175)span=Mathf.Max(span,5010);
            if(c.Id==178)span=4200;
        }
        return span;
    }
    void End(bool body){
        followAt=-1;deferred=false;
        if(pending){
            var c=SpeechData.Cues[SpeechData.Tags[delayed.Tag][0]];
            // No invented gap between streaming fragments. Reserve a silent
            // response only *after* the server confirms the end of the turn.
            if(post&&SpeechData.Cues.TryGetValue(requested,out var selected))c=selected;
            if((post||!c.MouthOK&&now-begin>=2)&&body){
                int span=SilentSpan(c);
                double end=RestUntil(c.Id,span,false);
                if(post&&end>now&&end-now<1.72){
                    postQueued=true;followAt=end;segLength=span;
                    }else Plan(delayed,"",span,0,true);
            }
            else Drop(delayed.Tag,"too_short");
            pending=false;
        }
        double until=postQueued?followAt:running?(closing?stopAt:actionAt+ActionDuration):now;
        release=Math.Max(now,until)+.2;releaseFace=FaceWeight;fadeSeconds=faceRelease;finish=release+Math.Max(.60,fadeSeconds+.035);
    }
    void Advance(float dt){
        if(!Active)return;
        TurnTime=(float)(now-begin);Elapsed=(float)(now-onset);
        if(nextFace>=0&&now>=upgrade&&now<release-.22&&now-faceStart>=faceDuration){BeginFace(nextFace,now-onset>.7?.58f:.44f);nextFace=-1;}
        FaceBlend=Smooth((now-faceStart)/faceDuration);
        // Preserve the blend midpoint while easing both ends of the preset.
        FaceBlend=Mathf.Lerp(FaceBlend,FaceBlend*FaceBlend*(3-2*FaceBlend),.13f);
        MouthScale=Mathf.Lerp(MouthScale,mouthTarget,1-Mathf.Exp(-dt*10));
        if(now<release){
            // Ease a fresh onset without re-starting across consecutive clauses.
            if(FaceWeight<=0)faceRamp=0;
            faceRamp=Mathf.MoveTowards(faceRamp,1,Mathf.Min(dt,Mathf.Max(0,(float)(now-faceStart)))/faceAttack);
            FaceWeight=Mathf.Lerp(faceRamp,Smooth(faceRamp),.58f);
            releaseFace=FaceWeight;
        }
        else{
            FaceWeight=releaseFace*(1-Smooth((now-release)/(Interrupted?.15:fadeSeconds)));
            // Recover the ramp position when a new phrase arrives mid-fade.
            if(FaceWeight>0&&FaceWeight<1){
                float x=FaceWeight;
                for(int i=0;i<3;i++)
                    x=Mathf.Clamp01(x-(Mathf.Lerp(x,Smooth(x),.58f)-FaceWeight)/(.42f+3.48f*x*(1-x)));
                faceRamp=x;
            }else faceRamp=FaceWeight;
        }
        if(running){
            float elapsed=(float)Math.Max(0,now-actionAt);
            if(closing){
                float u=Mathf.Clamp01((float)((now-fadeAt)/(stopAt-fadeAt)));
                float duration=(float)(stopAt-fadeAt);
                bool land=naturalRelease;
                // Slow the currently sampled phase without rewinding it. Preserve
                // velocity at the cut. The fade has zero endpoint derivatives.
                float releaseClock=fadeClock+duration*(land?u:u-u*u*u*(1-.5f*u));
                if(!land&&(ActionId==11||ActionId==3)){
                    // Catch the hand before the next wave or brush. The palm
                    // should not turn all the way over while descending.
                    float r=Mathf.Min(duration,ActionId==11?.212f:.32f);
                    float q=Mathf.Min(1,u*duration/r);
                    releaseClock=fadeClock+r*q*(1-q*q*(1-.5f*q));
                }
                ActionTime=Mathf.Min(releaseClock,ActionDuration)*motion.Speed;
                // Keep the source landing and its original release. Flatten the
                // high central slope on other cuts (1.38/s vs 1.875/s).
                float t=Mathf.Min(u,1-u);
                float x=t/.27f;
                float eased=(t<.27f?.27f*x*x*x*(1-.5f*x):t-.135f)/.73f;
                float strength=u<.5f?1-eased:eased;
                // Preserve the pre-cut slope of the action envelope. Carry the
                // incoming arm for just a fraction of a beat before letting go.
                float carry=Mathf.Min(.16f,duration*.29f);
                float h=Mathf.Clamp01(duration*u/Mathf.Max(.001f,carry));
                // A compact pulse preserves unit slope at the cut and
                // returns to the original gain within 160 ms (zero tangent).
                // The pose clock itself always runs forward.
                float source=fadeClock+carry*h*(1-h)*(1-h)*(1+2*h);
                ActionWeight=land?motion.Weight(releaseClock*1000):
                    motion.Weight(source*1000)*Mathf.Clamp01(strength);
            }else{
                ActionTime=Mathf.Min(elapsed,ActionDuration)*motion.Speed;
                ActionWeight=motion.Weight(elapsed*1000);
            }
            if(closing?now>=stopAt:elapsed>=ActionDuration){
                lastReleased=ActionId;lastEnd=closing?stopAt:actionAt+ActionDuration;
                running=closing=false;ActionId=-1;ActionWeight=0;HeadControl=Conflict=false;
            }
        }
        MicroWeight=Mathf.MoveTowards(MicroWeight,1-.7f*ActionWeight,dt*(running?6:1.75f));
        if(postQueued&&now>=followAt){
            postQueued=false;followAt=-1;
            if(!Interrupted&&Plan(delayed,"",segLength,0,true)){
                release=actionAt+ActionDuration+.2;fadeSeconds=faceRelease;finish=release+Math.Max(.60,fadeSeconds+.035);
            }
        }
        if(followAt>=0&&now>=followAt&&!postQueued){
            double at=followAt;followAt=-1;
            int late=Mathf.RoundToInt((float)((at-segOnset)*1000));
            if(deferred)late=Mathf.Max(late,Mathf.RoundToInt((float)((now-segOnset)*1000)));
            if(late<segLength-500){
                if(deferred&&scriptedBeat&&!delayedLead)PlanSpoken(followIntent,followWords,segLength,late,true);
                else Plan(followIntent,followWords,segLength,late,delayedLead,true);
                if(deferred&&!running)Trace("接续跳过 "+LastDrop);
            }
            deferred=false;
        }
        HeadWeight=Mathf.MoveTowards(HeadWeight,HeadControl?0:1,dt*(HeadControl?9:2.5f));
        if(now>=finish){
            Active=Speaking=running=closing=HeadControl=Conflict=false;
            FaceWeight=ActionWeight=0;ActionId=-1;MicroWeight=HeadWeight=MouthScale=1;
        }
    }
    // The first two cues keep their wire format. Later beats share one
    // audio clock, even if a protected contact delays the arm handoff.
    struct Clause {
        internal int At;
        internal SpeechFrame Cue;
    }
    readonly List<Clause> clauses=new List<Clause>();
    int clauseCursor;
    static bool Integer(JObject row,string key,out int n,int missing=-1){
        n=missing;
        JToken field=row[key];
        if(field==null)return true;
        return field.Type==JTokenType.Integer&&int.TryParse(field.ToString(),out n);
    }
    static bool VoiceFriendly(int id)=>SpeechData.Cues.TryGetValue(id,out var c)&&c.Available&&c.MouthOK;
    static int SpokenFloor(int key){
        switch(key){
            case 627:return 5800;
            case 117:return 5390;
            case 175:return 4900;
            case 178:return 4050;
            case 142:return 4520;
            case 287:case 289:case 136:return 3400;
            case 68:case 40:case 41:return 3550;
            default:return 2500;
        }
    }
    void AddClause(SpeechFrame source,SpeechFrame cue,int at,int until,int anchorMs,int next=0,string suffix=null){
        cue.OffsetMs=at;cue.Duration=until-at;
        cue.Anchor=source.PhraseAnchor(anchorMs,at,until);
        cue.ChangePick=next;cue.ChangeMs=next>0?cue.Duration:0;
        if(suffix!=null)cue.Text=cue.Text.Substring(0,cue.Text.Length-suffix.Length);
        clauses.Add(new Clause{At=at,Cue=cue});
    }
    // If the original pitch or expression cue shares a reply with a
    // later gesture, keep it independent of the body handoff. These marks
    // drive the existing face mixer only, never the phoneme or pose clock.
    struct PortraitMark {
        internal int At,Face;
        internal string Beat;
    }
    readonly List<PortraitMark> portraits=new List<PortraitMark>();
    int portraitCursor;
    void ReservePortraits(SpeechFrame f,bool bodyPivot){
        portraits.Clear();portraitCursor=0;
        if(!bodyPivot||f.PortraitCues==null)return;
        int previous=0;
        foreach(var entry in f.PortraitCues){
            var data=entry as JObject;
            if(data==null||!Integer(data,"ms",out int at)||at<1050||at-previous<1150&&previous!=0||
               at>f.Duration-1100||!Integer(data,"face",out int face)||
               !Integer(data,"voiceFace",out int voice,0)||data["beat"]?.Type!=JTokenType.String)continue;
            var beat=(string)data["beat"];
            if(string.IsNullOrWhiteSpace(beat)||voice<0)continue;
            if(voice>0)face=voice-1;
            if(!SpeechPortrait.Safe(face))continue;
            // Leave room for the next body's own face and anticipation.
            if(Math.Abs((long)at-f.ChangeMs)<1150)continue;
            bool conflict=false;
            foreach(var cue in clauses)
                if(Math.Abs((long)at-cue.At)<1150){conflict=true;break;}
            if(conflict)continue;
            portraits.Add(new PortraitMark{At=at,Face=face,Beat=beat});previous=at;
        }
    }
    void UpdatePortraits(int ms){
        while(portraitCursor<portraits.Count){
            var mark=portraits[portraitCursor];
            // An automatic highlight should not squeeze in a second smile.
            if(nextFace>=0&&upgrade>=speechAt+mark.At*.001-1.10)nextFace=-1;
            bool soft=mark.Beat.StartsWith("安慰",StringComparison.Ordinal)||
                mark.Beat.StartsWith("担心",StringComparison.Ordinal)||
                mark.Beat.StartsWith("害羞",StringComparison.Ordinal);
            int window=soft?315:260;
            if(PortraitTiming.TryGet(mark.Face,out var p))
                window=Mathf.Clamp(Mathf.RoundToInt(window*.6f+p.Cross*.26f+p.Attack*.14f),155,355);
            if(ms<mark.At-window)return;
            portraitCursor++;
            if(ms>mark.At+360||FaceId==mark.Face)continue;
            if(now-faceStart<faceDuration+.16){
                if(ms<mark.At){portraitCursor--;return;}
                continue;
            }
            BeginFace(mark.Face,soft?.62f:.50f);
            if(PortraitTiming.TryGet(mark.Face,out var curve)){
                PortraitAt=(float)(speechAt-begin)+(mark.At+curve.Peak)*.001f;
                PortraitCurve(curve);
                faceWord=mark.At+curve.Peak;faceSource=3;
            }
            Trace("独立表情 "+mark.Beat+" face="+mark.Face);
        }
    }
    void ReserveClauses(SpeechFrame f,bool third){
        clauses.Clear();clauseCursor=0;
        if(!third)return;
        var current=f;
        current.Lead=0;current.ExtraGestures=null;
        current.Beat=f.FinalBeat;current.Pick=f.FinalPick;current.ExpressionId=f.FinalFace;current.VoiceFace=f.FinalVoiceFace;
        current.Text=f.FinalText;current.LoopLimit=f.FinalLimit;current.Hold=false;
        int at=f.FinalMs,marker=f.FinalAnchor;
        if(f.ExtraGestures!=null){
            foreach(var item in f.ExtraGestures){
                // Keep the valid prefix. An unsafe boundary leaves the whole
                // remaining phrase to the last accepted motion and face.
                var data=item as JObject;
                if(data==null||!Integer(data,"ms",out int pos)||pos>f.Duration-2500||
                   pos<0||pos-at<Math.Max(3200,SpokenFloor(current.Pick))||
                   !Integer(data,"pick",out int k)||k==current.Pick||!VoiceFriendly(k)||!VoiceFriendly(current.Pick)||
                   f.Duration-pos<SpokenFloor(k))break;
                string beat=data["beat"]?.Type==JTokenType.String?(string)data["beat"]:null;
                string suffix=data["text"]?.Type==JTokenType.String?(string)data["text"]:null;
                if(string.IsNullOrWhiteSpace(beat)||string.IsNullOrWhiteSpace(suffix)||
                   current.Text.Length<=suffix.Length||!current.Text.EndsWith(suffix,StringComparison.Ordinal)||
                   !Integer(data,"face",out int face)||!Integer(data,"voiceFace",out int voice,0)||
                   !Integer(data,"limit",out int limit,1)||!Integer(data,"anchorMs",out int mark,0))break;
                if(face!=-1&&!SpeechPortrait.Safe(face)||voice!=0&&!SpeechPortrait.Safe(voice-1))break;
                AddClause(f,current,at,pos,marker,k,suffix);
                at=pos;marker=mark;
                current.Pick=k;current.Beat=beat;current.Text=suffix;
                current.ExpressionId=face;current.VoiceFace=voice;
                current.LoopLimit=Mathf.Clamp(limit,0,4);
                current.Hold=data["hold"]?.Type==JTokenType.Boolean&&(bool)data["hold"];
            }
        }
        AddClause(f,current,at,f.Duration,marker);
    }
    // Start only the explicit facial blend while the preceding hands
    // are still releasing. Preserve the jaw, the gesture clock and gain.
    void PreparePortrait(int voice,int remaining,int proposed,int pick,string words,string mood,string beat){
        int window=PortraitTiming.TryGet(voice>0?voice-1:proposed,out var t)?
            Mathf.Clamp(Mathf.RoundToInt(112+t.Cross*.36f+t.Attack*.20f),165,325):280;
        if(voice==0&&remaining>0&&remaining<=window&&pick>0&&SpeechPortrait.Safe(proposed)&&
           FaceId!=proposed&&!String.IsNullOrEmpty(words)&&!String.IsNullOrEmpty(beat)&&now-faceStart>=faceDuration+.25){
            var intent=SpeechIntent.Interpret(words,mood,beat,out string reading,out _);
            if(SpeechPortrait.Select(words,reading,intent,pick,proposed,-1)==proposed)
                voice=proposed+1;
        }
        if(remaining<=0||remaining>window||FaceWeight<.65f||voice<=0||
           FaceId==voice-1||!SpeechPortrait.Safe(voice-1)||now-faceStart<faceDuration+.25)return;
        // Aim the middle of the crossfade at the syllable. A delayed
        // audio update must still leave time for the eyes to soften.
        nextFace=-1;BeginFace(voice-1,Mathf.Clamp(remaining*.002f+.025f,.43f,.58f));
    }
    void ContinueClauses(SpeechFrame f,int ms,bool body){
        if(clauseCursor>=clauses.Count)return;
        // A delayed status update never replays a gesture that has ended.
        while(clauseCursor+1<clauses.Count&&ms>=clauses[clauseCursor+1].At)clauseCursor++;
        var clause=clauses[clauseCursor];
        var next=clause.Cue;
        int early=clause.At-ms;
        // With a late word in a follow-up, don't preview the face while
        // the previous thought may still be interrupted.
        if(next.Anchor<800||early<=175)
            PreparePortrait(next.VoiceFace,early,next.ExpressionId,next.Pick,next.Text,next.Mood,next.Beat);
        int prep=body&&!running&&!deferred&&f.Live?PhrasePrep(next.Pick,next.Anchor,next.ChangePick>0?180:455):0;
        if(early>prep||ms>=f.Duration-500)return;
        clauseCursor++;finishedPhrase=clauseCursor==clauses.Count;
        if(next.Duration+early<500)return;
        if(early>0){
            next.Duration+=early;
            if(next.Anchor>0)next.Anchor+=early;
        }
        Segment(next,Mathf.Max(0,-early),body,early);
        if(!finishedPhrase&&upgrade>=speechAt+clauses[clauseCursor].At*.001-1.28)nextFace=-1;
    }
    internal void Tick(double time,SpeechFrame f,bool busy=false,bool body=true){
        now=time;float dt=lastTick<0?.016f:Mathf.Clamp((float)(now-lastTick),0,.10f);lastTick=now;
        Preparing=busy&&!Active&&!f.Interrupted;
        if(f.Interrupted||f.Turn==blockedTurn||f.Turn==0||now-f.Stamp>1.4){
            if(Active&&!Interrupted&&double.IsInfinity(finish))Interrupt(time,Turn);
        }else{
            int ms=f.Elapsed+Mathf.RoundToInt((float)((now-f.Stamp)*1000));
            // A second intention can share one audio buffer. Its clock starts
            // at an aligned phrase boundary, with no extra TTS call or pause.
            // Preserve the portrait sync when a short turn has room for
            // a change of expression but no safe second body gesture.
            int minFirst=SpeechTransitions.HeadOnly(f.Pick)&&VoiceFriendly(f.ChangePick)?1500:2450;
            int minTail=SpeechTransitions.HeadOnly(f.ChangePick)&&VoiceFriendly(f.Pick)?1250:1750;
            bool roomForBody=f.ChangeMs>=minFirst&&f.Duration-f.ChangeMs>=minTail;
            bool onlyFace=(f.ChangePick==0||(!roomForBody&&SpeechData.Cues.ContainsKey(f.ChangePick)))&&
                (SpeechPortrait.Safe(f.ChangeFace)||(f.ChangeVoiceFace>0&&SpeechPortrait.Safe(f.ChangeVoiceFace-1)));
            bool briefQuestion=onlyFace&&f.ChangeVoiceFace>0&&f.ChangePick==0&&f.ChangeMs<1050&&
                f.Duration-f.ChangeMs>=1400&&f.VoiceFace==75;
            int faceMinimum=briefQuestion?850:(f.ChangeVoiceFace>0?1050:1350);
            bool pivot=f.Scripted&&(onlyFace||SpeechData.Cues.ContainsKey(f.ChangePick))&&f.Phase==1&&f.ChangeMs>=(onlyFace?faceMinimum:minFirst)&&f.Duration-f.ChangeMs>=(onlyFace?(f.ChangeVoiceFace>0?1050:1100):minTail)&&
                !string.IsNullOrEmpty(f.ChangeBeat)&&!string.IsNullOrEmpty(f.ChangeText);
            bool third=pivot&&!onlyFace&&f.FinalMs>=f.ChangeMs+3200&&f.Duration-f.FinalMs>=2500&&
                SpeechData.Cues.ContainsKey(f.FinalPick)&&f.FinalPick!=f.Pick&&f.FinalPick!=f.ChangePick&&
                !string.IsNullOrEmpty(f.FinalBeat)&&!string.IsNullOrEmpty(f.FinalText)&&
                f.ChangeText.EndsWith(f.FinalText,StringComparison.Ordinal);
            if(f.Seq>0&&(f.Speaking||f.Lead>0&&ms<0)&&!f.Done&&ms+f.Lead>=0&&(f.Turn!=Turn||f.Seq!=Seq)){
                shifted=finishedPhrase=false;
                ReserveClauses(f,third);
                ReservePortraits(f,pivot&&!onlyFace);
                speechAt=now-ms*.001;
                ReadClock(f);LoadProsody(f);
                stressAt=f.Stress>=360&&f.Stress<f.Duration-480?now+(f.Stress-ms)*.001:-100;
            stressNextAt=f.StressNext>=f.Stress+1600&&f.StressNext<f.Duration-480?now+(f.StressNext-ms)*.001:-100;
            var first=f;
                if(pivot){
                    if(!onlyFace)first.Duration=f.ChangeMs;
                    if(first.Anchor>=f.ChangeMs&&!(f.Reaction&&onlyFace))first.Anchor=0;
                    if(!(f.Reaction&&onlyFace&&first.Anchor>=f.ChangeMs)&&first.Text!=null&&first.Text.EndsWith(f.ChangeText,StringComparison.Ordinal))
                        first.Text=first.Text.Substring(0,first.Text.Length-f.ChangeText.Length);
                }
                if(!pivot||onlyFace)first.ChangePick=0;
                Segment(first,ms+first.Lead,body);Preparing=false;
                // Don't start an automatic expression accent just before a known change.
                // Leave room for the expression to settle after its blend. A
                // half-finished smile just before the second clause looks like a blink.
                if(pivot&&(nextFace==f.ChangeFace||upgrade>=onset+f.ChangeMs*.001-1.28))nextFace=-1;
            }
            // Lead with a small preparation only once the preceding arm is free.
        // The word marks and the end of the audio remain absolute.
            int prep=onlyFace&&(affectCount>0||f.ChangeVoiceFace>0)?(briefQuestion?110:f.ChangeVoiceFace>0?225:155):body&&!running&&!deferred&&!onlyFace&&f.Live?
            PhrasePrep(f.ChangePick,f.ChangeAnchor>0?f.ChangeAnchor-f.ChangeMs:0,third?60:f.ChangePick==28?380:
             f.ChangePick==144||f.ChangePick==29||f.ChangePick==31?245:170):0;
        if(pivot&&!onlyFace&&!shifted&&Active&&!Interrupted&&!f.Done&&f.Turn==Turn&&f.Seq==Seq)
                PreparePortrait(f.ChangeVoiceFace,f.ChangeMs-ms,third?-1:f.ChangeFace,
                    f.ChangePick,f.ChangeText,f.Mood,f.ChangeBeat);
            if(portraitCursor<portraits.Count&&Active&&!Interrupted&&!f.Done&&f.Turn==Turn&&f.Seq==Seq)
                UpdatePortraits(ms);
            if(pivot&&!shifted&&Active&&!Interrupted&&!f.Done&&f.Turn==Turn&&f.Seq==Seq&&ms>=f.ChangeMs-prep&&ms<f.Duration-500){
                shifted=true;
                var next=f;
                next.Beat=f.ChangeBeat;next.Pick=f.ChangePick;next.ExpressionId=f.ChangeFace;next.VoiceFace=f.ChangeVoiceFace;
                next.OffsetMs=f.ChangeMs;next.Lead=0;next.Duration=f.Duration-f.ChangeMs;next.Text=f.ChangeText;
                next.Anchor=f.PhraseAnchor(f.ChangeAnchor,f.ChangeMs,third?f.FinalMs:f.Duration);next.Hold=f.ChangeHold;next.LoopLimit=f.ChangeLimit;
                // A consumed change is not a pending follow-up. In particular
                // the final hand or wrist release may finish after the voice.
                next.ChangeMs=third?f.FinalMs-f.ChangeMs:0;
                next.ChangePick=third?f.FinalPick:0;
                if(third){
                    next.Duration=next.ChangeMs;
                    next.Text=f.ChangeText.Substring(0,f.ChangeText.Length-f.FinalText.Length);
                    if(next.Anchor>=next.Duration)next.Anchor=0;
                }
                int early=Mathf.Max(0,f.ChangeMs-ms);
                next.Duration+=early;
                if(next.Anchor>0)next.Anchor+=early;
                if(onlyFace)PortraitChange(next,Mathf.Max(0,ms-f.ChangeMs),early);
                else if(!third||ms<f.FinalMs){
                    Segment(next,Mathf.Max(0,ms-f.ChangeMs),body,early);
                    if(third&&upgrade>=speechAt+f.FinalMs*.001-1.28)nextFace=-1;
                }
            }
            if(third&&shifted&&!finishedPhrase&&Active&&!Interrupted&&!f.Done&&f.Turn==Turn&&f.Seq==Seq)
                ContinueClauses(f,ms,body);
            if(Active&&!Interrupted){
                if(f.Turn==Turn&&f.Seq==Seq)speechAt=now-ms*.001;
            Speaking=f.Turn==Turn&&!f.Done&&ms>=0&&(f.Speaking||ms<f.Duration+330);
                if(f.Turn==Turn&&f.Done&&double.IsInfinity(finish))End(body);
                if(!body){headStroke=stressAt=stressNextAt=-100;followAt=-1;joinAt=-100;deferred=postQueued=false;if(running)CloseMotion(.18);}
            }
        }
        Advance(dt);
    }
}

