using Unity.Burst;
using Unity.Jobs;
using Unity.Collections;
using UnityEngine;
using System;
using System.Collections.Generic;
using System.Linq;
using System.IO;

// Local to this GLB. Stitch coincident vertices into patches and sample the animated
// surface with bind-pose skinning. Only the cloth material reads the correction map.
public sealed class CuffSolver {
    readonly SkinnedMeshRenderer skin;
    readonly Mesh mesh;
    readonly Vector3[] rest,world,shift;
    VertexPass vertexPass;
    readonly BoneWeight[] weights;
    readonly Transform[] bones;
    readonly Matrix4x4[] bind,mat;
    readonly int[] use, panels;
    readonly int[][] bands=new int[2][];
    readonly int[] armBind=new int[2];
    readonly Vector3[] seamOffset;
    readonly int[][] sleeves=new int[2][];
    readonly int[] tags;
    readonly int[] backing,shell,slot;
    readonly int[] lining,cover,rimFaces,rimSlots;
    readonly Vector3[] rimNormals;
    readonly float[] thickness;
    readonly bool[] attached;
    readonly int[][] neighbours;
    readonly Vector3[] smoothed;
    readonly List<Trim> ornaments=new List<Trim>();
    readonly List<Vector3> directions=new List<Vector3>();
    readonly Vector3[] planes;
    readonly int[][] surface=new int[2][];
    readonly float[][] extent=new float[2][];
    sealed class Trim {
        internal int[] vertices,hull;
        internal int side;
        internal Vector3 offset;
    }
    readonly float[] free;
    readonly Texture2D map;
    readonly Color[] colors;
    readonly Transform chest,neck,hip;
    readonly Transform[] shoulder,elbow,wrist;
    bool fresh=true;
    const int W=128;
    static int Find(int[] a,int i){while(a[i]!=i){a[i]=a[a[i]];i=a[i];}return i;}
    static float S(float a,float b,float x)=>Mathf.SmoothStep(0,1,Mathf.InverseLerp(a,b,x));
    static Transform[] Pair(Gilberta pet,string name)=>new[]{pet.Bone(name+".L"),pet.Bone(name+".R")};
    readonly ArmholeTension tension;
    readonly Gilberta owner;
    public CuffSolver(Gilberta pet,SkinnedMeshRenderer r){
        owner=pet;
        skin=r; mesh=r.sharedMesh;rest=mesh.vertices;weights=mesh.boneWeights;
        bones=r.bones;bind=mesh.bindposes;mat=new Matrix4x4[bind.Length];
        neck=pet.Bone("首");hip=pet.Bone("上半身");chest=pet.Bone("上半身2");
        shoulder=Pair(pet,"腕");elbow=Pair(pet,"ひじ");wrist=Pair(pet,"手首");
        var materials=skin.sharedMaterials;
        var cloth=Array.FindIndex(materials,m=>m.name=="Cloth");
        int[] idx=mesh.GetTriangles(cloth);
        int[] par=Enumerable.Range(0,rest.Length).ToArray();
        for(int i=0;i<idx.Length;i+=3){
            int h=Find(par,idx[i]);
            par[Find(par,idx[i+1])]=h;par[Find(par,idx[i+2])]=h;
        }
        tags=new int[rest.Length];free=new float[rest.Length];
        var outer=new List<int>();
        var sleeveShell=new List<int>();
        var sleeveLining=new List<int>();
        var inner=new List<int>();
        var normals=mesh.normals;
        foreach(var patch in idx.Distinct().GroupBy(i=>Find(par,i))){
            var ids=patch.ToArray();
            var names=ids.Select(i=>bones[weights[i].boneIndex0].name).Distinct().ToArray();
            bool arm=names.Any(n=>n.StartsWith("xiuzi_base_"));
            bool front=names.Any(n=>n.Contains("QB_"));
            bool back=names.Any(n=>n.StartsWith("スカート_"));
            bool prop=names.Any(n=>n.StartsWith("Prop_base_"));
            // The black armband bridges the torso and the arm with separate
            // weights. The fitted undersleeve is a third surface inside it.
            bool band=names.Any(n=>n.Contains("_Bone_Chain_"));
            bool undersleeve=names.Any(n=>n.StartsWith("腕捩")||n.StartsWith("手捩"));
            if(!arm&&!front&&!back&&!prop){
                if(band||undersleeve)foreach(int i in ids)
                    if(Mathf.Abs(rest[i].x)>.082f&&Mathf.Abs(rest[i].x)<.46f)
                        tags[i]=(band?6:8)+(rest[i].x>0?0:1);
                continue;
            }
            if(arm && ids.Length==463)sleeveShell.AddRange(ids);
            if(arm && ids.Length==448)sleeveLining.AddRange(ids);
            // Long, double-layer panels have outward and inward surfaces a
            // few mm apart. Their motion must agree even at full compression.
            if(!arm && ids.Length>=100 && ids.Max(i=>rest[i].y)-ids.Min(i=>rest[i].y)>.68f){
                var radial=ids.Average(i=>rest[i].x*normals[i].x+rest[i].z*normals[i].z);
                if(radial>.12f)outer.AddRange(ids);
                if(radial<-.12f)inner.AddRange(ids);
            }
            foreach(int i in ids){
                if(ArmholeTension.Mounted(bones[weights[i].boneIndex0].name))continue;
                var v=rest[i];
                if(arm){
                    int side=v.x>0?1:-1;
                    tags[i]=side*(ids.Length==448?2:1);
                    free[i]=S(.185f,.313f,Mathf.Abs(v.x));
                }else if(v.y>.61f){
                    tags[i]=front?3:back?4:5;
                    free[i]=S(.62f,.78f,v.y)*(1-S(1.16f,1.267f,v.y));
                }
            }
        }
        use=Enumerable.Range(0,tags.Length).Where(i=>tags[i]!=0).ToArray();
        for(int s=0;s<2;s++)sleeves[s]=use.Where(i=>Math.Abs(tags[i])<=2&&(tags[i]>0)==(s==0)).ToArray();
        panels=use.Where(i=>tags[i]>=3&&tags[i]<=5).ToArray();
        for(int s=0;s<2;s++){
            bands[s]=use.Where(i=>tags[i]>=6&&(tags[i]&1)==s).ToArray();
            armBind[s]=Array.IndexOf(bones,shoulder[s]);
        }
        var pairs=new Dictionary<int,int>();
        foreach(int i in inner){
            if(tags[i]<3)continue;
            float best=.012f*.012f;
            foreach(int j in outer){
                if(tags[i]!=tags[j]||Vector3.Dot(normals[i],normals[j])>-.65f)continue;
                float dist=(rest[i]-rest[j]).sqrMagnitude;
                if(dist>=best)continue;
                pairs[i]=j;best=dist;
            }
        }
        backing=pairs.Keys.ToArray();shell=backing.Select(i=>pairs[i]).ToArray();
        slot=new int[tags.Length];
        // The cuff lining uses different weights on most vertices. Bind each
        // lining point to the red shell, retaining its individual rest offset.
        // Continue the constraint across the split UVs of the folded edge.
        var stitch=new Dictionary<Vector3,int>();
        foreach(int i in sleeveLining){
            float best=.008f*.008f;
            foreach(int j in sleeveShell){
                float d=(rest[i]-rest[j]).sqrMagnitude;
                if(d>=best)continue;
                stitch[rest[i]]=j;best=d;
            }
        }
        lining=use.Where(i=>tags[i]<3 && stitch.ContainsKey(rest[i])).ToArray();
        cover=lining.Select(i=>stitch[rest[i]]).ToArray();
        attached=new bool[use.Length+1];
        Debug.Log($"CUFF lining={lining.Length} inner={sleeveLining.Count} shell={sleeveShell.Count}");
        // Weld coincident UV islands for the pressure smoothing pass only.
        var ring=new Dictionary<Vector3,HashSet<int>>();
        foreach(int i in sleeveShell)ring[rest[i]]=new HashSet<int>();
        for(int k0=0;k0<idx.Length;k0+=3){
            for(int j=0;j<3;j++){
                int i=idx[k0+j];
                if(!ring.TryGetValue(rest[i],out var adjacent))continue;
                adjacent.Add(idx[k0+(j+1)%3]);adjacent.Add(idx[k0+(j+2)%3]);
            }
        }
        neighbours=new int[use.Length+1][];
        smoothed=new Vector3[use.Length+1];seamOffset=new Vector3[use.Length+1];
        Debug.Log("STITCH paired lining vertices="+backing.Length);
        int hgt=Mathf.CeilToInt((use.Length+1f)/W);
        map=new Texture2D(W,hgt,TextureFormat.RGBAFloat,false,true){filterMode=FilterMode.Point,wrapMode=TextureWrapMode.Clamp};
        colors=new Color[W*hgt];
        var uv=new List<Vector3>(new Vector3[rest.Length]);
        int k=0;
        foreach(int i in use){
            k++;slot[i]=k;
            if(tags[i]>=6)attached[k]=true;
            if(tags[i]<3 && ring.TryGetValue(rest[i],out var adjacent))
                neighbours[k]=adjacent.Where(j=>Math.Abs(tags[j])==1).ToArray();
            uv[i]=new Vector3(((k%W)+.5f)/W,((k/W)+.5f)/hgt,Math.Abs(tags[i])==2?-1:1);
        }
        // Rigid shoulder ornaments use one displacement per piece. Project
        // against the actual sleeve silhouette, after the cloth has settled.
        for(int x=-1;x<=1;x++)for(int y=-1;y<=1;y++)for(int z=-1;z<=1;z++){
            if(x!=0||y!=0||z!=0)directions.Add(new Vector3(x,y,z).normalized);
        }
        planes=new Vector3[directions.Count];
        for(int side=0;side<2;side++){
            surface[side]=sleeveShell.Where(i=>(rest[i].x>0)==(side==0)).ToArray();
            extent[side]=new float[directions.Count];
        }
        foreach(var piece in use.Where(i=>tags[i]==5&&rest[i].z>0).GroupBy(i=>weights[i].boneIndex0)){
            var item=new Trim{vertices=piece.ToArray(),side=rest[piece.First()].x>0?0:1};
            // Reduce each rigid ornament to its support points.
            var support=new HashSet<int>();
            for(int x=-2;x<=2;x++)for(int y=-2;y<=2;y++)for(int z=-2;z<=2;z++){
                if(Mathf.Max(Mathf.Abs(x),Mathf.Max(Mathf.Abs(y),Mathf.Abs(z)))!=2)continue;
                var n=new Vector3(x,y,z);
                float best=float.MinValue;int id=item.vertices[0];
                foreach(int j in item.vertices){
                    float value=Vector3.Dot(n,rest[j]);
                    if(value>best){best=value;id=j;}
                }
                support.Add(id);
            }
            item.hull=support.ToArray();
            ornaments.Add(item);
            foreach(int i in item.vertices)attached[slot[i]]=true;
        }
        foreach(int i in inner){
            var v=uv[i];v.z=-1;uv[i]=v;
        }
        // Accumulate face normals on the welded shell only. Neighbouring
        // triangles may have different UVs at the same physical point.
        var canonical=new Dictionary<Vector3,int>();
        rimSlots=new int[use.Length+1];
        rimNormals=new Vector3[use.Length+1];
        foreach(int i in sleeveShell){
            if(!canonical.TryGetValue(rest[i],out int key))canonical[rest[i]]=key=slot[i];
            rimSlots[slot[i]]=key;
        }
        var triangles=new List<int>();
        for(int j=0;j<idx.Length;j+=3){
            int x=idx[j],y=idx[j+1],z=idx[j+2];
            if(rimSlots[slot[x]]==0||rimSlots[slot[y]]==0||rimSlots[slot[z]]==0)continue;
            var normal=Vector3.Cross(rest[y]-rest[x],rest[z]-rest[x]);
            bool flip=Vector3.Dot(normal,normals[x]+normals[y]+normals[z])<0;
            triangles.Add(x);triangles.Add(flip?z:y);triangles.Add(flip?y:z);
        }
        rimFaces=triangles.ToArray();
        thickness=new float[lining.Length];
        for(int j=0;j<lining.Length;j++){
            int i=lining[j],outerId=cover[j];
            attached[slot[i]]=true;
            thickness[j]=Mathf.Clamp(Vector3.Dot(rest[outerId]-rest[i],normals[outerId]),.0005f,.0035f);
        }
        Debug.Log($"RIM faces={rimFaces.Length/3} accessories={use.Count(i=>tags[i]==5)}");
        mesh.SetUVs(2,uv);tension=new ArmholeTension(owner,skin,cloth,false);materials[cloth].SetTexture("_Drape",map);
        world=new Vector3[rest.Length];shift=new Vector3[rest.Length];vertexPass.Initialize(this);
        InitViewBounds();
        Debug.Log($"FABRIC L={sleeves[0].Length} R={sleeves[1].Length} panels={panels.Length} v0={rest[use[0]]}");
        Reset();
    }
    public void Dispose(){tension.Dispose();vertexPass.Dispose();UnityEngine.Object.Destroy(map);}
    public void Reset(){
        ReleaseContact();
        tension.Clear();Array.Clear(seamOffset,0,seamOffset.Length);Array.Clear(colors,0,colors.Length);map.SetPixels(colors);map.Apply(false);
        fresh=true;
    }
    int[] sole;
    internal float SoleLevel(){
        if(sole==null){
            var l=owner.Bone("足首D.L");var r=owner.Bone("足首D.R");
            var ids=new List<int>();
            for(int i=0;i<weights.Length;i++){
                var b=bones[weights[i].boneIndex0];
                if(b.IsChildOf(l)||b.IsChildOf(r))ids.Add(i);
            }
            sole=ids.ToArray();
        }
        UpdateMatrices();
        float low=float.PositiveInfinity;
        foreach(int i in sole){
            var w=weights[i];var v=rest[i];
            float y=mat[w.boneIndex0].MultiplyPoint3x4(v).y*w.weight0;
            if(w.weight1>0)y+=mat[w.boneIndex1].MultiplyPoint3x4(v).y*w.weight1;
            if(w.weight2>0)y+=mat[w.boneIndex2].MultiplyPoint3x4(v).y*w.weight2;
            if(w.weight3>0)y+=mat[w.boneIndex3].MultiplyPoint3x4(v).y*w.weight3;
            low=Mathf.Min(low,y);
        }
        return sole.Length>0?low:0;
    }
    void UpdateMatrices(){
        for(int i=0;i<bones.Length;i++)mat[i]=bones[i].localToWorldMatrix*bind[i];
    }
    PalmSurface originalHands;
    internal PalmSurface Hands=>originalHands??(originalHands=new PalmSurface(skin,wrist,false));
    internal void ReleaseContact(){originalHands?.ReleaseContact();}
    void ReadPose(){
        UpdateMatrices();
        foreach(int i in use){
            var v=rest[i];var w=weights[i];
            var p=mat[w.boneIndex0].MultiplyPoint3x4(v)*w.weight0;
            if(w.weight1>0)p+=mat[w.boneIndex1].MultiplyPoint3x4(v)*w.weight1;
            if(w.weight2>0)p+=mat[w.boneIndex2].MultiplyPoint3x4(v)*w.weight2;
            if(w.weight3>0)p+=mat[w.boneIndex3].MultiplyPoint3x4(v)*w.weight3;
            world[i]=p;
        }
    }
    public void Dump(int frame,string folder=""){
        ReadPose();
        var baked=new Mesh();skin.BakeMesh(baked);
        var src=baked.vertices;
        float err=0;
        foreach(int i in use)err=Mathf.Max(err,Vector3.Distance(skin.transform.TransformPoint(src[i]),world[i]));
        UnityEngine.Object.Destroy(baked);
        Debug.Log($"FABRIC sample={frame} skinError={err:F5} chest={chest.position} shoulder={shoulder[0].position} elbow={elbow[0].position} wrist={wrist[0].position}");
        var dir=Path.Combine(Application.dataPath,"..",folder);
        Directory.CreateDirectory(dir);
        using(var bw=new BinaryWriter(File.Create(Path.Combine(dir,"mesh"+frame+".bin")))){
            var indices=mesh.GetTriangles(Array.FindIndex(skin.sharedMaterials,m=>m.name=="Cloth"));
            bw.Write(tags.Length);bw.Write(indices.Length);
            foreach(int i in tags)bw.Write(i);
            foreach(int i in indices)bw.Write(i);
            for(int i=0;i<tags.Length;i++){
                var v=world[i]+shift[i];bw.Write(v.x);bw.Write(v.y);bw.Write(v.z);
            }
        }
    }
    // Separate the two garments in a moving frame attached to the chest. Positions
    // are metres. The contact surface follows the elbow, not the camera.
    struct PlaneFit {
        public Vector3 across,axis,el,hand,tip;
        public float active,radius,raise,tucked;
    }
    readonly PlaneFit[] fit=new PlaneFit[2];
    Vector3 center,up,right,forward;
    float pairWeight;
    Vector3 mid,separator;
    static Vector3 Project(Vector3 v,Vector3 n)=>v-n*Vector3.Dot(v,n);
    static float Positive(float x,float width=.012f){
        if(x<-width)return 0;
        if(x>width)return x;
        return (x+width)*(x+width)/(4*width);
    }
    public void FitArms(){
        center=.5f*(shoulder[0].position+shoulder[1].position);
        right=(shoulder[0].position-shoulder[1].position).normalized;
        up=Project(neck.position-hip.position,right).normalized;
        forward=Vector3.Cross(up,right).normalized;
        for(int side=0;side<2;side++){
            var upper=shoulder[side];var arm=elbow[side];var hand=wrist[side];
            Vector3 sideAxis=side==0?right:-right;
            Vector3 a=upper.position,e=arm.position,w=hand.position;
            var oldRot=hand.rotation;
            float height=Vector3.Dot(w-e,up);
            float front=Vector3.Dot(w-center,forward);
            float active=(1-S(.225f,.36f,Mathf.Abs(Vector3.Dot(e-center,sideAxis))))*
                (1-S(.01f,.17f,Vector3.Dot(e-center,up)));
            float raise=S(-.12f,.125f,height)*S(-.05f,.12f,front);
            // Retain authored arm length. Bias a folded elbow forward while keeping
            // the wrist at its target whenever the two-link chain can reach it.
            w+=forward*(.032f*raise*active*(1-S(.13f,.20f,front)));
            float sideways=Vector3.Dot(e-center,sideAxis);
            float pressure=S(.04f,.19f,sideways);
            float room=owner.WearsKnit?.017f*S(-.10f,-.21f,height):0;
            Vector3 correction=sideAxis*Mathf.Min(.058f,Positive(.218f-room-.031f*raise-sideways))+
                forward*Mathf.Min(.12f,Positive(.175f-Vector3.Dot(e-center,forward)))*raise;
            correction*=active*Mathf.Lerp(.7f,1,pressure);
            if(correction.sqrMagnitude>1e-8f){
                float len=(arm.position-hand.position).magnitude;
                Vector3 intended=a+(e+correction-a).normalized*(e-a).magnitude;
                Vector3 reach=w-a;
                float d=reach.magnitude;
                if(d>.018f){
                    Vector3 axis=reach/d;
                    float upperLen=(a-e).magnitude;
                    float along=(upperLen*upperLen+d*d-len*len)/(2*d);
                    Vector3 pivot=a+axis*along;
                    float radius=Mathf.Sqrt(Mathf.Max(0,upperLen*upperLen-along*along));
                    Vector3 exact=pivot+Project(intended-pivot,axis).normalized*radius;
                    intended=Vector3.Lerp(intended,exact,.42f*S(.025f,.085f,d));
                }
                var rot=Quaternion.FromToRotation(e-a,intended-a);
                upper.rotation=Quaternion.RotateTowards(Quaternion.identity,rot,34)*upper.rotation;
                arm.rotation=Quaternion.FromToRotation(hand.position-arm.position,w-arm.position)*arm.rotation;
                hand.rotation=oldRot;
            }
            e=arm.position;w=hand.position;
            Vector3 radial=Project(e-center,up);
            Vector3 n=(radial+forward*(.29f*raise)+sideAxis*.015f).normalized;
            fit[side]=new PlaneFit {across=n,el=e,hand=w,axis=(w-e).normalized,tip=Vector3.Lerp(e,w,.55f),
                tucked=S(-.13f,-.215f,height)*(1-S(.205f,.29f,Vector3.Dot(w-center,n))),
                active=active,radius=Mathf.Lerp(.16f,.154f,raise),raise=raise};
        }
        Vector3 delta=fit[0].tip-fit[1].tip;
        mid=.5f*(fit[0].tip+fit[1].tip);
        separator=delta.normalized;
        pairWeight=(1-S(.195f,.30f,delta.magnitude))*S(.025f,.088f,delta.magnitude);
    }
    static float SegmentDistance(Vector3 v,PlaneFit a){
        float h=Mathf.Clamp(Vector3.Dot(v-a.el,a.axis),-.055f,.17f);
        return (v-a.el-a.axis*h).magnitude;
    }
    // Contact and spring recovery are separate. Project current penetration
    // immediately, but let the displaced fabric relax over the next few frames.
    // The separator is almost lateral at the seam, then follows the forearm.
    // Its flare is evaluated at the same height for both garments.
    static float Gap(Vector3 p,int side,PlaneFit a,Vector3 center,Vector3 up,Vector3 right,out Vector3 n){
        Vector3 v=p-center;
        float y=-Vector3.Dot(v,up);
        float below=S(.035f,.185f,y);
        Vector3 lateral=side==0?right:-right;
        n=Vector3.Lerp(lateral,a.across,Mathf.Lerp(below,.86f,a.raise*.8f)).normalized;
        float r=Mathf.Lerp(.136f,a.radius,S(.015f,.152f,y))+
                Mathf.Clamp(y-.20f,0,.35f)*Mathf.Lerp(.43f,.10f,a.raise);
        // A wrist hanging beside the waist needs a channel along the
        // jacket. The forearm must still fit inside the sleeve after contact.
        r-=a.tucked*.048f*S(.142f,.30f,y);
        return Vector3.Dot(v,n)-r;
    }
    // Use the same monotone compression map on all three nested surfaces.
    // Fitting just the outer seam would pull it through the adjoining jacket.
    Vector3 ClearJacket(Vector3 point,int side,float h,float lowering){
        float weight=lowering*S(.018f,.055f,h)*(1-S(.155f,.22f,h));
        if(weight<=0)return point;
        float gap=Gap(point,side,fit[side],center,up,right,out var normal);
        return point+normal*(weight*.85f*Positive(.022f-gap,.038f));
    }
    // A tightly folded forearm brings the cuff over the upper seam.
    // Release the seam gradually as the forearm closes against the shoulder.
    float SeamWeight(int side,Vector3 upper){
        return S(-.85f,-.52f,Vector3.Dot(upper,fit[side].axis));
    }
    void FitUpperSleeve(int side,float fitWeight){
        var origin=shoulder[side].position;
        var upper=(elbow[side].position-origin).normalized;
        float combined=fitWeight;
        fitWeight*=SeamWeight(side,upper);
        float raise=S(-.84f,-.625f,Vector3.Dot(upper,up));
        float lowering=S(-.19f,-.44f,Vector3.Dot(upper,up));
        var joint=elbow[side].position;
        float length=(joint-origin).magnitude;
        Vector3 axis=(wrist[side].position-joint).normalized;
        var frame=mat[armBind[side]];
        float fold=S(.60f,-.45f,Vector3.Dot(upper,axis));
        Vector3 bend=Project(axis,upper).normalized;
        foreach(int i in bands[side]){
            Vector3 delta=Vector3.zero;
            float squeeze=tags[i]<8?fitWeight:Mathf.Lerp(fitWeight,combined,S(.218f,.307f,Mathf.Abs(rest[i].x)));
            if(squeeze>0){
                Vector3 rigid=frame.MultiplyPoint3x4(rest[i]);
                float along=Vector3.Dot(rigid-origin,upper);
                Vector3 radial=rigid-origin-upper*along;
                if(tags[i]<8){
                    // Keep the chest end fixed and transport the opening with the
                    // upper arm, without the collapse of linearly blended weights.
                    float follow=S(.087f,.141f,Mathf.Abs(rest[i].x))*(1-S(.128f,.178f,radial.magnitude));
                    float rear=S(.015f,.22f,-Vector3.Dot(upper,forward));
                    float shell=Mathf.Lerp(.075f,.099f+.009f*rear,S(.104f,.19f,along));
                    var goal=rigid+radial.normalized*Mathf.Max(0,shell-radial.magnitude);
                    float opening=S(.105f,.165f,Mathf.Abs(rest[i].x))*(1-S(.105f,.135f,radial.magnitude));
                    delta=(goal-world[i])*(Mathf.Lerp(opening,follow,raise));
                    // Preserve room for the seam on the chest-facing edge as well.
                    var local=world[i]+delta-origin;
                    float h=Vector3.Dot(local,upper);
                    var norm=local-h*upper;
                    delta+=norm.normalized*Mathf.Max(0,shell-norm.magnitude)*raise*S(.014f,.061f,h);
                    // Compress the band on the inside of a folded elbow.
                    // Shorten the facing edge before it meets the returning cuff.
                    if(fold>0){
                        Vector3 q=world[i]+delta-origin;
                        float u=Vector3.Dot(q,upper);
                        float front=Vector3.Dot(q,bend);
                        float pressure=fold*S(-.02f,.061f,front)*S(.031f,.085f,u);
                        delta-=pressure*(upper*Mathf.Max(0,u-.046f)*.81f
                            +bend*Mathf.Max(0,front-.044f)*.76f);
                    }
                }else{
                    // Ease the fitted knit inward only under the flared red sleeve.
                    Vector3 p=world[i]-origin;
                    var r=p-upper*Mathf.Clamp(Vector3.Dot(p,upper),0,length);
                    var lower=Project(world[i]-joint,axis);
                    if(Vector3.Dot(world[i]-joint,axis)>0 && lower.sqrMagnitude<r.sqrMagnitude)r=lower;
                    float elbowBend=1-Mathf.Clamp01(Vector3.Dot(upper,axis));
                    float roll=S(.147f,.21f,along)*(1-S(.26f,.322f,along));
                    float compression=1-S(.258f,.335f,along);
                    float rearFlex=S(.02f,.18f,-Vector3.Dot(upper,forward));
                    float radius=.0285f-.0045f*fold-roll*(.0065f*elbowBend+.004f*rearFlex);
                    delta=-r.normalized*(Mathf.Max(0,r.magnitude-radius)*compression);
                }
            }
            float seam=Vector3.Dot(frame.MultiplyPoint3x4(rest[i])-origin,upper);
            // Fade the arm correction into the fixed chest strap across several rings.
            float transport=tags[i]<8?S(.082f,.141f,Mathf.Abs(rest[i].x)):1;
            delta=(ClearJacket(world[i]+delta,side,seam,lowering)-world[i])*(squeeze*transport);
            shift[i]=delta;
            colors[slot[i]]=new Color(delta.x,delta.y,delta.z,Mathf.Clamp01(delta.magnitude*16));
        }
    }
    // Skin and solve all free vertices together. Run synchronously so seam,
    // trim and lining corrections see this frame's contacts before rendering.
    struct VertexData {
        public int id,tag,attached;
        public Vector3 rest;
        public BoneWeight weights;
        public float free;
    }
    [BurstCompile(FloatMode=FloatMode.Strict)]
    struct VertexPass:IJob {
        [ReadOnly] public NativeArray<VertexData> vertices;
        [ReadOnly] public NativeArray<Matrix4x4> mat;
        public NativeArray<Vector3> world,shift,prior,vel;
        public NativeArray<Color> colors;
        public PlaneFit left,rightArm;
        public Vector3 center,up,right,mid,separator;
        public float h,pairWeight;
        public bool reset;
        public void Initialize(CuffSolver solver){
            int count=solver.use.Length;
            vertices=new NativeArray<VertexData>(count,Allocator.Persistent);
            for(int j=0;j<count;j++){
                int i=solver.use[j];
                vertices[j]=new VertexData{id=i,tag=solver.tags[i],attached=solver.attached[j+1]?1:0,
                    rest=solver.rest[i],weights=solver.weights[i],free=solver.free[i]};
            }
            mat=new NativeArray<Matrix4x4>(solver.mat.Length,Allocator.Persistent);
            world=new NativeArray<Vector3>(solver.world.Length,Allocator.Persistent);
            shift=new NativeArray<Vector3>(solver.shift.Length,Allocator.Persistent);
            prior=new NativeArray<Vector3>(count,Allocator.Persistent);
            vel=new NativeArray<Vector3>(count,Allocator.Persistent);
            colors=new NativeArray<Color>(solver.colors.Length,Allocator.Persistent);
        }
        public void Dispose(){
            vertices.Dispose();mat.Dispose();world.Dispose();shift.Dispose();
            prior.Dispose();vel.Dispose();colors.Dispose();
        }
        Vector3 ProjectContact(int tag,float free,float absX,Vector3 p){

            float down=-Vector3.Dot(p-center,up);
            if(tag>=3){
                if((tag!=5 && down<=.019f) || down>=.59f)return Vector3.zero;
                Vector3 move=Vector3.zero;
                for(int k=0;k<2;k++){
                    PlaneFit plane=(k==0?left:rightArm);
                    if(plane.active<=0 || (p-plane.el).sqrMagnitude>.435f*.435f)continue;
                    float region=(1-S(tag==5?.16f:.14f,.264f,SegmentDistance(p,plane)))*plane.active;
                    if(region<=0)continue;
                    float depth=Gap(p,k,plane,center,up,right,out Vector3 normal)+(tag==5?.019f:.007f);
                    float mobility=tag==5?1-S(.405f,.59f,down):S(.019f,.073f,down)*(1-S(.405f,.59f,down));
                    move-=normal*(Mathf.Min(.090f,Positive(depth))*region*mobility);
                }
                return Vector3.ClampMagnitude(move,.094f);
            }
            int side=tag>0?0:1;
            var a=(side==0?left:rightArm);
            float cuff=free;
            float mobilityArm=Mathf.Max(cuff,S(.020f,.065f,down)*S(.122f,.16f,absX));
            float gap=Gap(p,side,a,center,up,right,out Vector3 n);
            // Keep a positive slope through the compression zone. At a hard
            // plane the two opposite walls of a folded sleeve become coincident.
            float depthArm=Positive(.009f-gap,.025f);
            float preserve=.75f*Positive(.043f-gap,.055f);
            float press=Mathf.Lerp(depthArm,Mathf.Max(depthArm,preserve),a.raise)*mobilityArm*a.active;
            Vector3 correction=n*(Mathf.Min(press,.112f));
            if(pairWeight>0){
                Vector3 sep=side==0?separator:-separator;
                float depth=.006f-Vector3.Dot(p+correction-mid,sep);
                correction+=sep*(Mathf.Min(.074f,Positive(depth))*pairWeight*cuff);
            }
            Vector3 q=p+correction-a.el;
            Vector3 radial=Project(q,a.axis);
            float h=Vector3.Dot(q,a.axis);
            if(h>0 && radial.sqrMagnitude<.046f*.046f){
                correction+=radial.normalized*((.046f-radial.magnitude)*S(0,.055f,h)*cuff);
                // The wrist projection can push the edge back into the coat.
                float lost=.006f-Gap(p+correction,side,a,center,up,right,out var normal);
                correction+=normal*(Mathf.Min(.035f,Positive(lost,.005f))*mobilityArm*a.active);
            }
            return correction;
        }
        public void Execute(){
            float decay=Mathf.Exp(-h*21);
            for(int index=0;index<vertices.Length;index++){
                var vtx=vertices[index];
                int i=vtx.id,k=index+1;
                Vector3 v=vtx.rest;var w=vtx.weights;
                var p=mat[w.boneIndex0].MultiplyPoint3x4(v)*w.weight0;
                if(w.weight1>0)p+=mat[w.boneIndex1].MultiplyPoint3x4(v)*w.weight1;
                if(w.weight2>0)p+=mat[w.boneIndex2].MultiplyPoint3x4(v)*w.weight2;
                if(w.weight3>0)p+=mat[w.boneIndex3].MultiplyPoint3x4(v)*w.weight3;
                world[i]=p;
                if(vtx.attached!=0)continue;
                bool cuff=vtx.tag<3;

                if(reset || (p-prior[index]).sqrMagnitude>.028f){
                    shift[i]=vel[index]=Vector3.zero;
                    prior[index]=p;
                }
                Vector3 sag=Vector3.zero;
                if(cuff){
                    // The arm supports the tube along its axis. Let the loose side
                    // fall across the arm, keeping the rolled rim around the wrist.
                    var a=vtx.tag>0?left:rightArm;
                    Vector3 pull=Vector3.down*.015f+Vector3.ClampMagnitude((prior[index]-p)*(.012f/h),.021f);
                    sag=(pull-a.axis*(.57f*Vector3.Dot(pull,a.axis)))*vtx.free;
                }else{
                    // Soft allowance below the collar, shared by attached straps.
                    sag=Vector3.down*(.0035f*vtx.free);
                }
                prior[index]=p;
                Vector3 constraint=ProjectContact(vtx.tag,vtx.free,Mathf.Abs(v.x),p+sag);
                Vector3 target=sag+constraint;
                Vector3 prev=shift[i];
                Vector3 change=prev-target;
                Vector3 impulse=(vel[index]+21*change)*h;
                Vector3 next=target+(change+impulse)*decay;
                vel[index]=(vel[index]-21*impulse)*decay;
                float str=constraint.magnitude;
                if(str>.0002f){
                    Vector3 n=constraint/str;
                    next+=n*Mathf.Max(0,Vector3.Dot(target-next,n));
                    vel[index]-=n*Mathf.Min(0,Vector3.Dot(vel[index],n));
                }
                shift[i]=next;
                colors[k]=new Color(next.x,next.y,next.z,Mathf.Clamp01(str*18f));
            }
        }
    }
    void RefreshContactPlanes(){
        // FitGrip can transport the pole by several centimetres. Update
        // contact capsules in place without applying a second arm solve.
        for(int side=0;side<2;side++){
            var p=fit[side];
            Vector3 e=elbow[side].position,w=wrist[side].position;
            p.el=e;p.hand=w;p.tip=Vector3.Lerp(e,w,.55f);
            p.axis=(w-e).normalized;
            fit[side]=p;
        }
        var delta=fit[0].tip-fit[1].tip;
        mid=.5f*(fit[0].tip+fit[1].tip);
        separator=delta.normalized;
        pairWeight=(1-S(.195f,.30f,delta.magnitude))*S(.025f,.088f,delta.magnitude);
    }
    public void Simulate(float dt,float fitWeight=1){
        RefreshContactPlanes();
        UpdateMatrices();
        // Keep the geometric fit out of the spring velocity.
        foreach(var shellSide in surface)foreach(int i in shellSide)shift[i]-=seamOffset[slot[i]];
        float h=Mathf.Clamp(dt,.001f,.06f);bool reset=fresh || dt>.15f;
        vertexPass.h=h;vertexPass.reset=reset;
        vertexPass.left=fit[0];vertexPass.rightArm=fit[1];
        vertexPass.up=up;vertexPass.center=center;vertexPass.right=right;
        vertexPass.pairWeight=pairWeight;vertexPass.mid=mid;vertexPass.separator=separator;
        vertexPass.mat.CopyFrom(mat);vertexPass.shift.CopyFrom(shift);
        vertexPass.Run();
        vertexPass.world.CopyTo(world);vertexPass.shift.CopyTo(shift);
        vertexPass.colors.CopyTo(colors);
        FitUpperSleeve(0,fitWeight);FitUpperSleeve(1,fitWeight);
        SmoothSleeves(1-Mathf.Exp(-22f*h),fitWeight);
        MoveTrim(h,reset);
        // An inner point inherits the correction of the corresponding shell
        // point. Retain its own skin weights and the authored panel thickness.
        for(int i=0;i<backing.Length;i++){
            int u=backing[i],v=shell[i];
            shift[u]=shift[v];
            vertexPass.vel[slot[u]-1]=vertexPass.vel[slot[v]-1];
            colors[slot[u]]=colors[slot[v]];
        }
        tension.Step(dt,colors,slot);
        map.SetPixels(colors);map.Apply(false);fresh=false;
    }
    void MoveTrim(float dt,bool reset){
        // Keep the support directions attached to the chest on turns.
        var rot=Quaternion.LookRotation(-forward,up);
        for(int j=0;j<planes.Length;j++)planes[j]=rot*directions[j];
        for(int side=0;side<2;side++){
            for(int j=0;j<directions.Count;j++){
                Vector3 n=planes[j];
                float edge=float.MinValue;
                foreach(int i in surface[side]){
                    var v=world[i]+shift[i];
                    float s=Vector3.Dot(n,v);
                    if(s>edge)edge=s;
                }
                extent[side][j]=edge;
            }
        }
        foreach(var item in ornaments){
            float penetration=float.MaxValue;
            Vector3 outward=Vector3.zero;
            for(int j=0;j<directions.Count;j++){
                Vector3 n=planes[j];
                float d=float.MaxValue;
                foreach(int i in item.hull){
                    float s=Vector3.Dot(n,world[i]);
                    if(s<d)d=s;
                }
                float need=extent[item.side][j]+.008f-d;
                // A little hysteresis stops two equally near planes alternating.
                if(need>0 && need-Vector3.Dot(item.offset,n)*.24f>=penetration-Vector3.Dot(item.offset,outward)*.24f)continue;
                penetration=need;outward=n;
                if(need<=0)break;
            }
            var target=outward*Mathf.Clamp(penetration,0,.044f);
            item.offset=reset?target:Vector3.Lerp(item.offset,target,1-Mathf.Exp(-32*dt));
            var v=penetration>0?item.offset+outward*Mathf.Max(0,Vector3.Dot(target-item.offset,outward))*.35f:item.offset;
            foreach(int i in item.vertices){
                shift[i]=v;colors[slot[i]]=new Color(v.x,v.y,v.z,0);
            }
        }
    }
    void SmoothSleeves(float diffusion,float fitWeight){
        // One Jacobi pass diffuses pressure changes around the cuff. Avoid
        // moving high pressure regions back through the contact plane.
        foreach(var side in sleeves)foreach(int i in side){
            int k=slot[i];var near=neighbours[k];
            if(near==null || near.Length==0)continue;
            Vector3 sum=Vector3.zero;
            foreach(int j in near)sum+=shift[j];
            var delta=Vector3.ClampMagnitude(sum/near.Length-shift[i],.008f);
            smoothed[k]=shift[i]+delta*(diffusion*free[i]*(1-colors[k].a));
        }
        foreach(var side in sleeves)foreach(int i in side){
            int k=slot[i];
            if(neighbours[k]==null || neighbours[k].Length==0)continue;
            var v=shift[i]=smoothed[k];
            colors[k]=new Color(v.x,v.y,v.z,colors[k].a);
        }
        // The proximal red seam must enclose the knit even when the
        // original blended skin weights collapse at the shoulder.
        for(int s=0;s<2;s++){
            var origin=shoulder[s].position;
            var upper=(elbow[s].position-origin).normalized;
            var frame=mat[armBind[s]];
            // Allow extra elbow volume only when the arm clears the torso.
            float alignment=Vector3.Dot(upper,fit[s].axis);
            float spread=S(.54f,.70f,Vector3.Dot(upper,s==0?right:-right));
            float hinge=S(.48f,-.49f,alignment);
            float fold=S(.60f,-.45f,alignment)*Mathf.Lerp(spread,1f,hinge*.49f);
            float seamWeight=fitWeight*Mathf.Lerp(S(-.33f,.10f,alignment),SeamWeight(s,upper),spread);
            float rear=S(.015f,.22f,-Vector3.Dot(upper,forward));
            float flex=Mathf.Max(rear,S(.92f,.49f,alignment))*fitWeight;
            float lowering=S(-.19f,-.44f,Vector3.Dot(upper,up));
            foreach(int i in surface[s]){
                int k=slot[i];
                Vector3 rigid=frame.MultiplyPoint3x4(rest[i])-origin;
                float h=Vector3.Dot(rigid,upper);
                float seat=seamWeight*(1-S(.135f+.057f*rear,.204f+.032f*rear,h));
                var normal=rigid-h*upper;
                float radius=normal.magnitude;
                float tuck=rear*S(.095f,.139f,h)*(1-S(.187f,.236f,h));
                var fitted=origin+rigid+normal.normalized*(Mathf.Max(0,.045f-radius)-tuck*Mathf.Max(0,radius-.077f));
                fitted=ClearJacket(fitted,s,h,lowering);
                var offset=(fitted-world[i]-shift[i])*seat;
                if(h>.11f&&h<.34f){
                    // Maintain a continuous shell around the outside of the folded elbow.
                    var elbowPoint=fit[s].el;
                    var axis=fit[s].axis;
                    var toPoint=world[i]+shift[i]+offset-elbowPoint;
                    var radial=toPoint-upper*Mathf.Min(0,Vector3.Dot(toPoint,upper));
                    var lower=toPoint-axis*Mathf.Max(0,Vector3.Dot(toPoint,axis));
                    if(lower.sqrMagnitude<radial.sqrMagnitude)radial=lower;
                    float ring=Mathf.Lerp(S(.155f,.194f,h)*(1-S(.26f,.305f,h)),S(.11f,.15f,h)*(1-S(.305f,.34f,h)),fold);
                    float arc=hinge*S(.123f,.172f,h)*(1-S(.266f,.33f,h));
                    offset+=radial.normalized*(Positive(.044f+.004f*rear+.012f*fold-radial.magnitude,.004f)*flex*Mathf.Max(ring,arc));
                }
                // The front seam can be carried onto the lower arm when
                // the elbow folds. Use its live axial position, not just
                // the distance from the shoulder in the bind pose.
                if(h>.040f&&h<.396f){
                    var p=world[i]+shift[i]+offset-fit[s].el;
                    Vector3 axis=fit[s].axis;
                    float along=Vector3.Dot(p,axis);
                    float prox=Vector3.Dot(p,upper);
                    var fore=p-axis*Mathf.Max(0,along);
                    var above=p-upper*Mathf.Min(0,prox);
                    float margin=Mathf.Lerp(.0365f,.040f,S(.015f,.105f,along));
                    float cuff=S(.040f,.081f,h)*(1-S(.324f,.396f,h))*(1-S(.155f,.201f,along));
                    float armMix=S(-.00078f,.00078f,above.sqrMagnitude-fore.sqrMagnitude);
                    var outward=Vector3.Lerp(above,fore,armMix);
                    float scale=Mathf.Sqrt(outward.sqrMagnitude+.000020f);
                    float slack=Positive(margin-Mathf.Sqrt(Mathf.Min(fore.sqrMagnitude,above.sqrMagnitude)),.003f);
                    float press=Mathf.Min(.022f,slack)*cuff*fitWeight;
                    offset+=outward*(press/scale);
                }
                seamOffset[k]=offset;
                var v=shift[i]+=offset;
                colors[k]=new Color(v.x,v.y,v.z,colors[k].a);
            }
        }
        // Compression rotates the cloth normal relative to the bone.
        // Follow the actual deformed shell, including the folded rim.
        Array.Clear(rimNormals,0,rimNormals.Length);
        for(int k=0;k<rimFaces.Length;k+=3){
            int x=rimFaces[k],y=rimFaces[k+1],z=rimFaces[k+2];
            var p=world[x]+shift[x];
            var n=Vector3.Cross(world[y]+shift[y]-p,world[z]+shift[z]-p);
            rimNormals[rimSlots[slot[x]]]+=n;
            rimNormals[rimSlots[slot[y]]]+=n;
            rimNormals[rimSlots[slot[z]]]+=n;
        }
        for(int k=0;k<lining.Length;k++){
            int i=lining[k],j=cover[k];
            Vector3 normal=rimNormals[rimSlots[slot[j]]].normalized;
            var v=shift[i]=world[j]+shift[j]-normal*thickness[k]-world[i];
            vertexPass.vel[slot[i]-1]=vertexPass.vel[slot[j]-1];

            colors[slot[i]]=new Color(v.x,v.y,v.z,colors[slot[j]].a);
        }
    }
    // Each skinned point lies in the convex hull of its bone contributions.
    // Project their local boxes and the actual corrected cloth, without baking
    // the full character mesh each frame.
    Bounds[] boxes;
    int[] occupied;
    void InitViewBounds(){
        boxes=new Bounds[bones.Length];
        var used=new bool[bones.Length];
        void Include(int j,float weight,Vector3 p){
            if(weight<=0)return;
            if(used[j])boxes[j].Encapsulate(p);
            else{boxes[j]=new Bounds(p,Vector3.zero);used[j]=true;}
        }
        for(int i=0;i<rest.Length;i++){
            BoneWeight w=weights[i];Vector3 p=rest[i];
            Include(w.boneIndex0,w.weight0,p);Include(w.boneIndex1,w.weight1,p);
            Include(w.boneIndex2,w.weight2,p);Include(w.boneIndex3,w.weight3,p);
        }
        occupied=Enumerable.Range(0,used.Length).Where(i=>used[i]).ToArray();
    }
    public Rect ViewBounds(Quaternion view,bool physics){
        if(!physics)ReadPose();
        var matrix=Matrix4x4.Rotate(Quaternion.Inverse(view));
        var bottom=new Vector2(100,100);var top=new Vector2(-100,-100);
        foreach(int i in occupied){
            Matrix4x4 m=matrix*mat[i];Vector2 c=m.MultiplyPoint3x4(boxes[i].center);
            Vector3 e=boxes[i].extents;
            var ext=new Vector2(Mathf.Abs(m.m00)*e.x+Mathf.Abs(m.m01)*e.y+Mathf.Abs(m.m02)*e.z,
                                Mathf.Abs(m.m10)*e.x+Mathf.Abs(m.m11)*e.y+Mathf.Abs(m.m12)*e.z);
            bottom=Vector2.Min(bottom,c-ext);top=Vector2.Max(top,c+ext);
        }
        if(physics)foreach(int i in use){
            Vector2 v=matrix.MultiplyVector(world[i]+shift[i]);
            bottom=Vector2.Min(bottom,v);top=Vector2.Max(top,v);
        }
        return Rect.MinMaxRect(bottom.x,bottom.y,top.x,top.y);
    }
}



