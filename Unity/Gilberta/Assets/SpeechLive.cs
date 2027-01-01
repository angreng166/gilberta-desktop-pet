using System;
using System.Collections;
using System.IO;
using UnityEngine;

public sealed partial class Gilberta {
    // Only for -petSandbox -petCheck -petUI -speechLive. The child service
    // uses a disposable chat history, local weights and no proactive turns.
    IEnumerator SpeechLive(){
        Switch(0);voice.Connect();StartCoroutine(WarmDirector());
        var dir=Path.Combine(Application.dataPath,"..","SpeechReview");
        Directory.CreateDirectory(dir);
        double Until(double seconds)=>Time.realtimeSinceStartupAsDouble+seconds;
        double timeout=Until(120);
        while(!voice.Online&&Time.realtimeSinceStartupAsDouble<timeout&&voice.Starting)yield return null;
        bool chatCheck=Array.IndexOf(Environment.GetCommandLineArgs(),"-speechChatCheck")>=0;
        if(!voice.Online||(voice.Brain!="9B"&&(chatCheck||voice.Brain!="4B"))){Debug.LogError("LIVE voice "+voice.Status);Application.Quit(2);yield break;}
        yield return new WaitForSecondsRealtime(3);
        tab=9;
        var questions=new[]{
            "请用一句话介绍你自己，先说我是洁尔佩塔。",
            "请开心地对我说一句“太好了，我就知道你一定可以做到的！”",
            "我比赛输了，很难受，能安慰我一句吗？",
            "嗯，谢谢你陪我。",
            "刚才你说错话了，认真道个歉。",
            "帮我分析一下先做哪一步比较好，要一步一步讲。",
            "我有个惊喜要告诉你，猜猜是什么。",
            "详细解释一下你刚才为什么这么做，分几步说。",
            "我今天有点难过，能抱抱我吗？",
            "你怎么这么笨啊，气死我了。",
            "我考了第一名！",
            "困死了，陪我休息一下。"
        };
        if(chatCheck)questions=new[]{
            "周六上午我要参加演讲比赛，有点紧张。",
            "先给我一句鼓励吧。",
            "再来一句。",
            "我记错了，比赛改到周日上午了。",
            "我刚才说比赛改到哪天了？"
        };
        Debug.Log("LIVE MODEL "+voice.Brain);
        int num=0,contextTurns=0;bool passed=true;
        foreach(var q in questions){
            num++;int old=voice.AudioFrame.Turn;
            double sent=Until(0);timeout=Until(65);
            draft=q;Submit();
            float peak=0,mouth=0,face=0,travel=0;
            int mouthShots=0;double lastMouth=-1;
            var left=Bone("手首.L");var right=Bone("手首.R");
            Vector3 l=left.position,r=right.position;
            bool started=false,captured=false,cut=false,context=false;
            while(Time.realtimeSinceStartupAsDouble<timeout){
                yield return null;
                var d=dialogueDirector;
                if(!started&&voice.AudioFrame.Turn>old&&d.Speaking){
                    started=true;
                    Debug.Log($"LIVE first {num} latency={Until(0)-sent:F2}s age={voice.AudioFrame.Elapsed}ms");
                }
                if(!started)continue;
                context|=d.Reading!="";
                peak=Mathf.Max(peak,d.ActionWeight);
                mouth=Mathf.Max(mouth,voice.Level);
                face=Mathf.Max(face,d.FaceWeight);
                travel=Mathf.Max(travel,Mathf.Max((left.position-l).magnitude,(right.position-r).magnitude));
                if(mouthShots<4&&voice.Level>.18f&&Time.realtimeSinceStartupAsDouble-lastMouth>.16){
                    lastMouth=Time.realtimeSinceStartupAsDouble;mouthShots++;
                    yield return new WaitForEndOfFrame();
                    Texture2D mouthImage=CapturePose();
                    File.WriteAllBytes(Path.Combine(dir,"mouth-"+num+"-"+mouthShots+".jpg"),mouthImage.EncodeToJPG(95));
                    Destroy(mouthImage);
                }
                if(!captured&&((num==1&&d.ActionTime>.54f&&d.ActionWeight>.65f)||(num==3&&d.TurnTime>.92f))){
                    captured=true;
                    yield return new WaitForEndOfFrame();
                    Texture2D image=CapturePose();
                    File.WriteAllBytes(Path.Combine(dir,num==1?"live.jpg":"live-care.jpg"),image.EncodeToJPG(95));
                    Destroy(image);
                }
                if(num==2&&!cut&&(d.ActionWeight>.68f||d.Elapsed>Math.Min(1.25f,voice.AudioFrame.Duration*.00061f))){cut=true;voice.StopSpeech();}
                if(!d.Active&&!voice.Busy)break;
            }
            if(chatCheck)Debug.Log("LIVE REPLY "+num+" "+voice.Reply);
            bool ok=started&&voice.Online&&mouth>.02f&&face>.5f&&!voice.Busy&&!dialogueDirector.Active&&(num!=2||cut);
            if(context)contextTurns++;
            Debug.Log($"LIVE turn {num} OK={ok} peak={peak:F2} face={face:F2} voice={mouth:F2} hand={travel:F3} interrupted={cut} reset={!dialogueDirector.Active}");
            passed&=ok;
            if(!started)break;
        }
        ToggleDirector();passed&=!voice.Direct;
        ToggleDirector();passed&=voice.Direct;
        Debug.Log("LIVE CONTEXT "+contextTurns+"/"+num);
        passed&=contextTurns>=2;
        Debug.Log("LIVE END "+passed);Application.Quit(passed?0:3);
    }
}
