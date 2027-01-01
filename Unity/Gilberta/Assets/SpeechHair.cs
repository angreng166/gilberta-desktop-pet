using UnityEngine;

// An approaching hand sweeps a wider arc than the forearm capsules. The
// hair solver takes the clearance on the yielding side and leaves the palm
// free to meet the nose, cheek or other hand. All lengths are model units.
public sealed partial class PetPhysics {
    bool looseHands;
    int lastPressureKey;
    Transform padLeft,padRight;
    static float HandEnvelope(Vector3 p,Vector3 wrist,Vector3 pad,Vector3 back,float range){
        var v=ClosestOnLine(p,wrist,(pad-wrist)*1.35f)-p;
        float z=Vector3.Dot(v,back);
        float r=(v-z*back).magnitude;
        return Mathf.Max(0,z+range)*(1-Fade(.079f,.20f,r))*Fade(-.14f,-.025f,z);
    }
    float SweepPressure(Link first,Vector3 wrist,Vector3 pad,Vector3 back){
        Vector3 root=first.point-first.axis;
        float load=0;
        for(var l=first;l!=null;l=l.next){
            if(l.depth<3)continue;
            var p=l.predicted;
            for(int j=0;j<(l.next==null?3:1);j++){
                if(j>0)p+=l.chain*l.axis*1.18f;
                float room=HandEnvelope(p,wrist,pad,back,l.next==null?.105f:.118f);
                if(room<=0)continue;
                float arm=Mathf.Max(.182f,Vector3.Cross(p-root,back).magnitude-.051f);
                load=Mathf.Max(load,Mathf.Atan2(room,arm)*Mathf.Rad2Deg);
            }
        }
        return Mathf.Min(21,load);
    }
    // A row of short hair links can multiply a small contact impulse at
    // the shoulder into a sharp kick at the tip. Filter each solved segment
    // in model space BEFORE the final hand constraint. Preserve its length
    // and twist, and let a new root pose move the entire strand immediately.
    void FilterPony(Link root,float dt,float amount){
        for(var p=root;p!=null;p=p.next)
            p.rawDirection=model.InverseTransformDirection(p.chain*p.axis.normalized);
        for(var p=root;p!=null;p=p.next){
            Vector3 target=p.rawDirection;
            if(p.freeSpan.sqrMagnitude<.01f||amount<.0001f){
                p.freeSpan=target;p.spanSpeed=Vector3.zero;
            }else{
                Damp(ref p.freeSpan,ref p.spanSpeed,target,Mathf.Lerp(24,17,Fade(1,8,p.depth)),dt);
                p.freeSpan.Normalize();
                p.spanSpeed=Vector3.ProjectOnPlane(p.spanSpeed,p.freeSpan);
            }
            Predict(p);
            var desired=model.TransformDirection(Vector3.Slerp(target,p.freeSpan,amount));
            Vector3 ray=(p.chain*p.axis).normalized;
            var axis=Vector3.Cross(ray,desired);
            float angle=Mathf.Atan2(axis.magnitude,Vector3.Dot(ray,desired))*Mathf.Rad2Deg;
            RotateWorld(p,axis.normalized*Mathf.Min(23,angle));
            Predict(p);
        }
    }
    void FollowGloves(PetIdle idle,float dt){
        var motion=idle?.library;
        int k=motion!=null&&motion.SpeechPlaying?motion.Key:idle?.SpokenGesture??0;
        bool mirrored=idle!=null&&idle.Reflected;
        bool behind=k==28||k==142||k==602||k==608;
        bool face=k==114||k==124||k==65||k==178;
        bool sweep=behind||k==147||k==287||k==223||k==154;
        bool contactTurn=behind||k==147;
        float response=contactTurn?(lastPressureKey==k?1:0):0;
        lastPressureKey=k;
        if(!sweep&&!face&&!looseHands)return;
        if(!padLeft){padLeft=character.Bone("中指２.L");padRight=character.Bone("中指２.R");}
        if(!padLeft||!padRight)return;
        float gain=k>0?(motion.SpeechPlaying?motion.SpokenGain:idle.SpokenGain):0;
        var back=model.forward;
        looseHands=false;
        foreach(var l in loose){
            if(l.edge==0||l.prev!=null)continue;
            Vector3 goal=Vector3.zero;
            if(face&&!l.pony&&((l.edge>=5)==mirrored)){
                bool lockB=l.edge==1||l.edge==5;
                float angle=k==114?(lockB?27f:13f):k==124?(lockB?19.2f:27.1f):
                    k==178?(lockB?7f:3f):lockB?2f:7f;
                float approach=Mathf.Min(((mirrored?padLeft:padRight).position-head.position).magnitude,
                    (hands[mirrored?0:1].position-head.position).magnitude);
                float near=1-Fade(k==114?.192f:k==124?.197f:.178f,k==114?.345f:k==124?.355f:.316f,approach);
                var give=head.TransformDirection(mirrored?1:-1,0,k==124?.82f:k==114?.64f:.42f);
                goal=Vector3.Cross(l.last.predicted-(l.point-l.axis),give).normalized*(angle*gain*near);
            }
            if(l.pony&&contactTurn)FilterPony(l,dt,response*.92f*Fade(0,.43f,gain));
            if(sweep&&l.pony&&(behind||((l.edge==4)!=mirrored?k==147:k==287||k==223||k==154))){
                bool left=l.edge==4;
                var hand=(left?padLeft:padRight).position;
                var wrist=hands[left?0:1].position;
                float angle=SweepPressure(l,wrist,hand,back);
                if(behind){
                    // Take up space before the tip reaches the outside of the
                    // sleeve. This anticipates the sweep on release as well.
                    float reach=Mathf.Abs(Vector3.Dot(hand-chest.position,model.right));
                    float depth=Vector3.Dot(hand-chest.position,back);
                    float room=Fade(.04f,.26f,reach)*Fade(-.19f,.04f,depth);
                    angle=Mathf.Min(26f,angle*1.36f+(k==608?15:8)*room);
                    angle=Mathf.Max(angle,(k==608?19:14)*room);
                }
                if(k==147)angle=Mathf.Min(20f,angle*1.25f+6f);
                // The second explanatory sweep brings the right wrist back
                // across the low, loose curl. Follow its reach, not the clock.
                if(k==154){
                    float reach=Mathf.Abs(Vector3.Dot(wrist-chest.position,model.right));
                    float sleeve=Fade(.14f,.31f,reach);
                    angle=Mathf.Min(21.0f,angle*1.16f+5.0f*sleeve);
                }
                bool releasing=motion.ReleasingContact&&behind;
                if(releasing&&(k==142||k==602))
                    angle+=(k==142?6.5f:10.5f)*Fade(0,.18f,1-gain)*Fade(0,.12f,motion.ContactReleaseAge);
                var span=l.last.predicted-(l.point-l.axis);
                goal=Vector3.Cross(span,back).normalized*(angle*Fade(0,releasing?.29f:.41f,gain));
                if(k==142||k==608){
                    // Keep the tuft outside the elbow when a deep forward
                    // lean brings the fringe down in front of the wrist.
                    var lateral=model.right*(left?1f:-1f);
                    float reach=Vector3.Dot(wrist-chest.position,lateral);
                    float load=Fade(.035f,.179f,reach)*(1-Fade(.305f,.48f,reach));
                    if(k==608){
                        // The right wrist crosses the end of the ponytail a second
                        // time as it comes back out. Keep a lateral corridor open
                        // past the widest part of the sleeve until the hand drops.
                        if(!left)load=Fade(.065f,.200f,reach)*(1-Fade(.387f,.517f,reach));
                        float forward=Vector3.Dot(hand-chest.position,back);
                        float arc=Fade(-.13f,.125f,forward)*Fade(0,.66f,gain);
                        goal+=Vector3.Cross(span,lateral).normalized*((left?21:23)*arc*load);
                        float sleeve=Fade(.235f,.370f,reach)*(1-Fade(.40f,.515f,reach));
                        goal+=Vector3.Cross(span,back).normalized*(arc*(left?8*load+8*sleeve:4*load));
                    }else{
                        float clear=releasing?Fade(0,.26f,motion.ContactReleaseAge)*Fade(.16f,.44f,gain):0;
                        goal+=Vector3.Cross(span,lateral).normalized*(18*load*gain+clear*(left?6:12));
                    }
                    goal=Vector3.ClampMagnitude(goal,k==608&&!left?36:34+(releasing?9*Fade(0,.20f,1-gain):0));
                }
            }
            if(goal.sqrMagnitude<.000001f&&l.fingerBias.sqrMagnitude<.000001f&&l.fingerVelocity.sqrMagnitude<.0001f)continue;
            // Damped load on the roots prevents independent tips snapping
            // between fingers. Release takes longer than first contact.
            Damp(ref l.fingerBias,ref l.fingerVelocity,goal,
                goal.sqrMagnitude>l.fingerBias.sqrMagnitude?26f:13f,dt);
            looseHands=true;
            for(var node=l;node!=null;node=node.next){
                float give=!l.pony?(l.next==null?1:node==l?.83f:.34f):
                    node.depth==0?.37f:node.depth==1?.31f:node.depth==2?.21f:node.depth==3?.11f:0;
                if(give>0)RotateWorld(node,l.fingerBias*give);
                Predict(node);
            }
        }
    }
}
