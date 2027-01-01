using System.Collections;
using System.IO;
using UnityEngine;

// Offline A/B render: the same neutral pose with LumenAct upper-face curves
// applied at several timeline points. Not part of normal play.
public sealed partial class Gilberta {
    IEnumerator CurveReview(){
        recording=true;cam.enabled=false;
        expression=new PetExpression(this,97);Switch(0);
        expression.Gaze=expression.Idle=expression.Sway=expression.EyeRoam=false;
        var rt=new RenderTexture(512,512,24);
        cam.targetTexture=rt;cam.orthographicSize=.175f;cam.transform.rotation=Quaternion.identity;
        string dir=Path.Combine(Application.dataPath,"..","CurveReview");
        Directory.CreateDirectory(dir);
        var tex=new Texture2D(512,512,TextureFormat.RGB24,false);
        int[] styles={77,84,46,95,87,54,45,73,63,5,23,24,59,58};
        float[] times={0f,.5f,1f,1.6f};
        foreach(int style in styles){
            PetExpression.DebugStyle=style;PetExpression.DebugWeight=1f;
            for(int k=0;k<times.Length;k++){
                PetExpression.DebugTime=times[k];
                for(int n=0;n<8;n++){
                    SamplePose(.04f);
                    expression.Step(.04f,0,Vector2.zero,"","",0,.04f,1);
                }
                cam.transform.position=Bone("頭").position+new Vector3(0,.075f,-4);
                yield return null;
                cam.Render();RenderTexture.active=rt;
                tex.ReadPixels(new Rect(0,0,512,512),0,0);tex.Apply();RenderTexture.active=null;
                File.WriteAllBytes(Path.Combine(dir,style+"_"+k+".jpg"),tex.EncodeToJPG(93));
                yield return null;
            }
        }
        PetExpression.DebugStyle=-2;
        for(int n=0;n<8;n++){SamplePose(.04f);expression.Step(.04f,0,Vector2.zero,"","",0,.04f,1);}
        cam.transform.position=Bone("頭").position+new Vector3(0,.075f,-4);
        yield return null;
        cam.Render();RenderTexture.active=rt;
        tex.ReadPixels(new Rect(0,0,512,512),0,0);tex.Apply();RenderTexture.active=null;
        File.WriteAllBytes(Path.Combine(dir,"base.jpg"),tex.EncodeToJPG(93));
        Debug.Log("CURVE_REVIEW done "+dir);
        Application.Quit();
    }
}
