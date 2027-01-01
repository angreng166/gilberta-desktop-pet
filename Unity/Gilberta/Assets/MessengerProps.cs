using UnityEngine;

// Meshes are shared between instances of each ornament. No runtime physics bodies.
sealed class MessengerProps {
    readonly Transform root,letter,water,orbit,left,right,head;
    readonly Transform[] glints=new Transform[9];
    readonly Transform pulse;
    const float FaceRadius=.132f;
    Vector3 Face=>head.TransformPoint(0,.068f,-.047f);
    readonly Transform[] drops=new Transform[6],stars=new Transform[11],arcs=new Transform[3];
    readonly Material[] paints=new Material[5];
    const float Tau=Mathf.PI*2;
    static Transform Group(Transform parent,string name){
        var t=new GameObject(name).transform;t.SetParent(parent,false);return t;
    }
    Transform Part(Transform parent,Mesh mesh,int kind){
        var t=Group(parent,mesh.name);
        t.gameObject.AddComponent<MeshFilter>().sharedMesh=mesh;
        var renderer=t.gameObject.AddComponent<MeshRenderer>();
        renderer.sharedMaterial=paints[kind];
        renderer.shadowCastingMode=UnityEngine.Rendering.ShadowCastingMode.Off;
        renderer.receiveShadows=false;
        return t;
    }
    // Parameter grid for the drop, rolled paper edges, scalloped seal and tapered trails.
    static Mesh Surface(string name,int cols,int rows,System.Func<float,float,Vector3> point,float uvScale=0){
        int stride=cols+1;
        var pos=new Vector3[stride*(rows+1)];var uv=new Vector2[pos.Length];
        var tris=new int[cols*rows*6];int k=0;
        for(int j=0;j<=rows;j++)for(int i=0;i<=cols;i++){
            float u=(float)i/cols,v=(float)j/rows;
            int n=i+stride*j;
            pos[n]=point(u,v);uv[n]=uvScale>0?(Vector2)pos[n]/uvScale:new Vector2(u,v*2-1);
            if(i==cols||j==rows)continue;
            tris[k++]=n;tris[k++]=n+stride;tris[k++]=n+1;
            tris[k++]=n+1;tris[k++]=n+stride;tris[k++]=n+stride+1;
        }
        var mesh=new Mesh{name=name,vertices=pos,uv=uv,triangles=tris};
        mesh.RecalculateNormals();
        if(name=="Rain"){
            var normals=mesh.normals;
            for(int j=0;j<=rows;j++){
                int n=j*stride;
                normals[n]=normals[n+cols]=(normals[n]+normals[n+cols]).normalized;
                if(j==0||j==rows)for(int i=0;i<=cols;i++)normals[n+i]=j==0?Vector3.down:Vector3.up;
            }
            mesh.normals=normals;
        }
        return mesh;
    }
    static Vector3 Paper(float u,float v){
        float a=u*Tau;
        float x=Mathf.Cos(a),y=Mathf.Sin(a);
        float edge=Mathf.Min(1.53f/Mathf.Max(.001f,Mathf.Abs(x)),1/Mathf.Max(.001f,Mathf.Abs(y)));
        float r=edge*(v<.25f?4*v:v>.75f?4*(1-v):1);
        return new Vector3(.064f*x*r,.064f*y*r,.003f*Mathf.Clamp(4*v-2,-1,1));
    }
    public MessengerProps(Gilberta pet){
        root=pet.Model;head=pet.Bone("頭");left=pet.Bone("手首.L");right=pet.Bone("手首.R");
        var shader=Resources.Load<Shader>("Courier");
        for(int i=0;i<paints.Length;i++){paints[i]=new Material(shader);paints[i].SetFloat("_Kind",i);}
        letter=Part(root,Surface("Correspondence",80,4,Paper,.064f),1);
        var seal=Surface("Wax",64,6,(u,v)=>{
            float a=Tau*u,r=.022f*(1+.046f*Mathf.Cos(a*8))*Mathf.Sin(v*Mathf.PI);
            return new Vector3(r*Mathf.Cos(a),r*Mathf.Sin(a),.006f*Mathf.Cos(v*Mathf.PI));
        },.022f);
        foreach(float z in new[]{-.004f,.004f})Part(letter,seal,2).localPosition=new Vector3(0,-.012f,z);
        water=Group(root,"Rain");orbit=Group(root,"Gravity");
        var drop=Surface("Rain",36,28,(u,v)=>{
            float y=-Mathf.Cos(v*Mathf.PI),r=.475f*Mathf.Sin(v*Mathf.PI)*Mathf.Pow(1-y,.55f);
            return new Vector3(r*Mathf.Cos(u*Tau),.65f*y,r*Mathf.Sin(u*Tau));
        });
        for(int i=0;i<drops.Length;i++)drops[i]=Part(water,drop,0);
        var star=Surface("Spark",32,2,(u,v)=>{
            float a=Tau*u,r=1/(1+2.8f*Mathf.Abs(Mathf.Sin(2*a)));
            return new Vector3(.019f*r*Mathf.Cos(a),.031f*r*Mathf.Sin(a),0)*(1-Mathf.Abs(2*v-1))
                 +Vector3.forward*(v-.5f)*.012f;
        },.031f);
        for(int i=0;i<stars.Length;i++)stars[i]=Part(orbit,star,3);
        for(int i=0;i<glints.Length;i++)glints[i]=Part(orbit,star,3);
        // A low travelling wave stays near the floor as the feet leave it.
        var wave=Surface("Ripple",112,4,(u,v)=>{
            float a=Tau*u,r=.42f+.014f*(v-.5f);
            return new Vector3(r*Mathf.Cos(a),.014f*(v-.5f)+.004f*Mathf.Sin(3*a),r*Mathf.Sin(a));
        });
        pulse=Part(orbit,wave,4);
        var arc=Surface("Gravity trail",80,6,(u,v)=>{
            float a=u*3.32f,r=.40f+.045f*u;
            return new Vector3(r*Mathf.Cos(a),.053f*Mathf.Sin(2*a)+.095f*(u-.5f)+(v-.5f)*.018f*Mathf.Sin(u*Mathf.PI),r*Mathf.Sin(a));
        });
        for(int i=0;i<arcs.Length;i++)arcs[i]=Part(orbit,arc,4);
        Hide();
    }
    public void Hide(){letter.gameObject.SetActive(false);water.gameObject.SetActive(false);orbit.gameObject.SetActive(false);}
    // Evaluate clearance in the same orthographic view that frames the model.
    // Start easing away before contact. At extreme angles the magic contracts
    // toward the palm rather than crossing the eyes.
    float Place(ref Vector3 center,float radius,float amount,Quaternion view){
        Vector3 world=root.TransformPoint(center);
        Vector3 d=Quaternion.Inverse(view)*(world-Face);
        float r=FaceRadius+radius*amount+.024f;
        float influence=Mathf.SmoothStep(0,1,Mathf.InverseLerp(r+.105f,r-.04f,new Vector2(d.x,d.y).magnitude));
        float push=.094f*influence;
        var offset=new Vector3(.085f*influence*Mathf.Clamp(d.x/.145f,-1,1),-push,0);
        d+=offset;
        center=root.InverseTransformPoint(world+view*offset);
        float room=new Vector2(d.x,d.y).magnitude-FaceRadius;
        return amount*Mathf.SmoothStep(0,1,Mathf.InverseLerp(.012f,1.22f*radius*amount+.012f,room));
    }
    public float Clearance(Quaternion view){
        var inv=Quaternion.Inverse(view);
        float gap=10;
        if(letter.gameObject.activeSelf)
            gap=((Vector2)(inv*(letter.position-Face))).magnitude-FaceRadius-.12f*letter.localScale.x;
        if(water.gameObject.activeSelf)foreach(var bead in drops)
            gap=Mathf.Min(gap,((Vector2)(inv*(bead.position-Face))).magnitude-FaceRadius-.68f*bead.localScale.y);
        return gap;
    }
    static void Cover(ref Rect box,Quaternion inv,Transform part,float radius){
        Vector2 center=inv*part.position;
        box.xMin=Mathf.Min(box.xMin,center.x-radius);box.xMax=Mathf.Max(box.xMax,center.x+radius);
        box.yMin=Mathf.Min(box.yMin,center.y-radius);box.yMax=Mathf.Max(box.yMax,center.y+radius);
    }
    public void IncludeBounds(ref Rect box,Quaternion view){
        Quaternion inv=Quaternion.Inverse(view);
        if(letter.gameObject.activeSelf)Cover(ref box,inv,letter,.12f*letter.localScale.x);
        if(water.gameObject.activeSelf)foreach(var bead in drops)Cover(ref box,inv,bead,.7f*bead.localScale.y);
        if(!orbit.gameObject.activeSelf)return;
        foreach(var star in stars)Cover(ref box,inv,star,.035f*star.localScale.x);
        foreach(var spark in glints)Cover(ref box,inv,spark,.035f*spark.localScale.x);
        foreach(var ribbon in arcs)CoverRing(ref box,inv,ribbon,.45f,.12f);
        CoverRing(ref box,inv,pulse,.43f,.025f);
    }
    static void CoverRing(ref Rect box,Quaternion inv,Transform part,float radius,float height){
        Vector2 c=inv*part.position;
        var normal=inv*part.up;
        float r=radius*part.localScale.x,h=height*part.localScale.y;
        float dx=r*Mathf.Sqrt(Mathf.Max(0,1-normal.x*normal.x))+h*Mathf.Abs(normal.x);
        float dy=r*Mathf.Sqrt(Mathf.Max(0,1-normal.y*normal.y))+h*Mathf.Abs(normal.y);
        box.xMin=Mathf.Min(box.xMin,c.x-dx);box.xMax=Mathf.Max(box.xMax,c.x+dx);
        box.yMin=Mathf.Min(box.yMin,c.y-dy);box.yMax=Mathf.Max(box.yMax,c.y+dy);
    }
    public void Show(int id,float sign,float t,float amount,Quaternion view){
        bool live=amount>.002f;
        letter.gameObject.SetActive(live&&id==7);water.gameObject.SetActive(live&&id==8);
        orbit.gameObject.SetActive(live&&id==9);
        if(!live)return;
        float beat=t*Tau;
        var palm=root.InverseTransformPoint((sign>0?left:right).position);
        if(id==7){
            float arc=Mathf.Sin(Mathf.PI*Mathf.Clamp01((t-.24f)/.52f));
            var center=palm+new Vector3(sign*(.05f+.085f*arc),.12f+.07f*arc,-.09f);
            float size=Place(ref center,.12f,amount,view);
            letter.gameObject.SetActive(size>.003f);
            letter.localPosition=center;
            letter.localScale=Vector3.one*size;
            Vector3 across=root.InverseTransformDirection(view*Vector3.right);
            float yaw=-52*across.z;
            letter.localRotation=Quaternion.Euler(-18+12*arc,yaw+sign*(12*Mathf.Sin(beat*2)-4),sign*(7+12*Mathf.Sin(beat)));
        }else if(id==8){
            var center=palm+new Vector3(.081f*sign,.193f+.022f*Mathf.Sin(beat*2),-.092f);
            float size=Place(ref center,.137f,amount,view);
            water.gameObject.SetActive(size>.003f);
            var plane=Quaternion.Inverse(root.rotation)*view;
            for(int i=0;i<drops.Length;i++){
                float theta=beat*2.2f+i*Tau/5;
                float delay=.009f*i;
                float travel=Mathf.SmoothStep(0,1,Mathf.InverseLerp(.30f+delay,.394f+delay,t))*
                             Mathf.SmoothStep(0,1,Mathf.InverseLerp(.704f+delay,.584f+delay,t));
                var pos=center;
                if(i>0)pos+=plane*new Vector3(.103f*Mathf.Cos(theta),.052f*Mathf.Sin(theta),.061f*Mathf.Sin(theta))*(size*travel);
                drops[i].localPosition=pos;
                float sway=Mathf.Sin(theta+beat);
                drops[i].localScale=new Vector3(1,1+.09f*sway,1)*size*(i==0?.082f:.001f+travel*(.02f+.005f*sway));
                drops[i].localRotation=plane*Quaternion.Euler(0,0,(i==0?8:26)*sway);
            }
        }else if(id==9){
            float height=Mathf.Max(0,root.position.y);
            float ripple=1-Mathf.SmoothStep(0,1,Mathf.InverseLerp(.01f,.15f,height));
            float ring=.64f+.36f*(1-ripple);
            pulse.localPosition=Vector3.up*(.039f-height);
            pulse.localScale=new Vector3(ring,amount*(.53f+.47f*ripple),ring);
            pulse.rotation=view*Quaternion.Euler(4.6f,t*140,0);
            for(int i=0;i<arcs.Length;i++){
                float radius=(.73f+.22f*amount)*(1+i*.107f);
                arcs[i].localScale=new Vector3(radius,amount,radius);
                arcs[i].localRotation=Quaternion.Euler(4-i*4,120*i+t*302,3*i-3);
                arcs[i].localPosition=Vector3.up*(.123f+.059f*i-.34f*height);
                for(int j=0;j<3;j++){
                    var spark=glints[i*3+j];
                    float u=.89f-j*.16f,a=u*3.32f,r=.40f+.045f*u;
                    spark.position=arcs[i].TransformPoint(r*Mathf.Cos(a),.053f*Mathf.Sin(2*a)+.095f*(u-.5f),r*Mathf.Sin(a));
                    spark.rotation=view*Quaternion.Euler(0,0,19*Mathf.Sin(beat*2+i));
                    spark.localScale=Vector3.one*amount*(1.16f-.365f*j);
                }
            }
            for(int i=0;i<stars.Length;i++){
                float angle=-beat*.74f+i*Tau/stars.Length;
                stars[i].localPosition=new Vector3(.43f*Mathf.Cos(angle),.172f+.085f*Mathf.Sin(angle*2)+.117f*(i%3),.39f*Mathf.Sin(angle));
                stars[i].localScale=Vector3.one*amount*(.78f+.43f*Mathf.Cos(angle*3));
                stars[i].rotation=view*Quaternion.Euler(0,0,16*Mathf.Sin(angle*2));
            }
        }
    }
}
