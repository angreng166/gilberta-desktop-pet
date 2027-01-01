using System;
using UnityEngine;
using Newtonsoft.Json.Linq;

// The text clock is validated once per audio buffer. All child clauses
// address the same timeline. Pauses, punctuation and early hand preparation
// must not move a syllable from one clause into another.
internal sealed partial class SpeechDirector {
    readonly int[] syllableTime=new int[160];
    readonly int[] syllableChar=new int[160];
    string sentence="";
    int timedCount,clockEnd;
    int phraseStart,phraseEnd;
    int goalWord=-1,faceWord=-1;
    int handSource,faceSource;
    float faceAttack=.36f,faceRelease=.52f,fadeSeconds=.52f;
    double keepUntil;
    internal float PortraitAt {get; private set;}
    internal float PortraitLift {get; private set;}=.16f;
    internal float PortraitFall {get; private set;}=.32f;
    internal float PortraitSpan {get; private set;}=.78f;

    void ReadClock(SpeechFrame f){
        timedCount=0;
        sentence=f.Text??"";
        clockEnd=f.Duration;
        var marks=f.WordClock;
        if(!f.Scripted||marks==null||marks.Count<1||marks.Count>160||sentence.Length>768)return;
        int n=0,prior=-1;
        for(int j=0;j<sentence.Length;j++){
            char ch=sentence[j];
            if(ch<'一'||ch>'鿿'){
                if(Char.IsLetterOrDigit(ch))return;
                continue;
            }
            if(n>=marks.Count||marks[n].Type!=JTokenType.Integer||
               !int.TryParse(marks[n].ToString(),out int ms)||ms<=prior||ms>=f.Duration)return;
            syllableTime[n]=ms;syllableChar[n++]=j;prior=ms;
        }
        if(n==marks.Count)timedCount=n;
    }

    // Only refine an already authorised gesture/portrait. The cue never
    // selects an action or overrides the intent, quote or safety filters.
    int Word(string phrases,int near,bool center){
        if(timedCount==0||string.IsNullOrEmpty(phrases))return -1;
        int best=-1,bestScore=int.MinValue;
        foreach(string term in phrases.Split('|')){
            if(term.Length==0)continue;
            for(int i=0;i<timedCount;i++){
                int ms=syllableTime[i],j=syllableChar[i];
                if(ms<phraseStart-35||ms>=phraseEnd||i+term.Length>timedCount||
                   j+term.Length>sentence.Length||sentence[j]!=term[0])continue;
                if(string.CompareOrdinal(sentence,j,term,0,term.Length)!=0)continue;
                int last=i+term.Length-1;
                if(syllableTime[last]>=phraseEnd||syllableChar[last]!=j+term.Length-1)continue;
                // Do not use the positive fragment of a negated predicate.
                if(j>0&&(sentence[j-1]=='不'||sentence[j-1]=='没'||sentence[j-1]=='别')&&
                   term[0]!='不'&&term[0]!='没'&&term[0]!='别')continue;
                int score=term.Length*900-Math.Min(1800,Math.Abs(ms-near));
                if(score<=bestScore)continue;
                int next=i+1<timedCount?syllableTime[i+1]:clockEnd;
                bestScore=score;
                best=ms+(center?Mathf.Clamp((next-ms)/2,0,110):0);
            }
        }
        return best;
    }

    void PhraseClock(SpeechFrame frame,int advance){
        phraseStart=frame.OffsetMs;
        phraseEnd=Math.Min(clockEnd,phraseStart+frame.Duration-Math.Max(0,advance));
        if(frame.ChangeMs>0)phraseEnd=Math.Min(phraseEnd,phraseStart+frame.ChangeMs);
        faceSource=handSource=0;goalWord=faceWord=-1;
        PortraitAt=AccentAt;
        if(!frame.Scripted||phraseEnd<=phraseStart)return;
        int raw=frame.Anchor>0?Math.Max(0,frame.Anchor-Math.Max(0,advance)):-1;
        int existing=raw<0?phraseStart:phraseStart+raw;
        if(!frame.Reaction&&frame.Phase==1&&GestureTiming.TryGet(frame.Pick,out var p)){
            int match=Word(p.Cue,existing,true);
            // Established anchors and late contact/landing budgets take
            // precedence. New marks only claim a free, early preparation.
            if(raw>=0){
                goalWord=existing;
                handSource=1;
                if(match>=0&&Math.Abs(match-existing)<=280){
                    goalWord+=Mathf.Clamp(match-existing,-65,75);
                    handSource=2;
                }
            }else if(match>=0&&match-phraseStart<=Math.Min(2250,(phraseEnd-phraseStart)*55/100)
                     &&phraseEnd-match>=900&&SpeechReach(frame.Pick)){
                goalWord=match;handSource=3;
            }
            if(goalWord>=0)goalWord=Mathf.Clamp(goalWord+p.Peak,phraseStart,Math.Max(phraseStart,phraseEnd-1));
        }
    }


