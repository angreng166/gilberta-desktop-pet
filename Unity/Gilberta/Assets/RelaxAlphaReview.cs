using UnityEngine;
using System.IO;
using System.Collections;
public sealed partial class Gilberta {
    IEnumerator ReviewRelaxAlpha(){
        recording=true;cam.enabled=false;Application.targetFrameRate=-1;
        cam.orthographicSize=1.04f;cam.transform.position=new Vector3(0,.92f,-4);
        expression=new PetExpression(this,51);
        Switch(RelaxAlpha);loop=true;spring.Reset();cuffs.Reset();
        var d=dances[mode];float dt=1/d.rate;
        var dir=Path.Combine(Application.dataPath,"..","RelaxFrames");Directory.CreateDirectory(dir);
        int end=d.count-1;
        float previous=0;int wraps=0;float motion=0;
        var wrist=Bone("手首.L");var last=wrist.position;
        for(int i=0;i<=end+30;i++){
            SamplePose(i==0?0:dt);
            expression.Step(dt,mode,Vector2.zero,"","",0,dt,blend);
            cuffs.FitArms();spring.Step(dt,expression.Leisure,RelaxPhase);cuffs.Simulate(dt);SkirtStep(dt);
            if(clock<previous)wraps++;
            previous=clock;
            if(i>240&&i<end)motion+=Vector3.Distance(last,wrist.position);
            last=wrist.position;
            if(i==20||i==105||i==174||i==222||i==240||i==282||i==330||i==388||i==432||i==end-1||i==end+20){
                yield return null;
                var pic=CapturePose();
                File.WriteAllBytes(Path.Combine(dir,i+".jpg"),pic.EncodeToJPG(94));Destroy(pic);
                Debug.Log("SP1 sample "+i+" clock="+clock+" frame="+RelaxFrame+" wrist="+last);
                yield return null;
            }
        }
        bool ok=wraps==1&&motion>.05f&&end==460&&Mathf.Abs(clock-30*dt)<.001f;
        loop=false;clock=TakeDuration-.005f;SamplePose(.04f);
        ok&=ended&&paused&&Mathf.Abs(RelaxFrame-end)<.001f;
        Debug.Log("SP1 review ok="+ok+" wraps="+wraps+" lateTravel="+motion+" stopFrame="+RelaxFrame);
        Application.Quit(ok?0:1);
    }
}
