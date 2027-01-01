using UnityEngine;
using System.IO;
using System.Collections.Generic;

sealed class WebFollow {
    readonly Dictionary<string,Quaternion[]>[] clips=new Dictionary<string,Quaternion[]>[4];
    readonly List<Transform> ribbons=new List<Transform>();
    float phase,amount,mix,t,dt;
    readonly Dictionary<string,Quaternion> filtered=new Dictionary<string,Quaternion>();
    readonly Dictionary<Transform,Quaternion> offsets=new Dictionary<Transform,Quaternion>();
    public void Strip(){
        foreach(var pair in offsets)pair.Key.localRotation*=Quaternion.Inverse(pair.Value);
        offsets.Clear();
    }
    public void Reset(){
        filtered.Clear();offsets.Clear();phase=amount=mix=t=0;
    }
    public float Inertia(string name){
        if(take==3&&clips[3].ContainsKey(name))return .42f;
        return clips[0].ContainsKey(name)?1-amount*Mathf.Lerp(.12f,.48f,mix):1;
    }
    int take;
    public WebFollow(IEnumerable<Transform> nodes){
        for(int block=0;block<2;block++)
        using(var r=new BinaryReader(new MemoryStream(Resources.Load<TextAsset>(block==0?"WebFollow":"MotionData/DashFollow").bytes))){
            for(int i=block==0?0:3;i<(block==0?3:4);i++){
                clips[i]=new Dictionary<string,Quaternion[]>();
                int n=r.ReadInt32(),count=r.ReadInt32();
                while(count-->0){
                    string key=r.ReadString();var q=new Quaternion[n];
                    for(int j=0;j<n;j++)q[j]=new Quaternion(r.ReadSingle(),r.ReadSingle(),r.ReadSingle(),r.ReadSingle());
                    clips[i][key]=q;
                }
            }
        }
        int hits=0;
        foreach(var node in nodes)if(clips[0].ContainsKey(node.name)){
            hits++;
            if(node.name.StartsWith("clothes_piaodai_"))ribbons.Add(node);
        }
        Debug.Log("WebFollow matched "+hits+" ribbons "+ribbons.Count);
    }
    public void Begin(PetIdle idle,float dt,float relaxPhase=-1,float dashPhase=-1){
        this.dt=dt;
        phase=Mathf.Repeat(phase+dt*60/130,1);
        amount=Mathf.MoveTowards(amount,idle!=null&&(idle.Current<0||idle.Current>=10)?1:0,dt*2);
        take=relaxPhase<0&&idle!=null&&idle.Current==11?2:1;
        mix=relaxPhase>=0?1:idle!=null&&idle.Current>=10?idle.TurnWeight:0;
        t=relaxPhase>=0?relaxPhase:idle==null?0:idle.WebTime;
        if(dashPhase>=0){take=3;t=dashPhase;mix=1;}
        foreach(var node in ribbons){
            var q=Sample(node.name);
            offsets[node]=q;
            node.localRotation*=q;
        }
    }
    static Quaternion At(Quaternion[] q,float time){
        float f=Mathf.Clamp01(time)*(q.Length-1);int i=Mathf.Min((int)f,q.Length-2);
        return Quaternion.SlerpUnclamped(q[i],q[i+1],f-i);
    }
    public Quaternion DashAt(string key,float phase)=>clips[3].TryGetValue(key,out var q)?At(q,phase):Quaternion.identity;
    public Quaternion Sample(string key){
        
        if(take==3){
            return clips[3].TryGetValue(key,out var dash)?At(dash,t):Quaternion.identity;
        }
        if(!clips[0].TryGetValue(key,out var q))return Quaternion.identity;
        if(amount<=0){filtered.Remove(key);return Quaternion.identity;}
        
        var target=Quaternion.Slerp(At(q,phase),At(clips[take][key],t),mix);
        if(filtered.TryGetValue(key,out var previous)){
            float rate=key.StartsWith("ear_")?49f:key.StartsWith("tail_")?26f:35f;
            target=Quaternion.Slerp(previous,target,1-Mathf.Exp(-rate*dt));
        }
        filtered[key]=target;
        return Quaternion.Slerp(Quaternion.identity,target,Mathf.SmoothStep(0,1,amount));
    }
}