    // Two previously approved portraits can belong to different parts of
    // a face-only pivot. Keep both only if separated by an audible clause
    // boundary and if the first can settle before the second is prepared.
    int StaggerPortrait(SpeechFrame f){
        int early=f.ExpressionId,late=f.VoiceFace-1;
        if(timedCount==0||early==late||portraits.Count!=0||reaction||
            !SpeechPortrait.Safe(early)||!SpeechPortrait.Safe(late)||
            !PortraitTiming.TryGet(early,out var a)||!PortraitTiming.TryGet(late,out var b))
            return f.VoiceFace;
        int first=Word(a.Cue,phraseStart,false),second=Word(b.Cue,phraseEnd,false);
        if(first<phraseStart||first>phraseStart+1050||second-first<Math.Max(1250,a.Hold+a.Cross+340)||
            phraseEnd-second<Math.Max(930,b.Hold+240))return f.VoiceFace;
        int i=Array.IndexOf(syllableTime,first,0,timedCount);
        int j=Array.IndexOf(syllableTime,second,0,timedCount);
        if(i<0||j<=i)return f.VoiceFace;
        for(int k=syllableChar[i]+1;k<syllableChar[j];k++){
            if("。！？；，!?;,".IndexOf(sentence[k])<0)continue;
            portraits.Add(new PortraitMark{At=second,Face=late,Beat=f.Beat??""});
            return early+1;
        }
        return f.VoiceFace;
    }

    void PortraitCurve(PortraitTiming.Profile p){
        PortraitLift=Mathf.Clamp(p.Attack*.00063f,.095f,.27f);
        PortraitFall=Mathf.Clamp(p.Release*.00076f,.19f,.50f);
        PortraitSpan=PortraitLift+PortraitFall+Mathf.Clamp(p.Hold*.00041f,.13f,.40f);
        }

    void ShapePortrait(int id,int duration){
        PortraitAt=AccentAt;
        PortraitLift=.16f;PortraitFall=.32f;PortraitSpan=.78f;
        if(!scriptedBeat||!PortraitTiming.TryGet(id,out var p))return;
        float at=AccentAt;
        int match=Word(p.Cue,Mathf.RoundToInt((float)((begin+AccentAt-speechAt)*1000)),false);
        faceSource=1;
        if(match>=0&&!reaction){
            at=(float)(speechAt-begin)+match*.001f;
            faceSource=2;
        }
        float end=(float)(speechAt-begin)+phraseEnd*.001f;
        if(!reaction)at+=p.Peak*.001f;
        PortraitAt=Mathf.Clamp(at,TurnTime,Mathf.Max(TurnTime,end-.085f));
        faceWord=Mathf.RoundToInt((float)((begin+PortraitAt-speechAt)*1000));
        PortraitCurve(p);
        if(nextFace>=0){
            double settle=Math.Max(begin+PortraitAt+.145,keepUntil);
            double latest=speechAt+phraseEnd*.001-.38;
            if(settle>latest)nextFace=-1;
            else {
                // Short-lived peaks should relax once the word has landed.
                if(p.Hold<=410)upgrade=Math.Min(upgrade,Math.Max(settle,faceStart+faceDuration+.33));
                upgrade=Math.Max(upgrade,settle);
                if(upgrade>latest)nextFace=-1;
            }
        }
    }

    static int EaseWindow(int authored,int wanted,int budget){
        // Blend around the original contact masks and short-phrase caps.
        int delta=Mathf.Clamp(Mathf.RoundToInt((wanted-authored)*.38f),-95,90);
        return Mathf.Clamp(authored+delta,1,Mathf.Max(1,budget));
    }

    void ShapeMotion(int key,ref SpeechPlan plan,bool after){
        if(!scriptedBeat||!GestureTiming.TryGet(key,out var p))return;
        int incoming=linkedEntry?Mathf.RoundToInt(p.Enter*.86f+p.Cross*.14f):p.Enter;
        int rise=EaseWindow(plan.In,incoming,plan.Duration*43/100);
        if(anchor>0&&!after&&anchor-plan.Start<plan.In)rise=Math.Min(plan.In,rise);
        if(key==139||key==222||key==117||key==287||key==289||key==136)
            rise=Math.Max(plan.In,rise);
        int fall=EaseWindow(plan.Out,p.Exit,plan.Duration*46/100);
        // Only spend uncommitted time. Never remove a minimum tail to
        // force the preferred hold into an unusually short segment.
        int free=plan.Duration-p.Hold;
        if(free>=plan.Out)fall=Math.Min(fall,free);
        else if(free>0)fall=Math.Min(plan.Out,fall);
        if(plan.Duration>segLength-plan.Start||key==139||key==222||key==117||
            key==287||key==289||key==136||key==627)fall=Math.Max(plan.Out,fall);
        plan.In=rise;plan.Out=fall;
    }

    internal string TimingStats=>FormattableString.Invariant(
        $"{motion.In}\t{motion.Out}\t{goalWord}\t{faceDuration:F3}\t{faceWord}\t{Math.Max(0,keepUntil-now):F3}\t{faceRelease:F3}\t{PortraitAt:F3}\t{handSource}/{faceSource}\t{motion.Duration}");
}
