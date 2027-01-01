using System.Collections;
using System.IO;
using UnityEngine;
public sealed partial class Gilberta {
    IEnumerator ReviewDash(){
        recording=true;cam.enabled=false;Application.targetFrameRate=-1;
        expression=new PetExpression(this,51);
        Switch(SpecialDash);loop=true;spring.Reset();cuffs.Reset();
        var d=dances[mode];float dt=1/d.rate;
        var dir=Path.Combine(Application.dataPath,"..","DashFrames");Directory.CreateDirectory(dir);
        int end=d.count-1;int wraps=0;
        var rt=new RenderTexture(600,720,24);cam.targetTexture=rt;
        var pic=new Texture2D(600,720,TextureFormat.RGB24,false);
        root.localRotation=Quaternion.Euler(0,42,0);
        for(int i=0;i<=end+20;i++){
            float before=clock;
            SamplePose(i==0?0:dt);
            expression.Step(dt,mode,Vector2.zero,"","",0,dt,blend);
            cuffs.FitArms();spring.Step(dt,expression.Leisure,-1,ActiveShaft,DashFollowPhase);staff.Draw(RelaxFrame,cam);cuffs.Simulate(dt);SkirtStep(dt);
            if(clock<before)wraps++;
            if(i%12==7||i==end-1){
                yield return null;
                var bounds=cuffs.ViewBounds(Quaternion.identity,true);staff.Include(ref bounds,Quaternion.identity);
                cam.transform.position=new Vector3(bounds.center.x,bounds.center.y,-4);
                cam.aspect=600f/720;cam.orthographicSize=Mathf.Max(1.1f,bounds.height*.55f,bounds.width*.66f);
                cam.Render();RenderTexture.active=rt;pic.ReadPixels(new Rect(0,0,600,720),0,0);pic.Apply();RenderTexture.active=null;
                File.WriteAllBytes(Path.Combine(dir,i+".jpg"),pic.EncodeToJPG(92));
                yield return null;
            }
        }
        loop=false;clock=TakeDuration-.005f;SamplePose(.04f);
        bool ok=wraps==1&&ended&&paused&&Mathf.Abs(RelaxFrame-end)<.001f;
        Switch(0);SamplePose(dt);expression.Step(dt,mode,Vector2.zero,"","",0,dt,blend);
        ok&=!root.Find("wpn_misc_0013").gameObject.activeSelf;
        Debug.Log("DASH checked="+ok+" wraps="+wraps+" stopFrame="+end);
        Application.Quit(ok?0:1);
    }
}
