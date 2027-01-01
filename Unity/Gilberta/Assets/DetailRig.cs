using UnityEngine;
using System.IO;
using System.Collections.Generic;

internal sealed class DetailRig {
    sealed class Joint {
        public Transform bone;
        public Vector3 rest,restScale,shift,turn;
        public Quaternion basis;
        public bool mouth,eye,articulator,iris;
        public Vector3 previousPosition,previousScale;
        public Quaternion previousRotation;
        public readonly Vector3[] p=new Vector3[84],q=new Vector3[84];
    }
    bool hasPose;
    internal void FinishFace(float dt,bool idle,float original,float speech,float blink,bool voiced=false){
        foreach(var j in face){
            var b=j.bone;
            if(voiced&&j.articulator){
                // Final fence after the native facial animation. Neither a
                // mouth translation nor last frame's smoothed pose may leak in.
                b.localPosition=j.rest;
                b.localRotation=j.basis;
                b.localScale=j.restScale;
            }else if(hasPose&&idle&&dt>0&&dt<.15f){
                float free=j.eye?blink:j.mouth?speech:0;
                float rate=j.eye?19:j.mouth?14:11;
                float amount=Mathf.Lerp(1-Mathf.Exp(-rate*dt),1,Mathf.Max(free,original));
                b.localPosition=Vector3.Lerp(j.previousPosition,b.localPosition,amount);
                b.localRotation=Quaternion.Slerp(j.previousRotation,b.localRotation,amount);
                b.localScale=Vector3.Lerp(j.previousScale,b.localScale,amount);
            }
            if(voiced&&j.eye&&blink>0&&original>0){
                float relax=blink*original;
                b.localPosition=Vector3.Lerp(b.localPosition,j.rest,relax);
                b.localRotation=Quaternion.Slerp(b.localRotation,j.basis,relax);
                b.localScale=Vector3.Lerp(b.localScale,j.restScale,relax);
            }
            j.previousPosition=b.localPosition;j.previousRotation=b.localRotation;j.previousScale=b.localScale;
        }
        hasPose=idle;
    }
    readonly Joint[] face=new Joint[87];
    readonly List<Joint> hinges=new List<Joint>();
    public DetailRig(Gilberta pet){
        using(var reader=new BinaryReader(new MemoryStream(Resources.Load<TextAsset>("DetailRig").bytes))){
            for(int i=0;i<face.Length;i++){
                var id=reader.ReadString();var bone=pet.Bone(id);
                face[i]=new Joint{bone=bone,rest=bone.localPosition,restScale=bone.localScale,basis=bone.localRotation,
                    articulator=id.Contains("lip")||id.Contains("jaw")||id.Contains("Jaw")||id.Contains("Tooth")||id.Contains("Tongue"),
                    iris=id.Contains("Iris")||id.Contains("Pupil"),eye=id.Contains("eye")||id.Contains("Iris")||id.Contains("Pupil"),mouth=id.Contains("lip")||id.Contains("jaw")||id.Contains("Tooth")};
            }
            for(int i=0;i<84;i++)foreach(var j in face){
                j.p[i]=Read(reader);j.q[i]=Read(reader);
            }
        }
        foreach(var kind in new[]{"Elbow","Wrist","Knee"})foreach(var side in new[]{"L","R"})foreach(var sign in new[]{"plus","minus"}){
            var bone=pet.Bone("corrective_"+kind+"_"+side+(kind=="Wrist"?"_tz_":"_ty_")+sign);
            if(bone)hinges.Add(new Joint{bone=bone,rest=bone.localPosition,basis=bone.parent.localRotation});
        }
        Debug.Log("DetailRig face="+face.Length+" hinges="+hinges.Count);
    }
    static Vector3 Read(BinaryReader r)=>new Vector3(r.ReadSingle(),r.ReadSingle(),r.ReadSingle());
    public void Apply(int preset,float dt,float blink,float speech,float smile,float wide,float worry,LeisureLibrary action,SpeechFaceLayer dialogue,StudioFaces studio){
        float nativeWeight=dialogue.NativeWeight(action);
        float pair=studio.PairMix;
        float f=1-Mathf.Exp(-20*dt);
        int id=preset>=0?preset:wide>.12f?71:worry>.15f?83:29;
        float weight=preset>=0?1:Mathf.Clamp01(Mathf.Max(smile,wide,worry))*.62f;
        foreach(var j in face){
            Vector3 shift=j.p[id]*weight,turn=j.q[id]*weight;
            if(studio.Rest.Weight>0&&preset<0){
                shift=studio.Rest.Detail(shift,j.p);
                turn=studio.Rest.Detail(turn,j.q);
            }
            if(pair>0){
                shift=Vector3.Lerp(shift,Vector3.Lerp(j.p[action.first],j.p[action.last],action.Reaction)*.84f,pair);
                turn=Vector3.Lerp(turn,Vector3.Lerp(j.q[action.first],j.q[action.last],action.Reaction)*.84f,pair);
            }
            if(dialogue.Active){
                shift=dialogue.Detail(shift,j.p,j.articulator);
                turn=dialogue.Detail(turn,j.q,j.articulator);
            }
            j.shift=Vector3.Lerp(j.shift,shift,f);
            j.turn=Vector3.Lerp(j.turn,turn,f);
            float gain=(j.eye?1-blink:j.mouth?1-speech:1)*(1-nativeWeight);
            if(j.iris&&dialogue.Active)gain*=Mathf.Lerp(1,.58f,dialogue.Strength);
            j.bone.localPosition=j.rest+j.shift*gain;
            j.bone.localRotation=j.basis*Quaternion.Euler(j.turn*gain);
        }
        foreach(var j in hinges){
            // Keep the cloth volume around a flexing joint by partly following the upstream segment.
            var relative=Quaternion.Inverse(j.basis)*j.bone.parent.localRotation;
            float bend=Mathf.SmoothStep(0,1,Mathf.InverseLerp(10,100,Quaternion.Angle(relative,Quaternion.identity)));
            var target=Quaternion.Slerp(Quaternion.identity,Quaternion.Inverse(relative),.13f*bend)*j.rest;
            j.bone.localPosition=j.rest+Vector3.ClampMagnitude(target-j.rest,.004f);
        }
    }
}


