using UnityEngine;
using System.IO;
using System.Collections;
public sealed partial class Gilberta {
    void RecordGlove(string dir,int key,float fraction){
        if(contact<.998f||staff.Shaft.localScale.y<.65f)return;
        var skin=Model.GetComponentInChildren<SkinnedMeshRenderer>();
        var mesh=new Mesh();skin.BakeMesh(mesh);
        var wrist=Bone("手首.R");var b=skin.bones;var w=skin.sharedMesh.boneWeights;
        var vert=mesh.vertices;var tris=mesh.triangles;var map=new int[vert.Length];
        var origin=(digit[3].position+digit[6].position)*.5f;
        var x=(digit[9].position-digit[0].position).normalized;
        var z=Vector3.Cross(x,digit[3].position-wrist.position).normalized;
        var y=Vector3.Cross(z,x);
        using(var writer=new BinaryWriter(File.Create(Path.Combine(dir,"glove"+key+"_"+Mathf.RoundToInt(fraction*100)+".bin")))){
            void Point(Vector3 v){v=(v-origin)*1000;writer.Write(Vector3.Dot(v,x));writer.Write(Vector3.Dot(v,y));writer.Write(Vector3.Dot(v,z));}
            Point(staff.Shaft.TransformPoint(0,along,0));Point(origin+staff.Shaft.up*.001f);
            foreach(var d in digit)Point(d.position);
            foreach(var n in new[]{"親指０.R","親指１.R","親指２.R","親指先.R"})Point(Bone(n).position);
            int count=0;
            for(int i=0;i<vert.Length;i++){
                var joint=b[w[i].boneIndex0];
                if(!joint.IsChildOf(wrist))continue;
                map[i]=++count;Point(skin.transform.TransformPoint(vert[i]));
                writer.Write(System.Array.IndexOf(digit,joint)>=0?System.Array.IndexOf(digit,joint):joint.name.Contains("親")?12:13);
            }
            for(int i=0;i<tris.Length;i+=3){
                int l=map[tris[i]],m=map[tris[i+1]],n=map[tris[i+2]];
                if(l*m*n==0)continue;writer.Write(l-1);writer.Write(m-1);writer.Write(n-1);
            }
            writer.Write(count);
        }
        Destroy(mesh);
    }
    void MeasureSeat(string dir,int tick){
        var shaft=staff.Shaft;
        var skin=cardigan?outfit:Model.GetComponentInChildren<SkinnedMeshRenderer>();
        var m=new Mesh();skin.BakeMesh(m);
        var p=shaft.position;var z=shaft.up;
        var x=Vector3.Cross(z,Vector3.up).normalized;
        var y=Vector3.Cross(x,z);
        var vs=m.vertices;var b=skin.bones;var w=skin.sharedMesh.boneWeights;
        var hip=(Bone("足D.L").position+Bone("足D.R").position)*.5f;
        using(var writer=new BinaryWriter(File.Create(Path.Combine(dir,"Drop"+tick.ToString("D4")+".bin")))){
            void Put(Vector3 v,int kind){
                writer.Write(Vector3.Dot(v-p,x));writer.Write(Vector3.Dot(v-p,y));writer.Write(Vector3.Dot(v-p,z));writer.Write((float)kind);
            }
            Put(hip,-1);Put(Bone("ひざD.L").position,-2);Put(Bone("ひざD.R").position,-3);
            for(int k=0;k<vs.Length;k++){
                var v=skin.transform.TransformPoint(vs[k]);
                if((v-hip).sqrMagnitude>.43f*.43f)continue;
                var bone=b[w[k].boneIndex0];
                Put(v,bone==Bone("下半身")?1:bone.IsChildOf(Bone("足D.L"))||bone.IsChildOf(Bone("足D.R"))?2:3);
            }
        }
        Destroy(m);
    }
    IEnumerator LibraryReview(){
        recording=true;cam.enabled=false;expression=new PetExpression(this,51);Switch(0);
        var rt=new RenderTexture(256,300,24);cam.targetTexture=rt;cam.aspect=256f/300;
        cam.orthographicSize=1.56f;cam.transform.position=new Vector3(0,.96f,-4);
        var pic=new Texture2D(256,300,TextureFormat.RGB24,false);
        var dir=Path.Combine(Application.dataPath,"..","LibraryFrames");Directory.CreateDirectory(dir);
        root.localRotation=Quaternion.identity;blend=1;
        if(System.Array.IndexOf(System.Environment.GetCommandLineArgs(),"-armLoad")>=0){
            var arm=Bone("腕.L");var low=Bone("ひじ.L");var skin=cardigan?outfit:Model.GetComponentInChildren<SkinnedMeshRenderer>();
            var geo=skin.sharedMesh;var weights=geo.boneWeights;var bones=skin.bones;var restPoints=geo.vertices;
            int sub=cardigan?0:System.Array.FindIndex(skin.sharedMaterials,m=>m.name=="Cloth");
            var uv=new System.Collections.Generic.List<Vector3>();geo.GetUVs(2,uv);
            var loadMap=skin.sharedMaterials[sub].GetTexture("_ArmPull") as Texture2D;var pullUV=geo.uv4;var map=cardigan?null:skin.sharedMaterials[sub].GetTexture("_Drape") as Texture2D;
            bool realStretch=System.Array.IndexOf(System.Environment.GetCommandLineArgs(),"-armStretch")>=0;
            bool front37=System.Array.IndexOf(System.Environment.GetCommandLineArgs(),"-front37")>=0;
            if(front37){realStretch=true;expression.Idle=true;expression.Leisure.library.Start(37);}
            else if(realStretch)expression.Leisure.Request(3);
            for(int j=0;j<=(front37?440:realStretch?240:170);j++){
                const float dt=.025f;
                SamplePose(dt);expression.Step(dt,0,Vector2.zero,"","",0,dt,blend);
                float tilt=Mathf.Lerp(-75,77,Mathf.Clamp01(Mathf.Min(j,160-j)/70f));
                var aim=Quaternion.AngleAxis(tilt,Vector3.forward)*Vector3.right-Vector3.forward*.17f;
                if(!realStretch)arm.rotation=Quaternion.FromToRotation(low.position-arm.position,aim)*arm.rotation;
                var other=Bone("腕.R");var otherLow=Bone("ひじ.R");
                var otherAim=Quaternion.AngleAxis(-tilt,Vector3.forward)*Vector3.left-Vector3.forward*.17f;
                if(!realStretch)other.rotation=Quaternion.FromToRotation(otherLow.position-other.position,otherAim)*other.rotation;
                cuffs.FitArms();FitGrip();spring.Step(dt,expression.Leisure,-1,null,-1);
                if(!cardigan)cuffs.Simulate(dt);SkirtStep(dt);
                if(j%(front37?5:10)!=0)continue;
                if(front37&&j>10&&!expression.Leisure.library.Playing)break;
                var m=new Mesh();skin.BakeMesh(m);var verts=m.vertices;
                var path=Path.Combine(dir,(front37?"Front":realStretch?"Reach":"Sewn")+j.ToString("D2"));
                using(var wr=new BinaryWriter(File.Create(path+".bin"))){
                    void V(Vector3 v){wr.Write(v.x);wr.Write(v.y);wr.Write(v.z);}
                    V(arm.position);V(low.position);wr.Write(verts.Length);
                    for(int k=0;k<verts.Length;k++){
                        var v=skin.transform.TransformPoint(verts[k]);
                        if(map&&Mathf.Abs(uv[k].z)>.5f){var c=map.GetPixel((int)(uv[k].x*map.width),(int)(uv[k].y*map.height));v+=new Vector3(c.r,c.g,c.b);}
                        if(pullUV[k].y>0){var off=loadMap.GetPixel((int)(pullUV[k].x*loadMap.width),(int)(pullUV[k].y*loadMap.height));v+=new Vector3(off.r,off.g,off.b);}V(restPoints[k]);V(v);wr.Write(weights[k].boneIndex0);
                    }
                    foreach(int k in geo.GetTriangles(sub))wr.Write(k);
                }
                if(j==0)File.WriteAllLines(path+".txt",System.Array.ConvertAll(bones,k=>k?k.name:"?"));
                Destroy(m);
                for(int angle=0;angle<=4;angle++){
                    cam.transform.rotation=Quaternion.Euler(front37?0:-14,angle>2?(angle-3)*(front37?40:65):-angle*(front37?40:65),0);cam.orthographicSize=.218f;
                    cam.transform.position=(angle>2?other:arm).position-Vector3.up*.04f-cam.transform.forward*3;
                    if(realStretch&&angle==2){
                        cam.transform.SetPositionAndRotation(new Vector3(0,1.31f,-3),Quaternion.identity);
                        cam.orthographicSize=.70f;
                    }
                    cam.Render();RenderTexture.active=rt;pic.ReadPixels(new Rect(0,0,256,300),0,0);pic.Apply();RenderTexture.active=null;
                    File.WriteAllBytes(path+"_"+angle+".jpg",pic.EncodeToJPG(97));
                }
                yield return null;
            }
            Application.Quit();yield break;
        }
        if(System.Array.IndexOf(System.Environment.GetCommandLineArgs(),"-studioSet")>=0){
            var g=expression.Leisure.library;
            expression.Idle=true;
            bool randomTest=System.Array.IndexOf(System.Environment.GetCommandLineArgs(),"-randomEquip")>=0;
            if(randomTest){
                int direct=0,late=0,stop=0;
                for(int trial=0;trial<500;trial++){
                    g.BeginStaff();
                    var seen=new System.Collections.Generic.HashSet<int>();
                    if(!g.Keeping)stop++;
                    while(g.Keeping){
                        int candidate=g.PendingStaff;
                        if(!seen.Add(candidate)||candidate==504)throw new System.Exception("Repeated staff action");
                        if(candidate==506){if(seen.Count==1)direct++;else late++;}
                        g.Seek(1);g.Step(.01f,false);g.Step(8.1f,false);
                        if(g.Key!=candidate)throw new System.Exception("Missed handoff");
                    }
                    g.Reset();
                }
                Debug.Log($"RandomEquip 500 stop={stop} direct={direct} later={late}");
                if(stop*direct*late==0)throw new System.Exception("Staff distribution");
            }
            int run=0;
            foreach(int key in randomTest?new[]{506,504,504}:new[]{609,625,626,619,622,504}){
                yaw=key==609?180:0;root.localRotation=Quaternion.Euler(0,yaw,0);
                if(key==504){
                    run++;
                    for(int trial=0;trial<2400;trial++){
                        g.BeginStaff();
                        if(run==1&&g.PendingStaff==506)break;
                        if(run==2&&g.PendingStaff==503){
                            g.Seek(1);g.Step(.01f,false);g.Step(8.1f,false);
                            if(g.PendingStaff==506)break;
                        }
                    }
                }else g.Start(key);
                int frames=0,lastKey=0;float next=0,maxDelta=0;bool equip=false;
                Vector3 lastWrist=Vector3.zero;float minClear=10,maxEquip=0,atTime=0;
                float maxAngle=0,handHeight=0;Quaternion prevHand=Quaternion.identity;
                while(g.Playing&&frames++<2300){
                    const float dt=1f/30;gripDelta=dt;
                    SamplePose(dt);expression.Step(dt,0,Vector2.zero,"","",0,dt,blend);
                    cuffs.FitArms();FitGrip();spring.Step(dt,expression.Leisure,-1,ActiveShaft,-1);cuffs.Simulate(dt);SkirtStep(dt);
                    if(!g.Playing)break;
                    if(lastKey!=g.Key){
                        Debug.Log($"STUDIO {g.Key} at {frames*dt:F2}");next=0;lastKey=g.Key;
                    }
                    if(lastKey==506) equip=true;
                    if(equip&&lastKey!=506){g.Reset();break;}
                    if(run==0&&g.SourceTime>=10.95f&&frames<480&&(!staff.Shaft.gameObject.activeSelf||contact<.99f))throw new System.Exception("Solo return");
                    var wrist=Bone("手首.R").position;
                    if(frames>1)maxDelta=Mathf.Max(maxDelta,(wrist-lastWrist).magnitude);
                    if(lastKey==506){
                        if(g.SourceTime>1.5f&&g.SourceTime<5.8f&&(contact!=0||!staff.Shaft.gameObject.activeSelf||Mathf.Abs(staff.Shaft.up.y)>.6f))
                            throw new System.Exception("Invalid seat");

                        maxAngle=Mathf.Max(maxAngle,Quaternion.Angle(prevHand,Bone("手首.R").rotation));
                        handHeight=Mathf.Max(handHeight,wrist.y);
                        if((wrist-lastWrist).magnitude>maxEquip){maxEquip=(wrist-lastWrist).magnitude;atTime=g.SourceTime;}
                        if(staff.Shaft.gameObject.activeSelf)minClear=Mathf.Min(minClear,Vector3.Cross(staff.Shaft.up,Bone("頭").position-staff.Shaft.position).magnitude);
                    }
                    prevHand=Bone("手首.R").rotation;lastWrist=wrist;
                    if(run==0&&lastKey==506&&g.SourceTime>5.85f&&g.SourceTime<7.18f)
                        MeasureSeat(dir,Mathf.RoundToInt(g.SourceTime*1000));
                    if(lastKey!=506||run!=0||g.SourceTime<5.8f||g.SourceTime<next)continue;
                    if(g.SourceTime>9.05f)Debug.Log($"RETURN t={g.SourceTime:F2} reach={catchReach:F2} curl={contact:F2} clearance={staff.Shaft.position.y+BottomOffset(staff.Shaft)-cuffs.SoleLevel():F3}");
                    next=g.SourceTime+(g.SourceTime<7f?.08f:g.SourceTime<9f?.14f:.051f);
                    cam.orthographicSize=lastKey==506?1.39f:1.56f;
                    cam.transform.SetPositionAndRotation(new Vector3(0,.96f,-4),Quaternion.identity);
                    cam.Render();RenderTexture.active=rt;pic.ReadPixels(new Rect(0,0,256,300),0,0);pic.Apply();RenderTexture.active=null;
                    File.WriteAllBytes(Path.Combine(dir,$"Drop{run}_{lastKey}_{frames:D4}.jpg"),pic.EncodeToJPG(91));
                    if(run==0){
                        cam.orthographicSize=.52f;cam.transform.rotation=Quaternion.Euler(2,112,0);
                        cam.transform.position=Bone("下半身").position-cam.transform.forward*3;
                        if(g.SourceTime>9f){
                            cam.transform.rotation=Quaternion.Euler(6,32,0);cam.orthographicSize=.235f;
                            cam.transform.position=Bone("手首.R").position-cam.transform.forward*3;
                        }
                        cam.Render();RenderTexture.active=rt;pic.ReadPixels(new Rect(0,0,256,300),0,0);pic.Apply();RenderTexture.active=null;
                        File.WriteAllBytes(Path.Combine(dir,$"DropSide506_{frames:D4}.jpg"),pic.EncodeToJPG(94));
                    }
                    yield return null;
                }
                Debug.Log($"DONE {key} {frames/30f:F2}s yaw={yaw:F2} maxWrist={maxDelta:F3} grip={gripError:F5} equip={equip} clear={minClear:F3} handHeight={handHeight:F3} maxAngle={maxAngle:F1} wrist506={maxEquip:F3}@{atTime:F2}");
                if(g.Playing||key==504&&!equip||float.IsNaN(maxDelta))throw new System.Exception("Studio check "+key);
            }
            Application.Quit();yield break;
        }
        if(System.Array.IndexOf(System.Environment.GetCommandLineArgs(),"-palmSweep")>=0){
            expression.Idle=true;
            var g=expression.Leisure.library;g.Start(59);
            for(int i=0;i<36;i++){
                pressAngle=.055f+(i%6)*.019f;extendAngle=(i/6)*1.8f;
                g.Seek(.45f);
                SamplePose(.016f);expression.Step(.016f,0,Vector2.zero,"","",0,.016f,1);
                cuffs.FitArms();FitGrip();
                yield return null;
                cam.transform.rotation=Quaternion.identity;cam.orthographicSize=.126f;
                cam.transform.position=(Bone("手首.L").position+Bone("手首.R").position)*.5f+Vector3.up*.07f-Vector3.forward*3;
                cam.Render();RenderTexture.active=rt;pic.ReadPixels(new Rect(0,0,256,300),0,0);pic.Apply();RenderTexture.active=null;
                File.WriteAllBytes(Path.Combine(dir,"Sweep"+i+".jpg"),pic.EncodeToJPG(95));
            }
            Application.Quit();yield break;
        }
        foreach(int show in new[]{501,503,504,505}){
        var lib504=expression.Leisure.library;lib504.Start(show);
        float last=-1;int count504=0;Vector3 previous=Vector3.zero;float peak=0;
        while(lib504.Playing&&count504++<1200){
            float step=1f/60;
            SamplePose(step);expression.Step(step,0,Vector2.zero,"","",0,step,blend);
            cuffs.FitArms();FitGrip();spring.Step(step,expression.Leisure,-1,ActiveShaft,-1);cuffs.Simulate(step);SkirtStep(step);
            float src=lib504.SourceTime*30;
            var tip=staff.Shaft.TransformPoint(0,.94f,0);
            if(count504>1&&lib504.Playing)peak=Mathf.Max(peak,Vector3.Distance(previous,tip));
            previous=tip;
            if(src-last<(show!=504?8:src>185?3:13)&&last>=0)continue;
            last=src;yield return null;
            cam.orthographicSize=1.34f;cam.transform.rotation=Quaternion.identity;
            cam.transform.position=new Vector3(0,.96f,-4);
            cam.Render();RenderTexture.active=rt;pic.ReadPixels(new Rect(0,0,256,300),0,0);pic.Apply();RenderTexture.active=null;
            File.WriteAllBytes(Path.Combine(dir,"Show"+show+"_"+Mathf.RoundToInt(src).ToString("D3")+".jpg"),pic.EncodeToJPG(90));
        }
        Debug.Log("Staff travel peak "+peak+" samples "+count504);}
        expression.Reset();
        expression.Idle=false;
        for(int i=0;i<LeisureLibrary.WandIds.Length;i++){
            expression.Leisure.Request(PetIdle.Titles.Length+i);
            for(int n=0;n<(LeisureLibrary.WandIds[i]==504?7200:800);n++){
                SamplePose(.025f);
                expression.Step(.025f,0,Vector2.zero,"","",0,.025f,blend);
                if(wandKey!=0){cuffs.FitArms();FitGrip();}
                if(n>40&&!expression.Leisure.library.Playing)break;
                if(n==38&&(!staff.Shaft.gameObject.activeSelf||wandKey!=LeisureLibrary.WandIds[i]))throw new System.Exception("Missing staff "+i);
            }
            if(staff.Shaft.gameObject.activeSelf)throw new System.Exception("Leaked staff");
        }
        expression.Leisure.library.Start(503);
        expression.Leisure.library.Seek(.42f);
        expression.Idle=true;
        for(int j=0;j<54;j++){
            if(j==2)expression.Presets.Select(2);
            if(j==28)expression.Presets.Select(-1);
            SamplePose(1f/60);expression.Step(1f/60,0,Vector2.zero,"","",0,1f/60,blend);
            if(j%5==0){
                cam.transform.rotation=Quaternion.identity;cam.orthographicSize=.214f;
                cam.transform.position=Bone("頭").position+Vector3.up*.075f-Vector3.forward*3;
                yield return null;cam.Render();RenderTexture.active=rt;pic.ReadPixels(new Rect(0,0,256,300),0,0);pic.Apply();RenderTexture.active=null;
                File.WriteAllBytes(Path.Combine(dir,"Face"+j+".jpg"),pic.EncodeToJPG(90));
            }
        }
        Switch(SpecialDash);SamplePose(.02f);Switch(0);expression.Idle=true;
        Debug.Log("Grip error "+gripError);Debug.Log("Staff tests passed");int launches=0;bool playing=false;
        for(int n=0;n<45*180;n++){
            SamplePose(1f/45);expression.Step(1f/45,0,Vector2.zero,"","",0,1f/45,blend);
            var lib=expression.Leisure.library;
            if(lib.Playing&&!playing){launches++;Debug.Log("Library auto "+lib.Key);}
            playing=lib.Playing;
        }
        expression.Leisure.library.Start(124);
        expression.Leisure.library.Seek(.5f);
        if(launches<3)throw new System.Exception("Library scheduler");
        expression.Idle=false;
        for(int n=0;n<60;n++){SamplePose(.02f);expression.Step(.02f,0,Vector2.zero,"","",0,.02f,blend);}
        if(expression.Leisure.library.Playing)throw new System.Exception("Library cancel");
        expression.Idle=true;Switch(0);blend=1;
        yaw=0;expression.Leisure.library.Start(609);
        if(expression.Leisure.library.Playing)throw new System.Exception("609 front");
        int checkedCount=0;var headRest=Bone("頭").rotation;
        foreach(var group in LeisureLibrary.Groups)foreach(int key in group){
            yaw=key==609?180:0;
            expression.Leisure.library.Start(key);
            for(int n=0;n<36;n++){
                var lib=expression.Leisure.library;
                if(n==14)lib.Seek(.46f);
                if(n==18)expression.Idle=false;
                SamplePose(.04f);expression.Step(.04f,0,Vector2.zero,"","",0,.04f,blend);
                cuffs.FitArms();FitGrip();spring.Step(.04f,expression.Leisure,-1,ActiveShaft,-1);
                if(float.IsNaN(Bone("手首.R").position.x))throw new System.Exception("Pose "+key);
            }
            if(expression.Leisure.library.Playing)throw new System.Exception("Interrupted "+key);
            expression.Idle=true;checkedCount++;
        }
        Debug.Log("Interrupted clips "+checkedCount);
        Transform[] check={Bone("頭"),Bone("上半身2"),Bone("手首.L"),Bone("手首.R"),Bone("足首D.L"),Bone("足首D.R")};
        var prev=new Vector3[6];var rot=new Quaternion[6];
        foreach(var group in LeisureLibrary.Groups)foreach(int key in group){
            yaw=key==609?180:0;
            var lib=expression.Leisure.library;
            expression.Presets.Select(2);
            root.localRotation=Quaternion.Euler(0,yaw,0);
            lib.Start(key);
            bool original=Resources.Load<TextAsset>("MotionData/Leisure/face"+key)!=null;
            float peakRight=-10,turnRange=0;Quaternion firstBody=Quaternion.identity;float minGap=1,maxHeight=0;int shot=0;float maxFace=0,priorFace=0,jump=0;
            float maxTurn=0,maxHand=0,maxHead=0,at=0,handAt=0;int sample=0;
            while(lib.Playing&&sample++<1400){
                const float dt=1f/30;
                SamplePose(dt);expression.Step(dt,0,Vector2.zero,"","",0,dt,blend);
                cuffs.FitArms();FitGrip();
                if(cardigan)SkirtStep(dt);
                if(lib.Playing){
                    if(key==59||key==105||key==136)minGap=Mathf.Min(minGap,handClearance);
                    if(key==186||key==190||key==201||key==202||key==206||key==609||key==616||key==617)
                        maxHeight=Mathf.Max(maxHeight,cuffs.ViewBounds(Quaternion.identity,false).height);
                }
                if(key==33&&lib.Playing){
                    var body=Bone("上半身2");
                    if(sample==1)firstBody=body.rotation;
                    turnRange=Mathf.Max(turnRange,Quaternion.Angle(firstBody,body.rotation));
                    float y=Bone("頭").position.y;
                    foreach(var name in rightStops){
                        var node=Bone(name);
                        if(node)peakRight=Mathf.Max(peakRight,node.position.y-y);
                    }
                    peakRight=Mathf.Max(peakRight,Bone("手首.R").position.y-y);
                }
                float amount=lib.NativeWeight+lib.PairWeight;
                if(float.IsNaN(amount)||lib.NativeWeight*lib.PairWeight!=0||expression.Presets.Selected!=2)throw new System.Exception("Face conflict "+key);
                maxFace=Mathf.Max(amount,maxFace);jump=Mathf.Max(jump,Mathf.Abs(amount-priorFace));priorFace=amount;
                if(lib.Playing&&key==59&&lib.SourceTime<1.05f)Debug.Log($"Closing {lib.SourceTime:F3} {handClearance:F5}");
                if(lib.Playing&&(key==59||key==105)&&lib.Phase>.45f&&lib.Phase<.46f)Debug.Log("CONTACT "+key+" "+handClearance);
                if(lib.Playing&&(key==59?shot<10&&lib.SourceTime>=.09f*(shot+1):(key==190||key==202||key==617)?shot<10&&lib.Phase>=.05f+.1f*shot:shot<2&&lib.Phase>=(shot==0?.32f:.70f))){
                    if(original?lib.NativeWeight<=0:lib.PairWeight<=0)throw new System.Exception("Missing face "+key);
                    yield return null;
                    var follow=Bone("頭").rotation*Quaternion.Inverse(headRest);
                    cam.transform.rotation=follow;cam.orthographicSize=.201f;
                    cam.transform.position=Bone("頭").position+follow*(Vector3.up*.075f-Vector3.forward*3);
                    cam.Render();RenderTexture.active=rt;pic.ReadPixels(new Rect(0,0,256,300),0,0);pic.Apply();RenderTexture.active=null;
                    File.WriteAllBytes(Path.Combine(dir,"CheckFace"+key+"_"+shot+".jpg"),pic.EncodeToJPG(91));
                    if(key==59||key==105||key==136){
                        cam.transform.rotation=Quaternion.identity;cam.orthographicSize=.225f;
                        cam.transform.position=(Bone("手首.L").position+Bone("手首.R").position)*.5f-Vector3.forward*3;
                        cam.Render();RenderTexture.active=rt;pic.ReadPixels(new Rect(0,0,256,300),0,0);pic.Apply();RenderTexture.active=null;
                        File.WriteAllBytes(Path.Combine(dir,"Palm"+key+"_"+shot+".jpg"),pic.EncodeToJPG(92));
                    }
                    if(cardigan||key==33||key==62||key==201||key==202||key==206||key==610||key==609||key==616||key==617||key==186||key==190){
                        cam.transform.rotation=Quaternion.identity;cam.orthographicSize=!cardigan&&key==62?.39f:1.06f;
                        cam.transform.position=!cardigan&&key==62?Bone("頭").position+new Vector3(0,-.055f,-4):new Vector3(0,.88f,-4);
                        cam.Render();RenderTexture.active=rt;pic.ReadPixels(new Rect(0,0,256,300),0,0);pic.Apply();RenderTexture.active=null;
                        File.WriteAllBytes(Path.Combine(dir,"FullRepair"+key+"_"+shot+".jpg"),pic.EncodeToJPG(92));
                    }
                    if(key==59||key==105){
                        var centre=(Bone("手首.L").position+Bone("手首.R").position)*.5f+Vector3.up*.06f;
                        cam.orthographicSize=.205f;cam.transform.rotation=Quaternion.Euler(0,60,0);
                        cam.transform.position=centre-cam.transform.forward*3;
                        cam.Render();RenderTexture.active=rt;pic.ReadPixels(new Rect(0,0,256,300),0,0);pic.Apply();RenderTexture.active=null;
                        File.WriteAllBytes(Path.Combine(dir,"SidePalm"+key+"_"+shot+".jpg"),pic.EncodeToJPG(91));
                    }
                    shot++;
                }
                for(int k=0;k<6;k++){
                    Vector3 p=check[k].position;var q=check[k].rotation;
                    if(sample>1){
                        float turn=Quaternion.Angle(rot[k],q);
                        if(float.IsNaN(turn)||float.IsInfinity(turn))throw new System.Exception("Invalid pose");
                        if(turn>maxTurn){maxTurn=turn;at=lib.SourceTime;}
                        float dist=(p-prev[k]).magnitude;
                        if(k==0)maxHead=Mathf.Max(maxHead,dist);
                        if((k==2||k==3)&&dist>maxHand){maxHand=dist;handAt=lib.SourceTime;}
                    }
                    prev[k]=p;rot[k]=q;
                }
            }
            if(maxHeight>0||minGap<1)Debug.Log($"Repair {key} gap={minGap:F4} bounds={maxHeight:F3}");
            if(key==33)Debug.Log($"SWAY33 turn={turnRange} peakAboveHeadPivot={peakRight}");
            if(key==609)Debug.Log("TURN end "+yaw);
            Debug.Log($"FACECHECK {key} {original} {shot} {maxFace:F3} {jump:F3} {priorFace:F3}");
            Debug.Log($"CALM {key} {sample} {maxTurn:F1} {at:F2} {maxHand:F3} {handAt:F2} {maxHead:F3}");
            yield return null;
        }
        var chain=expression.Leisure.library;
        expression.Idle=true;blend=1;
        float minFloor=10,peakWrist=0,peakShift=0;int snaps=0;
        int longest=0;
        float maxGround=0,maxDrift=0,minAlong=10,maxAlong=-10;
        float clearance=10;
        int captures=0;
        for(int trial=0;trial<32&&longest<4;trial++){
            var priorWrist=Bone("手首.R").rotation;var priorPoint=Bone("手首.R").position;
            chain.BeginStaff();int heldFrames=0;int mask=0,previousKey=0,total=0;
            for(int n=0;n<4800&&chain.Playing;n++){
                if(chain.Keeping&&chain.Phase>=1)heldFrames++;
                if(chain.Key!=previousKey){
                    if(previousKey!=0){
                        float interval=heldFrames*.04f;
                        Debug.Log("Staff interval "+interval);
                        if(interval<4.999f||interval>8.041f)throw new System.Exception("Staff pause duration");
                        heldFrames=0;
                    }
                    int bit=1<<System.Array.IndexOf(LeisureLibrary.WandIds,chain.Key);
                    if((mask&bit)!=0)throw new System.Exception("Repeated staff");
                    mask|=bit;previousKey=chain.Key;total++;
                }
                var before=staff.Shaft.localRotation;
                int beforeKey=chain.Key;
                SamplePose(.04f);expression.Step(.04f,0,Vector2.zero,"","",0,.04f,blend);
                cuffs.FitArms();FitGrip();
                if(chain.Playing&&chain.Key!=beforeKey)Debug.Log("Handoff angle "+Quaternion.Angle(before,staff.Shaft.localRotation));
                var current=Bone("手首.R");
                if(chain.Playing&&restBlend>.001f&&restBlend<.9999f){
                    var shaft=staff.Shaft;
                    if(shaft.up.y>.8f)minFloor=Mathf.Min(minFloor,shaft.position.y+BottomOffset(shaft)-planted.y);
                    peakWrist=Mathf.Max(peakWrist,Quaternion.Angle(current.rotation,priorWrist));
                    peakShift=Mathf.Max(peakShift,Vector3.Distance(current.position,priorPoint));
                    if(snaps<70){
                        yield return null;
                        cam.transform.rotation=Quaternion.identity;cam.orthographicSize=1.19f;
                        cam.transform.position=new Vector3(0,.94f,-4);
                        cam.Render();RenderTexture.active=rt;pic.ReadPixels(new Rect(0,0,256,300),0,0);pic.Apply();RenderTexture.active=null;
                        File.WriteAllBytes(Path.Combine(dir,"Ease"+snaps+".jpg"),pic.EncodeToJPG(91));snaps++;
                    }
                }
                priorWrist=current.rotation;priorPoint=current.position;
                if(chain.Playing&&heldFrames>0&&chain.Phase>=1){
                    var shaft=staff.Shaft;
                    maxGround=Mathf.Max(maxGround,Mathf.Abs(shaft.position.y+BottomOffset(shaft)-planted.y));
                    maxDrift=Mathf.Max(maxDrift,Vector3.Distance(planted,shaft.position+shaft.up*BottomOffset(shaft)/shaft.up.y));
                    minAlong=Mathf.Min(minAlong,along);maxAlong=Mathf.Max(maxAlong,along);
                    foreach(string bone in new[]{"足D.R","ひざD.R","足首D.R","足D.L","ひざD.L","足首D.L"}){
                        var joint=Bone(bone);if(!joint)continue;
                        clearance=Mathf.Min(clearance,Vector3.Cross(shaft.up,joint.position-shaft.position).magnitude);
                    }
                    if(captures<3&&heldFrames==35){
                        yield return null;
                        cam.transform.rotation=Quaternion.Euler(0,45*captures,0);cam.orthographicSize=1.14f;
                        cam.transform.position=new Vector3(0,.94f,0)-cam.transform.forward*4;
                        cam.Render();RenderTexture.active=rt;pic.ReadPixels(new Rect(0,0,256,300),0,0);pic.Apply();RenderTexture.active=null;
                        File.WriteAllBytes(Path.Combine(dir,"Rest"+captures+".jpg"),pic.EncodeToJPG(94));captures++;
                    }
                }
                if(chain.Playing&&(chain.Keeping||chain.Phase<.35f)&&(total>1||heldFrames>0)&&!staff.Shaft.gameObject.activeSelf)throw new System.Exception("Lost staff");
            }
            if(chain.Playing||wandKey!=0)throw new System.Exception("Chain leaked");
            longest=Mathf.Max(longest,total);
        }
        Debug.Log($"Ground gap {maxGround} drift {maxDrift} along {minAlong} {maxAlong} base {gripStaff.bounds.min.y}");
        Debug.Log("Rest clearance "+clearance+" grip "+gripError);
        Debug.Log($"Transition minFloor {minFloor} wrist {peakWrist} step {peakShift} snaps {snaps}");
        Debug.Log("Staff chain longest "+longest);
        if(cardigan){
            foreach(int k in new[]{59,105}){
                chain.Start(k);
                foreach(bool knit in new[]{true,false,true}){
                    Wear(knit);chain.Seek(.5f);
                    SamplePose(.016f);expression.Step(.016f,0,Vector2.zero,"","",0,.016f,1);
                    cuffs.FitArms();FitGrip();SkirtStep(.016f);
                    if(cardigan!=knit||float.IsNaN(handClearance)||handClearance<-.0005f||handClearance>.002f)
                        throw new System.Exception("Outfit contact "+k+" "+knit+" "+handClearance);
                    Debug.Log("Outfit contact "+k+" "+knit+" "+handClearance);
                }
                chain.Reset();
            }
        }
        Debug.Log("Library review complete");Application.Quit();
    }
}







