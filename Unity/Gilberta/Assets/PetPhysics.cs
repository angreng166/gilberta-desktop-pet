using UnityEngine;
using System.Collections.Generic;

// First sample the unmodified animation. Inertia never feeds a simulated bend
// back into the driving signal of the next joint.
public sealed partial class PetPhysics {
    readonly WebFollow web; sealed class Link {
        public Transform joint,end;
        public Vector3 shaftBend,shaftSpeed,fabric,fabricSpeed;
        public Vector3 history,fast,slow,bend,speed,load,axis,point,hang,hangSpeed;
        public Quaternion applied=Quaternion.identity,frame;
        // kind 0 hair, 1 sleeve, 2 garment, 3 tail, 4 ear
        public int depth,kind;
        public bool pony,tip;
        public int edge;
        public Vector3 fingerBias,fingerVelocity,freeSpan,spanSpeed,rawDirection;
        public Vector3 predicted,repel,reaction,reactionSpeed;
        public Quaternion chain;
        public float radius;
        public float gravity,limit,follow;
        public Link prev,next,left,right,first,last;
        public DrapeStrip strip;
    }
    readonly List<Link> links=new List<Link>();
    readonly List<Link> loose=new List<Link>(),tail=new List<Link>(),cuff=new List<Link>();
    DrapeStrip openingLeft,openingRight;
    readonly List<DrapeStrip> rear=new List<DrapeStrip>();
    readonly List<DrapeStrip> strips=new List<DrapeStrip>();
    readonly Transform model,chest,hip,neck,head;
    readonly Transform[] shoulders,elbows,hands,legs,knees,ankles;
    readonly Limb[] limbs=new Limb[4];
    readonly Limb[] upper=new Limb[6];
    public bool contact;
    public PetPhysics(Gilberta pet,IEnumerable<Transform> nodes){ web=new WebFollow(nodes);character=pet;
        model=pet.Model;chest=pet.Bone("上半身2");hip=pet.Bone("上半身");neck=pet.Bone("首");head=pet.Bone("頭");
        shoulders=Pair(pet,"腕");elbows=Pair(pet,"ひじ");hands=Pair(pet,"手首");
        legs=Pair(pet,"足D");knees=Pair(pet,"ひざD");ankles=Pair(pet,"足首D");
        int[] counts=new int[5];
        foreach(var t in nodes){

            string n=t.name;
            int k=n.StartsWith("hair_base_")?0:n.StartsWith("xiuzi_base_")?1:
                n.StartsWith("スカート")||n.Contains("QB_")||n.StartsWith("QJ_")?2:n.StartsWith("tail_base_")?3:n.StartsWith("ear_base_")?4:-1;
            if(k<0)continue;
            if(t.childCount==0){
                // The last 45 mm of the ear have weights but no end marker.
                if(k==4){links.Add(new Link{joint=t,kind=k,tip=true});counts[k]++;}
                continue;
            }
            var child=t.GetChild(0);
            if(child.localPosition.sqrMagnitude<.00001f)continue;
            links.Add(new Link{joint=t,end=child,kind=k,pony=k==0&&n.Contains("_a__"),edge=k!=0?0:n.Contains("_R_b_")?1:n.Contains("_R_c_")?2:n.Contains("_R_a__")?3:n.Contains("_L_a__")?4:n.Contains("_L_b_")?5:n.Contains("_L_c_")?6:0});
            counts[k]++;
        }
        links.Sort((a,b)=>Depth(a.joint).CompareTo(Depth(b.joint)));
        var chain=new Dictionary<Transform,Link>();
        var columns=new Dictionary<string,DrapeStrip>();
        foreach(var l in links){
            if(chain.TryGetValue(l.joint.parent,out var parent)&&parent.kind==l.kind){
                l.depth=parent.depth+1;l.prev=parent;parent.next=l;
            }
            chain[l.joint]=l;
            float tip=Mathf.Clamp01(l.depth/9f);
            if(l.pony){
                l.gravity=Mathf.Lerp(1.46f,.71f,tip);
                l.limit=Mathf.Lerp(1.86f,2.9f,tip);l.follow=Mathf.Lerp(30,12,tip);
                l.radius=Mathf.Lerp(.047f,.031f,tip);
            }else if(l.kind==0){
                l.gravity=.44f;l.limit=1.75f;l.follow=25;l.radius=.011f;
            }else if(l.kind==1){
                l.gravity=2.15f;l.limit=5;l.follow=24;cuff.Add(l);
            }else if(l.kind==2){
                string n=l.joint.name;
                int cut=n.LastIndexOf('_');
                string group=n.Substring(0,n.IndexOf('_'));
                int column=int.Parse(n.Substring(cut+1));
                string key=group+"_"+column;
                if(!columns.TryGetValue(key,out l.strip)){
                    l.strip=new DrapeStrip(group,column);
                    columns.Add(key,l.strip);strips.Add(l.strip);
                }
                l.strip.rows.Add(l);
                float dist=Mathf.Clamp01(l.depth/(l.strip.back?12f:8f));
                float mass=l.strip.back?.83f:1f;
                l.gravity=(.59f-.12f*dist)*mass;l.limit=mass*Mathf.Lerp(.72f,1.66f,dist);
                l.follow=Mathf.Lerp(32,14,dist);
            }else{
                if(l.kind==3){
                    tail.Add(l);
                    float t=l.depth/15f;
                    // Firm attachment, weighted brush, light curled tip.
                    l.gravity=(.65f+6.3f*Fade(0,5,l.depth))*(1-Fade(5,12,l.depth));
                    l.limit=Mathf.Lerp(1.05f,2.2f,t);
                    l.follow=Mathf.Lerp(21,10,t);
                    l.radius=Mathf.Lerp(.047f,.028f,t);
                }else{
                    l.gravity=l.tip?3.8f:1.65f;
                    l.limit=l.tip?8f:4.8f;
                    l.follow=l.tip?22f:31f;
                    l.radius=l.tip?.013f:.022f;
                }
            }
        }
        foreach(var l in links){
            if(l.kind==0||l.kind>=3)loose.Add(l);
            l.first=l.last=l;
            while(l.first.prev!=null)l.first=l.first.prev;
            while(l.last.next!=null)l.last=l.last.next;
        }
        foreach(var c in strips){
            if(c.back){
                rear.Add(c);
                if(c.column==6)openingLeft=c;
                if(c.column==7)openingRight=c;
            }
            if(c.group=="QJ")columns.TryGetValue("R QB_"+c.column,out c.under);
            if(!columns.TryGetValue(c.group+"_"+(c.column+1),out var adjacent))continue;
            c.right=adjacent;adjacent.left=c;
            for(int i=0;i<Mathf.Min(c.rows.Count,adjacent.rows.Count);i++){
                c.rows[i].right=adjacent.rows[i];adjacent.rows[i].left=c.rows[i];
            }
        }
        Debug.Log($"SPRINGS hair={counts[0]} sleeves={counts[1]} skirt={counts[2]} tail={counts[3]} ears={counts[4]} strips={strips.Count}");
    }
    static int Depth(Transform t){int d=0;while(t){d++;t=t.parent;}return d;}
    static Transform[] Pair(Gilberta g,string n)=>new[]{g.Bone(n+".L"),g.Bone(n+".R")};
    struct Limb {
        public Vector3 a,d;
        public float inv,r,dr;
        public Limb(Transform p,Transform q,float start,float end){
            a=p.position;d=q.position-a;inv=1/Mathf.Max(.00001f,d.sqrMagnitude);
            r=start;dr=end-start;
        }
        public Vector3 Delta(Vector3 p,out float radius){
            float u=Mathf.Clamp01(Vector3.Dot(p-a,d)*inv);
            radius=r+u*dr;return p-a-d*u;
        }
        public bool Push(ref Vector3 p,float margin){
            var v=Delta(p,out float radius);radius+=margin;
            if(v.sqrMagnitude>=radius*radius||v.sqrMagnitude<1e-10f)return false;
            p+=v.normalized*(radius-v.magnitude);return true;
        }
    }
    void CacheBody(){
        upper[0]=new Limb(hip,chest,.139f,.139f);
        upper[1]=new Limb(chest,neck,.122f,.122f);
        for(int i=0;i<2;i++){
            upper[2+i]=new Limb(elbows[i],hands[i],.038f,.038f);
            upper[4+i]=new Limb(shoulders[i],elbows[i],.062f,.068f);
            limbs[2*i]=new Limb(legs[i],knees[i],.083f,.066f);
            limbs[2*i+1]=new Limb(knees[i],ankles[i],.066f,.043f);
        }
    }
    // Exact first-order low pass for a linearly moving target over this frame.
    static Vector3 Trail(Vector3 old,Vector3 from,Vector3 to,float x){
        float a=Mathf.Exp(-x);
        return to+(old-from)*a-(to-from)*((1-a)/x);
    }
    static void Damp(ref Vector3 value,ref Vector3 speed,Vector3 target,float w,float dt){
        float decay=Mathf.Exp(-w*dt);
        Vector3 error=value-target;
        Vector3 move=(speed+w*error)*dt;
        value=target+(error+move)*decay;
        speed=(speed-w*move)*decay;
    }
    float previousLift,flow,previousYaw,spin,spinTrail;
    Quaternion previousChest,previousHead;
    // Relative rotation avoids Euler wrapping and ignores the desktop view angle.
    static float YawStep(Quaternion now,ref Quaternion prior,bool reset){
        var old=prior;
        prior=now;
        if(reset)return 0;
        var delta=now*Quaternion.Inverse(old);
        return 2*Mathf.Rad2Deg*Mathf.Atan2(delta.y*(delta.w<0?-1:1),Mathf.Abs(delta.w));
    }
    bool fresh=true;
    float roomAtTail;
    Vector3 rearAvoid,rearVelocity;
    readonly Gilberta character;
    // Evaluate the live wrist and sleeve after the animated lift. Put
    // pressure into the first free links, release it towards the tip.
    void YieldToCuffs(float dt,Vector3 up){
        if(tail.Count<9)return;
        var push=Vector3.zero;
        if(roomAtTail>1){
            float load=0;
            for(int j=1;j<9;j++){
                var p=tail[j].predicted;
                for(int side=0;side<2;side++){
                    var delta=upper[2+side].Delta(p,out float radius);
                    float n=delta.magnitude;
                    float depth=TailEnvelope(j)+radius+(character.WearsKnit?.042f:.024f)-n;
                    if(depth<=0||n<.0001f)continue;
                    var normal=delta/n;
                    var outward=(normal+.93f*up).normalized;
                    // Leave the pin and the upper seam intact.
                    float strength=depth*Fade(.000f,.035f,depth);
                    push+=strength*outward;
                    load+=strength;
                }
            }
            if(load>0){
                var edge=tail[4].predicted-tail[0].predicted;
                push=Vector3.Cross(edge,push)*(112f/Mathf.Max(.001f,edge.sqrMagnitude))*
                    Mathf.Min(1,.087f/load)*Fade(1,14,roomAtTail);
            }
        }
        if(push.sqrMagnitude+rearAvoid.sqrMagnitude+rearVelocity.sqrMagnitude<.000001f)return;
        Damp(ref rearAvoid,ref rearVelocity,Vector3.ClampMagnitude(push,character.WearsKnit?31:24),26,dt);
        for(int j=1;j<tail.Count;j++){
            float fraction=j==1?.33f:j==2?.34f:j==3?.23f:j==4?.10f:j>=6&&j<11?-.19f:0;
            if(fraction!=0)RotateWorld(tail[j],rearAvoid*fraction);
            Predict(tail[j]);
        }
    }
    public void Reset(){
        roomAtTail=0;rearAvoid=rearVelocity=Vector3.zero;
        web.Reset();looseHands=false;fresh=true;previousLift=flow=previousYaw=spin=spinTrail=0;
        exitBend=exitSpeed=tailLift=tailRate=Vector3.zero;
        foreach(var l in links){
            l.freeSpan=l.spanSpeed=l.fingerBias=l.fingerVelocity=l.fabric=l.fabricSpeed=l.shaftBend=l.shaftSpeed=l.reaction=l.reactionSpeed=l.hang=l.hangSpeed=l.speed=l.bend=Vector3.zero;
            l.applied=Quaternion.identity;
        }
        foreach(var c in strips)c.Reset();
    }
    public void StripMotion(){
        web.Strip();
        foreach(var l in links){
            l.joint.localRotation*=Quaternion.Inverse(l.applied);
            l.applied=Quaternion.identity;
        }
    }
    public void Step(float delta,PetIdle idle=null,float relaxPhase=-1,Transform staff=null,float dashPhase=-1){
        float lift=idle?.Flight??0;
        float sway=idle?.Turn??0;
        if(delta<=0)return;
        contact=false;
        float dt=Mathf.Clamp(delta,.001f,.06f);
        // Filter vertical air speed before applying drag to the free ends.
        float velocity=fresh?0:Mathf.Clamp((previousLift-lift)/delta,-.32f,.32f);
        previousLift=lift;
        flow=Mathf.Lerp(flow,velocity,1-Mathf.Exp(-10*dt));
        if(lift==0 && Mathf.Abs(flow)<.001f)flow=0;
        // Shoulder rotation leads the free ends. Use two filtered yaw rates to carry momentum through reversals.
        bool reset=fresh||delta>.15f;
        var inv=Quaternion.Inverse(model.rotation);
        float torso=YawStep(inv*chest.rotation,ref previousChest,reset);
        float gaze=YawStep(inv*head.rotation,ref previousHead,reset);
        // Authored turns already contain their blend weight. Fill only the
        // remaining fraction with measured motion, including idle interactions.
        float measured=(.84f*torso+.36f*gaze)*(1-(idle?.TurnWeight??0));
        float omega=reset?0:Mathf.Clamp((sway-previousYaw+measured)/(delta*175f),-1.25f,1.25f);
        previousYaw=sway;
        spin=Mathf.Lerp(spin,omega,1-Mathf.Exp(-16*dt));
        spinTrail=Mathf.Lerp(spinTrail,spin,1-Mathf.Exp(-7*dt));
        if(omega==0&&Mathf.Abs(spin)+Mathf.Abs(spinTrail)<.001f)spin=spinTrail=0;
        float swing=Mathf.Clamp01(Mathf.Abs(spin)*.67f+Mathf.Abs(spinTrail)*.58f);
        web.Begin(idle,dt,relaxPhase,dashPhase);
        float flight=Fade(.13f,.24f,dashPhase)*(1-Fade(.73f,.96f,dashPhase));
        float launch=Fade(.12f,.21f,dashPhase)*(1-Fade(.21f,.33f,dashPhase));
        Vector3 wind=model.forward*flight+Vector3.up*launch;
        CacheBody();
        Vector3 right=(shoulders[0].position-shoulders[1].position).normalized;
        Vector3 forward=Vector3.Cross(neck.position-hip.position,right).normalized;
        Vector3 skull=head.position+(head.position-neck.position).normalized*.067f;
        foreach(var l in links){
            var target=l.point=l.tip?l.joint.TransformPoint(0,.045f,0):l.end.position;
            l.frame=l.joint.rotation;l.axis=target-l.joint.position;
            if(fresh||delta>.15f||(target-l.history).sqrMagnitude>.12f){
                l.history=l.fast=l.slow=target;l.speed=Vector3.zero;
            }
            float tip=Mathf.Clamp01(l.depth/9f);
            float rate=l.pony?Mathf.Lerp(20,11,tip):l.kind==2?Mathf.Lerp(15,9,tip):l.kind==3?Mathf.Lerp(18,10,l.depth/15f):20f;
            l.fast=Trail(l.fast,l.history,target,rate*dt);
            l.slow=Trail(l.slow,l.history,target,.36f*rate*dt);
            l.history=target;
            Vector3 inertial=l.fast-target;
            // Two time scales distinguish turning/braking from constant speed.
            if(l.pony)inertial=1.42f*inertial-.28f*(l.slow-target);
            else if(l.kind==2)inertial=1.28f*inertial-.21f*(l.slow-target);
            else if(l.kind>=3)inertial=1.32f*inertial-.30f*(l.slow-target);
            float sensitivity=l.pony?.053f:l.kind==2?.076f:l.kind==4?.036f:.064f;
            var lag=Vector3.ClampMagnitude(inertial/sensitivity,1f);
            var pushed=target;
            if(l.kind==1){
                for(int j=0;j<4;j++)contact|=upper[j].Push(ref pushed,.018f);
            }else if(l.pony){
                foreach(var part in upper)part.Push(ref pushed,.032f);
                var v=pushed-skull;
                if(v.sqrMagnitude<.0144f)pushed=skull+v.normalized*.12f;
            }else if(l.kind==3)foreach(var part in limbs)part.Push(ref pushed,.011f);
            var deflect=Vector3.ClampMagnitude((pushed-target)/.021f,1.3f);
            float gain=l.kind==1?1f:l.pony?1.04f:l.kind==2?.95f:l.kind==4?1.05f:l.kind==3?.88f:.76f;
            // Only reduce duplicate inertia. Keep gravity and body contact at full strength.
            float inertia=l.kind==2?1:web.Inertia(l.joint.name);
            l.load=(lag*(gain*inertia)+deflect)*l.limit;
            if(flight>0||launch>0){
                float drag=l.pony?1.72f:l.kind==2?1.65f:l.kind==3?1.06f:l.kind==1?.82f:l.kind==4?.45f:.16f;
                l.load+=wind*(l.limit*drag*Mathf.Lerp(.52f,1,tip));
            }
            if(l.kind!=3)l.load+=Vector3.down*l.gravity;
            if(swing>0&&(l.pony||l.kind==2||l.kind==1)){
                var arm=Vector3.ProjectOnPlane(target-(l.pony?skull:hip.position),Vector3.up);
                var radial=Vector3.ClampMagnitude(arm*5,1);
                float rateYaw=Mathf.Lerp(spin,spinTrail,tip*.86f);
                var trail=-Vector3.Cross(Vector3.up,radial)*rateYaw;
                float weight=(l.pony?1.43f:l.kind==2?1.68f:.68f)*Mathf.Lerp(.65f,1,tip);
                l.load+=inertia*weight*l.limit*(trail+radial*(.60f*rateYaw*rateYaw));
            }
            if((lift>0||flow!=0)&&(l.pony||l.kind==2||l.kind==1)){
                float depth=Mathf.Lerp(.25f,1,tip);
                float air=Mathf.Clamp01(lift/.18f);
                var radial=Vector3.ProjectOnPlane(target-hip.position,Vector3.up);
                var outward=Vector3.ClampMagnitude(radial*4,1);
                float drag=flow*(l.pony?2.1f:1.6f);
                l.load+=depth*(Vector3.up*(.26f*air*l.gravity+drag*l.limit)
                    +outward*(.14f*air+.54f*Mathf.Max(0,flow))*l.limit);
            }
        }
        foreach(var l in links){
            var load=l.load;
            if(l.kind==2){
                // Curvature and shear coupling stop neighbouring rows from fluttering independently.
                load+=( (l.left?.load??l.load)+(l.right?.load??l.load)-2*l.load)*.21f;
                load+=( (l.prev?.load??l.load)+(l.next?.load??l.load)-2*l.load)*.13f;
            }
            Vector3 desired=Quaternion.Inverse(l.frame)*Vector3.Cross(l.axis.normalized,load);
            Damp(ref l.bend,ref l.speed,Vector3.ClampMagnitude(desired,l.limit*(1+swing*(l.pony?.68f:l.kind==2?.58f:0))),l.follow,dt);
            // When leaning, resist lifting the entire long garment rigidly with
            // the chest. Redistribute its weight across the upper and middle rows.
            if(l.pony || l.kind==2){
                var fall=(l.last.point-l.first.point).normalized;
                float slope=Vector3.Dot(fall,Vector3.down);
                // Use one gravity response from the first frame through motion
                // transitions. Rapid turns temporarily lift the free ends.
                float raised,torque;
                if(l.pony){
                    float rootWeight=1-Fade(1,7,l.depth);
                    torque=Mathf.Lerp(1.85f,.60f,Mathf.Clamp01(l.depth/9f))
                        +(10.5f*rootWeight+1.5f)*(1-.48f*swing);
                    raised=Mathf.InverseLerp(.965f,.48f,slope);
                }else{
                    torque=l.strip.back?3.1f*(1-Mathf.SmoothStep(0,1,Mathf.InverseLerp(4,11,l.depth)))
                        :(1-Fade(1,7,l.depth))*5.4f*(1-.42f*swing);
                    torque+=(1-Fade(1,7,l.depth))*(1-.64f*swing)*8.5f;
                    raised=Mathf.InverseLerp(1,.88f,slope);
                }
                Vector3 sag=Quaternion.Inverse(l.frame)*Vector3.Cross(fall,Vector3.down)*(raised*torque);
                if(swing>0){
                    float wave=Mathf.Lerp(spin,spinTrail,Mathf.Clamp01(l.depth/5f));
                    var tangent=Vector3.Cross(Vector3.up,Vector3.ProjectOnPlane(l.point-hip.position,Vector3.up));
                    float leverage=(1-Fade(1,8,l.depth))*(l.pony?4.8f:3.8f);
                    sag+=Quaternion.Inverse(l.frame)*Vector3.Cross(fall,-tangent)*(leverage*wave*3);
                }
                if(fresh)l.hang=sag;
                Damp(ref l.hang,ref l.hangSpeed,sag,l.pony?13f:16f,dt);
            }
            if(l.kind==3){
                // Use the remaining span for gravity torque: the direction of a
                // single short segment can reverse inside the curled tip.
                var span=l.last.point-(l.point-l.axis);
                var lever=span.normalized;
                float yaw=Mathf.Lerp(spin,spinTrail,Fade(0,9,l.depth));
                var drag=-Vector3.Cross(Vector3.up,lever)*(.85f*yaw);
                var force=Vector3.down*(1-.14f*swing-.36f*flow)+drag*.54f;
                var sag=Quaternion.Inverse(l.frame)*Vector3.Cross(lever,force)*l.gravity;
                if(reset){l.hang=sag;l.hangSpeed=Vector3.zero;}
                Damp(ref l.hang,ref l.hangSpeed,sag,Mathf.Lerp(18,10,Fade(0,10,l.depth)),dt);
            }
            var bend=l.bend+l.hang;
            // During dash the sampled cloth already carries gravity and airflow.
            if(flight>0){
                if(l.kind==2&&l.strip.back){
                    float hem=Fade(3,12,l.depth);
                    bend=Vector3.Lerp(bend,l.hang*(.46f-.19f*hem)+l.bend*(.10f+.32f*hem),flight);
                }
                if(l.kind==3)bend*=1-.88f*flight;
            }
            float angle=bend.magnitude;
            l.applied=angle>1e-6f?Quaternion.AngleAxis(angle,bend/angle):Quaternion.identity;
        }
        // Arms follow the chest, the open hem follows the hips during a twist.
        Vector3 waist=(limbs[0].a-limbs[2].a).normalized;
        var turn=Quaternion.Slerp(Quaternion.identity,Quaternion.FromToRotation(right,waist),.57f);
        Vector3 hipRight=turn*right,hipFront=turn*forward;
        foreach(var c in strips)c.Measure(limbs,hipRight,hipFront,flight);
        foreach(var c in strips)c.Resolve(dt);
        foreach(var l in links)if(l.kind!=2||(dashPhase>=0&&l.strip.back)){
            var sampled=web.Sample(l.joint.name);
            if(l.kind==2&&l.depth>3){
                float lag=.024f*flight*Fade(3,12,l.depth);
                sampled=Quaternion.Slerp(sampled,web.DashAt(l.joint.name,dashPhase-lag),flight*.72f);
            }
            l.applied=sampled*l.applied;
        }
        // A rear clasp passes under the tail. Give the middle of the brush
        // room to rise while the mount stays fixed and the tip relaxes.
        float need=idle!=null?idle.TailRoom:0;
        roomAtTail=reset?need:Mathf.Lerp(roomAtTail,need,1-Mathf.Exp(-(need>roomAtTail?18:8)*dt));
        if(roomAtTail>.001f){
            for(int j=1;j<tail.Count;j++){
                float gain=j==1?.26f:j==2?.34f:j==3?.29f:j==4?.15f:j==5?.04f:j>=6&&j<=11?-.175f:0;
                if(gain==0)continue;
                var l=tail[j];
                var localAxis=Quaternion.Inverse(l.frame)*hipRight;
                var tailLift=Quaternion.AngleAxis(-gain*roomAtTail,localAxis);
                var riseAxis=Quaternion.Inverse(l.frame)*Vector3.Cross(hipRight,hipFront).normalized;
                var brush=Quaternion.AngleAxis(-gain*roomAtTail*.34f,riseAxis);
                l.applied=brush*tailLift*l.applied;
            }
        }
        // The two studio floats already carry hair and cloth animation.
        // Fade out duplicate gravity, keeping the live contact passes below.
        float baked=character.StaffDrapeWeight;
        if(baked>0)foreach(var l in links){
            if(l.pony||l.kind>=2)l.applied=Quaternion.Slerp(l.applied,Quaternion.identity,baked*(l.pony?.975f:l.kind==2?.94f:.82f));
        }
        // Solve against this frame's deformed cloth, before publishing the pose.
        foreach(var l in links)Predict(l);
        SettleLayers(dt);
        ResolveFabric(dt,skull);
        ResolveLoose(dt,skull,swing,flight);
        FollowGloves(idle,dt);
        YieldToCuffs(dt,Vector3.Cross(hipRight,hipFront).normalized);
        if(staff)ResolveStaff(staff,dt,dashPhase);
        foreach(var l in links)l.joint.localRotation*=l.applied;
        // Resolve the fingertip against this frame's ear, after the ear spring.
        idle?.PostSpringContact();
        fresh=false;
    }
    // The shaft and flared head have different contact radii. Carry the
    // correction down each chain, with a short release as the staff departs.
    void ResolveStaff(Transform staff,float dt,float phase){
        Vector3 origin=staff.position,axis=staff.up;
        foreach(var l in links){
            Predict(l);
            if(l.kind==4&&phase<0)continue;
            if(fresh||(phase>=0&&phase<.005f))l.shaftBend=l.shaftSpeed=Vector3.zero;
            var segment=l.chain*l.axis;
            Vector3 push=Vector3.zero;
            for(int j=0;j<2;j++){
                Vector3 v=l.predicted-segment*(.48f*j)-origin;
                float along=Mathf.Clamp(Vector3.Dot(v,axis),-.9f,.97f);
                float radius=.021f+.075f*Fade(.31f,.57f,along)*(1-Fade(.76f,.99f,along));
                float thickness=l.kind==2?.022f:l.kind==1?.032f:l.kind==3?.047f:l.radius;
                var delta=Separate(v-axis*along,radius+thickness);
                if(delta.sqrMagnitude>push.sqrMagnitude)push=delta;
            }
            float cap=l.kind==4?3f:l.kind==2?3.1f:l.pony?6.2f:4f;
            var torque=Vector3.Cross(segment,push)*(37f/Mathf.Max(.00009f,segment.sqrMagnitude));
            Damp(ref l.shaftBend,ref l.shaftSpeed,Vector3.ClampMagnitude(torque,cap),push.sqrMagnitude>0?47:19,dt);
            RotateWorld(l,l.shaftBend);Predict(l);
        }
    }
    // Forward kinematics in memory. Preserve segment lengths and the animated twist.
    static void Predict(Link l){
        var parent=l.prev;
        var q=parent==null?Quaternion.identity:parent.chain;
        var pivot=parent==null?l.point-l.axis:parent.predicted;
        // Repeated contact passes on long chains amplify quaternion length error.
        l.chain=(q*l.frame*l.applied*Quaternion.Inverse(l.frame)).normalized;
        l.predicted=pivot+l.chain*l.axis;
    }
    static void RotateWorld(Link l,Vector3 angle){
        float n=angle.magnitude;
        if(n<.0001f)return;
        Quaternion frame=(l.prev==null?Quaternion.identity:l.prev.chain)*l.frame;
        l.applied=(Quaternion.Inverse(frame)*Quaternion.AngleAxis(n,angle/n)*frame*l.applied).normalized;
    }
    static float Fade(float lo,float hi,float d){
        float t=Mathf.Clamp01((d-lo)/(hi-lo));
        return t*t*(3-2*t);
    }
    // The upper four tail segments leave the garment at the waist. Allow a
    // broad dent there first, then direct the remaining force into a root swing.
    Vector3 tailLift,tailRate,exitBend,exitSpeed;
    static Vector3 ClosestOnLine(Vector3 p,Vector3 a,Vector3 edge){
        return a+edge*Mathf.Clamp01(Vector3.Dot(p-a,edge)/Mathf.Max(1e-9f,edge.sqrMagnitude));
    }
    static Vector3 BackNormal(Link l){
        var across=(l.right??l).predicted-(l.left??l).predicted;
        var along=(l.next??l).predicted-(l.prev??l).predicted;
        return Vector3.Cross(along,across).normalized;
    }
    // The fur is widest in the middle, well beyond the waist opening.
    static float TailEnvelope(int k){
        return (.055f+.036f*Fade(2,6,k))*(1-.60f*Fade(7,12,k));
    }
    void SettleLayers(float dt){
        // A knee can enter the simulated surface after gravity and shear.
        // Correct only residual pressure, cancelling the rotation below the
        // contact so an upper fold cannot whip the entire free hem.
        foreach(var c in strips)if(!c.back){
            Vector3 undo=Vector3.zero;
            foreach(var l in c.rows){
                Predict(l);
                var edge=l.chain*l.axis;
                Vector3 move=Vector3.zero;
                foreach(var leg in limbs){
                    Vector3 sep=leg.Delta(l.predicted,out float r);
                    float dist=sep.magnitude;
                    if(dist>=r+.014f || dist<1e-6f)continue;
                    var n=sep/dist;
                    float demand=(r+.014f-dist)*Fade(r+.014f,r+.004f,dist);
                    var tangent=Vector3.Cross(edge,n);
                    var angleKnee=tangent*(57.29578f*demand/Mathf.Max(.0018f,tangent.sqrMagnitude));
                    if(angleKnee.sqrMagnitude>move.sqrMagnitude)move=angleKnee;
                }
                Damp(ref l.reaction,ref l.reactionSpeed,Vector3.ClampMagnitude(move,12f),34,dt);
                var correction=l.reaction+undo;
                RotateWorld(l,correction);
                undo=-l.reaction;
                Predict(l);
            }
        }
        // Clearance between the asymmetric front layers. Only the outside
        // flap moves, and only where it overlaps the inside flap.
        foreach(var c in strips)if(c.under!=null){
            var inner=c.under.rows;
            Vector3 torqueFront=Vector3.zero;
            foreach(var l in c.rows){
                Vector3 n=-BackNormal(l);
                for(int j=1;j<inner.Count;j++){
                    var a=inner[j-1].predicted;
                    var v=l.predicted-ClosestOnLine(l.predicted,a,inner[j].predicted-a);
                    if(v.sqrMagnitude>=.0064f)continue;
                    float d=Vector3.Dot(v,n);
                    float need=(.034f-d)*(1-Fade(.033f,.070f,v.magnitude));
                    if(need<=0)continue;
                    var arm=l.predicted-(l.first.point-l.first.axis);
                    var angle=Vector3.Cross(arm,n)*(57.3f*need/Mathf.Max(.03f,arm.sqrMagnitude));
                    if(angle.sqrMagnitude>torqueFront.sqrMagnitude)torqueFront=angle;
                }
            }
            Damp(ref c.pressure,ref c.velocity,Vector3.ClampMagnitude(torqueFront,3.5f),18,dt);
        }
        foreach(var c in strips)if(c.under!=null){
            foreach(var l in c.rows){
                RotateWorld(l,c.pressure*(l.depth==0?1:l.depth>2&&l.depth<7?-.25f:0));
                Predict(l);
            }
        }
        if(tail.Count<7)return;
        var pivot=tail[0].point-tail[0].axis;
        var baseFrame=tail[0].frame;
        // Track the slit on the two central rear panels. Keep the attachment
        // fixed and unwind the correction gradually outside the opening.
        if(openingLeft!=null&&openingRight!=null){
            var a=openingLeft.rows;
            var b=openingRight.rows;
            var outlet=.4f*(a[0].predicted+b[0].predicted)+.1f*(a[1].predicted+b[1].predicted);
            var tangent=(tail[1].predicted-pivot).normalized;
            var aim=(outlet-pivot).normalized;
            var axis=Vector3.Cross(tangent,aim);
            float error=Mathf.Atan2(axis.magnitude,Vector3.Dot(tangent,aim))*Mathf.Rad2Deg;
            var correction=Quaternion.Inverse(baseFrame)*axis.normalized*Mathf.Min(32f,error*.84f);
            if(fresh){exitBend=correction;exitSpeed=Vector3.zero;}
            Damp(ref exitBend,ref exitSpeed,correction,43,dt);
            foreach(var node in tail){
                float factor=node.depth==0?.88f:node.depth==1?.24f:
                    node.depth>=2&&node.depth<=5?-.25f:0;
                RotateWorld(node,baseFrame*exitBend*factor);
                Predict(node);
            }
        }
        // Soft footprint shared across strips. The normal is signed, so a
        // tail crossing the fabric in one fast step is still pushed outward.
        foreach(var c in rear){
            float demand=0;
            foreach(var l in c.rows){
                if(l.depth>7)break;
                var n=BackNormal(l);
                for(int k=3;k<=6;k++){
                    Vector3 v=tail[k].predicted-l.predicted;
                    float d=Vector3.Dot(n,v);
                    float radial=(v-n*d).sqrMagnitude;
                    float need=(TailEnvelope(k)-d)*(1-Fade(.0005f,.015f,radial))*(1-Fade(.045f,.11f,-d));
                    demand=Mathf.Max(need,demand);
                }
            }
            var top=c.rows[0];
            var down=(c.rows[4].predicted-top.predicted).normalized;
            var angle=Vector3.Cross(down,-BackNormal(c.rows[2]))*Mathf.Min(14f,145f*demand);
            Damp(ref c.pressure,ref c.velocity,angle,22,dt);
        }
        foreach(var c in rear){
            var tilt=c.pressure*.60f+((c.left?.pressure??Vector3.zero)+(c.right?.pressure??Vector3.zero))*.20f;
            foreach(var l in c.rows){
                // Return to the original slope below the point of pressure.
                float weight=l.depth==0?.42f:l.depth==1?.35f:l.depth==2?.23f:l.depth<8?-.20f:0;
                RotateWorld(l,tilt*weight);
                Predict(l);
            }
        }
        // Contact against the bent back panel using a smoothed surface normal.
        float amplitude=0,weights=0;
        Vector3 torque=Vector3.zero;
        foreach(var c in rear){
            foreach(var l in c.rows){
                if(l.prev==null)continue;
                var a=l.prev.predicted;
                var edge=l.predicted-a;
                var n=BackNormal(l);
                // Sample segment interiors too, especially across a narrow panel during a turn.
                for(int h=6;h<=2*(tail.Count-1);h++){
                    int k=h/2;
                    bool middle=(h&1)!=0;
                    var point=middle?.5f*(tail[k].predicted+tail[k+1].predicted):tail[k].predicted;
                    var v=point-ClosestOnLine(point,a,edge);
                    if(v.sqrMagnitude>.035f)continue;
                    float gap=Vector3.Dot(v,n);
                    float coverage=1-Fade(.0004f,.0081f,(v-n*gap).sqrMagnitude);
                    float clearance=middle?.5f*(TailEnvelope(k)+TailEnvelope(k+1)):TailEnvelope(k);
                    if(coverage<=0||gap>=clearance)continue;
                    var arm=point-pivot;
                    Vector3 lever=Vector3.Cross(arm,n);
                    float strength=coverage*(clearance-gap)*(1-Fade(.12f,.18f,-gap));
                    float need=Mathf.Min(21f,58f*strength/Mathf.Max(.118f,lever.magnitude));
                    amplitude=Mathf.Max(amplitude,need);
                    torque+=need*need*lever.normalized;
                    weights+=need*need;
                }
            }
        }
        var target=weights>0?Quaternion.Inverse(baseFrame)*torque.normalized*amplitude:Vector3.zero;
        float response=target.sqrMagnitude>tailLift.sqrMagnitude?33f:13f;
        if(fresh){tailLift=target;tailRate=Vector3.zero;}
        Damp(ref tailLift,ref tailRate,target,response,dt);
        Vector3 swing=baseFrame*tailLift;
        foreach(var node in tail){
            // Lift near the attachment; let the tip fall back in a shallow arc.
            float fraction=node.depth==0?.56f:node.depth==1?.29f:node.depth==2?.15f:
                node.depth>=4&&node.depth<10?-.15f:0;
            RotateWorld(node,swing*fraction);
            Predict(node);
        }
    }
    static Vector3 Separate(Vector3 delta,float dist){
        float sq=delta.sqrMagnitude;
        if(sq>=dist*dist||sq<1e-10f)return Vector3.zero;
        float d=Mathf.Sqrt(sq);
        return delta*((dist-d)/d);
    }
    // Nearest points on two finite segments, including clamped ends.
    static Vector3 FlightContact(Link a,Link b,float radius){
        var x=a.chain*a.axis;var y=b.chain*b.axis;
        var d=a.predicted-b.predicted;
        float reach=radius+x.magnitude+y.magnitude;if(d.sqrMagnitude>reach*reach)return Vector3.zero;
        float xx=x.sqrMagnitude,yy=y.sqrMagnitude,xy=Vector3.Dot(x,y);
        float dx=Vector3.Dot(d,x),dy=Vector3.Dot(d,y);
        float det=xx*yy-xy*xy;
        float u=det>1e-12f?Mathf.Clamp01((dx*yy-xy*dy)/det):0;
        float v=Mathf.Clamp01((xy*u-dy)/Mathf.Max(yy,1e-9f));
        u=Mathf.Clamp01((dx+v*xy)/Mathf.Max(xx,1e-9f));
        return Separate(d-u*x+v*y,radius)*(1-.6f*u);
    }
    // Distribute contacts across the panel without stacking an impulse on every joint.
    void ResolveFabric(float dt,Vector3 skull){
        foreach(var sleeve in cuff){
            Predict(sleeve);
            var p=sleeve.predicted;
            var q=p;
            upper[0].Push(ref q,.027f);upper[1].Push(ref q,.027f);
            Vector3 push=q-p+Separate(p-skull,.143f);
            foreach(var other in cuff){
                if(other.first==sleeve.first)continue;
                var v=FlightContact(sleeve,other,.037f);
                if(v.sqrMagnitude>push.sqrMagnitude)push=v;
            }
            foreach(var c in strips)foreach(var row in c.rows){
                if((row.predicted-p).sqrMagnitude>.027f)continue;
                var v=FlightContact(sleeve,row,.042f);
                if(v.sqrMagnitude>push.sqrMagnitude)push=v;
            }
            ApplyFabric(sleeve,push,4.8f,dt);
        }
        foreach(var c in strips)foreach(var row in c.rows){
            Predict(row);
            Vector3 push=Vector3.zero;
            if(row.depth>=2){
                foreach(var other in strips){
                    if(other==c||other==c.left||other==c.right)continue;
                    if(other.group==c.group&&Mathf.Abs(other.column-c.column)<3)continue;
                    int end=Mathf.Min(row.depth+2,other.rows.Count-1);
                    for(int k=row.depth-2;k<=end;k++){
                        var b=other.rows[k];
                        if((row.predicted-b.predicted).sqrMagnitude>.015f)continue;
                        var v=FlightContact(row,b,.019f);
                        if(v.sqrMagnitude>push.sqrMagnitude)push=v;
                    }
                }
            }
            ApplyFabric(row,push*.45f,1.45f,dt);
        }
    }
    static void ApplyFabric(Link node,Vector3 push,float cap,float dt){
        Vector3 d=node.chain*node.axis;
        var torque=Vector3.Cross(d,push)*(32/Mathf.Max(.0001f,d.sqrMagnitude));
        Damp(ref node.fabric,ref node.fabricSpeed,Vector3.ClampMagnitude(torque,cap),push.sqrMagnitude>0?31:17,dt);
        RotateWorld(node,node.fabric);Predict(node);
    }
    void ResolveLoose(float dt,Vector3 skull,float swing,float flight){
        float coverage=.64f+.36f*flight;
        swing=Mathf.Max(swing,flight);
        for(int i=0;i<loose.Count;i++){
            var l=loose[i];var p=l.predicted;
            l.repel=Vector3.zero;
            if(l.kind!=3){
                var q=p;
                foreach(var limb in upper)limb.Push(ref q,l.radius);
                // Extend the mitten and sleeve envelope as the tails sweep across the arms.
                if(l.pony&&swing>0){
                    for(int k=2;k<6;k++)upper[k].Push(ref q,l.radius+swing*.018f);
                }
                float headRadius=l.kind==4?.142f:l.pony?.123f:.092f;
                l.repel=q-p+Separate(q-skull,headRadius);
                foreach(var sleeve in cuff){
                    var contact=Separate(p-sleeve.predicted,l.radius+.024f);
                    contact=Vector3.Lerp(contact,FlightContact(l,sleeve,l.radius+.032f),coverage);
                    l.repel+=contact;
                }
                if(l.pony){
                    var middle=p-.5f*(l.chain*l.axis);var corrected=middle;
                    foreach(var limb in upper)limb.Push(ref corrected,l.radius);
                    l.repel+=(corrected-middle)*(.52f*coverage);
                }
            }
            if(l.pony||(l.kind==3 && l.depth>=3)){
                foreach(var c in strips){
                    if(c.back && l.kind==3)continue;
                    foreach(var row in c.rows){
                        var nearest=row.predicted;
                        if(l.pony&&swing>0&&row.prev!=null){
                            var start=row.prev.predicted;
                            nearest=Vector3.Lerp(nearest,ClosestOnLine(p,start,nearest-start),swing);
                        }
                        var cloth=Separate(p-nearest,l.radius+.014f);
                        if(l.pony&&(p-row.predicted).sqrMagnitude<.04f)cloth=Vector3.Lerp(cloth,FlightContact(l,row,l.radius+.018f),coverage);
                        l.repel+=cloth;
                    }
                }
            }
            // Non-neighbours only: adjacent spheres overlap by construction.
            for(int j=0;j<i;j++){
                var other=loose[j];
                if(l.first==other.first&&Mathf.Abs(l.depth-other.depth)<4)continue;
                if((l.kind==3&&other.pony)||(other.kind==3&&l.pony)){
                    var brush=l.kind==3?l:other;
                    var hair=l.pony?l:other;
                    var push=Separate(hair.predicted-brush.predicted,TailEnvelope(brush.depth)+hair.radius+.012f);
                    // The lighter hair glides over the brush without kicking the tail.
                    hair.repel+=push*.72f;
                    brush.repel-=push*.12f;
                    continue;
                }
                var v=Separate(p-other.predicted,l.radius+other.radius);
                if(l.kind==0&&other.kind==0&&l.depth+other.depth>1)
                    v=Vector3.Lerp(v,FlightContact(l,other,l.radius+other.radius),.67f);
                if(((l.kind==4&&other.kind==0)||(other.kind==4&&l.kind==0))){
                    var hair=l.kind==0?l:other;var ear=l.kind==4?l:other;
                    var contact=FlightContact(hair,ear,hair.radius+.021f)*coverage;
                    hair.repel+=contact*.78f;ear.repel-=contact*.15f;
                    v*=1-coverage;
                }
                l.repel+=v*.5f;other.repel-=v*.5f;
            }
        }
        foreach(var l in loose){
            var push=l.repel+.45f*(l.next?.repel??Vector3.zero)+.18f*(l.prev?.repel??Vector3.zero);
            var d=l.chain*l.axis;
            var change=Vector3.Cross(d,push)*(50f/d.sqrMagnitude);
            float limit=l.kind==4?Mathf.Lerp(13f,6f,flight):l.pony?7f:4f;
            Damp(ref l.reaction,ref l.reactionSpeed,Vector3.ClampMagnitude(change,limit),33,dt);
            RotateWorld(l,l.reaction);
            Predict(l);
        }
    }

