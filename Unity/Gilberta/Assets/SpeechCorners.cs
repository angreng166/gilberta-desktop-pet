using UnityEngine;

// One local translation for both sides of the lip seam at a given x.
// The original smile also changes inner-lip height, width and jaw. None
// of those deltas belong in a speaking mouth. Leave the centre fixed.
internal sealed class SpeechCorners {
    const string Name="PetSpeech_CornerLift";
    readonly SkinnedMeshRenderer skin;
    readonly int index=-1;
    float cornerVelocity;
    internal float Amount {get;private set;}
    internal SpeechCorners(SkinnedMeshRenderer r,int up){
        skin=r;
        if(!Application.isPlaying||!r||up<0)return;
        var mesh=r.sharedMesh;
        index=mesh.GetBlendShapeIndex(Name);
        if(index>=0){Clear();return;}
        if(!mesh.isReadable||mesh.GetBlendShapeFrameCount(up)==0)return;
        var p=mesh.vertices;
        var delta=new Vector3[p.Length];
        mesh.GetBlendShapeFrameVertices(up,0,delta,null,null);
        int tip=0;
        for(int i=1;i<p.Length;i++)if(delta[i].y>delta[tip].y)tip=i;
        float side=Mathf.Abs(p[tip].x),rise=delta[tip].y;
        if(side<.007f||side>.023f||rise<.001f||rise>.005f)return;
        for(int i=0;i<p.Length;i++){
            float x=Mathf.Abs(p[i].x)/side,y=Mathf.Abs(p[i].y-p[tip].y)/side;
            float deep=Mathf.Abs(p[i].z-p[tip].z)/side;
            float support=1-Ease((x-1.06f)/1.48f);
            support*=1-Ease((y-.46f)/1.05f);
            support*=1-Ease((deep-.39f)/1.05f);
            delta[i]=Vector3.up*(Mathf.Min(rise*1.14f,.00268f)*Ease((x-.22f)/.84f)*support);
        }
        // A runtime-only additive target on this rig. Reused on rebind.
        mesh.AddBlendShapeFrame(Name,100,delta,null,null);
        index=mesh.GetBlendShapeIndex(Name);
        Debug.Log($"Speech corners slot={index}, half width={side*1000:F2}mm");
    }
    static float Ease(float v)=>Mathf.SmoothStep(0,1,v);
    internal void Clear(){
        cornerVelocity=0;
        Amount=0;
        if(index>=0)skin.SetBlendShapeWeight(index,0);
    }
    internal void Apply(float dt,SpeechFaceLayer layer,float round,float opened,float existing){
        if(index<0)return;
        // Lips can round without being stretched. Ease back before the
        // ordinary post-speech expression takes the corners again.
        float room=1-.54f*Mathf.Clamp01(round*2.25f)-.19f*Mathf.Clamp01(opened*1.7f);
        float aim=layer.Active&&!layer.Interrupted?layer.CornerDrive*Mathf.Max(.38f,room):0;
        Amount=PhraseDamping.Step(Amount,ref cornerVelocity,aim,24,dt);
        float roomLeft=Mathf.Clamp01(1-existing*.01f);
        if(Amount>roomLeft){Amount=roomLeft;cornerVelocity=Mathf.Min(0,cornerVelocity);}
        if(Amount<.0005f)Amount=0;
        skin.SetBlendShapeWeight(index,Amount*100);
    }
}