internal sealed class PalmSurface {
    readonly Mesh mesh;
    readonly Transform[] bones,wrist;
    readonly Vector3[] rest;
    readonly BoneWeight[] weights;
    readonly Matrix4x4[] bind,mat;
    readonly bool knit;
    internal PalmSurface(SkinnedMeshRenderer skin,Transform[] hands,bool cardigan){
        mesh=skin.sharedMesh;rest=mesh.vertices;weights=mesh.boneWeights;
        bones=skin.bones;bind=mesh.bindposes;mat=new Matrix4x4[bind.Length];
        wrist=hands;knit=cardigan;
    }
    Vector3[] contactVertices;
    bool pressed;
    float planeMid;
    internal void ReleaseContact(){
        if(!pressed)return;
        mesh.SetVertices(rest,0,rest.Length,UnityEngine.Rendering.MeshUpdateFlags.DontRecalculateBounds);
        pressed=false;
    }
    internal void PressContact(Vector3 axis,float join){
        float strength=Mathf.SmoothStep(0,1,Mathf.InverseLerp(.86f,1,join));
        if(strength<=0){ReleaseContact();return;}
        if(contactVertices==null)contactVertices=(Vector3[])rest.Clone();
        // Flatten the facing glove surfaces with a soft falloff, preserving the outer silhouette.
        for(int side=0;side<2;side++){
            float sign=side==0?1:-1;
            foreach(int i in glovePoints[side]){
                var w=weights[i];var v=rest[i];
                var p=Vector3.zero;var response=Vector3.zero;
                void Add(int j,float weight){
                    if(weight<=0)return;
                    var m=mat[j];
                    p+=m.MultiplyPoint3x4(v)*weight;
                    response+=m.transpose.MultiplyVector(axis)*weight;
                }
                Add(w.boneIndex0,w.weight0);Add(w.boneIndex1,w.weight1);Add(w.boneIndex2,w.weight2);Add(w.boneIndex3,w.weight3);
                float d=(Vector3.Dot(p,axis)-planeMid)*sign;
                float amount=Mathf.Max(0,d-.00014f)*(1-Mathf.SmoothStep(0,1,Mathf.InverseLerp(.0055f,.016f,d)));
                contactVertices[i]=v-response*(strength*sign*amount/Mathf.Max(.000001f,response.sqrMagnitude));
            }
        }
        mesh.SetVertices(contactVertices,0,rest.Length,UnityEngine.Rendering.MeshUpdateFlags.DontRecalculateBounds);
        pressed=true;
    }
    int[][] glovePoints;
    internal float PalmGap(Vector3 axis){
        if(glovePoints==null){
            glovePoints=new int[2][];
            for(int side=0;side<2;side++){
                var points=new List<int>();
                for(int i=0;i<weights.Length;i++){
                    var b=bones[weights[i].boneIndex0];
                    if(b.IsChildOf(wrist[side])&&(!knit||Mathf.Abs(rest[i].x)>.482f))points.Add(i);
                }
                glovePoints[side]=points.ToArray();
            }
        }
        for(int i=0;i<bones.Length;i++)mat[i]=bones[i].localToWorldMatrix*bind[i];
        float gap=0;
        for(int side=0;side<2;side++){
            float edge=float.PositiveInfinity;
            foreach(int i in glovePoints[side]){
                var w=weights[i];var v=rest[i];
                var p=mat[w.boneIndex0].MultiplyPoint3x4(v)*w.weight0;
                if(w.weight1>0)p+=mat[w.boneIndex1].MultiplyPoint3x4(v)*w.weight1;
                if(w.weight2>0)p+=mat[w.boneIndex2].MultiplyPoint3x4(v)*w.weight2;
                if(w.weight3>0)p+=mat[w.boneIndex3].MultiplyPoint3x4(v)*w.weight3;
                edge=Mathf.Min(edge,Vector3.Dot(axis,p)*(side==0?1:-1));
            }
            if(side==0)planeMid=edge;else planeMid=(planeMid-edge)*.5f;
            gap+=edge;
        }
        return gap;
    }
}

