using UnityEngine;
using System.Collections;
using System.IO;
using System.Linq;
public sealed partial class Gilberta{
    int failed;
    void Require(string name,bool result){
        if(!result)failed++;
        Debug.Log("QA "+name+" "+(result?"PASS":"FAIL"));
    }
    IEnumerator Shot(string name){
        yield return new WaitForSecondsRealtime(.38f);
        yield return new WaitForEndOfFrame();
        var pic=ScreenCapture.CaptureScreenshotAsTexture();
        int pixels=0;for(int y=100;y<pic.height-50;y+=4)for(int x=20;x<pic.width/2;x+=4){var c=pic.GetPixel(x,y);if(c.r>c.g+.15f||c.b<.46f)pixels++;}Require("render "+name,pixels>900);
        File.WriteAllBytes(Path.Combine(Application.dataPath,"..","ui-"+name+".png"),pic.EncodeToPNG());Destroy(pic);
    }
    IEnumerator CheckUI(){
        yield return new WaitForSecondsRealtime(.5f);
        Require("clips",clips.Skip(1).Take(3).All(c=>c)&&dances[3].count==316&&dances[RelaxAlpha].count>0&&dances[SpecialDash].count>0);
        Require("shapes",expression.ShapeCount>=26);
        SelectMotion(3);Tab(0);yield return Shot("motion");
        Pause();var now=clock;yield return new WaitForSecondsRealtime(.18f);Require("pause",now==clock);Pause();
        Rate(4);Require("rate",speed==3);Rate(.1f);Require("rate min",speed==.2f);Rate(1);
        loop=false;clock=dances[3].count/dances[3].rate-.01f;yield return new WaitForSecondsRealtime(.2f);
        Require("one shot",ended&&paused);Pause();Require("replay",clock<.5f&&!paused);loop=true;
        SelectMotion(0);Tab(1);expression.Trigger("wave");yield return Shot("wave");Require("wave",expression.Waving);
        SelectMotion(0);Tab(6);PlayIdle(1);yield return new WaitForSecondsRealtime(1.4f);
        Require("idle preview",expression.Leisure.Current==1);
        yield return Shot("idle");
        Require("idle partition",selectedKeys.Length==72&&new[]{507,508,509,510,511,627}.All(k=>selectedKeys.Contains(k))&&otherKeys.Length==14&&!otherKeys.Intersect(selectedKeys).Any()&&allKeys.SequenceEqual(selectedKeys.Concat(otherKeys).OrderBy(k=>k)));
        Tab(8);yield return Shot("other");variantPage=1;yield return Shot("other2");variantPage=0;Tab(6);
        PlayIdle(2);yield return new WaitForSecondsRealtime(1.1f);
        Require("idle transition",expression.Leisure.Current==2);
        expression.Trigger("wave");yield return new WaitForSecondsRealtime(1.1f);
        Require("yield to wave",expression.Waving&&expression.Leisure.Current<0);
        SelectMotion(0);
        foreach(var key in new[]{"smilemouth","surprise","sad"}){expression.Trigger(key);Require(key,key=="wave"?expression.Waving:expression.ActiveGesture==key);yield return null;}
        SelectMotion(0);Tab(2);yield return Shot("interact");Tab(3);yield return Shot("system");
        Notice("今天想做点什么？我可以陪你聊聊天，或者跳支舞给你看。",6);
        yield return Shot("chat");
        Notice(string.Concat(Enumerable.Repeat("窗外的风把树叶吹得沙沙响。今天辛苦了，先伸个懒腰，喝口水吧。",14)),6);yield return Shot("long");
        Require("reply scroll",longReply&&noticeRect.yMax<BarRect.y&&noticeRect.xMax<PanelRect.x);
        replyScroll.y=10000;yield return new WaitForEndOfFrame();yield return new WaitForEndOfFrame();
        Require("scroll end",replyScroll.y>0 && replyScroll.y<10000);
        Notice("早上好");yield return null;yield return null;
        Require("reply reset",!longReply&&replyScroll==Vector2.zero);until=0;
        foreach(var key in new[]{"head","body","hair","tail"}){Touch(key);Require("touch "+key,expression.ActiveGesture!="");}
        Cloth();Require("physics off",!physicsOn);Cloth();Zoom(1);Require("zoom",scale>1);ResetView();
        Require("view",pitch==0&&yaw==0);Chat();Require("hide",!chat);Chat();
        Tab(5);sound.volume=.001f;
        for(int i=0;i<10;i++){
            PlayLine(i);yield return new WaitForSecondsRealtime(.09f);
            Require("sound "+i,sound.isPlaying&&sound.clip==lines[i]&&lines[i].length>.25f);
        }
        yield return Shot("audio");sound.Stop();voice.Connect();
        float end=Time.unscaledTime+32;
        while(!voice.Online&&Time.unscaledTime<end)yield return null;
        Require("local service",voice.Online&&voice.Mode=="模拟");
        if(voice.Online&&voice.Mode=="模拟"){
            Tab(4);yield return Shot("memory");Require("memory",voice.Memory.Contains("薄荷茶"));
            yield return voice.Recognize(new byte[32000]);yield return null;yield return null;
            Require("draft only",draft=="测试听写"&&voice.ReplySeq==0);
            voice.Care();draft="你好";Submit();
            bool eyes=false;float loud=0;
            for(int i=0;i<50;i++){yield return new WaitForSecondsRealtime(.025f);loud=Mathf.Max(loud,voice.Level);eyes|=voice.Viseme.Length>0;}
            Require("chat",voice.Reply=="收到测试消息"&&draft=="");Require("care",voice.Proactive);Require("viseme",eyes&&loud>.2f);
            panel=false;Touch("hair");yield return new WaitForSecondsRealtime(.8f);Require("remote touch",voice.Reply=="触摸测试成功");
        }
        expression.Idle=false;expression.Sway=false;expression.Gaze=false;expression.EyeRoam=false;
        foreach(var name in new[]{"sway","shift","lookAround","glance","shy","bow","bounce","surprise","nod"}){
            expression.Trigger(name);yield return null;Require("gesture "+name,expression.ActiveGesture==name);
        }
        SelectMotion(0);expression.Trigger("smilemouth");yield return Shot("smile");
        var face=root.GetComponentInChildren<SkinnedMeshRenderer>();int eye=face.sharedMesh.GetBlendShapeIndex("笑い");
        Require("smile value",face.GetBlendShapeWeight(eye)>15);
        expression.Trigger("blink");yield return new WaitForSecondsRealtime(.075f);
        Require("blink value",face.GetBlendShapeWeight(face.sharedMesh.GetBlendShapeIndex("まばたき"))>5);
        expression.Reset();
        foreach(string v in new[]{"A","I","U","E","O"}){
            expression.BeginFrame();expression.Step(.05f,0,Vector2.zero,"",v,.75f);
            int id=face.sharedMesh.GetBlendShapeIndex("あいうえお"["AIUEO".IndexOf(v)].ToString());
            Require("mouth "+v,face.GetBlendShapeWeight(id)>5);
        }
        Debug.Log("QA COMPLETE errors="+failed);
        Application.Quit(failed>0?1:0);
    }

