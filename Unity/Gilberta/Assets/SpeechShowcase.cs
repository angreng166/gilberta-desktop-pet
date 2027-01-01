using System;
using System.Collections;
using System.IO;
using UnityEngine;
using Newtonsoft.Json.Linq;

public sealed partial class Gilberta {
    IEnumerator SmoothReel(){
        recording=true;cam.enabled=false;
        CheckDirector();
        expression=new PetExpression(this,51); Switch(0);blend=1;
        bool lab=Array.IndexOf(Environment.GetCommandLineArgs(),"-directorLab")>=0;
        var path=Path.Combine(Application.dataPath,"..",lab?"DirectorLab":"SmoothReel");
        var frames=Path.Combine(path,"frames");
        Directory.CreateDirectory(frames);
        var rt=new RenderTexture(720,900,24);cam.targetTexture=rt;cam.aspect=.8f;
        cam.orthographicSize=.81f;cam.transform.position=new Vector3(0,1.045f,-4);
        cam.transform.rotation=Quaternion.identity;
        cam.clearFlags=CameraClearFlags.SolidColor;cam.backgroundColor=new Color32(221,230,238,255);
        var pic=new Texture2D(720,900,TextureFormat.RGB24,false);
        var d=new SpeechDirector(expression.Leisure.library.PrepareSpeech,x=>Debug.Log(x));
        int n=0,turn=0;
        bool chat=Array.IndexOf(Environment.GetCommandLineArgs(),"-dialogueReplay")>=0;
        var tipL=Bone("人指３.L");var tipR=Bone("人指３.R");
        const float dt=1f/30;
        var left=Bone("手首.L");var right=Bone("手首.R");
        using(var csv=new StreamWriter(Path.Combine(path,"trace.tsv"),false,System.Text.Encoding.UTF8)){
            foreach(string line in File.ReadAllLines(Path.Combine(path,"plan.jsonl"))){
                var row=JObject.Parse(line);
                var f=SpeechFrame.Parse(row,0);
                string lips=(string)row["mouth"];
                turn++;f.Turn=chat?(int?)row["dialogTurn"]??turn:turn;f.Seq=turn;
                bool next=chat&&((bool?)row["more"]??false);
                bool seen=false;
                for(int j=turn==1?-24:0;j<700;j++){
                    double t=n/30.0;
                    f.Stamp=t;f.Elapsed=(int)Math.Round(j*1000.0/30)-f.Lead;
                    f.Done=!next&&f.Elapsed>=f.Duration;f.Speaking=f.Elapsed>=0&&f.Elapsed<f.Duration;
                    SamplePose(dt);
                    d.Tick(t,f);expression.SetSpeech(d);
                    float level=d.Speaking?.39f+.19f*Mathf.Sin(j*.91f)+.09f*Mathf.Sin(j*.43f):0;
                    string vowel=d.Speaking?"AIEOU"[j/5%5].ToString():"";
                    if(lips!=null){
                        int k=2*Mathf.FloorToInt(f.Elapsed*.1f+3.4f);
                        bool voiced=d.Speaking&&k>=0&&k+1<lips.Length;
                        level=voiced?(lips[k]-33)/90f:0;
                        vowel=voiced?lips[k+1].ToString():"";
                    }
                    expression.Step(dt,0,Vector2.zero,"",vowel,level,dt,blend);
                    SeatBackMount();cuffs.FitArms();FitGrip();spring.Step(dt,expression.Leisure,-1,null,-1);
                    if(!cardigan)cuffs.Simulate(dt);SkirtStep(dt);
                    if(d.ActionId==f.Pick&&d.ActionWeight>.4f)seen=true;
                    if(j>=0){
                        yield return null;
                        if(!lab||j%12==0||Array.IndexOf(Environment.GetCommandLineArgs(),"-fullReel")>=0){
                        cam.Render();RenderTexture.active=rt;pic.ReadPixels(new Rect(0,0,720,900),0,0);
                        pic.Apply();RenderTexture.active=null;
                        File.WriteAllBytes(Path.Combine(frames,n.ToString("D5")+".jpg"),pic.EncodeToJPG(96));}
                        csv.WriteLine($"{n}\t{turn}\t{f.Elapsed}\t{d.ActionId}\t{d.StageName}\t{d.SampleRate:F2}\t{d.ActionWeight:F2}\t{left.position.ToString("F5")}\t{right.position.ToString("F5")}"+(lab?$"\t{d.FaceId}\t{d.FaceWeight:F3}\t{level:F3}\t{vowel}\t{d.FaceBlend:F3}\t{d.Speaking}"+(chat?$"\t{Vector3.Distance(tipL.position,tipR.position)*1000:F2}\t{d.Timing}\t{d.LastDrop}":""):""));
                        n++;
                    }
                    if(next&&(j+1)*1000.0/30>=f.Lead+f.Duration||f.Done&&!d.Active)break;
                }
                csv.Flush();
                Debug.Log($"REEL {turn} frames={n} pick={f.Pick} seen={seen}");
                if(!seen&&!chat)throw new Exception("Missing reel action "+f.Pick);
            }
        }
        Debug.Log("REEL END");
        Application.Quit();
    }
}
