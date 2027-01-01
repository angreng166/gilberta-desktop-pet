using System;
using System.IO;
using UnityEngine;

// The SP1 clip includes facial bone translation and scale as well as rotation.
sealed class RelaxAlphaFace {
    struct Sample {
        public Vector3 shift,scale;
        public Quaternion delta;
    }
    static Sample Mix(Sample a,Sample b,float t)=>new Sample{
        shift=Vector3.Lerp(a.shift,b.shift,t),scale=Vector3.Lerp(a.scale,b.scale,t),
        delta=Quaternion.Slerp(a.delta,b.delta,t)
    };
    sealed class Channel {
        public Transform node;
        public Vector3 scale;
        public bool mouth;
        public Sample[] keys;
    }
    readonly Channel[] channels;
    bool scaled;
    static Vector3 Vector(BinaryReader r)=>new Vector3(r.ReadSingle(),r.ReadSingle(),r.ReadSingle());
    public RelaxAlphaFace(Gilberta pet,int frames,string resource="relaxAlphaFace"){
        using(var r=new BinaryReader(new MemoryStream(MotionSource.Read(resource)))){
            if(r.ReadInt32()!=frames)throw new InvalidDataException("Relax.SP1 face length");
            channels=new Channel[r.ReadInt32()];
            for(int i=0;i<channels.Length;i++){
                string id=r.ReadString();var node=pet.Bone(id);
                var channel=channels[i]=new Channel{node=node,scale=node.localScale,keys=new Sample[frames],
                    mouth=id.Contains("lip")||id.Contains("jaw")||id.Contains("Jaw")||id.Contains("Tooth")||id.Contains("Tongue")};
                // Keep the full facial curves for both floating clips. Speech is blended in Apply.
                bool library=resource.StartsWith("Leisure/")&&resource!="Leisure/face507"&&resource!="Leisure/face511";
                bool equip=resource=="Leisure/face506"||resource=="Leisure/face201"||resource=="Leisure/face202"||resource=="Leisure/face206"||resource=="Leisure/face622";
                bool lower=channel.mouth||id.Contains("Cheek")||id.Contains("Nose");
                bool interact=resource=="Leisure/face186"||resource=="Leisure/face190"||resource=="Leisure/face616"||resource=="Leisure/face617"||resource=="Leisure/face609";
                float gain=lower?(equip?.18f:resource=="Leisure/face221"?.38f:interact?.67f:1):1;
                for(int j=0;j<frames;j++){
                    channel.keys[j]=new Sample{shift=Vector(r),
                        delta=new Quaternion(r.ReadSingle(),r.ReadSingle(),r.ReadSingle(),r.ReadSingle()).normalized,
                        scale=Vector(r)};
                    if(!library)continue;
                    ref Sample s=ref channel.keys[j];
                    // Studio hides a decorative line by moving it metres outside the head.
                    if(id=="Detailline_jnt")s.shift=Vector3.zero;
                    s.shift*=gain;
                    s.delta=Quaternion.Slerp(Quaternion.identity,s.delta,gain);
                    if(equip&&!id.Contains("Iris"))s.scale=Vector3.one;
                    if(id.Contains("brow"))s.scale=Vector3.Max(Vector3.one*.15f,s.scale);
                }
            }
        }
    }
    // Interpolate the two endpoint expressions only. Sampling a body
    // return cursor as a backwards face clip replays blinks and vowel keys.
    public void Apply(float frame,float weight,float speech,SpeechStages.StrokeSample join=default){
        if(frame<0||weight<=0){
            if(scaled)foreach(var c in channels)c.node.localScale=c.scale;
            scaled=false;return;
        }
        scaled=true;
        int i=Mathf.FloorToInt(frame);
        float t=frame-i;
        bool bridge=join.Bridge;
        if(bridge)t=Mathf.SmoothStep(0,1,join.join);
        foreach(var c in channels){
            int last=c.keys.Length-1;
            Sample a=c.keys[Mathf.Min(bridge?join.from:i,last)];
            Sample b=c.keys[Mathf.Min(bridge?join.to:i+1,last)];
            if(join.releaseSkip>0){
                int j=Mathf.Min(i+join.releaseSkip,last);
                a=Mix(a,c.keys[j],join.releaseMix);
                b=Mix(b,c.keys[Mathf.Min(j+1,last)],join.releaseMix);
            }
            float w=c.mouth?weight*(1-Mathf.Clamp01(speech*1.4f)):weight;
            c.node.localPosition+=Vector3.Lerp(a.shift,b.shift,t)*w;
            c.node.localRotation*=Quaternion.Slerp(Quaternion.identity,Quaternion.Slerp(a.delta,b.delta,t),w);
            c.node.localScale=Vector3.Scale(c.scale,Vector3.Lerp(Vector3.one,Vector3.Lerp(a.scale,b.scale,t),w));
        }
    }
}