    // Each open panel has its own rows. Project along the outside of that
    // panel so a fast knee cannot flip the exit direction through the leg.
    sealed class DrapeStrip {
        public readonly string group;
        public readonly bool back;
        public readonly int column;
        public readonly List<Link> rows=new List<Link>();
        public DrapeStrip left,right,under;
        public Vector3 pressure,velocity;
        readonly float[] reach=new float[16], profile=new float[16];
        readonly float[] slide=new float[16],speed=new float[16];
        Vector3 normal;
        public DrapeStrip(string name,int col){group=name;column=col;back=group=="スカート";}
        public void Reset(){
            pressure=velocity=Vector3.zero;
            for(int i=0;i<rows.Count;i++)slide[i]=speed[i]=0;
        }
        public void Measure(Limb[] legs,Vector3 across,Vector3 forward,float flight){
            float side=group=="L QB"?1f:-1f;
            float spread=back?(column-6.5f)*.20f:side*Mathf.Lerp(1.15f,.78f,column/3f);
            normal=across*Mathf.Sin(spread)+forward*((back?-1:1)*Mathf.Cos(spread));
            for(int j=0;j<rows.Count;j++){
                float amount=0;
                var p=rows[j].point;
                foreach(var part in legs){
                    Vector3 sep=part.Delta(p,out float radius);
                    float dist=Vector3.Dot(sep,normal);
                    float lateral=(sep-normal*dist).magnitude;
                    // The overlapping front panels need additional space for the
                    // visible fabric between joints, particularly over bent knees.
                    float width=radius+(back?.019f:group=="R QB"?.021f:group=="L QB"?.035f:.034f);
                    float coverage=1-Mathf.SmoothStep(0,1,Mathf.InverseLerp(width*.78f,width*1.80f,lateral));
                    float guard=1-Mathf.SmoothStep(0,1,Mathf.InverseLerp(.055f,.17f,-dist));
                    amount=Mathf.Max(amount,(width-dist)*coverage*guard);
                }
                reach[j]=Mathf.Min(back?.175f-.119f*flight:.175f,amount);
            }
            // Spread a knee's displacement over a few rows above and below contact.
            for(int j=0;j<rows.Count;j++){
                float amount=0;
                for(int i=0;i<rows.Count;i++){
                    float r=(j-i)*(i>j?.49f:.32f);
                    amount=Mathf.Max(amount,reach[i]/(1+r*r));
                }
                profile[j]=amount;
            }
        }
        public void Resolve(float dt){
            Quaternion parent=Quaternion.identity;
            float last=0,prev=0;
            const float rate=36f;
            float decay=Mathf.Exp(-rate*dt);
            for(int i=0;i<rows.Count;i++){
                var l=rows[i];
                float demand=profile[i];
                // Share displacement across the fabric, including two columns
                // away. Never connect different panels or wrap the open edges.
                if(left!=null){
                    demand=Mathf.Max(demand,.82f*left.profile[i]);
                    if(left.left!=null)demand=Mathf.Max(demand,.53f*left.left.profile[i]);
                }
                if(right!=null){
                    demand=Mathf.Max(demand,.82f*right.profile[i]);
                    if(right.right!=null)demand=Mathf.Max(demand,.53f*right.right.profile[i]);
                }
                float len=l.axis.magnitude;
                float lift=i==0&&group=="L QB"?1.09f:.59f;
                float bound=Mathf.Clamp(demand,last-.22f*len,last+lift*len);
                last=bound;
                float error=slide[i]-bound;
                float change=(speed[i]+rate*error)*dt;
                slide[i]=bound+(error+change)*decay;
                speed[i]=(speed[i]-rate*change)*decay;
                float value=slide[i]+.13f*Mathf.Max(0,bound-slide[i]);
                var world=Quaternion.FromToRotation(l.axis,l.axis+normal*(value-prev));
                prev=value;
                var local=Quaternion.Inverse(l.frame)*Quaternion.Inverse(parent)*world*l.frame;
                l.applied=local*l.applied;
                parent=world;
            }
        }
    }
}




