using System;
using System.Collections;
using System.IO;
using UnityEngine;

public sealed partial class Gilberta {
    IEnumerator QuietHandsReview(){
        recording=true;cam.enabled=false;Application.targetFrameRate=-1;
        var path=Path.Combine(Application.dataPath,"..","QuietHands");
        Directory.CreateDirectory(path);
        const int width=600,height=900;
        var rt=new RenderTexture(width,height,24);cam.targetTexture=rt;cam.aspect=width/(float)height;
        cam.orthographicSize=.81f;cam.transform.position=new Vector3(0,1.045f,-4);
        cam.transform.rotation=Quaternion.identity;
        cam.clearFlags=CameraClearFlags.SolidColor;cam.backgroundColor=new Color32(221,230,238,255);
        var pic=new Texture2D(width,height,TextureFormat.RGB24,false);
        const float dt=1f/30;
        for(int suit=0;suit<2;suit++){
            Wear(suit==1);
            expression=new PetExpression(this,97);
            Switch(0);blend=1;root.localRotation=Quaternion.identity;
            spring.Reset();cuffs.Reset();expression.Idle=true;
            expression.Leisure.HoldForHandReview();
            var lh=Bone("手首.L");var rh=Bone("手首.R");
            var lf=Bone("薬指２.L");var rf=Bone("薬指２.R");
            var chest=Bone("上半身2");
            var file=Path.Combine(path,suit+".tsv");
            using(var csv=new StreamWriter(file)){
                for(int j=-30;j<385;j++){
                    if(j==240)expression.Idle=false;
                    if(j==330){expression.Idle=true;expression.Trigger("wave");}
                    SamplePose(dt);
                    expression.Step(dt,0,Vector2.zero,"","",0,dt,blend);
                    SeatBackMount();cuffs.FitArms();FitGrip();spring.Step(dt,expression.Leisure,-1,null,-1);
                    if(!cardigan)cuffs.Simulate(dt);SkirtStep(dt);
                    if(j>=0){
                        csv.WriteLine($"{j}\t{chest.InverseTransformPoint(lh.position).ToString("F6")}\t{chest.InverseTransformPoint(rh.position).ToString("F6")}\t{lh.localRotation.ToString("F6")}\t{rh.localRotation.ToString("F6")}\t{lf.localRotation.ToString("F6")}\t{rf.localRotation.ToString("F6")}\t{expression.Leisure.QuietHands:F3}");
                        if(j==352&&expression.Leisure.QuietHands>.01f)throw new Exception("hand motion during wave");
                        if(j<240||j==305){
                            yield return null;
                            cam.Render();RenderTexture.active=rt;pic.ReadPixels(new Rect(0,0,width,height),0,0);
                            pic.Apply();RenderTexture.active=null;
                            File.WriteAllBytes(Path.Combine(path,$"{suit}_{j:D3}.jpg"),pic.EncodeToJPG(95));
                        }
                    }
                }
            }
            Debug.Log("QUIET PASS "+suit);
        }
        Debug.Log("QUIET END");
        Application.Quit();
    }
}
