using System;
using UnityEngine;

// A small, independent shuffle bag. The body director and idle queue must
// not change just because a different facial preset was consumed.
internal sealed class RestPortrait {
    readonly int[] bag={24,31,37,38,42,43,44};
    readonly System.Random rng=new System.Random();
    int remaining,prior=-1;
    internal int From=38, To=38;
    internal float Mix=1, Weight;
    float wait,span,phase;
    int Draw(){
        if(remaining==0)remaining=bag.Length;
        int index=rng.Next(remaining);
        if(remaining>1&&bag[index]==To)index=(index+1)%remaining;
        int next=bag[index];
        bag[index]=bag[--remaining];bag[remaining]=next;
        return next;
    }
    internal void Clear(){prior=-1;Weight=phase=wait=0;Mix=1;}
    internal void Tick(float dt,bool allowed,int key){
        phase=Mathf.MoveTowards(phase,allowed?1:0,dt/(allowed?.83f:.43f));
        Weight=Mathf.SmoothStep(0,1,phase);
        if(!allowed){if(phase<=0)prior=-1;return;}
        wait-=dt;
        // Enter one mood at the start of a clip and keep it through its
        // release. In quiet standing change only after several breaths.
        if(Mix>=1&&(prior<0||(key>0&&prior!=key)||(key==0&&wait<=0))){
            From=To;To=Draw();Mix=0;
            span=.82f+.57f*(float)rng.NextDouble();
            wait=span+4.8f+4.1f*(float)rng.NextDouble();
        }
        prior=key;
        Mix=Mathf.Min(1,Mix+dt/Mathf.Max(span,.1f));
    }
    internal float Blend=>Mathf.SmoothStep(0,1,Mix);
    internal Vector3 Detail(Vector3 v,Vector3[] values){
        return Weight<=0?v:Vector3.Lerp(v,Vector3.Lerp(values[From],values[To],Blend),Weight);
    }
}

