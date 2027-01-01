using System;
using System.Collections;
using UnityEngine;

public sealed partial class Gilberta {
    SpeechDirector dialogueDirector;
    double awaitingUntil;
    int connectionId,historyAt,traceAt;
    double traceNext;
    bool warming;
    readonly string[] speechEvents=new string[4];
    readonly Vector3[] samplesSpeech=new Vector3[96];
    void RecordSpeech(string text){
        Debug.Log(text);
        speechEvents[(historyAt++)%4]=text.Substring(text.IndexOf(' ')+1);
    }
    void InitDirector(){
        voice.Direct=LoadInt("speechDirector",1)!=0;
        dialogueDirector=new SpeechDirector(expression.Leisure.library.PrepareSpeech,RecordSpeech);
        voice.OnInterrupt+=()=>dialogueDirector.Interrupt(Time.realtimeSinceStartupAsDouble,voice.AudioFrame.Turn);
        if(voice.Direct&&!testing)StartCoroutine(WarmDirector());
    }
    IEnumerator WarmDirector(){
        if(warming)yield break;
        warming=true;
        foreach(int id in SpeechDirector.Warm){
            yield return null;
            if(!voice.Direct)break;
            if(!expression.Leisure.library.PrepareSpeech(id))RecordSpeech("SPEECH missing "+id);
        }
        warming=false;
    }
    void ToggleDirector(){
        voice.Direct=!voice.Direct;Save("speechDirector",voice.Direct?1:0);
        if(voice.Direct){
            dialogueDirector=new SpeechDirector(expression.Leisure.library.PrepareSpeech,RecordSpeech);
            StartCoroutine(WarmDirector());
        }else dialogueDirector.Interrupt(Time.realtimeSinceStartupAsDouble,voice.AudioFrame.Turn);
    }
    void DirectSpeech(bool playing){
        var d=dialogueDirector;
        double now=Time.realtimeSinceStartupAsDouble;
        if(voice.Direct&&connectionId!=voice.Reconnect){
            connectionId=voice.Reconnect;
            dialogueDirector=d=new SpeechDirector(expression.Leisure.library.PrepareSpeech,RecordSpeech);
        }
        if(!voice.Direct&&!d.Active){expression.SetSpeech(null);return;}
        try{
            if(voice.Busy)awaitingUntil=0;
            bool disabled=playing||mode!=0||!voice.Direct||!voice.Online;
            var frame=disabled?default:voice.AudioFrame;
            d.Tick(now,frame,!disabled&&(voice.Busy||awaitingUntil>now),
                !paused&&blend>=1&&!expression.Waving&&string.IsNullOrEmpty(expression.ActiveGesture));
            expression.SetSpeech(d);
            if(now>=traceNext&&(d.Active||tab==9)){
                traceNext=now+.05;
                samplesSpeech[(traceAt++)%samplesSpeech.Length]=new Vector3(voice.Level,d.ActionWeight,d.FaceWeight);
            }
        }catch(Exception ex){
            Debug.LogWarning("SPEECH disabled "+ex.GetType().Name);
            expression.SetSpeech(null);voice.Direct=false;
            dialogueDirector=new SpeechDirector(expression.Leisure.library.PrepareSpeech,RecordSpeech);
        }
    }
    void DrawSpeechTrace(){
        var d=dialogueDirector;
        Label(new Rect(17,102,160,30),"对话时间轴",16,ink,true);
        Label(new Rect(PW-148,102,130,30),!voice.Direct?"已关闭":voice.Listening?"听写中":d.Speaking?"说话中":d.Preparing?"准备中":d.Active&&d.ActionId>0?d.Timing:d.Active?"收尾":"待机",14,muted,false,TextAnchor.MiddleRight);
        Color ocean=new Color32(45,117,150,255);
        float dx=(PW-36)/96;
        for(int row=0;row<3;row++){
            float y=136+row*37;
            Color col=row==0?ocean:row==1?red:green;
            string title=row==0?"声音   "+voice.Viseme+(d.Active&&d.Reading!=""?"    Qwen · "+d.Reading:""):row==1?"动作   "+(d.ActionId<0?"—":$"{d.ActionId:D3}  {d.Timing}  {d.StageName}  {d.SampleRate:F2}x"):"表情   "+(d.Active?d.FaceId.ToString():"—");
            Label(new Rect(18,y,PW-36,18),title,13,col,true);
            Fill(new Rect(18,y+20,PW-36,14),slate);
            for(int i=0;i<96;i++){
                float h=14*Mathf.Clamp01(samplesSpeech[(traceAt+i)%96][row]);
                if(h>.01f)Fill(new Rect(18+dx*i,y+34-h,dx,h),col);
            }
        }
        for(int i=0;i<4&&historyAt>i;i++)
            Label(new Rect(18,250+i*23,PW-36,23),speechEvents[(historyAt-i-1)%4],12,muted);
        if(Cell(0,"返回对话",false,2,354,43))Tab(2);
        if(Cell(1,"停止回复",false,2,354,43)&&voice.Direct)voice.StopSpeech();
    }
}
