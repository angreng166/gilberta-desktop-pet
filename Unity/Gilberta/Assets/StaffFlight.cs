using System.Collections.Generic;
using UnityEngine;


// Sample against clip time so speed, pause, loop and replays agree.
sealed class StaffFlight {
    [System.Serializable] sealed class Emitter {
        public int seed;
        public float delay,duration,rate,alpha;
        public float[] life,size,origin,fade,growth;
    }
    [System.Serializable] sealed class Data {
        public float start,rate,life,opacity;
        public float[] path,distance,travel;
        public Emitter[] emitters;
    }
    readonly Data cfg;
    struct Speck { public float birth,life,size,x,y;public int id; }
    readonly List<Speck> sparks=new List<Speck>();
    int layer;float meshPhase;
    readonly Mesh mesh=new Mesh{name="Staff slipstream"};
    
    readonly List<Vector3> vertices=new List<Vector3>(1024);
    readonly List<Vector4> uv=new List<Vector4>(1024);
    readonly List<Color> colors=new List<Color>(1024);
    readonly List<int> triangles=new List<int>(1600);
    readonly GameObject fx;
    readonly Vector3[] tips;
    readonly Transform root;
    public StaffFlight(Transform parent){
        root=parent;
        cfg=JsonUtility.FromJson<Data>(Resources.Load<TextAsset>("MotionData/SprintFlight").text);
        tips=new Vector3[cfg.distance.Length];
        for(int i=0;i<tips.Length;i++)tips[i]=new Vector3(cfg.path[i*3],cfg.path[i*3+1],cfg.path[i*3+2]);
        for(int id=0;id<cfg.emitters.Length;id++){
            var e=cfg.emitters[id];
            var rng=new System.Random(e.seed+id);
            for(int k=0;k<e.duration*e.rate;k++){
                float t=k/e.rate;
                if(id<2&&t/e.duration>.50219f&&t/e.duration<.740388f)continue;
                sparks.Add(new Speck{id=id,birth=e.delay+t,life=Mathf.Lerp(e.life[0],e.life[1],(float)rng.NextDouble()),
                    size=Mathf.Lerp(e.size[0],e.size[1],(float)rng.NextDouble()),x=(float)rng.NextDouble()-.5f,y=(float)rng.NextDouble()-.5f});
            }
        }
        fx=new GameObject("Flight particles"){layer=2};fx.transform.SetParent(root,false);
        mesh.MarkDynamic();fx.AddComponent<MeshFilter>().sharedMesh=mesh;
        var mat=new Material(Resources.Load<Shader>("StaffFlight"));
        foreach(string name in new[]{"trail_gfx_05","trail_gfx_16","trail_01_D","star_1612_D","flow_01_M","smoke_111_Sub","flow_216_M","flow_107_M","flow_zr006_M"}){
            var tex=new Texture2D(2,2,TextureFormat.RGBA32,true,true);
            if(!tex.LoadImage(Resources.Load<TextAsset>("MotionData/T_fx_"+name).bytes,true))throw new System.Exception(name);
            tex.wrapMode=name.StartsWith("flow")?TextureWrapMode.Repeat:TextureWrapMode.Clamp;
            mat.SetTexture("_"+name,tex);
        }
        fx.AddComponent<MeshRenderer>().sharedMaterial=mat;fx.SetActive(false);
    }
    public void Include(ref Rect rect,Quaternion inv){
        if(!fx.activeSelf)return;
        var m=Matrix4x4.Rotate(inv)*root.localToWorldMatrix;
        foreach(var v in vertices){
            var p=m.MultiplyPoint3x4(v);
            if(p.x<rect.xMin)rect.xMin=p.x;if(p.x>rect.xMax)rect.xMax=p.x;
            if(p.y<rect.yMin)rect.yMin=p.y;if(p.y>rect.yMax)rect.yMax=p.y;
        }
    }
    public void Hide()=>fx.SetActive(false);
    Vector3 Tip(float frame){
        frame=Mathf.Clamp(frame,0,tips.Length-1);
        int i=(int)frame;
        return Vector3.Lerp(tips[i],tips[Mathf.Min(i+1,tips.Length-1)],frame-i);
    }
    void Pair(Vector3 pos,Vector3 offset,Color c,float t){
        int i=vertices.Count;
        vertices.Add(pos-offset);vertices.Add(pos+offset);
        colors.Add(c);colors.Add(c);uv.Add(new Vector4(t,0,layer,meshPhase));uv.Add(new Vector4(t,1,layer,meshPhase));
        if(t<=0)return;
        triangles.Add(i-2);triangles.Add(i-1);triangles.Add(i);triangles.Add(i);triangles.Add(i-1);triangles.Add(i+1);
    }
    void Flash(Vector3 p,Vector3 axis,Vector3 width,Color c){
        Pair(p-axis,width,c,0);Pair(p+axis,width,c,1);
    }
    static float Curve(float[] keys,float t){
        for(int i=2;i<keys.Length;i+=2)if(t<=keys[i])
            return Mathf.Lerp(keys[i-1],keys[i+1],Mathf.InverseLerp(keys[i-2],keys[i],t));
        return keys[keys.Length-1];
    }
    Vector3 Travel(float f){
        f=Mathf.Clamp(f,0,tips.Length-1);
        int i=(int)f,j=Mathf.Min(i+1,tips.Length-1);
        return new Vector3(Mathf.Lerp(cfg.travel[2*i],cfg.travel[2*j],f-i),
            Mathf.Lerp(cfg.travel[2*i+1],cfg.travel[2*j+1],f-i),0);
    }
    float Distance(float f){
        f=Mathf.Clamp(f,0,tips.Length-1);int i=(int)f;
        return Mathf.Lerp(cfg.distance[i],cfg.distance[Mathf.Min(i+1,tips.Length-1)],f-i);
    }
    public void Draw(float frame,Camera camera){
        float t=frame/60f-cfg.start;
        fx.SetActive(t>=0&&t<3.4f);if(!fx.activeSelf)return;
        vertices.Clear();uv.Clear();colors.Clear();triangles.Clear();
        Vector3 right=root.InverseTransformDirection(camera.transform.right),up=root.InverseTransformDirection(camera.transform.up);
        // Preserve the source path relative to the pelvis. Compress forward travel to fit the pet window.
        float f=t*cfg.rate,end=tips.Length-1,head=Mathf.Min(f,end);
        float gain=Mathf.SmoothStep(0,1,t/.12f)*(1-Mathf.SmoothStep(0,1,(f-end)/(cfg.rate*cfg.life)));
        var now=Travel(head);
        float speed=Mathf.Clamp01((Distance(head)-Distance(head-2))*1.75f);
        layer=0;meshPhase=t;
        for(int k=0;k<=36;k++){
            float u=k/36f,old=Mathf.Max(0,head-u*cfg.life*cfg.rate);
            float back=2.45f*(1-Mathf.Exp(-(Distance(head)-Distance(old))*.48f));
            var pos=Tip(old)+(Travel(old)-now)*.86f+Vector3.forward*back;
            float width=(.25f+.36f*speed)*Mathf.Lerp(.38f,1,Mathf.Sin(u*2.85f));
            float roll=3.8f*old/cfg.rate;
            var side=(up+right*(.28f*Mathf.Sin(roll))).normalized;
            float a=gain*cfg.opacity*Mathf.SmoothStep(0,1,(1-u)/.19f);
            Pair(pos,side*width,new Color(.68f,1,1,a),u);
        }
        foreach(var s in sparks){
            float age=t-s.birth,z=age/s.life;
            if(z<0||z>=1)continue;
            var e=cfg.emitters[s.id];
            float a=e.alpha*Curve(e.fade,z),r=s.size*Curve(e.growth,z);
            if(s.id==2){
                layer=1;
                var pos=Tip(s.birth*cfg.rate)+(Travel(s.birth*cfg.rate)-now)*.86f+right*(s.x*.52f)+up*(s.y*.27f+age*age*.5f)+Vector3.forward*((Distance(head)-Distance(s.birth*cfg.rate))*.44f);
                Flash(pos,(right*.65f+Vector3.forward)*r*3.3f,up*r*1.6f,new Color(.8f,.97f,1,a));
            }else{
                layer=2;
                var p=new Vector3(e.origin[0]+s.x*(.29f+age),e.origin[1]+s.y*.18f+age*.12f,-e.origin[2]+age*.74f);
                var q=Quaternion.AngleAxis(s.y*360,Vector3.Cross(right,up));
                Flash(p,q*right*(r*.145f),q*up*(r*.105f),new Color(.83f,.87f,.89f,a*.33f));
            }
        }
        mesh.Clear();mesh.SetVertices(vertices);mesh.SetUVs(0,uv);mesh.SetColors(colors);mesh.SetTriangles(triangles,0);
    }
}