// Only used at a semantic boundary, never in the per-frame path.
// The model supplies the beat, the gesture supplies the context, and
// first-person phrases refine close neighbours in the same family.
internal static class SpeechPortrait {
    internal static bool Safe(int id)=>id>=0&&id<84&&id!=10&&id!=11;
    internal static int Select(string words,string reading,SpeechIntent intent,int key,int proposed,int last){
        string beat=reading.Length>=2?reading.Substring(0,2):"";
        string tone=intent.Tone,tag=intent.Tag;
        bool strong=intent.Intensity=="strong",light=intent.Intensity=="light";
        bool Has(params string[] tokens){
            foreach(string token in tokens)if(words.IndexOf(token,StringComparison.Ordinal)>=0)return true;
            return false;
        }
        int Pick(params int[] choices){
            // Keep a compatible, explicit plan. Rotate close neighbours
            // on successive replies, never on every audio callback.
            int slot=Array.IndexOf(choices,proposed);
            if(slot<0)slot=0;
            return choices[slot]==last?choices[(slot+1)%choices.Length]:choices[slot];
        }
        // Never mimic somebody else's distress during reassurance.
        if(Has("我相信你","咱们慢慢","慢慢试","我陪着你","有我在呢")&&(beat=="认同"||beat=="安慰"||beat=="倾听"))
            return beat=="安慰"?57:Pick(60,25);
        if(beat=="安慰"||tag=="comfort"||key==287&&beat=="倾听")
            return Has("已经没事了","好多了","松了口气","放心啦")?63:57;
        if(beat=="倾听")return Pick(58,16,37);
        if(beat=="道歉")return Has("真的很抱歉","很对不起")?52:Pick(32,57,33);
        if(Has("我不开心","我有点失落","我高兴不起来"))return Pick(51,57);
        if(Has("我不生气","我没生气","我不害怕","我不紧张","我没事","我不难过","我不怕"))return Pick(63,60,49);
        if(Has("别害怕","别紧张","不用担心","别难过","别怕","别伤心","不要怕","别生气","不要担心"))return Pick(60,57);
        if(Has("松了口气","虚惊一场","总算放心","终于放心","还好没事"))return 63;
        // Intense/special poses require a literal cue, not a generic mood.
        if(Has("我疼得","我痛得","我好痛","疼死我","我好疼"))return 40;
        if(Has("我有点疼","我有点痛","嘶，好疼","哎哟","我摔疼"))return 39;
        if(Has("吓坏我","吓死我","我吓得","我吓坏"))return Pick(0,13);
        if(Has("吓我一跳","我慌了","我慌得"))return Pick(13,12);
        if(Has("我好害怕","我好怕","我害怕极了"))return Pick(12,0);
        if(Has("我有点怕","我害怕","我有点害怕"))return 1;
        if(Has("我来警戒","我会守住","我来掩护"))return Pick(26,41);
        if(Has("我准备好防守","我来守护","我来保护你"))return Pick(41,26);
        if(Has("我冲过去","我飞奔","我全速","我跑得气喘"))return Pick(65,45);
        if(Has("我得赶路","我得快走","我跑过来","我赶过去"))return Pick(64,45);
        if(Has("我头晕","我晕了","我晕乎乎","天旋地转")||tone=="dizzy"||key==65)return Pick(82,46);
        if(Has("我才不在乎","我懒得理"))return 20;
        if(Has("我可看不上","我瞧不上"))return 18;
        if(Has("我鄙视","我最看不起"))return 21;
        if(Has("我才不屑","我不屑"))return 23;
        if(Has("我绝不允许","休想伤害","我不会放过"))return 79;
        if(Has("我气炸了","气死我了","我气得发抖"))return 7;
        if(Has("我真的生气","我可要生气","我很生气"))return Pick(5,6,2);
        if(Has("我瞪着","我瞪你"))return 6;
        if(Has("我气得闭","我忍住怒气","气得我闭"))return 3;
        if(Has("我很恼火","我快气死","我火大"))return 8;
        if(Has("我才没有","才不是呢","我吃醋了")||tone=="jealous")return Pick(80,81);
        if(Has("我好心痛","我悲痛","我心都碎了"))return 55;
        if(Has("我忍住眼泪","我不敢看","我想哭了"))return 54;
        if(Has("我好伤心","我真难过","我很难过"))return Pick(56,53,52);
        if(Has("我惊呆了","我简直不敢相信","天哪！"))return Pick(69,70);
        if(Has("我没听错吧","这不可能吧","这不对劲"))return 74;
        if(Has("我偷偷笑","嘿嘿","骗你的","逗你的")||beat=="坏笑")return Pick(14,15);
        if(Has("哈哈哈","笑死我","笑得肚子疼")||tag=="laugh_big")return Pick(35,34);
        if(Has("晚安","做个好梦","早点休息")&&(key==41||tone=="sleepy"||beat=="平静"))return Pick(44,49,60);
        if(beat=="问候"||beat=="告别"||tag=="wave_hello"||tag=="wave_bye"){
            if(Has("晚安","好梦","早点休息"))return Pick(44,49,60);
            if(Has("舍不得","想你了","会想你"))return Pick(25,57);
            if(beat=="告别"||tag=="wave_bye")return Pick(60,61,25);
            return strong?Pick(28,62,27):Pick(29,61,62);
        }
        switch(beat){
        case "感谢":return strong?Pick(62,25,28):Pick(60,25,61);
        case "介绍":return Pick(60,29,17);
        case "认同":return Pick(60,29,61);
        case "俏皮":case "玩笑":return Pick(30,14,15,62);
        case "倾诉":case "难过":return Pick(51,52,57);
        case "伤心":return strong?Pick(56,53):Pick(53,52,51);
        case "严肃":return Pick(58,19);
        case "拒绝":return strong?Pick(58,4):Pick(32,58,9);
        case "担心":case "担忧":return Pick(83,33,32);
        case "苦恼":return Pick(33,32,83);
        case "无奈":return Pick(32,36,33);
        case "恼怒":return strong?Pick(8,2):Pick(4,9);
        case "生气":return light?Pick(4,9):Pick(2,8);
        case "好奇":return key==175?Pick(48,47):Pick(47,48,73);
        case "惊讶":return strong?Pick(68,67):light?Pick(73,66,71):Pick(67,71,72,66);
        case "自信":return Pick(17,22);
        case "得意":return Pick(22,17,14);
        case "强调":case "解释":
            if(key==178||tag=="think")return Pick(76,77,78);
            if(Has("小心","仔细看","留意"))return 16;
            if(Has("暖暖","像极了","好可爱","美极了","软乎乎","甜甜的"))return Pick(61,29,60);
            if(Has("别着急","慢慢来","很简单"))return Pick(60,61);
            if(key==208||key==24||key==25)return Pick(17,60,38);
            return beat=="强调"?Pick(17,19,58):Pick(38,37,60,43);
        }
        if(tag=="laugh"||tag=="laugh_soft"||(key==62||key==616)&&(tone=="happy"||tone=="excited"))return Pick(34,30,27);
        if(tag=="lean_relax"||Has("放松一下","歇一会儿"))return Pick(49,44);
        if(beat=="困倦"||tone=="sleepy")return strong||key==7?Pick(50,36):Pick(36,49,44);
        if(beat=="害羞"||tone=="shy")return key==136?59:Pick(59,25);
        if(beat=="思考"||tone=="thinking")return Has("闭上眼","静静想")?Pick(75,76):Pick(77,78,76,75);
        if(beat=="庆祝"||beat=="激动"||tone=="excited")return Pick(28,27,62);
        if(beat=="开心"||beat=="愉快"||tone=="happy")return key==99||key==222?Pick(62,28,30):Pick(29,61,28,62);
        if(tone=="angry")return strong?Pick(2,8):Pick(4,9);
        if(tone=="nervous")return Pick(83,32,33);
        if(tone=="sad_soft"||tone=="sad")return strong?Pick(53,56):Pick(57,51,52);
        if(tone=="confused")return Pick(47,48);
        if(tone=="surprised")return strong?Pick(68,67):Pick(73,71,72,66);
        if(tone=="proud")return Pick(17,22);
        if(key==289||tag=="touch")return Pick(25,60);
        if(key==68)return Pick(83,58);
        if(key==178)return Pick(77,78);
        if(key==4||key==37)return Pick(49,44);
        if(beat=="平静"||key==139)return Pick(38,37,31,43,42,24);
        return Safe(proposed)?proposed:-1;
    }
}
