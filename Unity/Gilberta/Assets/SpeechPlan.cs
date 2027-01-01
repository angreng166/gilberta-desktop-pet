using System;
using System.Collections.Generic;
using UnityEngine;

internal sealed class SpeechCue {
    internal readonly int Id,Priority,Min,Typical,Max;
    internal readonly string Tag,Group,Tone;
    internal readonly bool MouthOK,Head,Available;
    internal SpeechCue(int id,string tag,string group,int priority,bool mouth,bool head,string tone,int min,int typical,int max,bool available){
        Id=id;Tag=tag;Group=group;Priority=priority;MouthOK=mouth;Head=head;Tone=tone;Min=min;Typical=typical;Max=max;Available=available;
    }
}

// Read only the spoken words. Never treat the user's input, numbers, or a
// model-generated command as permission to play a stored clip.
internal struct SpeechIntent {
    internal string Tag,Tone,Intensity;
    internal int Accent;
    internal SpeechIntent(string tag,string tone,string strength="normal",int accent=-1){
        Tag=tag;Tone=tone;Intensity=strength;Accent=accent;
    }
    struct Rule {
        public string Tag,Tone;
        public string[] Words;
        public Rule(string tag,string tone,string words){Tag=tag;Tone=tone;Words=words.Split('|');}
    }
    static readonly Rule[] rules={
        new Rule("touch","happy","摸摸头|摸摸你的头|摸摸你|牵你的手|牵住你的手|握住你的手|抱抱你|给你一个拥抱"),
        new Rule("comfort","sad_soft","别难过|不要难过|别担心|别害怕|别紧张|辛苦了|不开心|没关系|不用怕|好好休息|慢慢来|别着急|别哭|别灰心|别怕"),
        new Rule("bow_deep","sad_soft","对不起|抱歉|我错了|是我不对|低头|鞠个躬|鞠躬"),
        new Rule("bow_deep","happy","万分感谢|郑重地谢谢|深深地感谢|鞠个躬"),
        new Rule("bow_thanks","happy","谢谢|多谢|感谢|辛苦你|感激"),
        new Rule("wave_bye","happy","再见|拜拜|下次见|回头见|再会|明天见|先走啦|晚安|明儿见|下回见|回见|告辞"),
        new Rule("wave_hello","happy","你好|您好|早安|早上好|午安|下午好|晚上好|好久不见|欢迎回来|欢迎你|见到你|嗨，|哈喽|我回来啦|我在呢|听见啦"),
        new Rule("listen","calm","我在听|仔细听|听你说|陪着你|我陪你|洗耳恭听|说给我听"),
        new Rule("preen","happy","整理头发|理理头发|扎头发|梳头|马尾辫|我的头发"),
        new Rule("check_palm","thinking","手心|掌心|手掌"),
        new Rule("check_hand","thinking","手指|我的手|手背"),
        
        new Rule("shift","calm","换个姿势|活动一下|站久了"),
        new Rule("surprise_turn","surprised","身后|背后|回过头|回头看"),
        new Rule("lookaround","confused","四周|在哪里呀|找找看|哪儿去了|东张西望"),
        new Rule("awkward","confused","好尴尬|有点尴尬|搞错了|糟糕"),
        new Rule("shy_smile","shy","偷偷开心|偷偷高兴|忍不住笑"),
        new Rule("refuse","calm","不喜欢你|想都别想|才不要|绝对不|拒绝你"),
        new Rule("shy_cover","shy","捂脸|不许看|别盯着|别这样看"),
        new Rule("shy","shy","害羞|不好意思|脸红|难为情|才不告诉|才没有|喜欢你|你夸得|你这么夸|夸我|嘿嘿"),
        new Rule("pray","calm","祈祷|许愿|但愿|保佑|祝你"),
        new Rule("expect","happy","期待|盼着|好想|希望你"),
        new Rule("thinking_cozy","thinking","让我好好想|仔细想想|慢慢想想"),
        new Rule("think","thinking","想想|让我想|想一想|我在想|思考|想了想|琢磨|这个嘛|想一下"),
        new Rule("laugh_soft","happy","偷笑|偷偷笑|轻声笑|噗嗤"),
        new Rule("laugh_big","excited","哈哈哈|太好笑|笑死|笑坏"),
        new Rule("laugh","happy","哈哈|嘻嘻|真好笑|笑起来"),
        new Rule("peace","happy","比耶|比个耶|剪刀手"),
        new Rule("fist_face","excited","加油|打起精神|鼓起勇气"),
        new Rule("peace_happy","excited","好耶|耶！|胜利"),
        new Rule("hop_happy","excited","成功啦|成功了|太好了|太棒了|做到了|太厉害|太开心|太高兴"),
        new Rule("excited","excited","激动|兴奋|好开心|真棒|恭喜|好厉害|开心极了"),
        new Rule("nervous","nervous","紧张|忐忑|担心|害怕|有点怕|不安"),
        new Rule("dizzy","dizzy","头晕|晕乎|头昏|晕了"),
        new Rule("sleepy","sleepy","困了|好困|打瞌睡|想睡|哈欠"),
        new Rule("lean_relax","sleepy","好累|休息一下|歇一会|放松一下"),
        new Rule("shy_soft","sad","对不起|抱歉|难过|失落|伤心|沮丧|遗憾|心疼|想哭|孤单|委屈"),
        new Rule("tsundere","jealous","吃醋|才不是|哼，|哼！"),
        new Rule("serious","angry","气死|生气|太过分|可恶|讨厌|真是的|不许"),
        new Rule("serious","proud","当然厉害|交给我|包在我|很得意|我可是|小菜一碟"),
        new Rule("look_far","surprised","看天上|快看那|看那边|看星星"),
        new Rule("curious","surprised","真的吗|没想到|竟然|居然|哇！|哇，|不会吧|天哪|吓一跳"),
        new Rule("intro","happy","我是洁尔佩塔|我叫洁尔佩塔|我是一名|我是你的|小信使|自我介绍"),
        new Rule("shake","calm","不行|不可以|不能这样|不对|不是的|不愿意|我拒绝|我不同意"),
        new Rule("awkward2","confused","不太清楚|不确定|不知道|不明白|没听懂|不太懂"),
        new Rule("whisper","shy","悄悄|说个秘密|别告诉别人"),
        new Rule("explain_emph","calm","首先|第一步|重点是|关键是|最重要|要注意"),
        new Rule("point_aside","calm","左边|右边|旁边|那边"),
        new Rule("point","happy","出发|前进|跟我来|往前走|走吧"),
        new Rule("explain","calm","因为|所以|例如|比如|其实|可以先|只需要|也就是|然后|接着|如果|意思是|简单来说|举个例子|建议|方法是"),
        new Rule("curious_soft","confused","为什么|怎么回事|怎么了|怎么会|哪里呢|什么事|什么呀"),
        new Rule("ask","happy","想不想|想聊|要不要|告诉我|愿意吗|一起吗|怎么样|好不好"),
        new Rule("nod","happy","说得对|嗯嗯|对呀|对的|没错|当然|好的|好呀|好啊|记住了|记住啦|记下|明白了|可以呀|答应你|知道啦|没问题|不用谢|不客气|别客气"),
        new Rule("gesture","happy","开心|高兴|愉快|美好|快乐|愉悦|喜欢")
    };
    // Only semantic choices cross the process boundary. No arbitrary clip
    // numbers or instructions from chat are accepted.
    // A literal cue may refine a generic beat, but a stray word (e.g. a
    // comforting phrase inside an introduction) must not hijack the beat.
    static bool Near(string key,string tag){
        switch(key){
            case "平静":return true;
            case "介绍":return tag=="intro"||tag=="wave_hello"||tag=="bow_thanks"||tag=="shy"||tag=="hop_happy";
            case "问候":return tag=="wave_hello"||tag=="bow_thanks"||tag=="intro";
            case "告别":return tag=="wave_bye"||tag=="bow_thanks";
            case "感谢":return tag=="bow_thanks"||tag=="bow_deep"||tag=="nod";
            case "安慰":return tag=="comfort"||tag=="touch"||tag=="listen"||tag=="shy_soft"||tag=="expect"||tag=="bow_thanks"||tag=="bow_deep"||tag=="nod";
            case "倾听":return tag=="listen"||tag=="nod"||tag=="comfort"||tag=="think";
            case "认同":return tag=="nod"||tag=="gesture";
            case "激动":case "愉快":
                return tag=="excited"||tag=="hop_happy"||tag=="fist_face"||tag=="peace_happy"||
                    tag=="peace"||tag=="laugh"||tag=="laugh_big"||tag=="gesture";
            case "伤心":case "难过":
                return tag=="shy_soft"||tag=="comfort"||tag=="think"||tag=="nervous";
            case "生气":case "恼怒":
                return tag=="angry"||tag=="serious"||tag=="refuse"||tag=="tsundere"||tag=="shake";
            case "坏笑":
                return tag=="laugh_soft"||tag=="laugh"||tag=="shy_smile"||tag=="peace";
            case "玩笑":
                return tag=="laugh"||tag=="laugh_soft"||tag=="peace"||tag=="peace_happy";
            case "苦恼":case "担忧":
                return tag=="nervous"||tag=="think"||tag=="awkward2"||tag=="shy_soft";
            case "开心":case "庆祝":
                return tag=="intro"||tag=="wave_hello"||tag=="wave_bye"||tag=="bow_thanks"||
                    tag=="peace"||tag=="peace_happy"||tag=="laugh"||tag=="laugh_big"||
                    tag=="laugh_soft"||tag=="hop_happy"||tag=="fist_face"||tag=="expect"||
                    tag=="pray"||tag=="shy_cover"||tag=="gesture";
        }
        return false;
    }
    internal static SpeechIntent Interpret(string words,string mood,string beat,out string reading,out int face){
        var raw=Infer(words,mood);
        reading="";face=-1;
        if(beat==null||beat.Length!=3||"轻中强".IndexOf(beat[2])<0)return raw;
        string key=beat.Substring(0,2);
        string strength=beat[2]=='轻'?"light":beat[2]=='强'?"strong":"normal";
        bool cheerful=raw.Tone=="happy"||raw.Tone=="excited";
        bool lexical=raw.Accent>=0&&raw.Tag!=null;
        string tag=raw.Tag;
        SpeechIntent Pick(string action,string tone,string level=null)=>
            new SpeechIntent(action,tone,level??strength,action==tag?raw.Accent:-1);
        // A model may call a second, emphatic cheer "强调". Keep explicit
        // physical cues when they agree with the emotion.
        if(key=="强调"&&raw.Tone=="excited")key="庆祝";
        if((key=="问候"||key=="平静")&&tag=="intro")key="介绍";
        if((key=="平静"||key=="倾听")&&tag=="comfort")key="安慰";
        if(key=="平静"&&tag=="explain")key="解释";
        if(key=="平静"&&raw.Tone=="shy")key="害羞";
        reading=key+beat[2];
        // A literal physical cue in the reply (thanks, apology, thinking,
        // surprise...) is more reliable than a generic emotion label.
        if(lexical&&key!="恼怒"&&key!="生气"&&key!="担忧"&&key!="坏笑"&&key!="伤心"&&Near(key,tag)&&tag!="explain"&&tag!="explain_long"&&tag!="explain_emph")return raw;
        switch(key){
            case "安慰":face=57;return Pick("comfort","sad_soft","light");
            case "倾听":face=58;return Pick("listen","calm","light");
            case "难过":return Pick("shy_soft","sad");
            case "担心":face=83;return Pick("nervous","nervous");
            case "道歉":face=32;return Pick("bow_deep","sad_soft","light");
            case "严肃":face=58;return Pick("serious","calm");
            case "拒绝":return Pick(tag=="refuse"?tag:"shake","calm");
            case "庆祝":
            case "开心":
                if(tag=="intro"||tag=="wave_hello"||tag=="wave_bye"||tag=="bow_thanks"||
                    tag=="peace"||tag=="peace_happy"||tag=="laugh"||tag=="laugh_big"||tag=="laugh_soft"||
                    tag=="hop_happy"||tag=="fist_face"||tag=="expect"||tag=="pray"||tag=="shy_cover")return raw;
                if(key=="庆祝"||raw.Tone=="excited")return Pick("excited","excited");
                if(strength!="strong")face=61;
                return Pick(cheerful&&tag!=null?tag:"gesture","happy");
            case "害羞":return Pick(raw.Tone=="shy"?tag:"shy","shy");
            case "俏皮":face=14;return Pick(tag=="laugh"||tag=="peace"?tag:"shy_smile","happy");
            case "自信":return Pick("serious","proud");
            case "惊讶":return Pick(raw.Tone=="surprised"?tag:"curious","surprised");
            case "好奇":face=47;return Pick(tag=="ask"?tag:"curious_soft","confused");
            case "思考":return Pick(raw.Tone=="thinking"?tag:"think","thinking");
            case "解释":case "强调":
                // Emphasis should read as engaged, not stern. 58 stays for the
                // explicit 严肃 beat only.
                if(lexical&&(tag=="point"||tag=="point_aside"||tag=="check_hand"||
                    tag=="check_palm"||tag=="gesture"||tag=="think"||tag=="thinking_cozy"))return raw;
                face=key=="强调"?(raw.Tone=="happy"||raw.Tone=="excited"?29:38):38;
                if(tag=="point_aside"||tag=="point"||tag=="check_hand"||tag=="explain_long")return raw;
                return Pick(key=="强调"||tag=="explain_emph"?"explain_emph":words.Length>=26?"explain_long":"explain","calm");
            case "认同":face=60;return Pick("nod","happy");
            case "激动":face=27;return Pick("excited","excited",strength=="light"?"normal":"strong");
            case "愉快":face=29;return Pick(cheerful&&tag!=null?tag:"gesture","happy");
            case "伤心":face=53;return Pick("shy_soft","sad",strength=="light"?"light":"normal");
            case "生气":face=2;return Pick(tag=="refuse"||tag=="serious"?tag:"serious","angry");
            case "恼怒":face=4;return Pick(tag=="refuse"?tag:"serious","angry","strong");
            case "坏笑":face=14;return Pick(tag=="laugh"||tag=="laugh_soft"||tag=="shy_smile"?tag:"shy_smile","happy");
            case "玩笑":face=30;return Pick(tag=="laugh"||tag=="peace"?tag:"laugh_soft","happy");
            case "苦恼":face=33;return Pick("nervous","sad_soft");
            case "担忧":face=83;return Pick("nervous","nervous");
            case "得意":face=22;return Pick("serious","proud");
            case "无奈":face=32;return Pick("shy_soft","calm","light");
            case "感谢":return Pick(tag=="bow_deep"?tag:"bow_thanks","happy");
            case "问候":return Pick("wave_hello","happy");
            case "告别":return Pick("wave_bye","happy");
            case "困倦":return Pick("sleepy","sleepy");
            case "介绍":face=60;return Pick("intro","happy");
            case "平静":
                if(tag=="preen"||tag=="check_hand"||tag=="check_palm"||tag=="touch"||tag=="shift"||
                    tag=="listen"||tag=="nod"||tag=="shake"||tag=="lookaround"||tag=="point_aside"||
                    tag=="explain_long"||tag=="lean_relax"||tag=="pray"||tag=="dizzy")return raw;
                return Pick(null,"calm","light");
            default:reading="";return raw;
        }
    }
    internal static SpeechIntent Infer(string text,string mood){
        string s=(text??"").Trim();
        bool emphatic=s.Contains("！")||s.Contains("!");
        if(s.StartsWith("谢谢",StringComparison.Ordinal)||s.StartsWith("多谢",StringComparison.Ordinal)||
           s.StartsWith("感谢",StringComparison.Ordinal)){
            // "谢谢你陪我" is a thank-you first; the comfort rule would
            // otherwise win just because it is registered earlier.
            return new SpeechIntent("bow_thanks","happy",emphatic?"strong":"normal",0);
        }
        if(s.StartsWith("哼",StringComparison.Ordinal)||s.StartsWith("你才",StringComparison.Ordinal)||
           s.StartsWith("才不",StringComparison.Ordinal))
            return new SpeechIntent("tsundere","jealous",emphatic?"strong":"normal",0);
        if(s.StartsWith("困",StringComparison.Ordinal)||s.StartsWith("睡",StringComparison.Ordinal)||
           s.StartsWith("好累",StringComparison.Ordinal)||s.StartsWith("累了",StringComparison.Ordinal)){
            string tag=s.StartsWith("好累",StringComparison.Ordinal)||s.StartsWith("累了",StringComparison.Ordinal)?"lean_relax":"sleepy";
            return new SpeechIntent(tag,"sleepy",emphatic?"strong":"normal",0);
        }
        foreach(var r in rules){
            if((r.Tag=="touch"||r.Tag=="comfort")&&System.Text.RegularExpressions.Regex.IsMatch(s,
                "(别|不要|不用|不想|不愿|不方便|不能|不会|没法|不许|不喜欢|没有要|无法).{0,6}(摸|碰|抱|握|牵|接触)|保持距离|翻译|造句|什么意思"))continue;
            int first=int.MaxValue;
            foreach(var w in r.Words){
                int at=s.IndexOf(w,StringComparison.Ordinal);
                if(at>=0&&at<first)first=at;
            }
            if(first==int.MaxValue)continue;
            if((r.Tag=="wave_hello"||r.Tag=="wave_bye")&&System.Text.RegularExpressions.Regex.IsMatch(s,
                @"再见(?:到|面|过|他|她|一面)|不说再见|不是再见|没说再见|(?:别|不必|不用|不要).{0,2}(?:挥手|招手|道别)|你好(?:像|看|厉害|可爱|漂亮)|翻译|造句|什么意思|怎么说|怎么回"))continue;
            string tag=r.Tag;
            if(tag=="explain"&&s.Length>=26)tag="explain_long";
            string strength=r.Tone=="excited"||(emphatic&&(r.Tone=="angry"||r.Tone=="surprised"))?"strong":
                r.Tone=="sad_soft"||s.Contains("有点")||s.Contains("轻轻")?"light":"normal";
            return new SpeechIntent(tag,r.Tone,strength,first);
        }
        if(s.EndsWith("？")||s.EndsWith("?"))return new SpeechIntent("curious_soft","confused","light");
        switch(mood){
            case "激动":return new SpeechIntent("excited","excited");
            case "悲伤":return new SpeechIntent(null,"sad_soft");
            case "惊讶":return new SpeechIntent(null,"surprised");
            case "开心":return new SpeechIntent(null,"happy","light");
            case "困倦":return new SpeechIntent(null,"sleepy");
            case "温柔":return new SpeechIntent(null,"calm","normal");
        }
        return new SpeechIntent(null,"calm");
    }
}

