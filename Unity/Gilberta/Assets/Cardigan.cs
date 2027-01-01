using System;
using System.IO;
using UnityEngine;

// Local conversion of Gilberta Date Cardigan by Experi42. Original mesh stays intact.
public sealed partial class Gilberta {
    ArmholeTension knitTension;
    SkinnedMeshRenderer outfit;
    Material[] hiddenLayers;
    Transform[] pleats=new Transform[24];
    float[] angles=new float[24],rates=new float[24];
    Transform belt,chestAnchor;
    Quaternion beltBind,chestBind;
    readonly Transform[] caps=new Transform[2];
    readonly Quaternion[] capBind=new Quaternion[2];
    readonly float[] pressure=new float[24],restRadius=new float[24];
    readonly Vector3[] supports=new Vector3[24],lastEdge=new Vector3[24],airflow=new Vector3[24];
    bool settleKnit=true;
    Transform knitHead;
    MaterialPropertyBlock knitLighting;
    static readonly int headShadowId=Shader.PropertyToID("_HeadCenter");
    static readonly int armShadowL=Shader.PropertyToID("_SleeveLeft");
    static readonly int armShadowR=Shader.PropertyToID("_SleeveRight");
    readonly Transform[] sleeves=new Transform[2],wrists=new Transform[2];
    readonly Vector3[] lastWrist=new Vector3[2],shift=new Vector3[2],motionRate=new Vector3[2];
    Transform[] thighs,shins;