// Local tensile constraints. UV splits belonging to the same sewn point
// share one particle, while the sleeve lining remains a separate layer.
internal sealed class ArmholeTension {
    // These are rigid descendants of the thoracic mount, not coat panels.
    internal static bool Mounted(string n)=>n=="tp_base_Back_a_01_jnt"||n=="metal_base_Dn_a_01_jnt"||n=="Prop_base_L_g_01_jnt";
    struct Edge {public int a,b; public float limit,minimum;}
    readonly Transform[] bones;
    readonly Matrix4x4[] bind,pose;
    readonly BoneWeight[] weights;
    readonly Vector3[] rest;
    readonly int[] ids,group;
    readonly Vector3[] original,points;
    readonly float[] mass,invCount;
    [BurstCompile(FloatMode=FloatMode.Fast)]
    struct TensionPass:IJob {
        [ReadOnly] public NativeArray<Edge> edges;
        [ReadOnly] public NativeArray<float> mass;
        public NativeArray<Vector3> points;
        public void Execute(){
            for(int pass=0;pass<44;pass++){
                for(int j=0;j<edges.Length;j++){
                    var e=edges[j];
                    var delta=points[e.b]-points[e.a];
                    float sq=delta.sqrMagnitude;
                    if(sq<=e.limit*e.limit){
                        // Soft resistance to collapsed stitches. Leave broad folds free.
                        if(e.minimum>0 && pass%2==1 && sq>1e-10f && sq<e.minimum*e.minimum){
                            delta*=.38f*(1-e.minimum/Mathf.Sqrt(sq))/(mass[e.a]+mass[e.b]+.002f);
                            points[e.a]+=delta*mass[e.a];points[e.b]-=delta*mass[e.b];
                        }
                        continue;
                    }
                    delta*=(1-e.limit/Mathf.Sqrt(sq))/(mass[e.a]+mass[e.b]+.002f);
                    points[e.a]+=delta*mass[e.a];points[e.b]-=delta*mass[e.b];
                }
            }
        }
    }
    TensionPass job;
    readonly float leftSign;
    readonly Edge[] stitches;
    readonly int[] lining;
    readonly Vector3[] lag;
    readonly Transform left,right,el,er,neck,spine;
    readonly Texture2D map;
    readonly Color[] tex;
    readonly int[] side;
    readonly float[] drive=new float[2];
    bool active;
    const int width=128;
    static float Ramp(float a,float b,float v)=>Mathf.SmoothStep(0,1,Mathf.InverseLerp(a,b,v));
    public ArmholeTension(Gilberta owner,SkinnedMeshRenderer skin,int sub,bool knit){
        var mesh=skin.sharedMesh;rest=mesh.vertices;weights=mesh.boneWeights;
        bind=mesh.bindposes;bones=skin.bones;pose=new Matrix4x4[bind.Length];
        left=owner.Bone("腕.L");right=owner.Bone("腕.R");el=owner.Bone("ひじ.L");er=owner.Bone("ひじ.R");
        neck=owner.Bone("首");spine=owner.Bone("上半身");
        var f=mesh.GetTriangles(sub);
        var dict=new Dictionary<Vector3Int,int>();
        var index=new int[rest.Length];var vertices=new List<int>();var parts=new List<int>();
        var unique=new List<Vector3>();var counts=new List<int>();
        foreach(int v in f){
            if(index[v]!=0)continue;
            var p=rest[v];float x=Mathf.Abs(p.x);
            if(x<.038f||x>(knit?.33f:.407f)||p.y<1.072f||p.y>1.405f||Mathf.Abs(p.z)>.184f)continue;
            var key=Vector3Int.RoundToInt(p*20000);
            if(!dict.TryGetValue(key,out int g)){
                g=unique.Count;dict.Add(key,g);unique.Add(p);counts.Add(0);
            }
            counts[g]++;index[v]=g+1;vertices.Add(v);parts.Add(g);
        }
        ids=vertices.ToArray();group=parts.ToArray();
        original=new Vector3[ids.Length];points=new Vector3[unique.Count];
        mass=new float[points.Length];side=new int[points.Length];invCount=new float[points.Length];
        float sign=leftSign=Mathf.Sign(bind[Array.IndexOf(bones,left)].inverse.m03);
        for(int j=0;j<points.Length;j++){
            var p=unique[j];var x=Mathf.Abs(p.x);
            mass[j]=Ramp(.046f,.115f,x)*Ramp(knit?.32f:.398f,knit?.24f:.335f,x)*Ramp(1.084f,1.181f,p.y)*Ramp(1.395f,1.314f,p.y)*Ramp(.178f,.127f,Mathf.Abs(p.z));
            side[j]=p.x*sign>0?0:1;invCount[j]=1f/counts[j];
        }
        // Keep cloth-to-clasp edges in the solve with immovable mounting points.
        if(!knit)for(int j=0;j<ids.Length;j++)
            if(Mounted(bones[weights[ids[j]].boneIndex0].name))mass[group[j]]=0;
        var all=new List<Edge>();
        // Some UV islands on the upper arm are rounded differently on export.
        // Keep their small authored clearance instead of welding across layers.
        var cells=new Dictionary<Vector3Int,List<int>>();
        for(int j=0;j<unique.Count;j++){
            var p=unique[j];
            if(knit||Mathf.Abs(p.x)>.27f||p.y<1.112f||p.y>1.36f)continue;
            var c=Vector3Int.FloorToInt(p*1900);
            for(int x=-1;x<=1;x++)for(int y=-1;y<=1;y++)for(int z=-1;z<=1;z++){
                if(!cells.TryGetValue(c+new Vector3Int(x,y,z),out var near))continue;
                foreach(int other in near)
                    if((unique[other]-p).sqrMagnitude<.0005f*.0005f)
                        all.Add(new Edge{a=j,b=other,limit=.00065f});
            }
            if(!cells.TryGetValue(c,out var bucket))cells[c]=bucket=new List<int>();
            bucket.Add(j);
        }
        // The red yoke and front panel have corresponding cut edges separated
        // by 3-14 mm in bind space. Match each station on both sides by its
        // rest coordinates, independent of vertex ordering or mirrored UVs.
        if(!knit){
            int count=0;
            void Join(float x,float y,float z,float innerX,float innerY){
                for(int mirror=-1;mirror<=1;mirror+=2){
                    int Find(float px,float py){
                        var target=new Vector3(mirror*px,py,z)*.001f;
                        int nearest=-1;float best=.00012f*.00012f;
                        for(int i=0;i<unique.Count;i++){
                            float d=(unique[i]-target).sqrMagnitude;
                            if(d<best){best=d;nearest=i;}
                        }
                        return nearest;
                    }
                    int a=Find(x,y),b=Find(innerX,innerY);
                    if(a<0||b<0)continue;
                    all.Add(new Edge{a=a,b=b,limit=0f});
                    count++;
                }
            }
            Join(101.512f,1215.659f,-89.705f,98.326f,1215.354f);
            Join(115.549f,1222.401f,-77.514f,108.688f,1221.068f);
            Join(126.740f,1230.697f,-65.090f,117.243f,1227.943f);
            Join(138.418f,1238.936f,-52.995f,127.018f,1234.186f);
            Join(143.618f,1226.555f,-48.964f,130.811f,1221.139f);
            Join(142.194f,1203.402f,-42.596f,136.399f,1200.925f);
            // Match the inner cut separately. Keep its own thickness and transfer
            // pull through the lining instead of leaving it behind the shell.
            int start=all.Count-count;
            Join(98.704f,1215.329f,-87.089f,95.540f,1215.106f);
            Join(112.347f,1221.850f,-75.304f,105.536f,1220.740f);
            Join(123.409f,1230.102f,-63.047f,113.894f,1227.694f);
            Join(135.129f,1238.295f,-50.809f,123.706f,1233.999f);
            Join(140.332f,1225.448f,-46.747f,127.500f,1220.491f);
            Join(138.865f,1202.393f,-40.799f,132.945f,1200.055f);
            if(count==24)for(int n=0;n<12;n++){
                var outer=all[start+n];var inner=all[start+n+12];
                all.Add(new Edge{a=outer.a,b=inner.a,limit=.0041f});
                all.Add(new Edge{a=outer.b,b=inner.b,limit=.0041f});
            }
            Debug.Log("Front yoke stitches="+count);
        }
        stitches=all.ToArray();
        var seen=new HashSet<long>();
        for(int j=0;j<f.Length;j++){
            int a=index[f[j]]-1,b=index[f[j%3==2?j-2:j+1]]-1;
            if(a<0||b<0||a==b||side[a]!=side[b]||mass[a]+mass[b]<.001f)continue;
            if(!seen.Add(((long)Math.Min(a,b)<<32)+(uint)Math.Max(a,b)))continue;
            float len=Vector3.Distance(unique[a],unique[b]);
            var mid=(unique[a]+unique[b])*.5f;
            float fold=knit?Ramp(.082f,.123f,Mathf.Abs(mid.x))*Ramp(.245f,.18f,Mathf.Abs(mid.x))
                *Ramp(1.15f,1.22f,mid.y)*Ramp(1.346f,1.287f,mid.y):0;
            all.Add(new Edge{a=a,b=b,limit=len*(knit?1.20f-.015f*fold:1.17f)+.00045f,
                minimum=len<.038f?len*.78f*fold:0});
        }
        // Finish each sweep on short edges to preserve the knitted stitch spacing.
        all.Sort((x,y)=>y.limit.CompareTo(x.limit));
        job.edges=new NativeArray<Edge>(all.ToArray(),Allocator.Persistent);
        job.mass=new NativeArray<float>(mass,Allocator.Persistent);
        job.points=new NativeArray<Vector3>(points.Length,Allocator.Persistent);
        lag=new Vector3[points.Length];
        lining=knit?mesh.GetTriangles(1).Distinct().Where(i=>index[i]==0&&
            Mathf.Abs(rest[i].x)>.08f&&Mathf.Abs(rest[i].x)<.225f&&rest[i].y>1.17f&&rest[i].y<1.36f).ToArray():Array.Empty<int>();
        int rows=(ids.Length+lining.Length+width)/width;
        map=new Texture2D(width,rows,TextureFormat.RGBAFloat,false,true){filterMode=FilterMode.Point,wrapMode=TextureWrapMode.Clamp};
        tex=new Color[width*rows];map.SetPixels(tex);map.Apply(false);
        var uv=new Vector2[rest.Length];
        for(int k=0;k<ids.Length;k++)uv[ids[k]]=new Vector2(((k+1)%width+.5f)/width,((k+1)/width+.5f)/rows);
        for(int j=0;j<lining.Length;j++){
            int k=j+ids.Length+1;
            uv[lining[j]]=new Vector2((k%width+.5f)/width,(k/width+.5f)/rows);
        }
        mesh.uv4=uv;skin.sharedMaterials[sub].SetTexture("_ArmPull",map);
        if(knit)skin.sharedMaterials[1].SetTexture("_ArmPull",map);
    }
    public void Dispose(){
        job.mass.Dispose();job.edges.Dispose();job.points.Dispose();UnityEngine.Object.Destroy(map);
    }
    public void Clear(){
        if(!active)return;
        Array.Clear(lag,0,lag.Length);Array.Clear(tex,0,tex.Length);map.SetPixels(tex);map.Apply(false);active=false;
    }
    public void Step(float dt,Color[] drape=null,int[] slots=null){
        var up=(neck.position-spine.position).normalized;
        float Lift(Transform arm,Transform elbow)=>Ramp(-.92f,-.32f,Vector3.Dot((elbow.position-arm.position).normalized,up));
        drive[0]=Lift(left,el);drive[1]=Lift(right,er);
        // The front straps can be loaded even with the elbows down.
        if(drape!=null)drive[0]=drive[1]=1;
        if(drive[0]+drive[1]<.001f){Clear();return;}
        bool reset=!active||dt>.1f;active=true;
        for(int j=0;j<pose.Length;j++)pose[j]=bones[j].localToWorldMatrix*bind[j];
        Array.Clear(points,0,points.Length);
        for(int j=0;j<ids.Length;j++){
            int g=group[j],v=ids[j];
            if(drive[side[g]]==0)continue;
            var p=rest[v];var w=weights[v];
            var x=pose[w.boneIndex0].MultiplyPoint3x4(p)*w.weight0;
            if(w.weight1>0)x+=pose[w.boneIndex1].MultiplyPoint3x4(p)*w.weight1;
            if(w.weight2>0)x+=pose[w.boneIndex2].MultiplyPoint3x4(p)*w.weight2;
            if(w.weight3>0)x+=pose[w.boneIndex3].MultiplyPoint3x4(p)*w.weight3;
            if(drape!=null&&slots[v]>0){var c=drape[slots[v]];x+=new Vector3(c.r,c.g,c.b);}
            original[j]=x;points[g]+=x*invCount[g];
        }
        // Project tensile strain only. Permit compression and folds on the inner elbow.
        job.points.CopyFrom(points);job.Run();
        // Relax the correction, not the animated position. The seam stays sewn
        // while the surrounding fabric settles after a rapid change of direction.
        float step=Mathf.Clamp(dt,.001f,.06f);
        float pull=reset?1:1-Mathf.Exp(-47*step),release=reset?1:1-Mathf.Exp(-23*step);
        for(int k=0;k<points.Length;k++){
            var strain=job.points[k]-points[k];
            bool unloading=strain.sqrMagnitude<lag[k].sqrMagnitude;
            lag[k]=Vector3.Lerp(lag[k],strain,unloading?release:pull);
            points[k]+=strain+Vector3.ClampMagnitude(lag[k]-strain,unloading?.0045f:.002f);
        }
        // The independent recovery offsets must not unzip the two sides of a cut.
        for(int pass=0;pass<3;pass++)foreach(var seam in stitches){
            int a=seam.a,b=seam.b;
            var d=points[b]-points[a];
            if(d.sqrMagnitude<=seam.limit*seam.limit)continue;
            d*=(1-seam.limit/d.magnitude)/Mathf.Max(.00001f,mass[a]+mass[b]);
            points[a]+=d*mass[a];points[b]-=d*mass[b];
        }
        var lateral=(left.position-right.position).normalized;
        float highL=Ramp(.18f,.89f,Vector3.Dot((el.position-left.position).normalized,up));
        float highR=Ramp(.18f,.89f,Vector3.Dot((er.position-right.position).normalized,up));
        for(int j=0;j<lining.Length;j++){
            var p=rest[lining[j]];float x=Mathf.Abs(p.x);
            bool isLeft=p.x*leftSign>0;
            float high=isLeft?highL:highR;
            float taper=Ramp(.087f,.145f,x)*Ramp(.216f,.18f,x)*Ramp(1.178f,1.228f,p.y)*Ramp(1.33f,1.287f,p.y);
            var inset=((isLeft?-1:1)*lateral*.067f+up*.009f)*high*taper;
            tex[ids.Length+j+1]=new Color(inset.x,inset.y,inset.z,0);
        }
        for(int j=0;j<ids.Length;j++){
            int g=group[j];float load=drive[side[g]];
            var move=(points[g]-original[j])*load;
            tex[j+1]=new Color(move.x,move.y,move.z,0);
        }
        map.SetPixels(tex);map.Apply(false);
    }
}
