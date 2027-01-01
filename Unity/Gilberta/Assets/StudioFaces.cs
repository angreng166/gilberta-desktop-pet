using UnityEngine;
using System.IO;
using System.Collections.Generic;
public sealed class StudioFaces {
    public readonly List<string> names=new List<string>(),ids=new List<string>();
    readonly List<float[]> values=new List<float[]>();
    readonly float[] current=new float[32];
    int selected=-1;
    float mix,look;
    public int Selected=>selected;
    internal float ManualWeight=>mix;
    internal float Channel(int id,int channel)=>values[id][channel];
    public StudioFaces(){
        foreach(string line in Resources.Load<TextAsset>("StudioFaces").text.Trim().Split('\n')){
            var a=line.Trim().Split(' ');
            ids.Add(a[0]);names.Add(a[1]);
            var v=new float[32];
            for(int i=0;i<32;i++)v[i]=int.Parse(a[i+2]);
            values.Add(v);
        }
    }
    public void Select(int id){selected=id;}
    public void Tick(float dt){
        float f=1-Mathf.Exp(-16*dt);
        mix=Mathf.Lerp(mix,selected<0?0:1,f);
        if(selected<0&&mix<.001f)mix=0;
        string key=selected<0?"":ids[selected];
        look=Mathf.Lerp(look,key=="thinklooklefta"?9:key=="thinklookside01"?-7:0,f);
        if(selected<0)return;
        for(int i=0;i<32;i++)current[i]=Mathf.Lerp(current[i],values[selected][i],mix<.01f?1:f);
    }
    internal LeisureLibrary action;
    internal readonly RestPortrait Rest=new RestPortrait();
    // A synthetic first/last pair is an accent over a quiet expression.
    // Original keyed facial tracks never enter this branch.
    internal float PairMix {
        get {
            if(action==null||action.PairWeight<=0)return 0;
            float core;
            switch(action.Key){
                case 28:case 29:case 31:case 38:case 139:case 144:case 148:
                case 150:case 152:case 154:case 287:case 289:core=.42f;break;
                case 62:case 65:case 68:case 88:case 91:case 108:case 136:case 142:core=1;break;
                default:core=.82f;break;
            }
            return action.PairWeight*Mathf.Lerp(1,core,Rest.Weight);
        }
    }
    float EyeTarget(int i)=>ids[i]=="thinklooklefta"?9:ids[i]=="thinklookside01"?-7:0;
    public float Gaze(float yaw){
        float gaze=Mathf.Lerp(yaw,look,Mathf.Clamp01(Mathf.Abs(look)*.2f));
        if(action==null||action.PairWeight<=0)return gaze;
        float cue=Mathf.Lerp(EyeTarget(action.first),EyeTarget(action.last),action.Reaction);
        return Mathf.Lerp(gaze,Mathf.Lerp(yaw,cue,Mathf.Clamp01(Mathf.Abs(cue)*.2f)),action.PairWeight);
    }
    internal float Excitement(int i,float original,float blink,float speech,float weight){
        float v=Mathf.Lerp(values[71][i],values[28][i],i<11?.23f:.83f);
        if(i==0)v=Mathf.Max(v,100*blink);
        else if(i<11)v*=1-blink;
        return Mathf.Lerp(original,v,.79f*weight*(i>=11&&i<=25?1-speech:1));
    }
    public float Apply(int i,float original,float blink,float speech){
        if(Rest.Weight>0&&i!=0){
            float basePose=Mathf.Lerp(values[Rest.From][i],values[Rest.To][i],Rest.Blend);
            // Let active blinks, procedural eyelids and vowel shapes pass.
            float room=i<11?1-blink:i<=25?1-Mathf.Clamp01(speech*1.35f):1;
            original=Mathf.Lerp(original,basePose,Rest.Weight*room);
        }
        float pair=PairMix;
        if(mix==0&&pair==0)return original;
        float v=current[i];
        if(i==0)v=Mathf.Max(v,100*blink);
        else if(i<11)v*=1-blink;
        float w=i>=11&&i<=25?mix*(1-Mathf.Clamp01(speech*1.35f)):mix;
        float manual=Mathf.Lerp(original,v,w);
        if(pair==0)return manual;
        float planned=Mathf.Lerp(values[action.first][i],values[action.last][i],action.Reaction);
        if(i==0)planned=Mathf.Max(planned,100*blink);
        else if(i<11)planned*=1-blink;
        float strength=i>=11&&i<=25?1-Mathf.Clamp01(speech*1.35f):1;
        return Mathf.Lerp(manual,Mathf.Lerp(original,planned,.84f*strength),pair);
    }
}
public sealed partial class Gilberta {
    int facePage;
    void FaceMenu(){
        var f=expression.Presets;
        int pages=(f.names.Count+11)/12;
        for(int i=0;i<12;i++){
            int j=facePage*12+i;
            if(j<f.names.Count&&Cell(i,f.names[j],f.Selected==j,2,105,36))f.Select(j);
        }
        if(Cell(0,"上一页",false,3,322,37))facePage=(facePage+pages-1)%pages;
        if(Cell(1,(facePage+1)+" / "+pages,false,3,322,37))facePage=f.Selected<0?0:f.Selected/12;
        if(Cell(2,"下一页",false,3,322,37))facePage=(facePage+1)%pages;
        if(Cell(0,"自动表情",f.Selected<0,2,360,39))f.Select(-1);
        if(Cell(1,"返回动作",false,2,360,39))Tab(0);
    }
    System.Collections.IEnumerator FaceReview(){
        recording=true;cam.enabled=false;
        expression=new PetExpression(this,97);Switch(0);
        expression.Gaze=expression.Idle=expression.Sway=expression.EyeRoam=false;
        var f=expression.Presets;
        var rt=new RenderTexture(256,256,24);cam.targetTexture=rt;
        cam.orthographicSize=.175f;cam.transform.rotation=Quaternion.identity;
        string dir=Path.Combine(Application.dataPath,"..","Faces");Directory.CreateDirectory(dir);
        var tex=new Texture2D(256,256,TextureFormat.RGB24,false);
        for(int i=0;i<f.names.Count;i++){
            f.Select(i);expression.HoldBlinkForReview();
            for(int n=0;n<16;n++){SamplePose(.04f);expression.Step(.04f,0,Vector2.zero,"","",0,.04f,1);}
            cam.transform.position=Bone("頭").position+new Vector3(0,.075f,-4);
            yield return null;cam.Render();RenderTexture.active=rt;tex.ReadPixels(new Rect(0,0,256,256),0,0);tex.Apply();RenderTexture.active=null;
            File.WriteAllBytes(Path.Combine(dir,i.ToString("D2")+"_"+f.ids[i]+".png"),tex.EncodeToPNG());
            if(i==38||i==60){
                var close=new RenderTexture(1024,1024,24);
                var detail=new Texture2D(1024,1024,TextureFormat.RGB24,false);
                cam.targetTexture=close;cam.orthographicSize=.091f;
                cam.transform.position=Bone("頭").position+new Vector3(0,.051f,-4);
                cam.Render();RenderTexture.active=close;
                detail.ReadPixels(new Rect(0,0,1024,1024),0,0);detail.Apply();RenderTexture.active=null;
                File.WriteAllBytes(Path.Combine(dir,"..","Close"+i+".png"),detail.EncodeToPNG());
                cam.targetTexture=rt;cam.orthographicSize=.175f;close.Release();Destroy(close);Destroy(detail);
            }
            yield return null;
        }
        f.Select(-1);for(int n=0;n<25;n++)f.Tick(.04f);
        Debug.Log("FACE_REVIEW "+f.names.Count+" auto="+f.Apply(11,37,0,0));
        Application.Quit();
    }
}