    bool cardigan;
    PalmSurface knitHands;
    PalmSurface ActiveHands=>cardigan?knitHands:cuffs.Hands;
    public bool WearsKnit=>cardigan;
    readonly Transform[] sleeveEnds=new Transform[2];
    readonly Vector3[] cuffShift=new Vector3[2],cuffRate=new Vector3[2];
    readonly float[] desired=new float[24];
    float bias,biasRate;
    static float SoftFloor(float x,float floor,float width){
        float d=Mathf.Clamp(width-Mathf.Abs(x-floor),0,width);
        return Mathf.Max(x,floor)+.25f*d*d/width;
    }
    void Wear(bool on,bool persist=false){
        try{
            if(on&&!outfit)LoadOutfit();
            if(outfit){
                foreach(var m in hiddenLayers)m.SetFloat("_Cut",on?2:0);
                outfit.enabled=on;
                settleKnit=true;
                for(int i=0;i<2;i++)lastWrist[i]=wrists[i].position;
            }
            knitHands?.ReleaseContact();
            cuffs?.ReleaseContact();
            cardigan=on;
            if(persist)Save("cardigan",on?1:0);
        }catch(Exception e){Debug.LogException(e);Notice("开衫加载失败，保留原装");}
    }
    void LoadOutfit(){
        var original=root.GetComponentInChildren<SkinnedMeshRenderer>();
        hiddenLayers=Array.FindAll(original.sharedMaterials,m=>m.name=="Cloth"||m.name=="肌");
        if(hiddenLayers.Length!=2)throw new InvalidDataException("Missing original layers");
        using(var stream=File.OpenRead(Path.Combine(Application.dataPath,"..","Cardigan.bytes")))
        using(var r=new BinaryReader(stream)){
            if(r.ReadUInt32()!=0x33434447)throw new InvalidDataException("Expected GDC3");
            int size=r.ReadInt32(),count=r.ReadInt32(),indices=r.ReadInt32();
            int clothIndices=r.ReadInt32(),clothBytes=r.ReadInt32();
            if(count!=48194||indices!=204753||clothIndices!=195618||size<1||size>4096||
               clothBytes<=0||clothBytes>=stream.Length-stream.Position-size-count*56-indices*2)
                throw new InvalidDataException("Incomplete cardigan or skin data");
            var names=System.Text.Encoding.UTF8.GetString(r.ReadBytes(size)).Split('|');
            var rig=new Transform[names.Length];
            var bind=new Matrix4x4[names.Length];
            var src=original.bones;var bp=original.sharedMesh.bindposes;
            belt=Bone("下半身");
            thighs=new[]{Bone("足D.L"),Bone("足D.R")};
            shins=new[]{Bone("ひざD.L"),Bone("ひざD.R")};
            for(int i=0;i<names.Length;i++){
                bool extra=names[i][0]=='#';
                bool cuff=names[i][0]=='%';
                bool knit=cuff||names[i][0]=='~';
                bool cap=names[i][0]=='^';
                var b=extra?belt:Bone(cap?"腕"+names[i].Substring(1):knit?"ひじ"+names[i].Substring(1):names[i]);
                int k=Array.IndexOf(src,b);
                if(!b||k<0)throw new InvalidDataException("Missing joint "+names[i]);
                rig[i]=b;bind[i]=bp[k];
                if(cap){
                    int side=names[i]=="^.L"?0:1;
                    capBind[side]=bp[k].rotation;
                    rig[i]=caps[side]=new GameObject("Shoulder seam"+side).transform;
                    rig[i].SetParent(b,false);
                }
                if(knit){
                    int side=names[i].EndsWith(".L",StringComparison.Ordinal)?0:1;
                    rig[i]=new GameObject((cuff?"KnitEnd":"Knit")+side).transform;
                    if(cuff)sleeveEnds[side]=rig[i];else sleeves[side]=rig[i];
                    rig[i].SetParent(b,false);
                    wrists[side]=Bone("手首"+names[i].Substring(1));
                }
                if(extra){
                    int j=int.Parse(names[i].Substring(1));
                    rig[i]=pleats[j]=new GameObject("Pleat"+j).transform;
                    rig[i].SetParent(belt,false);
                }
            }
            for(int i=0;i<2;i++)if(!sleeves[i]||!sleeveEnds[i]||!caps[i])throw new InvalidDataException("Missing sleeve bindings");
            chestAnchor=Bone("上半身2");
            chestBind=bp[Array.IndexOf(src,chestAnchor)].rotation;
            beltBind=bp[Array.IndexOf(src,belt)].rotation;
            float sign=Mathf.Sign(bind[Array.IndexOf(names,"腕.L")].inverse.m03);
            Debug.Log("DRESS bind "+bind[Array.IndexOf(names,"腕.L")].inverse.GetColumn(3)+" scale "+original.transform.lossyScale);
            var points=new Vector3[count];var uv=new Vector2[count];var bw=new BoneWeight[count];
            var faces=new int[indices];
            for(int i=0;i<count;i++){
                points[i]=new Vector3(sign*r.ReadSingle(),r.ReadSingle(),sign*r.ReadSingle());
                uv[i]=new Vector2(r.ReadSingle(),r.ReadSingle());
                bw[i]=new BoneWeight{boneIndex0=(int)r.ReadSingle(),boneIndex1=(int)r.ReadSingle(),boneIndex2=(int)r.ReadSingle(),boneIndex3=(int)r.ReadSingle(),weight0=r.ReadSingle(),weight1=r.ReadSingle(),weight2=r.ReadSingle(),weight3=r.ReadSingle()};
            }
            // The sleeve rings occupy separate UV islands from the gloves.
            // Follow the forearm cuff even when the palm turns inward.
            var sleeveMap=new int[names.Length];
            for(int j=0;j<names.Length;j++){
                sleeveMap[j]=names[j]=="手首.L"?Array.IndexOf(names,"%.L"):
                    names[j]=="手首.R"?Array.IndexOf(names,"%.R"):j;
            }
            for(int j=0;j<count;j++){
                if(uv[j].x<.5f)continue;
                var w=bw[j];
                w.boneIndex0=sleeveMap[w.boneIndex0];w.boneIndex1=sleeveMap[w.boneIndex1];
                w.boneIndex2=sleeveMap[w.boneIndex2];w.boneIndex3=sleeveMap[w.boneIndex3];
                bw[j]=w;
            }
            // Taper only the concealed glove extension behind each wrist.
            // It rotates with the palm and otherwise cuts through a twisted cuff.
            for(int i=0;i<count;i++){
                var p=points[i];
                float x=Mathf.Abs(p.x);
                if(x<.43f||x>.49f||p.y<1.04f||p.y>1.16f||!names[bw[i].boneIndex0].StartsWith("手首"))continue;
                float trim=.83f*Mathf.SmoothStep(0,1,Mathf.InverseLerp(.49f,.443f,x));
                points[i]=Vector3.Lerp(p,new Vector3(Mathf.Sign(p.x)*.492f,1.091f,sign*.020f),trim);
            }
            var shades=new Color32[count];
            for(int i=0;i<count;i++)shades[i]=new Color32(r.ReadByte(),r.ReadByte(),r.ReadByte(),r.ReadByte());
            for(int i=0;i<24;i++){
                float t=i*Mathf.PI/12;
                supports[i]=new Vector3(Mathf.Sin(t)*sign,0,Mathf.Cos(t)*sign);
                restRadius[i]=.226f;
            }
            // Measure the narrowest point at each pleat, including the lining.
            for(int i=0;i<count;i++)if(shades[i].b==255&&points[i].y<.79f){
                int k=(24+Mathf.RoundToInt(Mathf.Atan2(points[i].x*sign,points[i].z*sign)*12/Mathf.PI))%24;
                restRadius[k]=Mathf.Min(restRadius[k],Vector3.Dot(points[i],supports[k]));
            }
            for(int i=0;i<indices;i++)faces[i]=r.ReadUInt16();
            // Taper the hidden end of each stocking under the boot tongue.
            // Keep the calf unchanged and allow room for ankle flexion.
            for(int i=0;i<count;i++){
                var p=points[i];
                if(p.y>.158f||p.y<.09f||uv[i].y<.66f||uv[i].x<.46f||uv[i].x>.62f)continue;
                float tuck=1-Mathf.SmoothStep(0,1,Mathf.InverseLerp(.112f,.158f,p.y));
                p.x=Mathf.Lerp(p.x,Mathf.Sign(p.x)*.078f,.23f*tuck);
                p.z=Mathf.Lerp(p.z,sign*.019f,.24f*tuck);
                points[i]=p;
            }
            var mesh=new Mesh{name="Date Cardigan",vertices=points,uv=uv,colors32=shades,bindposes=bind,boneWeights=bw,subMeshCount=2};
            mesh.SetTriangles(faces,0,clothIndices,0,false);
            mesh.SetTriangles(faces,clothIndices,indices-clothIndices,1,false);
            mesh.RecalculateNormals();mesh.RecalculateTangents();mesh.RecalculateBounds();
            // Bind-space UV islands exclude the stockings at the ankle.
            var leather=new Vector2[count];
            int shoes=0;
            for(int i=0;i<count;i++){
                if(points[i].y>.16f||uv[i].y>.233f)continue;
                float u=uv[i].x;
                if(!((u>.26f&&u<.45f)||(u>.785f&&u<.88f)))continue;
                leather[i]=new Vector2(1,points[i].y);
                shoes++;
            }
            mesh.uv2=leather;
            var tex=new Texture2D(2,2,TextureFormat.RGBA32,true,false){anisoLevel=4,filterMode=FilterMode.Trilinear};
            var bodyTex=new Texture2D(2,2,TextureFormat.RGBA32,true,false){name="Cardigan skin",wrapMode=TextureWrapMode.Clamp};
            if(!tex.LoadImage(r.ReadBytes(clothBytes),true)||
               !bodyTex.LoadImage(r.ReadBytes((int)(stream.Length-stream.Position)),true)||
               bodyTex.width!=512||bodyTex.height!=512)throw new InvalidDataException("Cardigan skin texture");
            var bodyMat=new Material(Resources.Load<Shader>("DateKnit")){name="Cardigan skin",mainTexture=bodyTex};
            bodyMat.SetFloat("_Skin",1f);
            
            var mat=new Material(Resources.Load<Shader>("DateKnit")){mainTexture=tex};
            
            var map=Resources.Load<TextAsset>("ShoeRelief");
            if(map&&shoes==1044){
                var detail=new Texture2D(2,2,TextureFormat.RGBA32,true,true){
                    name="Shoe relief",anisoLevel=8,filterMode=FilterMode.Trilinear,wrapMode=TextureWrapMode.Clamp};
                if(detail.LoadImage(map.bytes,true)){
                    mat.SetTexture("_Relief",detail);
                    mat.SetFloat("_Leather",1);
                    Debug.Log("SHOES "+shoes+" relief="+detail.width+" mips="+detail.mipmapCount);
                }
            }else Debug.LogWarning("SHOES default shading "+shoes);
            // The band and clasp have single-texel UVs. Supply a stable
            // bind-space height and circumferential coordinate for their trim.
            var hos=new System.Collections.Generic.List<Vector4>(count);
            int socks=0,bands=0,clasps=0;
            for(int i=0;i<count;i++){
                var p=points[i];var st=uv[i];float kind=0;
                if(p.y<.75f&&st.y>.66f&&st.x>.46f&&st.x<.62f){kind=1;socks++;}
                else if(p.y>.64f&&p.y<.78f&&Mathf.Abs(st.y-.811098f)<.0001f){
                    if(Mathf.Abs(st.x-.754046f)<.0001f){kind=2;bands++;}
                    if(Mathf.Abs(st.x-.656279f)<.0001f){kind=3;clasps++;}
                }
                float arc=kind==2?Mathf.Atan2(Mathf.Abs(p.x)-.081f,-sign*p.z-.0085f):0;
                hos.Add(new Vector4(kind,p.y,arc,0));
            }
            var hosiery=Resources.Load<TextAsset>("HosieryNormal");
            if(hosiery&&socks==1329&&clasps==100){
                var relief=new Texture2D(2,2,TextureFormat.RGBA32,true,true){
                    name="Hosiery relief",anisoLevel=8,filterMode=FilterMode.Trilinear,wrapMode=TextureWrapMode.Clamp};
                if(relief.LoadImage(hosiery.bytes,true)){
                    mesh.SetUVs(2,hos);
                    mat.SetTexture("_HosieryNormal",relief);
                    mat.SetFloat("_Hosiery",1);
                    Debug.Log($"HOSIERY socks={socks} bands={bands} clasps={clasps}");
                }
            }
            var go=new GameObject("Date Cardigan");
            go.transform.SetParent(original.transform,false);
            var skin=go.AddComponent<SkinnedMeshRenderer>();
            skin.sharedMesh=mesh;skin.bones=rig;skin.rootBone=original.rootBone;
            skin.sharedMaterials=new[]{mat,bodyMat};skin.updateWhenOffscreen=true;skin.localBounds=original.localBounds;
            knitHead=Bone("頭");
            knitLighting=new MaterialPropertyBlock();
            knitHands=new PalmSurface(skin,wrists,true);
            knitTension=new ArmholeTension(this,skin,0,true);
            outfit=skin;
            Debug.Log($"DRESS loaded {tex.width} skin={bodyTex.width} triangles={mesh.GetIndexCount(1)/3}");
        }
    }
    // Signed angle needed to move a sector past both thigh capsules. Work
    // in the bind-pose frame because the waist bone's local up is inverted.
    float HemContact(Vector3 down,Vector3 radial,float radius){
        float result=-18f;
        for(int k=0;k<2;k++){
            var thigh=shins[k].position-thighs[k].position;
            var hip=thighs[k].position-belt.position;
            float incline=Mathf.Atan2(Vector3.Dot(thigh,radial),Mathf.Max(.036f,Vector3.Dot(thigh,down)));
            var normal=radial*Mathf.Cos(incline)-down*Mathf.Sin(incline);
            float room=.087f+Vector3.Dot(hip,normal);
            float length=Mathf.Sqrt(radius*radius+.20f*.20f);
            float angle=incline-Mathf.Atan2(radius,.20f)+Mathf.Asin(Mathf.Clamp(room/length,-.85f,.85f));
            if(expression?.Leisure.library.Key==506){
                // A raised thigh supports only the panels crossing its capsule.
                var tangent=Vector3.Cross(down,radial);
                float side=Mathf.Abs(Vector3.Dot(hip+thigh.normalized*.17f,tangent));
                float proximity=1-Mathf.SmoothStep(0,1,Mathf.InverseLerp(.095f,.205f,side));
                angle=Mathf.Lerp(-12*Mathf.Deg2Rad,angle,proximity);
            }
            result=Mathf.Max(result,angle*Mathf.Rad2Deg);
        }
        return Mathf.Min(71,result);
    }
    static Vector3 EaseKnit(ref Vector3 value,ref Vector3 speed,Vector3 load,float dt,float response){
        var error=value-load;
        var move=(speed+response*error)*dt;
        float decay=Mathf.Exp(-response*dt);
        value=load+(error+move)*decay;
        speed=(speed-response*move)*decay;
        return value;
    }
    Transform[] brushNearSleeve;
    Vector3 BrushPressure(Vector3 wrist,Vector3 elbow,LeisureLibrary library){
        int k=library.Key;
        if(!library.SpeechPlaying||(k!=28&&k!=142&&k!=602&&k!=608))return Vector3.zero;
        if(brushNearSleeve==null){
            brushNearSleeve=new Transform[8];
            for(int n=0;n<brushNearSleeve.Length;n++)brushNearSleeve[n]=Bone("tail_base_M_a__jnt"+(1+n));
        }
        var mid=Vector3.Lerp(wrist,elbow,.16f);
        float nearest=1;
        var away=Vector3.zero;
        foreach(var joint in brushNearSleeve){
            if(!joint)continue;
            var r=mid-joint.position;
            float d=Mathf.Max(.000025f,r.sqrMagnitude);
            nearest=Mathf.Min(nearest,d);
            // Average the surface normal across links so passing one
            // joint does not change the direction on the next frame.
            away+=r/(d*d);
        }
        var shoulderAxis=(caps[0].parent.position-caps[1].parent.position).normalized;
        float held=library.SpokenGain;
        float near=1-Curve((Mathf.Sqrt(nearest)-.118f)/.061f);
        return (away.normalized*(k==142?.024f:.031f)+shoulderAxis*.014f)*near*Curve(held);
    }
    void SkirtStep(float dt){
        if(!cardigan||!outfit||dt<=0)return;
        bool reset=settleKnit||dt>.12f||!physicsOn;
        settleKnit=!physicsOn;
        dt=Mathf.Clamp(dt,.001f,.05f);
        var torso=chestAnchor.rotation*chestBind;
        var frame=belt.rotation*beltBind;
        var down=frame*Vector3.down;
        var spine=chestAnchor.position-belt.position;
        for(int i=0;i<2;i++){
            var shoulder=caps[i].parent;
            var turn=shoulder.rotation*capBind[i];
            caps[i].rotation=Quaternion.Slerp(torso,turn,.5f)*Quaternion.Inverse(capBind[i]);
            var elbow=sleeves[i].parent.position;
            var wrist=wrists[i].position;
            var axis=(wrist-elbow).normalized;
            var velocity=reset?Vector3.zero:Vector3.ClampMagnitude((wrist-lastWrist[i])/dt,1.7f);
            lastWrist[i]=wrist;
            // Project most of the weight across the arm. Let a loose sleeve
            // slide a few millimetres down the arm while keeping the cuff fixed.
            var gravity=Vector3.down*.021f-velocity*.009f;
            var load=gravity-axis*(.42f*Vector3.Dot(gravity,axis));
            var away=Vector3.zero;
            for(int j=0;j<3;j++){
                var sample=Vector3.Lerp(elbow,wrist,.19f+j*.28f)+load;
                float h=Mathf.Clamp(Vector3.Dot(sample-belt.position,spine)/Mathf.Max(.001f,spine.sqrMagnitude),.12f,1.38f);
                var normal=sample-(belt.position+spine*h);
                var push=normal.normalized*Mathf.Clamp(.185f-normal.magnitude,0,.041f);
                if(push.sqrMagnitude>away.sqrMagnitude)away=push;
            }
            var towardArm=Vector3.ProjectOnPlane(shoulder.position-elbow,axis).normalized;
            float fold=Mathf.SmoothStep(0,1,Mathf.InverseLerp(-.12f,.8f,Vector3.Dot((shoulder.position-elbow).normalized,axis)));
            var target=Vector3.ClampMagnitude(load+away*.86f-towardArm*(fold*.011f),.036f);
            float contact=Mathf.SmoothStep(0,1,Mathf.InverseLerp(.001f,.024f,away.magnitude));
            var edgeTarget=Vector3.ClampMagnitude(.75f*target+.009f*Vector3.down-.006f*velocity+away*.32f,.042f);
            // Crossed forearms support the cuff and limit its downward travel.
            var library=expression.Leisure.library;
            float joined=library.Key==59||library.Key==105?library.Joining:0;
            float support=Mathf.Max(expression.JoinedHands,joined);
            target*=1-.62f*support;
            edgeTarget*=1-.85f*support;
            if(reset){shift[i]=target;cuffShift[i]=edgeTarget;cuffRate[i]=motionRate[i]=Vector3.zero;}
            var move=EaseKnit(ref shift[i],ref motionRate[i],target,dt,Mathf.Lerp(14,28,contact));
            var edgeMove=EaseKnit(ref cuffShift[i],ref cuffRate[i],edgeTarget,dt,Mathf.Lerp(11,23,contact));
            sleeves[i].position=elbow+(physicsOn?move:Vector3.zero);
            // Leave room for both cuff rims when the forearms converge.
            var outward=Vector3.ProjectOnPlane(wrist-wrists[1-i].position,axis);
            float near=1-Mathf.SmoothStep(0,1,Mathf.InverseLerp(.07f,.185f,Vector3.Distance(wrist,wrists[1-i].position)));
            var tuck=outward.normalized*.010f*near-axis*(.014f*near+.005f*fold);
            if(joined>0)tuck+=(root.right*((i==0?1:-1)*.014f)-axis*.013f)*joined;
            if(i==(expression.Leisure.Reflected?0:1)&&library.Key==117)tuck-=axis*(.020f*library.TouchWeight(117));
            if(i==0)tuck+=BrushPressure(wrist,elbow,library);
            // The hanging fabric can swing more freely than the narrow opening.
            // Bias just the rim along the hand as the thumb turns past it.
            var free=(physicsOn?edgeMove:Vector3.zero)+tuck;
            var rim=sleeveEnds[i];
            rim.localRotation=Quaternion.identity;
            rim.position=elbow+free;
            float speaking=library.SpeechPlaying?library.SpokenGain:expression.Leisure.SpokenGain;
            if(speaking>.0001f&&wandKey==0){
                string suffix=i==0?".L":".R";
                var knuckle=Bone("中指１"+suffix);
                var thumb=Bone("親指１"+suffix);
                Vector3 aim=(Vector3.Lerp(knuckle.position,thumb.position,.30f)-wrist).normalized;
                float amount=Curve(speaking/.67f);
                float contactAngle=Vector3.Angle(axis,aim);
                float curlRoom=Curve((contactAngle-12f)/53f);
                var lean=Quaternion.Slerp(Quaternion.identity,Quaternion.FromToRotation(axis,aim),amount*.40f);
                Vector3 centred=Vector3.ClampMagnitude(Vector3.ProjectOnPlane(free,axis),.009f);
                float travel=Vector3.Dot(free,axis);
                float cuffTop=Mathf.Min(-.013f-.017f*curlRoom,travel);
                if(library.Key==49||library.Key==147)cuffTop-=.006f;
                if(library.Key==117&&i==(expression.Leisure.Reflected?0:1))cuffTop=Mathf.Min(-.029f,cuffTop);
                var pressure=centred+axis*cuffTop;
                var bearing=wrist-.014f*axis;
                rim.position=bearing+lean*(elbow-bearing)+Vector3.Lerp(free,pressure,amount);
                rim.rotation=lean*rim.rotation;
            }
            sleeves[i].position+=tuck*.32f;
        }
        knitTension.Step(dt);
        // Keep soft contact shadows on this outfit only, including the skin layer.
        knitLighting.SetVector(headShadowId,knitHead.position+(knitHead.position-chestAnchor.position).normalized*.065f);
        knitLighting.SetVector(armShadowL,Vector3.Lerp(sleeves[0].position,wrists[0].position,.64f));
        knitLighting.SetVector(armShadowR,Vector3.Lerp(sleeves[1].position,wrists[1].position,.64f));
        knitLighting.SetVector("_HemPlane",new Vector4(down.x,down.y,down.z,-Vector3.Dot(belt.position,down)));
        outfit.SetPropertyBlock(knitLighting);
        float yaw=0;
        for(int i=0;i<24;i++){
            var radial=frame*supports[i];
            var edge=belt.position+radial*restRadius[i]+down*.20f;
            var velocity=reset?Vector3.zero:Vector3.ClampMagnitude((edge-lastEdge[i])/dt,1.7f);
            lastEdge[i]=edge;
            airflow[i]=reset?Vector3.zero:Vector3.Lerp(airflow[i],velocity,1-Mathf.Exp(-11*dt));
            yaw+=Vector3.Dot(airflow[i],Vector3.Cross(-down,radial))/24;
            pressure[i]=HemContact(down,radial,restRadius[i]);
        }
        // Drag acts around the waist; filter the twist separately from the lift.
        float twist=Mathf.Clamp(-yaw*19f,-7,7);
        if(reset){bias=0;biasRate=0;}
        float e=bias-twist,carry=(biasRate+13*e)*dt;
        bias=twist+(e+carry)*Mathf.Exp(-13*dt);
        biasRate=(biasRate-13*carry)*Mathf.Exp(-13*dt);
        // Neighbouring panels carry a fold together. Contact is unilateral,
        // the trailing edge is free to settle after the knee recedes.
        for(int i=0;i<24;i++){
            var radial=frame*supports[i];
            float gravity=Vector3.Dot(Vector3.down,radial)*34f;
            float drag=Vector3.Dot(airflow[i],radial)*10f+Vector3.Dot(airflow[i],Vector3.up)*4f;
            float support=pressure[i];
            for(int k=1;k<=3;k++){
                float side=Mathf.Max(pressure[(i+24-k)%24],pressure[(i+k)%24]);
                support=SoftFloor(support,side-3.45f*k*k,2.8f);
            }
            float hang=Mathf.Clamp(-5.4f+gravity-1.16f*drag+Mathf.Abs(bias)*.52f,-13f,17f);
            desired[i]=SoftFloor(hang,support,3.4f);
        }
        for(int i=0;i<24;i++){
            var radial=frame*supports[i];
            float target=.60f*desired[i]+.2f*(desired[(i+23)%24]+desired[(i+1)%24]);
            float support=pressure[i];
            if(reset){angles[i]=target;rates[i]=0;}
            float response=Mathf.Lerp(10.5f,21f,Mathf.SmoothStep(0,1,Mathf.InverseLerp(-1,8,target-angles[i])));
            if(expression?.Leisure.library.Key==506&&angles[i]>target)response=17;
            float decay=Mathf.Exp(-response*dt),error=angles[i]-target;
            float move=(rates[i]+response*error)*dt;
            rates[i]=(rates[i]-response*move)*decay;
            float free=target+(error+move)*decay;
            angles[i]=SoftFloor(free,support-.28f,1.45f);
            if(free<support&&rates[i]<0)rates[i]*=Mathf.Exp(-35*dt);
            // Seat pressure is local to each pleat. Push the lining onto the
            // upper surface of the wand and remove the offset as the legs clear it.
            float lift=0;
            if(wandKey==511&&physicsOn&&staff!=null){
                var bar=staff.Shaft;
                var line=bar.up;
                var up=Vector3.ProjectOnPlane(Vector3.up,line).normalized;
                var side=Vector3.Cross(line,up);
                var swing=Quaternion.AngleAxis(angles[i],Vector3.Cross(down,radial));
                var probe=belt.position+swing*(radial*restRadius[i]+down*.194f)-bar.position;
                float near=1-Curve((Mathf.Abs(Vector3.Dot(probe,side))-.056f)/.114f);
                float press=.053f-Vector3.Dot(probe,up);
                lift=Mathf.Clamp(press,0,.067f)*near*Swell(.326f,.66f);
            }
            pleats[i].localPosition=lift>0?belt.InverseTransformVector(Vector3.up*lift):Vector3.zero;
            pleats[i].rotation=physicsOn?Quaternion.AngleAxis(bias,-down)*Quaternion.AngleAxis(angles[i],Vector3.Cross(down,radial))*belt.rotation:belt.rotation;
        }
    }
}

