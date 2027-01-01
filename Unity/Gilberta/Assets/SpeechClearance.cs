using UnityEngine;
using SurfacePart=SpeechSurface.Part;

public sealed partial class PetIdle {
    internal int SpokenGesture=>speech!=null&&!speechBlocked&&speech.Active&&action<0?speech.ActionId:-1;
    internal float SpokenGain=>speechGain;
    internal float SpokenPhase=>speechT;
    internal float ContactStep {get;private set;}
    internal float TailRoom {
        get{
            int k=library.Key;
            if(!library.SpeechPlaying||(k!=28&&k!=142&&k!=602&&k!=608))return 0;
            float w=library.SpokenGain;
            float lead=k==608?w:Mathf.Max(.69f*w,library.TouchWeight(k));
            float arc=(k==142?46:k==608?52:k==28?37:41)*(owner.WearsKnit?1.08f:1);
            return arc*Mathf.SmoothStep(0,1,Mathf.Clamp01(lead/.65f));
        }
    }
    internal void PostSpringContact(){
        if(library.Key==175&&(library.SpeechPlaying||Reflected))owner.FinishEarTouch();
    }
}
sealed partial class LeisureLibrary {
    internal float SpokenGain=>SpeechPlaying?speechWeight:0;
    internal float SpokenFrame=>speechFrame;
}
public sealed partial class Gilberta {
    internal void FinishEarTouch(){
        var m=expression.Leisure.library;
        float w=expression.Leisure.Reflected?m.MirroredTouch:m.TouchWeight(175);if(w<=0)return;
        bool left=expression.Leisure.Reflected;
        var ear=Bone(left?"ear_base_L_a_01_jnt":"ear_base_R_a_01_jnt");
        var end=Bone(left?"ear_base_L_a_02_jnt":"ear_base_R_a_02_jnt");
        if(!end||!ear)return;
        var axis=(end.position-ear.position).normalized;
        var outward=Vector3.ProjectOnPlane(Bone("頭").TransformDirection(left?.010f:-.010f,0,-.027f),axis).normalized;
        SeatGlove(left?SurfacePart.LeftIndex:SurfacePart.Index,left?SurfacePart.LeftEar:SurfacePart.Ear,outward,w,cardigan?.0060f:.0051f,.014f,.019f);
    }
    // Test the actual receiving mesh. Only the left wrist carries a watch.
    // Keep the approach tangent intact and resolve only the contact normal.
    void SeatReflectedGlove(LeisureLibrary m){
        float w=m.MirroredTouch;
        if(w<=.001f)return;
        if(m.Key==124&&!m.SpeechPlaying){
            SeatGlove(SurfacePart.Left,SurfacePart.Face,Bone("頭").TransformDirection(.65f,-.13f,-.74f),w,.0025f,0,.016f);
        }else if(m.Key==117){
            var axis=(Bone("手首.L").position-Bone("ひじ.L").position).normalized;
            var approach=(-Model.up-Model.forward*1.04f).normalized;
            var n=(approach-axis*(Vector3.Dot(approach,axis)*.94f)).normalized;
            SeatGlove(SurfacePart.Right,SurfacePart.LeftCuff,n+axis*.78f,w,cardigan?.0037f:.003f,m.SpeechPlaying?.0055f:0,m.SpeechPlaying?.032f:.015f,1);
        }else if(m.Key==178){
            SeatGlove(SurfacePart.Right,SurfacePart.LeftElbow,Model.TransformDirection(-.09f,-1,-.54f),w,cardigan?.003f:.0043f,m.SpeechPlaying?.021f:0,m.SpeechPlaying?.040f:.018f,1);
        }
    }
    SpeechSurface originalContact,knitContact;
    int nearAction;
    float[] contactLift=new float[3];
    SpeechSurface OriginalContact=>originalContact??(originalContact=new SpeechSurface(Model.GetComponentInChildren<SkinnedMeshRenderer>(),false));
    SpeechSurface Gloves=>cardigan?(knitContact??(knitContact=new SpeechSurface(outfit,true))):OriginalContact;
    static float Curve(float x)=>Mathf.SmoothStep(0,1,Mathf.Clamp01(x));
    // The hand moves in the tangent plane under animation control. Only the
    // normal is constrained. During release, remove contact before unbending.
    void SeatGlove(SurfacePart hand,SurfacePart surface,Vector3 normal,float gain,float margin,float inward,float outward,int lane=0){
        if(gain<=.001f||normal.sqrMagnitude<.01f){contactLift[lane]=0;return;}
        normal.Normalize();
        string side=(hand==SurfacePart.Left||hand==SurfacePart.LeftIndex)?".L":".R";
        var palm=Bone("中指１"+side);if(!palm)return;
        var other=surface==SurfacePart.Face||surface==SurfacePart.Ear||surface==SurfacePart.LeftEar?OriginalContact:Gloves;
        float unit=Model.TransformVector(Vector3.right).magnitude;
        float gap=Gloves.Separation(hand,other,surface,palm.position,normal)/Mathf.Max(.01f,unit);
        float seek=Curve((gain-.78f)/.21f)*Curve((gap+.060f)/.027f);
        float target=Mathf.Clamp(gap+margin,-inward*seek,outward);
        float previous=contactLift[lane];
        float dt=expression.Leisure.ContactStep;
        bool linked=lane==1&&(nearAction==28||nearAction==602);
        float soft=Mathf.Lerp(previous,target,1-Mathf.Exp(-(linked?11f:28f)*Mathf.Clamp(dt,.001f,.066f)));
        // Yield quickly on approach. Ease the return to avoid a nearest-vertex tick.
        float wanted=Mathf.Lerp(soft,Mathf.Max(target-.0007f,soft),Curve((gain-.83f)/.16f));
        contactLift[lane]=Mathf.MoveTowards(previous,wanted,Mathf.Clamp(dt,.001f,.05f)*(linked?.055f:.204f));
        PlaceSpeechHand(side,normal*(unit*contactLift[lane]),gain);
    }
    void ProtectRestArm(string side,float sign,float share){
        var wrist=Bone("手首"+side);var arm=Bone("腕"+side);
        if(!wrist||!arm)return;
        var w=Model.InverseTransformPoint(wrist.position);
        var baseX=Model.InverseTransformPoint(Bone("下半身").position).x;
        float x=sign*(w.x-baseX);
        // The glove may brush the flared hem. Only correct a wrist that
        // sinks toward the coat body. A permanent shoulder lift unwinds
        // before the authored reach, even when the hand is meant to rest.
        float low=Curve((1.19f-w.y)/.238f);
        float flank=Curve((x-.106f)/.091f);
        float depth=Curve((w.z+.289f)/.182f)*Curve((.158f-w.z)/.124f);
        float edge=sign<0?.257f:.240f;
        float gain=low*flank*depth*share*Curve((edge-x)/.036f);
        if(gain<=.001f)return;
        arm.Rotate(Model.forward,sign*1.6f*gain,Space.World);
        arm.Rotate(Model.right,.38f*gain,Space.World);
    }
    void RestOnWaist(bool left,int key,float load){
        if(load<=.001f)return;
        if(!cardigan){
            // The front straps sit on a different depth plane than the
            // outer coat. Bring each hand in along its measured waist normal.
            Vector3 offset=key==49?(left?new Vector3(-.0255f,-.0082f,.001f):new Vector3(.0135f,-.006f,.001f)):
                          (left?new Vector3(-.024f,-.002f,.002f):new Vector3(.018f,-.002f,.001f));
            // The belt crosses the hand twice, just before contact and
   // just after release. Let the knuckles pass over its top first.
   PlaceSpeechHand(left?".L":".R",Model.TransformVector(offset),load,true);
            return;
        }
        float pull=key==49?(left?.032f:.035f):(left?.018f:.017f);
        var outward=Model.TransformDirection(left?1:-1,0,-.17f).normalized;
        PlaceSpeechHand(left?".L":".R",-outward*pull,load,true);
        SeatGlove(left?SurfacePart.Left:SurfacePart.Right,
                  left?SurfacePart.LeftWaist:SurfacePart.RightWaist,
                  outward,load,.0044f,.023f,.038f,left?0:1);
    }
    void ProtectRestingSleeves(PetIdle idle){
        var motion=idle.library;
        int current=motion.SpeechPlaying?motion.Key:idle.SpokenGesture;
        // Fade the residual clearance with the resting pose.
        float rest=mode==0?idle.RestShare:0;
        // Follow the same rest-to-source blend as menu playback.
        if(motion.SpeechPlaying&&LeisureLibrary.MenuArms(current))rest*=1-motion.SpokenGain;
        if(!cardigan&&rest>0){
            ProtectRestArm(".L",1,rest);ProtectRestArm(".R",-1,rest);
        }
        if(cardigan&&rest>0){
            // Small overlap of the ring finger with the pleated hem
            // at the deepest point of the relaxed sway after a cut.
            var hand=Bone("中指先.R");var pelvis=Bone("下半身");
            if(hand&&pelvis){
                var at=Model.InverseTransformVector(hand.position-pelvis.position);
                float room=Curve((-at.y-.047f)/.077f)*Curve((at.x+.233f)/.047f)
                    *Curve((-.104f-at.x)/.051f)*Curve((at.z+.16f)/.075f)*Curve((.067f-at.z)/.109f);
                if(room>.0001f)Bone("腕.R").Rotate(Model.forward,-1.20f*room*rest,Space.World);
            }
        }
    }
    void ProtectSpeechPose(int key){
        if(expression==null)return;
        var idle=expression.Leisure;var motion=idle.library;
        int spoken=idle.SpokenGesture;
        int current=motion.SpeechPlaying?key:spoken;
        if(idle.Reflected&&!motion.SpeechPlaying)current=key;
        if(current!=nearAction){nearAction=current;System.Array.Clear(contactLift,0,contactLift.Length);}
        if(!idle.Reflected)ProtectRestingSleeves(idle);
        if(wandKey!=0||current<1||idle.Reflected&&!motion.SpeechPlaying)return;
        float w=motion.SpeechPlaying?motion.SpokenGain:idle.SpokenGain;
        if(w<=.001f)return;
        float f=motion.SpokenFrame;
        if(current==37){
            // Fingers interlace only after the palms clear one another.
            float pass=Curve((f-13)/8)*Curve((35-f)/9)*w;
            var up=Model.TransformVector(new Vector3(.002f,-.0081f,.0044f));
            PlaceSpeechHand(".L",up,pass,true);PlaceSpeechHand(".R",-up,pass,true);
        }
        if(current==12){
            float k=idle.SpokenPhase;
            if(cardigan){
                // Round the right finger pads past the fold on the approach.
                float edge=Curve(k/.074f)*Curve((.238f-k)/.098f);
                PlaceSpeechHand(".R",Model.TransformVector(new Vector3(-.013f,.007f,-.018f)),w*edge,true);
            }
            float hold=Curve((k-.044f)/.213f)*Curve((.976f-k)/.225f)*w;
            var away=Model.forward*(cardigan?-.034f:-.005f);
            PlaceSpeechHand(".L",away+Model.up*(cardigan?.013f:.003f),hold);
            PlaceSpeechHand(".R",away-Model.forward*(cardigan?.026f:.017f),hold);
            SeatGlove(SurfacePart.Left,SurfacePart.Right,Model.forward,hold,.0015f,.006f,.021f,1);
        }
        if(current==24||current==25||current==49){
            float gain=current==49?w:Curve((w-.04f)/.87f);
            if(current!=25)PlaceSpeechHand(".L",Model.TransformVector(cardigan?new Vector3(.035f,.006f,-.009f):new Vector3(.045f,.006f,-.023f)),gain);
            if(current!=24)PlaceSpeechHand(".R",Model.TransformVector(cardigan?new Vector3(-.024f,.004f,-.008f):new Vector3(current==25?-.083f:-.058f,.005f,current==25?-.043f:-.031f)),gain);
        }
        if(current==24||current==25||current==49){
            float seated=Curve((f-(current==49?17:39))/(current==49?27:21))*
                         Curve(((current==49?193:122)-f)/(current==49?34:21))*Curve(w);
            if(current==49&&!cardigan)seated=Curve((f-31f)/18f)*Curve((174f-f)/19f)*Curve(w);
   if(current!=25)RestOnWaist(true,current,seated);
            if(current!=24)RestOnWaist(false,current,seated);
        }
        if(current==82){
            // Leave the brooch visible and settle the right fingertips on the breast.
            PlaceSpeechHand(".R",Model.forward*(cardigan?.013f:.012f),motion.TouchWeight(82));
        }
        if(current==289&&!cardigan){
            // The reaching hand is on the other side. Keep the resting
            // glove clear of the hem while the shoulder turns forward.
            PlaceSpeechHand(".R",Model.TransformVector(new Vector3(-.122f,.008f,-.045f)),w,true);
        }
        if(current==147||current==82){
            // The relaxed left arm should skirt the ponytail when the upper body turns.
            var left=Bone("手首.L");
            float close=Curve((Model.InverseTransformPoint(left.position).z+.025f)/.14f);
            PlaceSpeechHand(".L",Model.TransformVector(new Vector3(.020f,0,-.086f)),close*w);
            if(current==147)PlaceSpeechHand(".L",Model.TransformVector(new Vector3(.012f,-.015f,-.063f)),w,true);
        }
    }
}
