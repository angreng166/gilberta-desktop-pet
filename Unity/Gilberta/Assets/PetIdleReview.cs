using UnityEngine;
using System.IO;
using System.Collections;

public sealed partial class Gilberta {
    // Test-only snapshot of the animated glove, face and hair surfaces.
    void SaveHeadContact(string folder,int frame){
        var skin=Model.GetComponentInChildren<SkinnedMeshRenderer>();
        var mesh=skin.sharedMesh;
        var bone=skin.bones;var weights=mesh.boneWeights;
        var left=Bone("手首.L");var right=Bone("手首.R");var head=Bone("頭");
        var group=new int[bone.Length];
        for(int i=0;i<bone.Length;i++){
            var b=bone[i];
            if(!b)continue;
            group[i]=b.IsChildOf(left)||b.IsChildOf(right)?1:b==head?2:b.IsChildOf(head)?3:0;
        }
        var baked=new Mesh();skin.BakeMesh(baked);
        var vertices=baked.vertices;
        Destroy(baked);
        var triangles=mesh.triangles;
        using(var bw=new BinaryWriter(File.Create(Path.Combine(folder,"contact"+frame+".bin")))){
            bw.Write(vertices.Length);bw.Write(triangles.Length);
            foreach(var w in weights)bw.Write(group[w.boneIndex0]);
            foreach(int i in triangles)bw.Write(i);
            foreach(var point in vertices){bw.Write(point.x);bw.Write(point.y);bw.Write(point.z);}
        }
    }
    void SaveKnitProbe(string folder,int pose,int frame){
        var mesh=new Mesh();
        outfit.BakeMesh(mesh);
        using(var bw=new BinaryWriter(File.Create(Path.Combine(folder,$"{pose}_{frame}.bin")))){
            void Point(Vector3 v){bw.Write(v.x);bw.Write(v.y);bw.Write(v.z);}
            foreach(string joint in new[]{"下半身","上半身2","腕.L","ひじ.L","手首.L","腕.R","ひじ.R","手首.R","足D.L","ひざD.L","足D.R","ひざD.R"})Point(Bone(joint).position);
            Point(belt.up);Point(belt.forward);
            foreach(var pt in mesh.vertices)Point(outfit.transform.TransformPoint(pt));
        }
        Destroy(mesh);
    }
    IEnumerator IdleReview(bool film){
        string knitProbe=cardigan&&System.Array.IndexOf(System.Environment.GetCommandLineArgs(),"-knitProbe")>=0?
            Path.Combine(Application.dataPath,"..","KnitProbe"):null;
        if(knitProbe!=null)Directory.CreateDirectory(knitProbe);
        if(cardigan){
            Wear(false);
            if(outfit.enabled||hiddenLayers[0].GetFloat("_Cut")!=0)throw new System.Exception("Original outfit failed");
            Wear(true);
            if(!outfit.enabled||hiddenLayers[0].GetFloat("_Cut")!=2)throw new System.Exception("Cardigan failed");
            var layers=outfit.sharedMaterials;
            if(layers.Length!=2||!layers[1].mainTexture||layers[1].mainTexture.width!=512||
               outfit.sharedMesh.GetIndexCount(1)!=9135||System.Array.Exists(hiddenLayers,m=>m.GetFloat("_Cut")!=2))
                throw new System.Exception("Cardigan skin missing");
            Debug.Log("WARDROBE switch PASS");
        }
        recording=true;cam.enabled=false;Application.targetFrameRate=-1;
        bool emotions=System.Array.IndexOf(System.Environment.GetCommandLineArgs(),"-emoteReview")>=0;
        bool ordinary=System.Array.IndexOf(System.Environment.GetCommandLineArgs(),"-everyday")>=0;
        bool refs=System.Array.IndexOf(System.Environment.GetCommandLineArgs(),"-refIdle")>=0;
        bool floatOnly=System.Array.IndexOf(System.Environment.GetCommandLineArgs(),"-floatPreview")>=0;
        bool stretchOnly=System.Array.IndexOf(System.Environment.GetCommandLineArgs(),"-stretchPreview")>=0;
        bool quickArm=System.Array.IndexOf(System.Environment.GetCommandLineArgs(),"-quickArm")>=0;
        bool sweep=System.Array.IndexOf(System.Environment.GetCommandLineArgs(),"-idleSweep")>=0;
        bool contacts=System.Array.IndexOf(System.Environment.GetCommandLineArgs(),"-idleContacts")>=0;
        bool alternate=System.Array.IndexOf(System.Environment.GetCommandLineArgs(),"-idleAlternate")>=0;
        expression=new PetExpression(this,alternate?14:97);
        if(stretchOnly||floatOnly)expression.Leisure.PreviewSide=alternate?-1:1;
        var folder=Path.Combine(Application.dataPath,"..",ordinary?(alternate?"EverydaySide":"EverydayFront"):film?(refs?(alternate?"TakeSide":"TakeFilm"):floatOnly?(alternate?"FloatSide":"FloatFilm"):stretchOnly?(alternate?"StretchSide":"StretchFilm"):"IdleFilm"):sweep?"IdleSweep":alternate?"IdleAlternate":"IdleReview");
        if(emotions)folder=Path.Combine(Application.dataPath,"..",alternate?"EmotionSide":cardigan?"EmotionKnit":"EmotionFront");
        Directory.CreateDirectory(folder);
        var old=RenderTexture.active;
        var full=new RenderTexture(1600,1800,24);
        var rt=new RenderTexture(800,900,0);
        var frame=new Texture2D(800,900,TextureFormat.RGB24,false);
        cam.targetTexture=full;cam.orthographicSize=1.085f;
        cam.transform.position=new Vector3(0,.965f,-4);
        float dt=refs||ordinary?1f/60:1f/45;
        Switch(0);spring.Reset();cuffs.Reset();
        var tracked=new[]{Bone("足首D.L"),Bone("足首D.R"),Bone("手首.L"),Bone("手首.R"),Bone("頭"),Bone("中指３.L"),Bone("中指３.R")};
        var last=new Vector3[tracked.Length];var startPos=new Vector3[2];
        if(alternate){
            cam.transform.rotation=Quaternion.Euler(0,emotions?55:ordinary||refs?132:50,0);
            cam.transform.position=new Vector3(0,.965f,0)-cam.transform.forward*4;
        }
        var previewWrist=Bone("手首.R");
        var otherWrist=Bone("手首.L");var previousOther=Quaternion.identity;var previousWrist=Quaternion.identity;
        int index=0;
        var trace=refs && !film?new System.Text.StringBuilder():null;
        for(int i=-1;i<PetIdle.Titles.Length;i++){
            if(ordinary&&i>=0)break;
            if(refs&&i>=0&&i<10)continue;
            if(floatOnly && i>=0 && i!=9)continue;
            if(stretchOnly && i>=0 && i!=3)continue;
            int limit=i==11?1450:i==10?600:390;
            int shown=0,checkedFrames=0;
            float minGap=10;
            int n=0;float slide=0,step=0,finger=0;int at=0;
            if(i>=0)expression.Leisure.Request(i);
            do{
                if(sweep&&(i==7||i==8)){
                    float u=Mathf.Clamp01((n-82)/166f);
                    cam.transform.rotation=Quaternion.Euler(21*Mathf.Sin(u*6.283f),Mathf.Lerp(-78,78,u),0);
                    cam.transform.position=new Vector3(0,.965f,0)-cam.transform.forward*4;
                }
                SamplePose(dt);
                if(ordinary){
                    if(emotions){
                        if(n==65)expression.Trigger("shy");
                        if(n==400)expression.Trigger("bounce");
                    }else{
                    if(n==129)expression.Trigger("lookAround");
                    if(n==315)expression.Trigger("wave");
                    if(n==510)expression.Trigger("bow");
                    if(n==681)expression.Trigger("sway");
                    }
                }
                expression.Step(dt,0,Vector2.zero,"","",0,dt,blend);
                cuffs.FitArms();spring.Step(dt,expression.Leisure);cuffs.Simulate(dt);SkirtStep(dt);expression.Leisure.Present();
                if(i==7||i==8){
                    float gap=expression.Leisure.PropClearance(cam.transform.rotation);
                    if(gap<9){minGap=Mathf.Min(minGap,gap);shown++;}
                    if(n>=140&&n<=190&&gap<9)checkedFrames++;
                }
                if(trace!=null&&i>=10){
                    trace.Append(i).Append(" ").Append(n);
                    foreach(var node in tracked){
                        var pt=node.position;
                        trace.AppendFormat(System.Globalization.CultureInfo.InvariantCulture," {0:F6} {1:F6} {2:F6}",pt.x,pt.y,pt.z);
                    }
                    trace.AppendLine();
                }
                for(int j=0;j<tracked.Length;j++){
                    var pos=tracked[j].position;
                    if(i==-1&&n==40&&j<2)startPos[j]=pos;
                    if(i>=0&&j<2&&(i<10||j!=(i==10?1:0))&&(i!=9||n<47||n>298))slide=Mathf.Max(slide,(pos-startPos[j]).magnitude);
                    if(float.IsNaN(pos.x+pos.y+pos.z)||float.IsInfinity(pos.x+pos.y+pos.z))throw new System.Exception("Non-finite joint position");
                    if(i>=0&&j>=5)finger=Mathf.Max(finger,(pos-last[j]).magnitude);
                    if(i>=0&&j>=2&&j<5&&step<(pos-last[j]).magnitude){step=(pos-last[j]).magnitude;at=n;}
                    last[j]=pos;
                }
                if(ordinary&&!alternate&&n%6==0)cuffs.Dump(200000+n,emotions?(cardigan?"KnitSleeveTest":"BaseSleeveTest"):"EverydaySleeve");
                if(contacts && (i==2||i==3||i==4||i==6) && n%(i==2?3:12)==0)SaveHeadContact(folder,1000*(i+1)+n);
                if(contacts&&i>=10&&(n%6==0||(i==10&&n>=178&&n<=240)))cuffs.Dump((i+1)*10000+n,alternate?"TakeSleeveB":"TakeSleeve");
                if(contacts && i==9 && n%4==0)cuffs.Dump(10000+n,alternate?"FloatSleeveB":"FloatSleeve");
                if(contacts && i==3 && n%4==0)cuffs.Dump(4000+n,alternate?"UpperSleeveB":"UpperSleeve");
                if(!refs && i>=0 && !film && !sweep && (!stretchOnly||contacts) && n%23==9)cuffs.Dump(1000*(i+1)+n,alternate?"IdleSamplesB":"IdleSamples");
                if(emotions){
                    float change=Quaternion.Angle(previousWrist,previewWrist.rotation);
                    change=Mathf.Max(change,Quaternion.Angle(previousOther,otherWrist.rotation));previousOther=otherWrist.rotation;if(n>0&&change>23)Debug.Log($"WRIST frame={n} degrees={change}");
                    previousWrist=previewWrist.rotation;
                }
                if(emotions?(n%7==0):(film?(i>=0||n>=35):(n%23==9))){
                    if(knitProbe!=null&&(n==55||n==101||n==147||n==193||n==285||n==584||n==929))
                        SaveKnitProbe(knitProbe,i,n);
                    if(i==-1&&n==55&&outfit&&System.Array.IndexOf(System.Environment.GetCommandLineArgs(),"-shoeReview")>=0){
                        var tr=cam.transform;var rot=tr.rotation;var pos=tr.position;float size=cam.orthographicSize;
                        var mat=outfit.sharedMaterial;float enabled=mat.GetFloat("_Leather");
                        cam.orthographicSize=.187f;
                        foreach(int angle in new[]{0,57,140}){
                            tr.rotation=Quaternion.Euler(13,angle,0);
                            tr.position=new Vector3(0,.085f,-.026f)-tr.forward*4;
                            for(int pass=0;pass<2;pass++){
                                mat.SetFloat("_Leather",pass*enabled);
                                cam.Render();Graphics.Blit(full,rt);RenderTexture.active=rt;
                                frame.ReadPixels(new Rect(0,0,800,900),0,0,false);
                                File.WriteAllBytes(Path.Combine(folder,$"shoe{angle}_{pass}.png"),frame.EncodeToPNG());
                            }
                        }
                        tr.rotation=rot;tr.position=pos;cam.orthographicSize=size;
                    }
                    if(i==-1&&n==55&&outfit&&System.Array.IndexOf(System.Environment.GetCommandLineArgs(),"-legReview")>=0){
                        var tr=cam.transform;var rot=tr.rotation;var pos=tr.position;float size=cam.orthographicSize;
                        var mat=outfit.sharedMaterial;float enabled=mat.GetFloat("_Hosiery");
                        cam.orthographicSize=.406f;
                        foreach(int angle in new[]{0,57,140}){
                            tr.rotation=Quaternion.Euler(0,angle,0);
                            tr.position=new Vector3(0,.414f,0)-tr.forward*4;
                            for(int pass=0;pass<2;pass++){
                                mat.SetFloat("_Hosiery",pass*enabled);
                                cam.Render();Graphics.Blit(full,rt);RenderTexture.active=rt;
                                frame.ReadPixels(new Rect(0,0,800,900),0,0,false);
                                File.WriteAllBytes(Path.Combine(folder,$"leg{angle}_{pass}.png"),frame.EncodeToPNG());
                            }
                        }
                        tr.rotation=rot;tr.position=pos;cam.orthographicSize=size;
                    }
                    if(emotions&&n==56){
                        var originalSize=cam.orthographicSize;var pos=cam.transform.position;
                        cam.orthographicSize=.435f;
                        cam.transform.position+=Vector3.up*.42f;
                        cam.Render();Graphics.Blit(full,rt);RenderTexture.active=rt;
                        frame.ReadPixels(new Rect(0,0,800,900),0,0,false);
                        File.WriteAllBytes(Path.Combine(folder,"portrait.png"),frame.EncodeToPNG());
                        cam.orthographicSize=originalSize;cam.transform.position=pos;
                    }
                    cam.Render();Graphics.Blit(full,rt);RenderTexture.active=rt;
                    frame.ReadPixels(new Rect(0,0,800,900),0,0,false);
                    File.WriteAllBytes(Path.Combine(folder,film?index.ToString("D4")+".jpg":$"{i}_{n:D3}.jpg"),frame.EncodeToJPG(96));
                    index++;yield return null;
                }
                n++;
            }while(i<0?n<(emotions?578:ordinary?875:80):n<limit&&expression.Leisure.Current>=0);
            if(i==7||i==8){
                Debug.Log($"PROP {i} visible={shown} peak={checkedFrames}/51 minGap={minGap*1000:F2}mm");
                if(minGap<0 || shown<110 || checkedFrames!=51)
                    throw new System.Exception("Prop occlusion or visibility regression "+i);
            }
            if(i>=0&&(n<180||n>=limit||slide>.0005f||step>.040f||float.IsNaN(step)))
                throw new System.Exception("Invalid idle trajectory "+i+" frames="+n+" step="+step+" slide="+slide+" at="+at);
            if(quickArm&&i==3)break;
            Debug.Log($"IDLE {i} frames={n} ankleMm={slide*1000:F3} maxStepMm={step*1000:F2} at={at} fingerMm={finger*1000:F2}");
        }
        RenderTexture.active=old;cam.targetTexture=null;Destroy(frame);full.Release();rt.Release();
        if(!film&&!quickArm&&!stretchOnly&&!floatOnly&&!refs&&!ordinary){
            // Run the real random scheduler without preview requests. SamplePose
            // restores the underlying rig each time, including during pauses.
            Switch(0);
            int seen=0,previous=-1,started=0,restFrames=0;
            for(int j=0;j<45*900 && started<13;j++){
                SamplePose(dt);
                expression.Step(dt,0,Vector2.zero,"","",0,dt,blend);
                int id=expression.Leisure.Current;
                if(id<0)restFrames++;
                if(previous<0&&id>=0){
                    if((started<12&&(seen&(1<<id))!=0)||restFrames<(started>0?245:100))
                        throw new System.Exception("Idle schedule repeated or rushed");
                    seen|=1<<id;started++;
                    Debug.Log($"IDLE auto={id} rest={restFrames*dt:F2}");
                    restFrames=0;
                }
                previous=id;
            }
            if(seen!=4095 || started!=13)throw new System.Exception("Incomplete idle schedule");
            expression.Idle=false;
            for(int j=0;j<45*17;j++){
                SamplePose(dt);expression.Step(dt,0,Vector2.zero,"","",0,dt,blend);
                if(j>50&&expression.Leisure.Current>=0)throw new System.Exception("Idle disable failed");
            }
            Debug.Log("IDLE schedule PASS");
        }
        if(trace!=null)File.WriteAllText(Path.Combine(folder,"pose-trace.txt"),trace.ToString());
        Debug.Log("IDLE complete "+index);Application.Quit();
    }
}


