using System;
using System.IO;
using System.Collections;
using UnityEngine;

public sealed partial class Gilberta {
    static void AssertSpeech(bool condition,string name){
        if(!condition)throw new InvalidDataException("Speech test failed: "+name);
        Debug.Log("DQA PASS "+name);
    }
    static SpeechFrame AudioTest(int t,int seq,double time,int elapsed,string text,int duration=3000){
        return new SpeechFrame{Turn=t,Seq=seq,Text=text,Mood="默认",Stamp=time,Elapsed=elapsed,Duration=duration,
            Speaking=elapsed>=0&&elapsed<duration,Done=elapsed>=duration};
    }
    static void CheckPortraits(){
        var heard=new SpeechDirector(i=>true);
        var spoke=AudioTest(8,1,0,0,"我真的生气了，先让我冷静一会儿。",3900);
        spoke.Scripted=true;spoke.Phase=1;spoke.Beat="生气强";spoke.VoiceFace=6;
        spoke.ChangeVoiceFace=20;spoke.ChangeMs=1850;spoke.ChangeText="先让我冷静一会儿。";
        spoke.ChangeBeat="严肃轻";spoke.ChangeFace=19;
        heard.Tick(0,spoke);
        AssertSpeech(heard.FaceId==5,"voice and angry face share the same cue");
        for(int k=1;k<=108;k++){spoke.Stamp=k/60.0;spoke.Elapsed=Mathf.RoundToInt(k*1000f/60);heard.Tick(spoke.Stamp,spoke);}
        AssertSpeech(heard.FaceId==19&&heard.FaceBlend>0&&heard.FaceBlend<.6f,"calm release starts before the phrase and keeps blending");
        var prosody=new SpeechDirector(i=>true);
        var testFrame=AudioTest(7,1,0,0,"真的太开心啦。",2800);
        testFrame.FaceCues=Newtonsoft.Json.Linq.JArray.Parse("[[500,75,95],[550,99,0],[1250],[1740,76,10]]");
        testFrame.EmotionTrack=Newtonsoft.Json.Linq.JArray.Parse("[[0,1240,1,80],[20,1600,3,99],[1240,2800,2,80],[1]]");
        prosody.Tick(0,testFrame);
        testFrame.Stamp=.5;testFrame.Elapsed=500;prosody.Tick(.5,testFrame);
        AssertSpeech(Mathf.Abs(prosody.PhrasePulse(0,true)-.95f)<.001f,"smile cue follows real voice time");
        testFrame.Stamp=1.24;testFrame.Elapsed=1240;prosody.Tick(1.24,testFrame);
        AssertSpeech(prosody.Affect(1)>.28f&&prosody.Affect(2)>.32f&&Mathf.Abs(prosody.Affect(1)+prosody.Affect(2)-.80f)<.001f&&prosody.Affect(3)==0,"clauses share one smooth envelope");
        AssertSpeech(prosody.PhrasePulse(0,true)==0,"relax between adjacent words");
        testFrame.Stamp=1.74;testFrame.Elapsed=1740;prosody.Tick(1.74,testFrame);
        AssertSpeech(Mathf.Abs(prosody.PhrasePulse(0,true)-.10f)<.001f,"second phrase keeps its own intensity");
        AssertSpeech(prosody.Affect(1)==0&&prosody.Affect(2)>.79f,"voice clock reaches next clause");
        prosody.Interrupt(1.75,7);
        AssertSpeech(prosody.Affect(2)==0,"interrupt affect");
        AssertSpeech(prosody.PhrasePulse(0,true)==0,"cancel future smile pulses");
        int Choose(string line,string label,int key,int id=-1,int previous=-1){
            var hint=SpeechIntent.Interpret(line,"默认",label,out string beat,out int face);
            return SpeechPortrait.Select(line,beat,hint,key,id<0?face:id,previous);
        }
        AssertSpeech(Choose("嗨，好久不见！","问候中",41,29)==29&&
            Choose("晚安，做个好梦。","告别轻",41,29)==44,"wave reads greeting and good night differently");
        AssertSpeech(Choose("我相信你，下次咱们慢慢试。","认同中",208,29)==60&&
            Choose("太棒了，我真为你高兴！","庆祝强",208,28)==28,"encouragement vs celebration");
        AssertSpeech(Choose("我不生气啦。","恼怒中",49,4)==63&&
            Choose("我真的生气了。","生气强",49,4)==5,"negative cue polarity");
        AssertSpeech(Choose("我有点怕。","担心中",68)==1&&Choose("别害怕。","安慰轻",287)==57,"own fear vs comforting");
        foreach(int fps in new[]{24,60,120}){
            var rest=new RestPortrait();
            var pool=new System.Collections.Generic.HashSet<int>();
            int last=-1;float dt=1f/fps;
            for(int step=0;step<fps*90&&pool.Count<7;step++){
                float before=rest.Weight;
                rest.Tick(dt,true,0);
                if(Mathf.Abs(rest.Weight-before)>dt*2)throw new InvalidDataException("rest attack");
                if(last==rest.To)continue;
                if(!pool.Add(rest.To))throw new InvalidDataException("repeated idle face");
                last=rest.To;
            }
            for(int step=0;step<fps;step++)rest.Tick(dt,false,0);
            AssertSpeech(pool.SetEquals(new[]{24,31,37,38,42,43,44})&&rest.Weight==0,"rest shuffle and release "+fps);
        }
        foreach(int id in new[]{10,11}){
            var d=new SpeechDirector(i=>true);
            var f=AudioTest(2,1,0,0,"这一封信");
            f.Scripted=f.Live=true;f.ExpressionId=id;f.Phase=1;
            d.Tick(0,f);
            AssertSpeech(SpeechPortrait.Safe(d.FaceId),"reject attack preset "+id);
        }
        var seen=new System.Collections.Generic.HashSet<int>();
        // Exercise all upstream proposals plus literal cues reserved
        // for context-specific expressions, excluding both attacks.
        foreach(string label in "平静 倾听 安慰 庆祝 开心 愉快 激动 害羞 俏皮 坏笑 玩笑 惊讶 好奇 思考 解释 强调 自信 得意 担心 担忧 苦恼 难过 伤心 生气 恼怒 道歉 严肃 拒绝 认同 感谢 问候 告别 困倦 介绍 无奈".Split(' '))
        foreach(char intensity in "轻中强")
        for(int id=0;id<84;id++){
            var chosen=Choose("这件事呀。",label+intensity,0,id);
            if(!SpeechPortrait.Safe(chosen))throw new InvalidDataException("bad face "+label+"/"+id);
            seen.Add(chosen);
        }
        foreach(string line in "我有点怕 我吓坏了 我好害怕 吓我一跳 我疼得 我有点疼 我才不在乎 我可看不上 我鄙视 我才不屑 我来警戒 我来保护你 我冲过去 我得快走 我头晕 我才没有 我绝不允许 我气炸了 我真的生气 我瞪你 我忍住怒气 我很恼火 我好心痛 我忍住眼泪 我好伤心 我惊呆了 我没听错吧 松了口气 哈哈哈 闭上眼".Split(' ')){
            int first=Choose(line,"平静中",0,38);
            seen.Add(first);seen.Add(Choose(line,"平静中",0,38,first));
        }
        for(int i=0;i<84;i++)if(SpeechPortrait.Safe(i)&&!seen.Contains(i))throw new InvalidDataException("unreachable portrait "+i);
        AssertSpeech(seen.Count==82,"all 82 non-attack portraits routed");
        AssertSpeech(Choose("暖暖的晚霞。","解释轻",31,38)==61&&
            Choose("小心这一步。","解释轻",31,38)==16,"same motion warm vs careful");
    }