    bool sizingTest;
    IEnumerator FitCheck(){
        sizingTest=true;
        yield return new WaitForSecondsRealtime(1.25f);
        var renderer=root.GetComponentInChildren<SkinnedMeshRenderer>();var mesh=new Mesh();
        int i=0;
        foreach(int n in new[]{0,4,20,20,20,20,20,20,20,-6,-30,-30,0}){
            SelectMotion(i%4);if(i==0||i==12)ResetView();else Zoom(n);
            if(i==2)window.Move(new Vector2(-350,-120));
            if(i==5)window.Move(new Vector2(2200,1250));
            panel=i==3||i==8||i==11;
            yaw=i==4?90:i==6?-90:i==7?165:0;
            pitch=i==6?40:i==7?-38:0;
            yield return new WaitForSecondsRealtime(.52f);
            if(i==4||i==5||i==6||i==7){SelectMotion(1);clock=7.2f;blend=1;}
            if(i==8){SelectMotion(0);expression.Trigger("wave");}
            yield return new WaitForSecondsRealtime(.42f);
            yield return new WaitForEndOfFrame();
            renderer.BakeMesh(mesh);
            var mx=cam.worldToCameraMatrix*renderer.transform.localToWorldMatrix;
            float px=Screen.height/(2*cam.orthographicSize);
            float x1=10000,x2=-10000,y1=10000,y2=-10000;
            foreach(var point in mesh.vertices){
                var v=mx.MultiplyPoint3x4(point)*px;
                x1=Mathf.Min(x1,v.x);x2=Mathf.Max(x2,v.x);y1=Mathf.Min(y1,v.y);y2=Mathf.Max(y2,v.y);
            }
            float left=Screen.width*.5f+x1,right=Screen.width*.5f-x2-(panel?PW+13:0);
            float bot=Screen.height*.5f+y1-(chat?52:0),top=Screen.height*.5f-y2;
            Debug.Log($"FIT {i} scale={scale:F2} {Screen.width}x{Screen.height} origin={window.Origin} body={(y2-y1):F0} margins={left:F0},{right:F0},{bot:F0},{top:F0}");
            Require("visible"+i,Mathf.Min(Mathf.Min(left,right),Mathf.Min(bot,top))>=4);
            if(i==2||i==3||i==6||i==10||i==11){
                var pic=ScreenCapture.CaptureScreenshotAsTexture();
                File.WriteAllBytes(Path.Combine(Application.dataPath,"..","fit"+i+".png"),pic.EncodeToPNG());Destroy(pic);
            }
            if(i==0)Require("default size",y2-y1>550&&y2-y1<700);
            if(i==2)Require("enlarge",y2-y1>850);
            if(i==10)Require("shrink",y2-y1<325);
            i++;
        }
        Destroy(mesh);Debug.Log("FIT complete "+failed);Application.Quit(failed==0?0:1);
    }
}