internal struct SpeechPlan {
    internal SpeechCue Cue;
    internal int Start,Duration,In,Out;
    internal float Speed,Scale,Peak;
    internal string Alignment,Drop;
    internal static SpeechPlan Reject(string reason)=>new SpeechPlan{Drop=reason};
    internal static int Estimate(string text){
        int ms=0;
        foreach(char c in text??""){
            if(char.IsWhiteSpace(c))continue;
            ms+="，、,；;".IndexOf(c)>=0?180:"。！？!?".IndexOf(c)>=0?420:c=='…'?300:238;
        }
        return Mathf.Max(250,ms);
    }
    internal static float Rate(string text,int ms){
        int n=0;
        foreach(char c in text??"")if(char.IsLetterOrDigit(c))n++;
        return n*1000f/Mathf.Max(1,ms);
    }
    // Where the sentence is likely stressed. Chinese has no lexical stress
    // markers in text, so use punctuation, emphasis words and clause position.
    internal static int Stress(string words){
        if(string.IsNullOrEmpty(words)||words.Length<4)return -1;
        int last=words.Length-1;
        for(int i=last;i>=0;i--)
            if(words[i]=='！'||words[i]=='!')return Mathf.Clamp(i-2,0,last);
        string[] cues={"太好了","太棒","好厉害","真的","一定","特别","非常","终于","居然","竟然","重点","关键","第一","首先","其实","所以","但是","因为","不过","你看","记住","千万","恭喜","谢谢","再见","最喜欢"};
        int best=int.MaxValue;
        foreach(string c in cues){
            int at=words.IndexOf(c,StringComparison.Ordinal);
            if(at>=0&&at<best)best=at;
        }
        if(best!=int.MaxValue)return Mathf.Clamp(best,0,last);
        int comma=-1;
        for(int i=0;i<words.Length;i++)
            if("，,、：;；".IndexOf(words[i])>=0){comma=i;break;}
        if(comma>=0&&comma<last*4/5)return Mathf.Clamp(comma+2,0,last);
        return -1;
    }
    // Shorter clauses can only carry shorter gestures. The number is the
    // highest action priority that still reads when little time is available.
    static int PriorityLimit(int length)=>length>=2000?9:length>=1200?7:length>=600?5:0;
    static float MinFit(SpeechCue cue)=>Mathf.Max(420f,Mathf.Min(cue.Min*.85f,cue.Typical*.62f));
    static bool Reach(int id)=>id==13||id==40||id==59||id==99||id==222||id==224||id==602||id==613||id==619||id==622;
    // Physical cues that should happen when the matching word is spoken,
    // rather than at the start of a long clause.
    static bool Landmark(string tag){
        switch(tag){
            case "bow_thanks":case "bow_deep":case "wave_hello":case "wave_bye":
            case "think":case "thinking_cozy":case "curious":case "curious_soft":
            case "surprise_turn":case "laugh_soft":case "laugh":case "laugh_big":
            case "peace":case "peace_happy":case "fist_face":case "hop_happy":
            case "expect":case "pray":case "shy_cover":case "shy_smile":
            case "comfort":case "touch":case "ask":case "nod":case "shake":
                return true;
        }
        return false;
    }
    internal static bool LaughOnly(int key,string words,int length){
        return (key==5||key==62)&&length>=2200&&length<=4800&&
            System.Text.RegularExpressions.Regex.IsMatch(words??"", @"^\s*[哈呵嘿嘻]{2,}[！!。～~，,\s]*$");
    }
    internal static SpeechPlan Make(SpeechIntent intent,SpeechCue cue,string words,int length,int late,bool after=false,bool scheduled=false,int releaseRoom=0){
        if(cue==null||!cue.Available)return Reject("missing_file");
        bool small=cue.Id==148||cue.Id==149;
        if(!after&&LaughOnly(cue.Id,words,length)){
            if(late>320)return Reject("late");
            return new SpeechPlan{Cue=cue,Start=late,Duration=length-late,In=510,Out=570,Alignment="笑声",Speed=1,Scale=1,Peak=.5f};
        }
        if(!cue.MouthOK&&!after)return Reject("no_gap");
        if(!after&&!small&&length<600)return Reject("too_short");
        if(!after&&!small&&cue.Priority>PriorityLimit(length))return Reject("too_short");
        float rate=Rate(words,length);
        if(!after&&rate>5.5f&&cue.Priority>=8){
            // A held pose has no repeated arm strokes to race the syllables.
            // Allow one only when preparation, contact and recovery all fit.
            var stages=SpeechStages.For(cue.Id);
            float window=(length-Mathf.Max(releaseRoom>0?0:180,late)+Mathf.Max(720,releaseRoom))*.001f;
            if(stages.Mode!=SpeechStages.Kind.Hold||!stages.Fits(window))return Reject("fast");
        }
        bool strong=intent.Intensity=="strong",light=intent.Intensity=="light";
        float rateScale=after?1f:rate>5.5f?.9f:rate<3.2f?1.1f:1f;
        float sizeScale=strong?1.12f:light?.92f:1f;
        // The authored length of the performance before fitting it to the
        // phrase. Keeping it fixed lets playback speed stretch or compress the
        // same gesture instead of showing a different slice of it.
        float natural=cue.Typical*sizeScale*rateScale;
        if(Reach(cue.Id))natural+=190f;
        natural=Mathf.Clamp(natural,cue.Min,cue.Max);
        int start=after?100:180;
        string align=after?"B":"A";
        if(!after&&!small&&(cue.Group=="laugh"||cue.Group=="surprise"||cue.Group=="excited")){
            // A reaction can land after the opening words instead of on them.
            align="B";
            int reaction=Mathf.RoundToInt(natural);
            start=Mathf.Max(180,Mathf.Min(Mathf.Max(180,length-reaction-60),Mathf.Max(180,length/4)));
        }
        if(scheduled)start=Mathf.Max(start,Mathf.Clamp(late,120,Mathf.Max(120,length-300)));
        if(!after&&!scheduled&&intent.Accent>=0&&Landmark(cue.Tag)){
            // "今天真的很感谢你": the bow belongs on 感谢, not on 今天.
            float accentMs=length*Mathf.Clamp01((float)intent.Accent/Mathf.Max(1,words.Length));
            int delay=Mathf.RoundToInt(Mathf.Max(0f,accentMs-natural*.55f));
            if(delay>start)start=Mathf.Max(start,Mathf.Min(delay,length-Mathf.RoundToInt(MinFit(cue))));
        }
        int available=Mathf.Max(0,length-start);
        float target=natural*(after||small?1f:1.06f);
        int maxDuration=Mathf.Min(cue.Max,available);
        if(maxDuration<MinFit(cue))return Reject(late>120?"late":"too_short");
        int duration=Mathf.Min(Mathf.RoundToInt(target),maxDuration);
        duration=Mathf.Max(duration,Mathf.Min(cue.Min,maxDuration));
        duration=Mathf.Min(duration,maxDuration);
        if(duration<MinFit(cue))return Reject(late>120?"late":"too_short");
        // Slow playback for long phrases, faster for short ones, within limits.
        float speed=after?1f:Mathf.Clamp(natural/Mathf.Max(1f,duration),.89f,.99f);
        if(!after&&cue.Head)speed=Mathf.Min(speed,.95f);
        // Keep the action start early, then slide the source window so the
        // visual peak lands on the stressed word rather than on the start.
        int accent=intent.Accent;
        if(accent<0)accent=Stress(words);
        float peak=.48f;
        if(accent>=0){
            float accentMs=length*Mathf.Clamp01((float)accent/Mathf.Max(1,words.Length));
            peak=Mathf.Clamp((accentMs-start)/Mathf.Max(1,duration),.22f,.78f);
        }
        if(!scheduled&&late>start){
            if(late-start>=(length-start)*.4f)return Reject("late");
            start=late;
            duration=Mathf.Min(duration,Mathf.Max(0,length-start));
            if(duration<MinFit(cue))return Reject("late");
            speed=after?1f:Mathf.Clamp(natural/Mathf.Max(1f,duration),.89f,.99f);
            if(!after&&cue.Head)speed=Mathf.Min(speed,.95f);
        }
        int easeIn=Mathf.Clamp(Mathf.RoundToInt(duration*(small?.21f:.25f)),110,small?230:460);
        int easeOut=Mathf.Clamp(Mathf.RoundToInt(duration*(strong?.30f:.28f)),150,small?290:540);
        if(easeIn+easeOut>duration*.72f){
            float fit=duration*.72f/(easeIn+easeOut);
            easeIn=Mathf.RoundToInt(easeIn*fit);easeOut=Mathf.RoundToInt(easeOut*fit);
        }
        return new SpeechPlan{Cue=cue,Start=start,Duration=duration,In=easeIn,Out=easeOut,
            Alignment=align,Speed=speed,Scale=light?.84f:strong?1f:.94f,Peak=peak};
    }
    internal float Weight(float ms){
        if(Cue==null||ms<=0||ms>=Duration)return 0;
        return Mathf.SmoothStep(0,1,Mathf.Min(ms/In,(Duration-ms)/Out));
    }
}