    static void CheckDirector(){
        CheckPortraits();
        var d=new SpeechDirector(i=>true);
        d.Tick(0,AudioTest(1,1,0,0,"明天天气转凉"));
        AssertSpeech(d.FaceId==38&&d.ActionId==-1,"neutral");
        var sample=new SpeechIntent("shy","shy");
        var nervous=new SpeechDirector(i=>true);
        var fastWorry=AudioTest(1,1,0,0,"有点怕忘词和出错，不过相信自己能行加油！",2990);
        fastWorry.Live=fastWorry.Scripted=true;fastWorry.Pick=68;fastWorry.Beat="担心轻";
        fastWorry.Phase=1;fastWorry.Anchor=1460;fastWorry.ExpressionId=83;
        nervous.Tick(0,fastWorry);
        AssertSpeech(nervous.ActionId==68&&nervous.Segmented&&nervous.ActionDuration<3.72f,"voiced worry fits");
        AssertSpeech(SpeechPlan.Make(sample,SpeechData.Cues[68],fastWorry.Text,2200,0).Drop=="fast","no rushed worry");
        var underThree=new SpeechDirector(i=>true);
        fastWorry.Text="怕表现不好让你失望，但我会加油的！";
        fastWorry.Duration=2440;fastWorry.Anchor=0;
        underThree.Tick(0,fastWorry);
        AssertSpeech(underThree.ActionId==68&&underThree.Segmented&&underThree.ActionDuration>=3.4f&&underThree.ActionDuration<=3.55f,"short explicit worry keeps both fists");
        var patient=new SpeechDirector(i=>true);
        var listen=AudioTest(1,1,0,0,"我在听，你想从哪里说起都可以。",4030);
        listen.Live=listen.Scripted=listen.Hold=true;listen.Pick=117;listen.Phase=1;listen.Beat="倾听轻";listen.ExpressionId=57;
        patient.Tick(0,listen);
        AssertSpeech(patient.ActionId==117&&patient.Segmented&&patient.ActionDuration>=5.38f,"listen keeps wrist through short reply");
        listen.Duration=3820;
        var listening=new SpeechDirector(i=>true);
        listening.Tick(0,listen);
        AssertSpeech(listening.ActionId==117&&listening.Segmented&&listening.ActionDuration>=5.38f&&listening.ActionDuration<=5.55f,"wrist timing does not accelerate on short replies");

        SpeechPlan Make(int key,int ms=2400,int late=0,bool after=false)=>SpeechPlan.Make(sample,SpeechData.Cues[key],"这件事",ms,late,after);
        AssertSpeech(Make(136).Start>=170&&Make(136).Speed>=.72f&&Make(136).Speed<=1.1f,"shy offset");
        AssertSpeech(SpeechIntent.Infer("哈哈哈哈哈！这太好笑了！","").Tag=="laugh_big"&&Make(616).Alignment=="B","laugh");
        AssertSpeech(Make(616,1400).Drop=="too_short","short laugh");
        d=new SpeechDirector(i=>true);
        d.Tick(0,AudioTest(1,1,0,0,"我都有点害羞了。"));
        d.Tick(1,AudioTest(1,1,1,1000,"我都有点害羞了。"));
        AssertSpeech(d.ActionId==136&&d.ActionWeight>.8f,"body");
        d.Tick(3,AudioTest(1,1,3,3000,""));
        d.Tick(4,AudioTest(2,2,4,0,"我都有点害羞了。"));
        AssertSpeech(d.LastDrop=="cooldown"&&d.ActionId==148,"shared cooldown");
        AssertSpeech(Make(62).Drop=="no_gap"&&Make(62,1400,0,true).Cue.Id==62,"reserved silence");
        AssertSpeech(Make(24,1500).Cue.Id==24&&Make(148,800).Cue.Id==148,"short speech");
        d=new SpeechDirector(i=>false);
        d.Tick(0,AudioTest(1,1,0,0,"嗯嗯。",1300));
        AssertSpeech(d.LastDrop=="missing_file"&&d.Speaking,"missing file");
        d=new SpeechDirector(i=>true);
        d.Tick(0,AudioTest(1,1,0,0,"嘿嘿，才没有。"));
        d.Tick(.6,AudioTest(1,1,.6,600,""));
        float atCut=d.ActionWeight;
        d.Interrupt(.6,1);
        d.Tick(.76,AudioTest(1,1,.76,760,""));
        AssertSpeech(!d.Speaking&&d.FaceWeight==0&&d.ActionWeight<=atCut&&d.ActionWeight>=0,"immediate voice stop, controlled arm release");
        for(int j=1;j<50;j++){
            float previous=d.ActionWeight;
            d.Tick(.76+j/60.0,AudioTest(1,1,.76+j/60.0,760+17*j,""));
            if(d.ActionWeight>previous+.00005f||d.ActionWeight<-.00005f||d.Speaking)throw new Exception("interruption rebound");
        }
        AssertSpeech(!d.Active&&d.ActionWeight==0,"interrupt end");
        var leadTest=new SpeechDirector(i=>true);
        var anticipation=AudioTest(9,1,0,-520,"让我想一想。",2400);
        anticipation.Lead=520;anticipation.Beat="思考中";anticipation.Gesture="think";
        leadTest.Tick(0,anticipation);
        AssertSpeech(leadTest.Active&&!leadTest.Speaking&&leadTest.ActionId>0,"silent preparation");
        leadTest.Tick(.55,anticipation);
        AssertSpeech(leadTest.Speaking&&leadTest.ActionWeight>0,"voice joins gesture");
        var sustained=new SpeechDirector(i=>true);
        var longLine=AudioTest(1,1,0,0,"让我解释一下。",6500);
        longLine.Beat="解释中";longLine.Scripted=true;longLine.Pick=25;longLine.Hold=true;longLine.ExpressionId=38;
        sustained.Tick(0,longLine);
        AssertSpeech(sustained.ActionId==25&&sustained.ActionDuration>6,"planned sustained explanation");
        foreach(var pair in new[]{(5,3150),(7,4100),(11,4150),(12,2550),(13,2350)}){
            var before=new SpeechDirector(i=>true);
            var pre=AudioTest(1,1,0,-pair.Item2,"等我一下。");
            pre.Live=true;pre.Scripted=true;pre.Phase=0;pre.Pick=pair.Item1;pre.Lead=pair.Item2;pre.Beat="平静中";
            before.Tick(0,pre);
            AssertSpeech(before.ActionId==pair.Item1&&!before.Speaking,"before "+pair.Item1);
            pre.Elapsed=0;pre.Speaking=true;pre.Stamp=pair.Item2*.001;
            before.Tick(pre.Stamp,pre);
            AssertSpeech(before.ActionId<0&&before.Speaking,"hands clear "+pair.Item1);
        }
        var afterLine=AudioTest(2,1,0,0,"谢谢你。");
        afterLine.Live=true;afterLine.Scripted=true;afterLine.Phase=2;afterLine.Pick=12;afterLine.Beat="感谢中";
        var response=new SpeechDirector(i=>true);
        response.Tick(0,afterLine);
        AssertSpeech(response.ActionId<0,"bow waits");
        afterLine.Done=true;afterLine.Speaking=false;afterLine.Stamp=3;afterLine.Elapsed=3000;
        response.Tick(3,afterLine);
        AssertSpeech(response.ActionId==12&&!response.Speaking,"bow on audio end");
        var timed=new SpeechDirector(i=>true);
        var hit=AudioTest(1,1,0,0,"今天最重要的一点是先休息。",7200);
        hit.Live=hit.Scripted=hit.Hold=true;hit.Phase=1;hit.Pick=24;hit.Anchor=2400;hit.Beat="解释中";
        timed.Tick(0,hit);hit.Stamp=.9;hit.Elapsed=900;timed.Tick(.9,hit);
        AssertSpeech(timed.ActionWeight==0&&timed.Timing=="关键词","anchor waits");
        hit.Stamp=2.4;hit.Elapsed=2400;timed.Tick(2.4,hit);
        AssertSpeech(timed.ActionWeight>.8f,"anchor hits");
        // Long lines leave quiet space. Short lines permit a clean exit.
        foreach(int id in new[]{3,35,38,49,59,82,178,147}){
            var policy=SpeechStages.For(id);
            AssertSpeech(policy.Pace(id,11700,true,720)<6500,"no stretch "+id);
        }
        var arc605=SpeechStages.For(605);
        AssertSpeech(arc605.Pace(605,11700,false,720)<6500&&arc605.Pace(605,11700,true,720)<9000,"605 keeps two arcs at most");
        var finishTest=new SpeechDirector(i=>true);
        var shortCue=AudioTest(7,1,0,0,"请看这里。",2340);
        shortCue.Live=shortCue.Scripted=true;shortCue.Phase=1;shortCue.Pick=29;shortCue.Beat="解释中";
        finishTest.Tick(0,shortCue);
        shortCue.Stamp=2.34;shortCue.Done=true;shortCue.Elapsed=2340;shortCue.Speaking=false;
        finishTest.Tick(2.34,shortCue);
        AssertSpeech(finishTest.ActionId==29&&finishTest.ActionWeight>0,"finish beyond audio");
        shortCue.Stamp=3.22;finishTest.Tick(3.22,shortCue);
        AssertSpeech(finishTest.ActionId<0&&finishTest.ActionWeight==0,"bounded release");
        var change=new SpeechDirector(i=>true);
        var multi=AudioTest(4,1,0,0,"讲到这里。其实我有点不好意思。",7800);
        multi.Live=multi.Scripted=true;multi.Phase=1;multi.Pick=29;multi.Beat="解释中";multi.ExpressionId=38;
        multi.ChangeMs=3800;multi.ChangePick=136;multi.ChangeBeat="害羞轻";multi.ChangeFace=59;
        multi.ChangeText="其实我有点不好意思。";
        for(int i=0;i<=90;i++){multi.Stamp=i*.05;multi.Elapsed=i*50;change.Tick(multi.Stamp,multi);}
        AssertSpeech(change.FaceId==59&&change.ActionId==136&&change.Played==2,"one audio two gestures");
        var mix=new SpeechFaceLayer();
        var poses=new[]{Vector3.right,Vector3.up,Vector3.forward};
        mix.Transition(0,1);
        mix.Transition(1,.39f);
        var visible=mix.MixedDetail(poses);
        mix.Transition(2,0);
        AssertSpeech((visible-mix.MixedDetail(poses)).magnitude<.00001f,"interrupted preset preserves visible mixture");
        mix.Transition(2,1);
        AssertSpeech(mix.MixedDetail(poses)==Vector3.forward,"finish interrupted face");
        foreach(int fps in new[]{24,30,60,120}){
            var pair=new SpeechDirector(i=>true,z=>Debug.Log(z));
            bool firstSeen=false,secondSeen=false,eyesFirst=false,lean=false;
            for(int j=0;j<fps*7;j++){
                double t=j/(double)fps;
                bool first=t<1.74;
                var line=AudioTest(12,first?1:2,t,(int)((first?t:t-1.74)*1000),first?"你拿第一了？":"太棒了，我真为你高兴！",first?1740:3300);
                line.Live=line.Scripted=true;line.Phase=1;
                line.Pick=first?139:99;line.Beat=first?"惊讶中":"庆祝强";line.ExpressionId=first?73:28;
                pair.Tick(t,line);
                firstSeen|=pair.ActionId==139&&pair.ActionWeight>.4f;
                secondSeen|=pair.ActionId==99&&pair.ActionWeight>.4f;
                eyesFirst|=!first&&pair.FaceId==28&&pair.FaceBlend>.03f&&pair.Played==1;
                lean|=Mathf.Abs(pair.Transfer(0))>.35f;
            }
            AssertSpeech(firstSeen&&secondSeen&&pair.Played==2&&eyesFirst&&lean&&!pair.Active,"queued surprise celebration "+fps+$" {firstSeen} {secondSeen} {pair.Played} {eyesFirst} {lean} {pair.Active}");
        }
        var queued=new SpeechDirector(i=>true);
        var g=AudioTest(24,1,0,0,"真的吗？",1740);
        g.Live=g.Scripted=true;g.Phase=1;g.Pick=139;g.Beat="惊讶中";
        queued.Tick(0,g);
        g.Stamp=1.74;g.Seq=2;g.Duration=3500;g.Pick=99;g.Beat="庆祝强";
        queued.Tick(1.74,g);
        queued.Interrupt(1.85,24);
        g.Stamp=2.6;queued.Tick(2.6,g);
        AssertSpeech(!queued.Active&&queued.Played==1,"cancel pending join");
        var brief=new SpeechDirector(i=>true);
        var soft=AudioTest(16,1,0,0,"我有点担心。没关系，我陪你。",3650);
        soft.Live=soft.Scripted=true;soft.Phase=1;soft.Pick=68;soft.Beat="担心中";soft.ExpressionId=83;
        soft.ChangeMs=1710;soft.ChangeBeat="安慰轻";soft.ChangeFace=57;soft.ChangeText="没关系，我陪你。";
        for(int i=0;i<48;i++){soft.Stamp=i*.05;soft.Elapsed=i*50;brief.Tick(soft.Stamp,soft);}
        AssertSpeech(brief.FaceId==57&&brief.FaceBlend>.5f&&brief.Played==1,"short pivot keeps body");
        var postPair=new SpeechDirector(i=>true);
        var last=AudioTest(17,1,0,0,"真的呀？",1740);
        last.Live=last.Scripted=true;last.Phase=1;last.Pick=139;last.Beat="惊讶中";
        postPair.Tick(0,last);
        last.Stamp=1.35;last.Seq=2;last.Duration=280;last.Pick=12;last.Phase=2;last.Beat="感谢中";
        postPair.Tick(1.35,last);
        last.Stamp=1.63;last.Done=true;last.Speaking=false;postPair.Tick(1.63,last);
        AssertSpeech(postPair.ActionId==139&&postPair.Played==1,"no cut for post gesture");
        for(int j=0;j<=36;j++){
            last.Stamp=1.63+j/30.0;last.Elapsed=280+j*1000/30;
            postPair.Tick(last.Stamp,last);
        }
        AssertSpeech(postPair.ActionId==12&&postPair.Played==2,"post gesture after release");
        // The sampler must depend only on time and a per-action seed.
        foreach(int id in new[]{3,24,25,28,29,31,35,40,41,117,152,154,605}){
            var spec=SpeechStages.For(id);
            float duration=spec.Pace(id,id==117?11400:8800,true,720)*.001f;
            bool varied=false,spatial=false;
            float maxOffset=0;
            for(int t=0;t<=Mathf.RoundToInt(duration*120);t++){
                float at=t/120f;
                float f1=spec.Sample(id,at,duration,out var checkPhase,out var pass,2751,out var arc);
                float f2=spec.Sample(id,at,duration,out _,out _,8353,out var other);
                float repeat=spec.Sample(id,at,duration,out _,out _,2751,out var same);
                if(f1!=repeat||arc.offset!=same.offset||float.IsNaN(f1)||f1<spec.First||f1>spec.Last)
                    throw new Exception("unstable stroke "+id);
                if(Mathf.Abs(f1-f2)>.005f)varied=true;
                if((arc.offset-other.offset).sqrMagnitude>.02f)spatial=true;
                maxOffset=Mathf.Max(maxOffset,arc.offset.magnitude);
                if((checkPhase=="起手"||checkPhase=="收势")&&(f1!=f2||arc.offset!=Vector3.zero))
                    throw new Exception("changed entry or release "+id);
            }
            AssertSpeech(varied&&spatial==(id!=117&&id!=28&&id!=35&&id!=3)&&maxOffset<=3.151f,"bounded variation "+id);
        }
        // Continuous arms at both edges of every randomized join, including
        // cadence changes. Check the rate using the original stage clock.
        foreach(int id in new[]{24,25,28,29,31,35,40,41,117,152,154,605}){
            var spec=SpeechStages.For(id);
            int joins=0;
            foreach(int hz in new[]{24,30,60,120}){
                for(int run=1;run<=16;run++){
                    float duration=spec.Pace(id,6300+run*365,true,720)*.001f;
                    if(!spec.Fits(duration))continue;
                    int seed=run*700001+id*31;
                    Vector3 beforeArc=Vector3.zero;
                    int previousPass=1;
                    bool atSeam=false;
                    for(int j=0;j<duration*hz;j++){
                        float f=spec.Sample(id,j/(float)hz,duration,out var step,out var pass,seed,out var arc);
                        if(!atSeam&&arc.Bridge)joins++;
                        if(arc.Bridge&&(arc.to<spec.First||arc.from>spec.Last||arc.join<0||arc.join>1))
                            throw new Exception("bad join "+id);
                        if((arc.offset-beforeArc).magnitude*hz>35||float.IsNaN(f)||arc.offset.magnitude>3.151f)
                            throw new Exception("unsafe offset "+id);
                        if(step=="正向循环"&&pass<previousPass)throw new Exception("stroke reversed "+id);
                        previousPass=pass;atSeam=arc.Bridge;beforeArc=arc.offset;
                    }
                    float exit=spec.Sample(id,duration,duration,out _,out _,seed,out var endArc);
                    if(endArc.offset!=Vector3.zero||Mathf.Abs(exit-spec.Last)>.01f)throw new Exception("late release "+id);
                }
            }
            AssertSpeech(joins>0,"seam stress "+id);
        }
        // Every explanatory gesture must open completely before it returns.
        // A geometrically neat seam alone can cut the gesture off at frame 55.
        foreach(int id in new[]{24,25}){
            var spec=SpeechStages.For(id);
            float duration=spec.Pace(id,9300,true,720)*.001f;
            for(int run=1;run<=16;run++){
                int seed=run*700001+id*31,completed=0;
                float previousReach=0,reach=0,spread=0,previousSpread=0;
                bool opened=false;
                float lastJoin=0;
                for(int j=0;j<=duration*60;j++){
                    float f=spec.Sample(id,j/60f,duration,out var step,out var pass,seed,out var arc);
                    var p=arc.palm;
                    if(float.IsNaN(p.reach+p.open+p.height+p.depth+p.roll+p.lean+p.nod+p.fold)
                        ||p.reach<-.015f||p.reach>.069f||p.open<0||p.open>1.001f||Mathf.Abs(p.height)>.046f)
                        throw new Exception("unsafe presentation "+id);
                    if(arc.Bridge&&(completed!=pass||arc.join<lastJoin||
                        (arc.join>.90f&&p.open<.30f)))throw new Exception("interrupted return "+id);
                    lastJoin=arc.Bridge?arc.join:0;
                    if(step!="正向循环"||completed>=pass)continue;
                    if(f>=66&&f<=80){
                        opened=true;
                        reach=Mathf.Max(reach,p.reach);
                        spread=Mathf.Max(spread,p.open);
                    }
                    // Check retraction 4 frames before the new end of the complete gesture.
                    if(f<spec.Right-4)continue;
                    if(!opened||pass!=completed+1||p.reach>.01f||
                       (pass>1&&(Mathf.Abs(previousReach-reach)<.024f||Mathf.Abs(previousSpread-spread)<.08f)))
                        throw new Exception("incomplete presentation "+id+" pass "+pass+" seed "+seed);
                    completed=pass;previousReach=reach;previousSpread=spread;
                    opened=false;reach=spread=0;
                }
                if(completed!=3)throw new Exception("missing palm cycle "+id);
            }
            AssertSpeech(true,"complete presentation and relaxed return "+id);
        }
        // Check the meaningful source beats, not just distance across seams.
        // Short plans must never replay a wave or a refusal by accident.
        foreach(int id in new[]{3,28,29,31,35,40,41,117,152,154,605}){
            var spec=SpeechStages.For(id);
            foreach(bool held in new[]{false,true}){
                float duration=spec.Pace(id,11200,held,720)*.001f;
                int beats=0,joins=0;
                bool wasJoin=false,firstBeat=false,secondBeat=false;
                float lastReach=0,lastOpen=0,previous=0;
                for(int j=0;j<=Mathf.CeilToInt(duration*120);j++){
                    float f=spec.Sample(id,Mathf.Min(duration,j/120f),duration,out var step,out var pass,872961,out var arc);
                    var cue=arc.palm;
                    if(!wasJoin&&arc.Bridge)joins++;
                    if(Mathf.Abs(cue.reach-lastReach)>.005f||Mathf.Abs(cue.open-lastOpen)>.09f||
                       Mathf.Abs(cue.roll)>10||Mathf.Abs(cue.lean)>1.6f)
                        throw new Exception("abrupt detail "+id);
                    if((id==28||id==117)&&(cue.reach!=0||cue.open!=0||arc.offset!=Vector3.zero))
                        throw new Exception("separated linked hands "+id);
                    if(id==3&&f<previous-.001f)throw new Exception("hair reversed");
                    previous=f;lastReach=cue.reach;lastOpen=cue.open;wasJoin=arc.Bridge;
                    if(step!="正向循环"&&step!="顺发")continue;
                    if(pass!=beats){
                        if(beats>0&&(!firstBeat||!secondBeat))throw new Exception("missed accent "+id);
                        beats=pass;firstBeat=secondBeat=false;
                    }
                    switch(id){
                        case 29:case 31:firstBeat|=f>=51&&f<=55;secondBeat|=f>=64;break;
                        case 152:case 154:firstBeat|=f>=39&&f<=43;secondBeat|=f>=60&&f<=64;break;
                        case 3:firstBeat|=cue.fold>.3f;secondBeat|=cue.roll<-.10f;break;
                        default:
                            float u=id==117?(f-163)/68:(f-spec.Left)/(spec.Right-spec.Left);
                            firstBeat|=u>.35f&&u<.65f;secondBeat|=u>.9f;break;
                    }
                }
                if(held?(beats<2||!firstBeat||!secondBeat||joins!=(id==3?0:beats-1)):(beats!=0||joins!=0))
                    throw new Exception("unexpected repetitions "+id+" "+held+" beats="+beats);
            }
            AssertSpeech(true,"one gesture or complete strokes "+id);
        }
        foreach(int hz in new[]{24,30,60,120}){
            float lastAngle=0;
            for(int j=1;j<=7*hz;j++){
                float angle=SpeechStages.Sway(j/(float)hz,195764,out float size,out float tilt);
                float speed=(angle-lastAngle)*hz;
                if(speed<2.25f||speed>2.8f||size<.83f||size>1.18f||tilt<.66f||tilt>1.26f)
                    throw new Exception("sway discontinuity");
                lastAngle=angle;
            }
        }
        AssertSpeech(true,"sway clock across display rates");
        foreach(int id in new[]{5,62}){
            var sync=new SpeechDirector(i=>true);
            var line=AudioTest(99,1,0,0,"哈哈哈！",3300);
            line.Live=line.Scripted=true;line.Pick=id;line.Phase=1;line.Beat="开心中";
            sync.Tick(0,line);
            AssertSpeech(sync.ActionId==id&&Mathf.Abs(sync.ActionDuration-3.3f)<.01f,"laugh timing "+id);
        }
        var scratch=new SpeechDirector(i=>true);
        var note=AudioTest(100,1,0,0,"让我想想。",2500);
        note.Live=note.Scripted=note.Hold=true;note.Pick=114;note.Phase=2;note.Beat="思考中";
        scratch.Tick(0,note);
        AssertSpeech(scratch.ActionId!=114,"no early scratch");
        note.Elapsed=2500;note.Stamp=2.5;note.Done=true;note.Speaking=false;scratch.Tick(2.5,note);
        AssertSpeech(scratch.ActionId==114&&scratch.ActionDuration>5.8f,"scratch after voice");
        foreach(int id in new[]{38,114,136,144,148,149,150,175,602}){
            var spec=SpeechStages.For(id);
            float length=spec.Pace(id,10000,true,720,32)*.001f;
            bool crossed=false,second=false;
            for(int t=0;t<=length*90;t++){
                spec.Sample(id,t/90f,length,out var state,out int round,32,out var link);
                if(link.Bridge)crossed=true;
                if(crossed&&round==2&&state=="正向循环")second=true;
            }
            AssertSpeech(second,"complete loop "+id);
        }
        foreach(int id in new[]{38,49,59,62,65,68,72,82,99,102,105,117,124,139,142,147,178,208}){
            var spec=SpeechStages.For(id);
            float length=spec.Pace(id,5750,true,720,128)*.001f;
            bool moving=false;
            for(int t=0;t<=length*30;t++){
                spec.Sample(id,t/30f,length,out var state,out _,128,out var link);
                var p=link.palm;
                if(state=="维持"&&Mathf.Abs(p.lean)+Mathf.Abs(p.nod)+Mathf.Abs(p.height)>.001f)moving=true;
            }
            AssertSpeech(moving,"moving hold "+id);
        }
        foreach(int id in new[]{117,287,289}){
            var spec=SpeechStages.For(id);
            foreach(int hz in new[]{24,30,60,120}){
                float duration=spec.Pace(id,10700,true,720,37,2)*.001f;
                float low=0,high=0,prev=0;
                int passes=1;
                for(int j=0;j<duration*hz;j++){
                    spec.Sample(id,j/(float)hz,duration,out _,out int pass,37,out var detail);
                    float value=id==117?detail.palm.roll:detail.palm.height*100;
                    if(Mathf.Abs(value-prev)*hz>65)throw new Exception("contact velocity "+id);
                    low=Mathf.Min(low,value);high=Mathf.Max(high,value);prev=value;
                    passes=Mathf.Max(passes,pass);
                }
                AssertSpeech(id==289?passes==1&&high>.5f:passes==2&&
                    (id==117?low < -5&&high>5:low < -3.5f),"touch gesture "+id);
            }
        }
        // Include the near-threshold two-tap clip and a one-pass cap.
        foreach(int id in new[]{3,24,25,28,29,31,35,38,40,41,114,117,136,144,148,149,150,152,154,175,287,602,605}){
            var spec=SpeechStages.For(id);
            for(int n=1;n<=2;n++){
                int room=id==136?5010:10400;
                for(int seed=1;seed<=6;seed++){
                    float length=spec.Pace(id,room,true,720,seed*37,n)*.001f;
                    int count=0;
                    for(int i=0;i<=length*60;i++){
                        spec.Sample(id,i/60f,length,out _,out int pass,seed*37,out var testedBeat);
                        if(float.IsNaN(testedBeat.palm.roll+testedBeat.palm.open+testedBeat.palm.height))throw new Exception("bad presentation "+id);
                        count=Mathf.Max(count,pass);
                    }
                    if(count!=(SpeechStages.StillOffer(id,seed*37)?1:n))throw new Exception("speech loop budget "+id+" "+n+" observed "+count);
                }
            }
        }
        AssertSpeech(true,"23 loop budgets");
        var refusal=new SpeechDirector(i=>true);
        var shortNo=AudioTest(41,1,0,0,"我不能替你撒谎。",1330);
        shortNo.Live=shortNo.Scripted=true;shortNo.Phase=1;shortNo.Pick=35;shortNo.Beat="拒绝中";
        refusal.Tick(0,shortNo);
        AssertSpeech(refusal.ActionId==149,"compact refusal");
        var taps=new SpeechDirector(i=>true);
        var medium=AudioTest(42,1,0,0,"说得我都不好意思了。",5070);
        medium.Live=medium.Scripted=medium.Hold=true;medium.Phase=1;medium.Pick=136;
        medium.LoopLimit=2;medium.Anchor=1250;medium.Beat="害羞轻";
        taps.Tick(0,medium);
        AssertSpeech(taps.ActionId==136&&taps.ActionDuration>=5.13f&&taps.ActionDuration<5.45f,"two taps on a medium line");
        int known=0;
        foreach(var n in SpeechData.Cues.Keys){
            if(n<3||n==39)continue;
            if(!SpeechStages.Known(n))throw new Exception("missing stage "+n);
            var bounds=SpeechStages.Limits(n);
            if(bounds.tempo<=0||bounds.tempo>.033f||bounds.spread<=0||bounds.spread>1)
                throw new Exception("missing variation limits "+n);
            float first=-1;
            bool changed=false;
            for(int seed=1;seed<=32;seed++){
                float previous=0,previousPhase=0;
                // The fixed correction has derivative 1-c*(1-x²)²*(1-7x²)
                // in its support. Its exact range is [1-c,1+c*32/49].
                float correction=n==4?.084f:n==13?.069f:n==5||n==11?.132f:0;
                for(int probeStep=0;probeStep<=60;probeStep++){
                    float u=probeStep/60f;
                    float beatAt=SpeechStages.SingleBeat(n,seed,u,out var angles,out float phase);
                    float rate=60*(phase-previousPhase);
                    float total=60*(beatAt-previous);
                    if(probeStep==30){
                        if(first<0)first=beatAt;
                        else if(Mathf.Abs(first-beatAt)>.00001f)changed=true;
                    }
                    if(float.IsNaN(beatAt+angles.sqrMagnitude)||angles.magnitude>1.6f||
                       float.IsNaN(phase)||phase<0||phase>1||beatAt<0||beatAt>1||
                       (probeStep>0&&(Mathf.Abs(rate-1)>bounds.tempo+.0001f||
                           total<rate*(1-correction)-.0001f||total>rate*(1+correction*32/49)+.0001f))||
                       ((probeStep==0||probeStep==60)&&(phase!=u||beatAt!=u||angles!=Vector3.zero)))
                        throw new Exception($"gesture drift {n} seed {seed} sample {probeStep} rate {rate} total {total}");
                    previousPhase=phase;
                    previous=beatAt;
                }
            }
            if(!changed)throw new Exception("frozen variation "+n);
            known++;
            var spec=SpeechStages.For(n);
            if(spec.Mode==SpeechStages.Kind.Whole||spec.Mode==SpeechStages.Kind.Sway)continue;
            foreach(float duration in new[]{2.8f,4.3f,6.5f,8f,11f}){
                if(!spec.Fits(duration))continue;
                float prev=spec.First;
                for(int j=0;j<=Mathf.RoundToInt(duration*60);j++){
                    float frame=spec.Sample(n,j/60f,duration,out _,out _);
                    if(float.IsNaN(frame)||frame<spec.First-.01f||frame>spec.Last+.01f||Mathf.Abs(frame-prev)>10)
                        throw new Exception($"stage jump {n} {duration} {prev} {frame}");
                    prev=frame;
                }
                if(Mathf.Abs(prev-spec.Last)>.1f)throw new Exception("stage exit "+n);
            }
        }
        AssertSpeech(SpeechStages.DocumentSpan(3000,1260,false,1)==0,"627 cannot fit a short reply");
        AssertSpeech(SpeechStages.DocumentSpan(13550,990,true,2)>=13050,"627 supports two full cycles");
        AssertSpeech(known==53&&known==SpeechData.Cues.Count&&SpeechStages.Known(627),"53 stage policies including 627");
        foreach(int action in new[]{114,136}){
            var releaseSpec=SpeechStages.For(action);
            float blendPrevious=0;
            for(int j=0;j<=120;j++){
                float t=8-releaseSpec.Exit+releaseSpec.Exit*j/120f;
                float at=releaseSpec.Sample(action,t,8,out _,out _,15346,out var detail);
                int originalEnd=action==114?264:217;
                AssertSpeech(detail.releaseMix>=blendPrevious&&detail.releaseMix<=1
                    &&at+detail.releaseSkip<=originalEnd+.001f,"release overlap "+action);
                blendPrevious=detail.releaseMix;
                if(j==120)AssertSpeech(blendPrevious==1&&Mathf.Abs(at+detail.releaseSkip-originalEnd)<.001f,"release endpoint "+action);
            }
        }
        // A forward greeting and a goodbye share the same body track but
        // take their mood from the line. A long unrelated sentence is one pass.
        foreach(var test in new[]{
            ("问候轻","嗨！",740,1,0), ("问候中","你好呀，欢迎回来！",2690,1,0),
            ("问候中","哈喽，哈喽，又见面啦！",3600,2,0),
            ("告别轻","拜拜！",805,1,0), ("告别轻","我会记得的，明天见。",5100,1,3750),
            ("告别中","挥挥手，明天见，拜拜！",5250,2,0)
        }){
            var waveTest=new SpeechDirector(i=>true);
            var input=AudioTest(1,1,0,0,test.Item2,test.Item3);
            input.Live=input.Scripted=true;input.Phase=1;input.Pick=41;
            input.Beat=test.Item1;input.Hold=test.Item4>1;input.LoopLimit=test.Item4;input.Anchor=test.Item5;
            waveTest.Tick(0,input);
            var waveSpec=SpeechStages.For(41);
            int observed=0;
            for(int f=0;f<=waveTest.ActionDuration*60;f++){
                waveSpec.Sample(41,f/60f,waveTest.ActionDuration,out _,out int wavePass);
                observed=Mathf.Max(observed,wavePass);
            }
            AssertSpeech(waveTest.ActionId==41&&waveTest.Segmented&&observed==test.Item4&&
                waveTest.ActionDuration>=2.70f&&waveTest.ActionDuration<4.3f&&
                (test.Item5==0||waveTest.Timing=="关键词"),"forward wave "+test.Item1+" "+test.Item3);
        }
        AssertSpeech(SpeechIntent.Infer("很高兴能再见到你！","").Tag!="wave_bye"&&
            SpeechIntent.Infer("再见用英语怎么说？","").Tag!="wave_bye"&&
            SpeechIntent.Infer("明儿见！","").Tag=="wave_bye","forward wave meaning");
        var greeting=new SpeechDirector(i=>true);
        var hello=AudioTest(1,1,0,0,"你好呀！",2670);
        hello.Live=true;hello.Beat="问候中";
        greeting.Tick(0,hello);
        AssertSpeech(greeting.ActionId==40&&greeting.Segmented&&greeting.ActionDuration>=2.7f,"gentle live greeting even without explicit plan");
        var two=new SpeechDirector(i=>true);
        var a=AudioTest(5,1,0,0,"第一步。",2800);
        a.Live=a.Scripted=true;a.Pick=29;a.Phase=1;a.Beat="解释中";
        two.Tick(0,a);
        a.Seq=2;a.Stamp=2.81;a.Pick=150;two.Tick(2.81,a);
        // Allow the last wrist beat to finish. The queued offer must still
        // be visible in the second clause, even though both use the same tag.
        float peakSecond=0;
        for(int j=1;j<=45;j++){
            a.Elapsed=j*33;a.Stamp=2.81+j*.033;two.Tick(a.Stamp,a);
            if(two.ActionId==150)peakSecond=Mathf.Max(peakSecond,two.ActionWeight);
        }
        AssertSpeech(peakSecond>.63f&&two.Played==2,"second explanation not blocked by shared tag");
        var flow=new SpeechDirector(i=>true);
        var part=AudioTest(4,1,0,0,"很高兴见到你。",1500);
        part.Beat="开心中";flow.Tick(0,part);
        int initialFace=flow.FaceId;
        part.Seq++;part.Stamp=.52;flow.Tick(.52,part);
        AssertSpeech(flow.FaceId==initialFace&&flow.BeatStart==0,"short split holds face");
        AssertSpeech(Make(24,1500).Speed<=1&&Make(136).In>=250&&Make(136).Out>=300,"gentle motion window");
        var plan=Make(148);
        AssertSpeech(plan.Weight(0)==0&&plan.Weight(plan.Duration)==0&&plan.Weight(350)>.95,"normalized endpoints");
        AssertSpeech(Make(24,3000,1800).Drop=="late"&&Make(24,3000,480).Start==480,"late arrival");
        AssertSpeech(SpeechData.Cues.Count==53&&SpeechData.Cues.ContainsKey(627)&&SpeechDirector.Warm.Length==12&&SpeechData.Tones.Count==15,"catalogue");
        foreach(int key in new[]{1,2,8,9,10,39,88,91,94,108,186,190,201,224,286,501,502,503,504,505,506,609,610,612,613,619,622,625,626}){
            if(SpeechData.Cues.ContainsKey(key)||SpeechStages.Known(key))throw new Exception("excluded "+key);
            var blocked=new SpeechDirector(i=>true);
            var input=AudioTest(key,1,0,0,"我有些好奇。",6400);
            input.Scripted=input.Live=true;input.Pick=key;input.Phase=1;input.Beat="好奇中";
            blocked.Tick(0,input);
            if(blocked.ActionId>=0)throw new Exception("idle leaked "+key);
        }
        foreach(var pool in SpeechData.Tags.Values)foreach(int id in pool)
            if(!SpeechData.Cues.ContainsKey(id))throw new Exception("bad speech alias "+id);
        AssertSpeech(true,"idle-only actions isolated from speech");
        AssertSpeech(!d.Plan(new SpeechIntent("not_a_tag","calm"),"",3000,0)&&d.LastDrop=="invalid_tag","unknown");
        AssertSpeech(SpeechPlan.Estimate("你好，世界。")==1552,"estimate");
        AssertSpeech(Make(99,3000).Speed>=.72f&&Make(99,3000).Speed<=1.32f&&Make(148).Speed<=.95f&&Make(148).Speed>=.72f,"speed caps");
        AssertSpeech(SpeechData.Cues[24].Id==24&&SpeechData.Tones["calm"][2]==24,"separate ids");
        d=new SpeechDirector(i=>true);
        d.Tick(0,AudioTest(1,1,0,-100,"早上好呀"));
        AssertSpeech(!d.Active&&d.ActionId<0,"wait for sound");
        for(int i=0;i<=80;i++)d.Tick(i*.05,AudioTest(1,1,i*.05,i*50,"真是太棒了！"));
        AssertSpeech(d.Played==1&&d.ActionId<0&&!d.Active,"20fps");
        d=new SpeechDirector(i=>true);
        d.Tick(0,AudioTest(1,1,0,0,"好害羞，别盯着我看啦。"));
        AssertSpeech(d.Speaking&&d.ActionId<0,"no mouth cover");
        d.Tick(3,AudioTest(1,1,3,3000,""));
        AssertSpeech(!d.Speaking&&d.ActionId==11,"postroll");
        d=new SpeechDirector(i=>true);
        d.Tick(0,AudioTest(1,1,0,0,"愿望交给星星，许愿吧。"));
        AssertSpeech(d.ActionId<0&&d.LastDrop=="no_gap","palms leave mouth clear");
        d.Tick(3,AudioTest(1,1,3,3000,""));
        AssertSpeech(d.ActionId==105&&!d.Speaking,"prayer after voice");
        const string reply="你问我？嘿嘿，我才不告诉你呢。";
        var reaction=SpeechPlan.Make(SpeechIntent.Infer(reply,""),SpeechData.Cues[136],reply,3500,0);
        AssertSpeech(reaction.Start>=170&&reaction.Peak>=.45f&&reaction.Peak<=.80f,"beat on stress");
        var neutral=SpeechPlan.Make(SpeechIntent.Infer("明天天气转凉。",""),SpeechData.Cues[38],"明天天气转凉。",2400,0);
        AssertSpeech(neutral.Peak>=.4f&&neutral.Peak<=.7f,"neutral stress");
        AssertSpeech(SpeechIntent.Infer("我在听，你继续说吧。","").Tag=="listen"&&
            SpeechIntent.Infer("不喜欢你这样。","").Tag=="refuse","listen and refusal");
        d=new SpeechDirector(i=>true);
        d.Tick(0,AudioTest(1,1,0,0,"这个啊。",1500));
        d.Tick(1.5,AudioTest(1,2,1.5,0,"太好了！我就知道你可以的。"));
        AssertSpeech(d.Emotion=="excited"&&d.ActionId==99,"new emotional beat");
        d=new SpeechDirector(i=>true);
        d.Tick(0,AudioTest(1,1,0,0,"太好了！我就知道你一定可以做到的！",2170));
        AssertSpeech((d.ActionId==148||d.ActionId==99)&&d.Emotion=="excited","quick cheer");
        d.Tick(.46,AudioTest(1,1,.46,460,"",2170));
        double cut=.46;
        if(d.ActionId==99){
            AssertSpeech(d.ActionWeight>0&&d.ActionWeight<.85f,"peace gradual rise");
            cut=1.10;
            d.Tick(cut,AudioTest(1,1,cut,1100,"",2170));
        }
        AssertSpeech(d.ActionWeight>.85f,"greeting or peace peak");
        d.Interrupt(cut,1);
        d.Tick(cut+.22,AudioTest(1,1,cut+.22,(int)(1000*cut)+220,"",2170));
        if(d.ActionId==99){
            AssertSpeech(!d.Speaking&&d.ActionWeight<.88f,"lower peace sign instead of dropping arm");
            d.Tick(cut+.74,AudioTest(1,1,cut+.74,(int)(1000*cut)+740,"",2170));
        }
        AssertSpeech(!d.Active&&d.ActionId<0,"interrupted nod or cheer");
        SpeechFrame Context(string reading,int ms=0){
            var f=AudioTest(1,1,ms*.001,ms,"我就知道。");f.Beat=reading;return f;
        }
        d=new SpeechDirector(i=>true);
        d.Tick(0,Context("开心中"));
        AssertSpeech(d.Emotion=="happy"&&d.ActionId!=287,"context win");
        d=new SpeechDirector(i=>true);
        d.Tick(0,Context("安慰中"));
        AssertSpeech(d.ActionId==287&&d.FaceId==57,"context loss");
        d.Tick(2.2,Context("安慰中",2200));
        AssertSpeech(d.FaceId==60&&d.PreviousFaceId==57&&d.FaceBlend<1,"comfort release");
        var pivot=AudioTest(1,2,3,0,"接下来从第一步说起。");
        pivot.Beat="解释中";d.Tick(3,pivot);
        AssertSpeech(d.Emotion=="calm"&&d.ActionId==38,"second clause shift");
        d=new SpeechDirector(i=>true);
        d.Tick(0,Context("504"));
        AssertSpeech(d.ActionId<0&&d.Reading=="","invalid context ignored");
        d.Tick(.7,Context("庆祝强",700));
        AssertSpeech(d.ActionId<0,"late result cannot snap");
        d=new SpeechDirector(i=>true);
        d.Tick(0,Context("庆祝强"));
        d.Interrupt(.42,1);
        d.Tick(.65,Context("开心中",650));
        AssertSpeech(!d.Active&&d.ActionId<0,"cancel context");
        d=new SpeechDirector(i=>true);
        d.Tick(0,Context("安慰中"));
        d.Tick(2.3,Context("安慰中",2300));
        var gentle=AudioTest(1,2,3,0,"我会一直在这里。",1750);
        gentle.Beat="强调中";d.Tick(3,gentle);
        AssertSpeech(d.Reading=="安慰中"&&d.FaceId==60&&d.ActionId==-1,"continue gentle phrase");
        gentle=AudioTest(1,3,5,0,"第一步，我们先把这件事想清楚。");
        gentle.Beat="强调中";d.Tick(5,gentle);
        AssertSpeech(d.Reading=="强调中"&&d.ActionId==38,"explicit pivot");
        d=new SpeechDirector(i=>true);
        d.Tick(0,AudioTest(1,1,0,0,"第一步，我们先把这件事情的来龙去脉想清楚，然后再决定下一步怎么做。",8000));
        for(int i=1;i<=400;i++)d.Tick(i*.05,AudioTest(1,1,i*.05,i*50,"",8000));
        AssertSpeech(d.Played>=2,"long clause follow");
        d=new SpeechDirector(i=>true);
        var comfort=AudioTest(1,1,0,0,"别难过，我会一直陪着你。",6000);
        comfort.Beat="安慰中";
        d.Tick(0,comfort);
        for(int i=1;i<=130;i++)d.Tick(i*.05,AudioTest(1,1,i*.05,i*50,"",6000));
        AssertSpeech(d.Played>=2,"comfort follow");
        d=new SpeechDirector(i=>true);
        d.Tick(0,AudioTest(1,1,0,0,"你好呀！",3000));
        d.Tick(3,AudioTest(1,1,3,3000,""));
        d.Tick(4,AudioTest(2,2,4,0,"你好呀！",3000));
        AssertSpeech(d.ActionId==148,"wave variant");
        var curves=SpeechCurves.Load();
        AssertSpeech(curves.Ready&&curves.StyleFor("happy")==46&&curves.StyleFor("neutral")==77,"face curves");
        AssertSpeech(SpeechIntent.Infer("对不起，是我不好。","").Tag=="bow_deep"&&
            SpeechIntent.Infer("谢谢你一直陪着我。","").Tag=="bow_thanks"&&
            SpeechIntent.Infer("让我想一想。","").Tag=="think"&&
            SpeechIntent.Infer("真的吗？","").Tag=="curious","text cues");
        string tr;int tf;
        AssertSpeech(SpeechIntent.Interpret("谢谢你一直陪着我。","","感谢中",out tr,out tf).Tag=="bow_thanks"&&
            SpeechIntent.Interpret("对不起，是我不好。","","道歉中",out tr,out tf).Tag=="bow_deep"&&
            SpeechIntent.Interpret("让我想一想。","","思考中",out tr,out tf).Tag=="think","text beats");
        AssertSpeech(SpeechIntent.Interpret("真的吗？","","平静中",out tr,out tf).Tag=="curious"&&
            SpeechIntent.Interpret("谢谢你。","","平静中",out tr,out tf).Tag=="bow_thanks","text overrides calm");
        AssertSpeech(SpeechIntent.Interpret("别担心，我是洁尔佩塔，我会一直陪着你。","","介绍中",out tr,out tf).Tag=="intro","intro priority");
        AssertSpeech(SpeechIntent.Infer("谢谢你陪我。","").Tag=="bow_thanks"&&
            SpeechIntent.Infer("别难过，谢谢你。","").Tag=="comfort","leading thanks");
        AssertSpeech(SpeechIntent.Infer("哼，你才笨蛋呢。","").Tag=="tsundere"&&
            SpeechIntent.Infer("困了就睡吧，我会陪着你。","").Tag=="sleepy","leading mood cues");
        AssertSpeech(SpeechIntent.Interpret("谢谢你陪我。","","安慰中",out tr,out tf).Tag=="bow_thanks","thanks over comfort");
        AssertSpeech(SpeechIntent.Infer("不用谢，能帮到你就好。","").Tag=="nod"&&
            SpeechIntent.Interpret("不用谢，能帮到你就好。","","安慰中",out tr,out tf).Tag=="nod","no thanks nod");
        d=new SpeechDirector(i=>true);
        d.Tick(0,AudioTest(1,1,0,0,"让我想想。",800));
        AssertSpeech(d.ActionId==148,"short think nod");
        d=new SpeechDirector(i=>true);
        var sadFrame=AudioTest(1,1,0,0,"今天天气不错。",3000);
        sadFrame.Mood="悲伤";
        d.Tick(0,sadFrame);
        AssertSpeech(d.ActionId==148,"tone fallback");
        d=new SpeechDirector(i=>true);
        var calmFrame=AudioTest(1,1,0,0,"今天天气不错。",3000);
        calmFrame.Beat="平静中";
        d.Tick(0,calmFrame);
        AssertSpeech(d.ActionId==148,"calm context beat");
        string thanksWords="今天真的很感谢你。";
        var thanks=SpeechPlan.Make(SpeechIntent.Infer(thanksWords,""),SpeechData.Cues[SpeechData.Tags["bow_thanks"][0]],thanksWords,4000,0);
        AssertSpeech(thanks.Start>1000,"keyword timing");
        string early="谢谢你。";
        var quick=SpeechPlan.Make(SpeechIntent.Infer(early,""),SpeechData.Cues[SpeechData.Tags["bow_thanks"][0]],early,3000,0);
        AssertSpeech(quick.Start<=220,"keyword early");
        foreach(string label in "平静 倾听 安慰 庆祝 开心 愉快 激动 害羞 俏皮 坏笑 玩笑 惊讶 好奇 思考 解释 强调 自信 得意 担心 担忧 苦恼 难过 伤心 生气 恼怒 道歉 严肃 拒绝 认同 感谢 问候 告别 困倦 介绍 无奈".Split(' ')){
            var choice=SpeechIntent.Interpret("这件事啊。","",label+"中",out tr,out tf);
            AssertSpeech(tr!=""&&SpeechData.Tones.ContainsKey(choice.Tone)&&(choice.Tag==null||SpeechData.Tags.ContainsKey(choice.Tag))&&tf<84,"label "+label);
        }
    }
    IEnumerator SpeechReview(){
        var test=Array.IndexOf(Environment.GetCommandLineArgs(),"-quietHands")>=0?QuietHandsReview():Array.IndexOf(Environment.GetCommandLineArgs(),"-smoothReel")>=0?SmoothReel():ReviewGestures();
        while(true){
            try{if(!test.MoveNext())break;}
            catch(Exception ex){Debug.LogException(ex);Application.Quit(1);yield break;}
            yield return test.Current;
        }
    }
    IEnumerator ReviewGestures(){
        recording=true;cam.enabled=false;
        try{CheckDirector();}catch(Exception ex){Debug.LogException(ex);Application.Quit(1);yield break;}
        expression=new PetExpression(this,51);Switch(0);
        var path=Path.Combine(Application.dataPath,"..","SpeechReview");
        Directory.CreateDirectory(path);
        var rt=new RenderTexture(360,460,24);cam.targetTexture=rt;cam.aspect=360f/460;
        cam.orthographicSize=.66f;cam.transform.position=new Vector3(0,1.17f,-4);
        cam.transform.rotation=Quaternion.identity;
        var pic=new Texture2D(360,460,TextureFormat.RGB24,false);
        var skin=Model.GetComponentInChildren<SkinnedMeshRenderer>();
        int shape(string n)=>skin.sharedMesh.GetBlendShapeIndex(n);
        float amount(string n)=>shape(n)<0?0:skin.GetBlendShapeWeight(shape(n));
        foreach(int id in SpeechDirector.Warm)AssertSpeech(expression.Leisure.library.PrepareSpeech(id),"warm "+id);
        var ids=SpeechData.Cues.Keys;
        bool metrics=Array.IndexOf(Environment.GetCommandLineArgs(),"-speechMetrics")>=0;
        bool quick=Array.IndexOf(Environment.GetCommandLineArgs(),"-speechQuick")>=0;
        foreach(int id in ids){
            if(quick&&Array.IndexOf(new[]{13,24,38,40,41,49,59,62,65,68,72,82,99,102,105,114,117,124,136,139,142,144,147,148,149,150,175,178,208,222,287,289,602},id)<0)continue;
            var cue=SpeechData.Cues[id];
            bool staged=id==627||Array.IndexOf(new[]{3,6,24,25,28,29,31,35,38,40,41,49,59,68,72,82,99,102,117,136,139,142,144,147,148,149,150,152,154,175,178,208,287,289,602},id)>=0;
            var d=new SpeechDirector(expression.Leisure.library.PrepareSpeech,s=>{if(staged)Debug.Log(s);});
            Switch(0);blend=1;root.localRotation=Quaternion.identity;
            expression.Presets.Select(id==148?35:-1);
            float dt=1f/30,peak=0,jump=0,lip=0,open=0,travel=0;
            var left=Bone("手首.L");var right=Bone("手首.R");
            Vector3 l=Vector3.zero,r=Vector3.zero;
            var arm=Bone("腕.L");Quaternion prev=arm.localRotation;
            int span=id==627?13550:id==41?4210:id==40?2670:id==117?12000:id==289?3200:staged?8000:3000;
            bool bridge=false,repeated=false;
            int touches=0;bool apart=false;
            float maxOpen=0,closestSurface=float.PositiveInfinity;
            float maxStep=0,maxBend=0;
            Vector3 lp=left.position,rp=right.position,lv=Vector3.zero,rv=Vector3.zero;
            for(int j=-21;j<span*30/1000+35;j++){
                float t=j*dt;
                SamplePose(dt);
                if(j>=0){
                    var f=AudioTest(1,1,t,(int)(t*1000),"这一封信",span);
                    if(staged){f.Live=f.Scripted=f.Hold=true;f.Pick=id;f.Phase=1;f.Beat="平静中";f.ExpressionId=38;}
                    if(id==627){
                        f.Text="我们来看看这份清单，先确认收件人的名字和地址，再对照一下信封上的邮编，最后检查邮票是不是贴好。";
                        f.Beat="解释中";f.LoopLimit=2;
                    }
                    if(id==41){f.Text="嗨，欢迎回来！";f.Beat="问候中";f.ExpressionId=29;f.LoopLimit=2;}
                    d.Tick(t,f);
                    if(j==0&&!staged){
                        d.Emotion=id==136?"shy":id==178?"thinking":id==99?"excited":"happy";
                        d.FaceId=id==136?59:id==178?77:28;
                        d.ReviewVariant(cue);
                        if(!d.Plan(new SpeechIntent(cue.Tag,d.Emotion),id==13?"耶！":"这一封信",3000,0,!cue.MouthOK))
                            throw new Exception("play "+id+" "+d.LastDrop);
                        if(d.ActionId!=id)throw new Exception("wrong variant "+id+" got "+d.ActionId);
                    }
                    if(!cue.MouthOK)d.Speaking=false;
                }
                expression.SetSpeech(d);
                if(staged&&j==12&&d.ActionId!=id)throw new Exception("stage selection "+id+" "+d.LastDrop);
                if(staged&&d.StageName.StartsWith("回接"))bridge=true;
                    if(staged&&bridge&&d.StageName=="正向循环 2")repeated=true;
                if(id==627&&d.StageName=="原生循环 2")repeated=true;
                bool talk=d.Speaking;
                expression.Step(dt,0,Vector2.zero,"",talk?"A":"",talk?.55f:0,dt,blend);
                SeatBackMount();cuffs.FitArms();FitGrip();spring.Step(dt,expression.Leisure,-1,null,-1);
                if(!cardigan)cuffs.Simulate(dt);SkirtStep(dt);
                if(j>=0){
                    if(j==0){l=left.position;r=right.position;}
                if(id==136&&d.StageName.StartsWith("正向循环")){
                    float space=Vector3.Distance(Bone("人指３.L").position,Bone("人指３.R").position);
                    // The third joint is not the padded fingertip. On the knit rig
                    // it sits about 2 mm nearer to the centre at real contact.
                    // Guard the joint envelope and test both posed glove surfaces.
                    float unit=Model.TransformVector(Vector3.right).magnitude;
                    if(float.IsNaN(space)||float.IsInfinity(space)||!(unit>0))throw new Exception($"invalid tap pose {j}");
                    space/=unit;
                    if(space<(cardigan?.027f:.031f)||space>.105f)throw new Exception($"index spacing {j} {space}");
                    if(space<=.045f){
                        var normal=(Bone("腕.L").position-Bone("腕.R").position).normalized;
                        var centre=(Bone("人指３.L").position+Bone("人指３.R").position)*.5f;
                        var gloves=Gloves;
                        float surface=-Mathf.Max(
                            gloves.Separation(SpeechSurface.Part.Left,gloves,SpeechSurface.Part.Right,centre,normal),
                            gloves.Separation(SpeechSurface.Part.Right,gloves,SpeechSurface.Part.Left,centre,-normal))/unit;
                        if(float.IsNaN(surface)||float.IsInfinity(surface)||surface<.0001f)throw new Exception($"finger surface crossing {j} {surface}");
                        closestSurface=Mathf.Min(closestSurface,surface);
                    }
                    if(space>.048f)apart=true;
                    if(apart&&space<.040f){touches++;apart=false;}
                    maxOpen=Mathf.Max(maxOpen,space);
                }
                    Vector3 dl=left.position-lp,dr=right.position-rp;
                    if(j>1){
                        maxStep=Mathf.Max(maxStep,Mathf.Max(dl.magnitude,dr.magnitude));
                        maxBend=Mathf.Max(maxBend,Mathf.Max((dl-lv).magnitude,(dr-rv).magnitude));
                    }
                    lp=left.position;rp=right.position;lv=dl;rv=dr;
                    travel=Mathf.Max(travel,Mathf.Max((left.position-l).magnitude,(right.position-r).magnitude));
                    jump=Mathf.Max(jump,Quaternion.Angle(prev,arm.localRotation));
                    peak=Mathf.Max(peak,d.ActionWeight);
                    if(talk){
                        lip=Mathf.Max(lip,Mathf.Max(amount("ワ"),amount("口角上げ"),amount("にやり"),amount("∧")));
                        open=Mathf.Max(open,amount("あ"));
                    }
                }
                prev=arm.localRotation;
                if(metrics&&j%60==0)yield return null;
                if(!metrics&&(staged&&(j==103||j==133||j==175||j==218)||j==9||j==21||j==31||j==42||j==56||j==76||j==120)){
                    // Unity updates skinned meshes once per rendered frame.
                    yield return null;
                    cam.Render();RenderTexture.active=rt;pic.ReadPixels(new Rect(0,0,360,460),0,0);
                    pic.Apply();RenderTexture.active=null;
                    File.WriteAllBytes(Path.Combine(path,id+"_"+j+".jpg"),pic.EncodeToJPG(94));
                }
            }
            if(id==136){
                Debug.Log($"DQA TAP contacts={touches} peak={maxOpen*1000:F2} surface={closestSurface*1000:F3}mm");
                if(closestSurface>.004f)throw new Exception($"missing glove contact {closestSurface}");
                if(touches<4||maxOpen<.061f)throw new Exception("missing index tap");
            }
            if((id==24||id==41||id==117||id==152||id==154||id==287||id==627)&&!repeated)throw new Exception("no repeat "+id);
            if(peak<.65f||lip>1||d.ActionWeight>.001f||float.IsNaN(travel)||float.IsNaN(jump))throw new Exception("invalid gesture "+id);
            Debug.Log($"DQA WRIST {id} travel={maxStep*1000:F2} delta={maxBend*1000:F2}");
            Debug.Log($"DQA BODY {id} peak={peak:F2} jump={jump:F2} hand={travel:F3} leak={lip:F2} vowel={open:F2} return={d.ActionWeight:F2}");
            yield return null;
        }
        Debug.Log("DQA END");
        Application.Quit();
    }
}
