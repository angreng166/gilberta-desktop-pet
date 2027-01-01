using System.Collections;
using UnityEngine;

// Normal desktop mode with -speechDemo: drive three short chats through the
// real local voice service so the user can see the performance without typing.
public sealed partial class Gilberta {
    IEnumerator SpeechDemo(){
        double until=Time.realtimeSinceStartupAsDouble+150;
        voice.Connect();
        while(!voice.Online&&Time.realtimeSinceStartupAsDouble<until){
            if(!voice.Starting&&!voice.Online)break;
            yield return null;
        }
        if(!voice.Online){
            Debug.LogWarning("DEMO voice "+voice.Status);
            yield break;
        }
        string[] lines={
            "请用一句话介绍你自己，先说我是洁尔佩塔。",
            "我比赛输了，请用一句话安慰我，开头先说“别难过”。",
            "请对我说一句“谢谢你一直陪着我”。"
        };
        Notice("试演开始：介绍 → 安慰 → 感谢（首句加载约 30 秒）",9);
        for(int i=0;i<lines.Length;i++){
            while((voice.Busy||(dialogueDirector!=null&&dialogueDirector.Active))&&
                  Time.realtimeSinceStartupAsDouble<until)yield return null;
            if(Time.realtimeSinceStartupAsDouble>=until)break;
            draft=lines[i];
            Submit();
            Debug.Log("DEMO submit "+(i+1)+" online="+voice.Online+" busy="+voice.Busy+" status="+voice.Status);
            double limit=Time.realtimeSinceStartupAsDouble+25;
            while(!voice.Busy&&Time.realtimeSinceStartupAsDouble<limit)yield return null;
            while((voice.Busy||dialogueDirector.Active)&&Time.realtimeSinceStartupAsDouble<until)yield return null;
            yield return new WaitForSecondsRealtime(.65f);
            Debug.Log("DEMO after "+(i+1)+" busy="+voice.Busy+" turn="+voice.AudioFrame.Turn+" status="+voice.Status);
        }
        Debug.Log("DEMO done");
    }
}
