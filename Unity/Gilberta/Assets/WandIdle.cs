using UnityEngine;
using System.IO;
public sealed partial class Gilberta {
    Mesh originalStaff,gripStaff;
    static readonly float[] gripFlex={13,90,32,34,83,43,33,84,40,19,73,35};
    void FitHandle(){
        var filter=staff.Shaft.GetComponent<MeshFilter>();
        if(!gripStaff){
            originalStaff=filter.sharedMesh;gripStaff=Instantiate(originalStaff);
            var v=gripStaff.vertices;
            for(int i=0;i<v.Length;i++){
                float y=v[i].y;
                float t=Mathf.SmoothStep(0,1,Mathf.InverseLerp(-.67f,-.615f,y))*
                    (1-Mathf.SmoothStep(0,1,Mathf.InverseLerp(.2591f,.32f,y)));
                var radial=new Vector2(v[i].x+.00023f,v[i].z-.00168f);
                float fit=Mathf.Min(.86f,.013f/Mathf.Max(1e-6f,radial.magnitude));
                v[i].x=Mathf.Lerp(v[i].x,radial.x*fit,t);
                v[i].z=Mathf.Lerp(v[i].z,radial.y*fit,t);
            }
            float low=float.PositiveInfinity;
            foreach(var point in v)low=Mathf.Min(low,point.y);
            ferrule=System.Array.FindAll(v,point=>point.y<low+.06f);
            gripStaff.vertices=v;gripStaff.RecalculateBounds();
        }
        filter.sharedMesh=gripStaff;
    }
    int wandKey;
    Vector3[] wandPositions,grips;
    Quaternion[] wandTurns;
    static readonly int SeatBar=Shader.PropertyToID("_PetSeatBar");
    static readonly int SeatAxis=Shader.PropertyToID("_PetSeatAxis");
    Quaternion teamBase;
    Vector3 teamRestAxis;
    float teamMove,teamTwist,beat;
    float Swell(float a,float b)=>Mathf.SmoothStep(0,1,Mathf.InverseLerp(a,b,beat));
    internal void TeamFloor(int key,float phase,Vector3 support){
        if(phase<=0)return;
        // Preserve the raised free leg. Only the planted boot sets the floor.
        if(key>=508&&key<=510){
            var delta=support-Bone("足首D.R").position;
            root.position+=Vector3.ProjectOnPlane(delta,Vector3.up)*Mathf.SmoothStep(0,1,phase*4);
        }
        float fix=-cuffs.SoleLevel();
        if(key==507||key==511){
            // Ease off the supporting foot instead of clamping as it leaves the floor.
            float air=-fix;
            if(air>0)fix=-air*Mathf.Exp(-air/.011f);
        }
        root.position+=Vector3.up*Mathf.Clamp(fix,-.12f,.12f)*Mathf.SmoothStep(0,1,phase*64);
    }
    // Both arms solve to actual points on the handle. The grip is defined
    // in hand space so moving an elbow never lets the staff slide through it.
    Transform[] farDigits;
    float PalmArc(float a,float b,float c)=>Swell(a,b)*(1-Swell(b,c));
    Vector3 HipCentre=>(Bone("足D.L").position+Bone("足D.R").position)*.5f;
    Vector3 StaffWorld(Vector3 point)=>root.TransformDirection(point);
    Vector3 SeatGrip(Vector3 source,Quaternion turn){
        var axis=turn*Vector3.up;
        // The right palm rests on the bar during the float. Keep the
        // authored vertical movement and add clearance for the two hems.
        return source+axis*HoldPoint+new Vector3(.026f,cardigan?-.082f:-.055f,.014f);
    }
    Vector3 flightGrip;
    float flightAim;
    Vector3 crossPalm,crossFlight,sourceBack;
    float crossRelease;
    void BehindPath(Vector3 source,Quaternion turn,Vector3 axis){
        Vector3 dir=turn*Vector3.up;
        var rear=Vector3.Cross(Vector3.up,dir).normalized;
        var target=source-rear*(cardigan?.108f:.119f)+Vector3.up*.048f;
        var home=new Vector3(-.346f,1.115f,-.254f);
        float reach=lifting?Swell(.082f,.831f):Swell(.086f,.912f);
        var point=Vector3.Lerp(home,target,reach);
        float round=lifting?PalmArc(.063f,.452f,.839f):PalmArc(.094f,.468f,.905f);
        point.x-=(lifting?.182f:.204f)*round;
        point.x-=(lifting?.018f*PalmArc(.072f,.238f,.402f):.027f*PalmArc(.07f,.242f,.497f));
        point.z+=(lifting?.111f:.122f)*round;
        point.y+=lifting?.076f*PalmArc(.018f,.224f,.485f)-.085f*PalmArc(.195f,.556f,.846f):
                         .102f*PalmArc(.026f,.281f,.567f)-.066f*PalmArc(.253f,.619f,.901f);
        // Let the ferrule pass the coat before the fingers close behind her.
        point-=rear*(lifting?.021f*PalmArc(.619f,.799f,.987f):.031f*PalmArc(.602f,.795f,.997f));
        crossPalm=point;
        // The right hand lets the shaft roll past, then closes near its
        // lower end. Keep the tip behind the shoulder while the grip changes.
        float roll=lifting?Swell(.283f,.743f):Swell(.248f,.738f);
        along=Mathf.Lerp(HoldPoint,-.508f,roll);
        crossRelease=lifting?Swell(.166f,.299f)*(1-Swell(.739f,.926f)):Swell(.146f,.277f)*(1-Swell(.758f,.935f));
        float air=lifting?PalmArc(.207f,.53f,.838f):PalmArc(.182f,.492f,.836f);
        crossFlight=point-axis*along+new Vector3(-.064f,.055f,lifting?.401f:.38f)*air;
        // The released staff passes beneath the tail, then rises into the
        // palms. On the return the tip rounds the outer side of the ponytail.
        float under=lifting?PalmArc(.264f,.563f,.775f):PalmArc(.236f,.454f,.735f);
        crossFlight.y-=(lifting?.162f:.215f)*under;
        if(lifting)crossFlight.x-=.056f*PalmArc(.189f,.345f,.53f);
        crossFlight.z+=lifting?.121f*PalmArc(.315f,.624f,.794f):.19f*PalmArc(.253f,.493f,.82f);
        if(!lifting)crossFlight.x-=.183f*PalmArc(.114f,.326f,.523f);
    }
    void FlightPath(Vector3 source,Quaternion turn){
        var seat=SeatGrip(source,turn);
        var home=new Vector3(-.347f,1.116f,-.261f);
        if(lifting){
            // A small upward toss from the palm. The free end trails behind
            // the lifted knees while the high point coasts into the seat.
            var launch=Vector3.Lerp(home,new Vector3(-.43f,1.184f,-.245f),Swell(.015f,.302f));
            var lateral=Vector3.Lerp(launch,seat,Swell(.256f,.944f));
            lateral.x-=.164f*PalmArc(.231f,.478f,.811f);
            lateral.y+=.102f*PalmArc(.143f,.363f,.695f)-.076f*PalmArc(.47f,.67f,.887f);
            lateral.z+=.256f*PalmArc(.287f,.607f,.944f);
            if(!cardigan)lateral.y-=.052f*PalmArc(.394f,.551f,.72f);
            if(cardigan){
                float rim=PalmArc(.436f,.714f,.953f);
                lateral.x+=.026f*rim;
                lateral.y-=.045f*rim;
            }
            flightGrip=lateral;
            flightAim=Swell(.009f,.161f);
        }else{
            // She holds on as she rises off the seat. The wand now follows
            // the wrist, still nearly horizontal until the knees clear.
            float step=Swell(.115f,.764f);
            var take=Vector3.Lerp(home,seat,step);
            take.x-=.091f*PalmArc(.051f,.393f,.918f);
            if(!cardigan)take.x-=.045f*PalmArc(.026f,.184f,.393f);
            take.y-=.045f*PalmArc(.328f,.659f,.911f);
            take.y+=.087f*PalmArc(.017f,.28f,.594f);
            take.z+=.205f*PalmArc(.094f,.397f,.893f)+.033f*PalmArc(.435f,.673f,.897f);
            if(cardigan){
                float rim=PalmArc(.401f,.61f,.9f);
                take.x+=.016f*rim;
                take.y-=.045f*rim;
            }
            flightGrip=take;
            flightAim=Swell(.014f,.16f);
        }
    }
    void TransferArm(bool right,Vector3 palm,Vector3 shaftAxis,Vector3 guide,Vector3 pole,float amount){
        if(amount<=0)return;
        var hand=Bone(right?"手首.R":"手首.L");var elbow=Bone(right?"ひじ.R":"ひじ.L");var arm=Bone(right?"腕.R":"腕.L");
        var knuckles=right?digit:farDigits;
        var across=(knuckles[9].position-knuckles[0].position).normalized;
        var forward=(knuckles[3].position-hand.position).normalized;
        float side=right?1:-1;
        var normal=side*Vector3.Cross(across,forward).normalized;
        var pad=(knuckles[3].position+knuckles[6].position)*.5f-hand.position+normal*.0235f-forward*.002f;
        var turn=Quaternion.LookRotation(shaftAxis,guide)*Quaternion.Inverse(Quaternion.LookRotation(across,forward));
        var aim=turn*hand.rotation;
        var goal=palm-turn*pad;
        var a=arm.position;var b=elbow.position;var c=hand.position;
        float u=(b-a).magnitude,v=(c-b).magnitude;
        var line=goal-a;
        float distance=line.magnitude;
        if(distance<.01f)return;
        var axis=line/distance;
        float soft=right?(wandKey==507?.030f+.048f*crossRelease:.029f):.016f;
        float cap=u+v-.0013f;
        // Approach full extension asymptotically, preserving shoulder velocity.
        float over=Mathf.Max(0,(distance-cap+soft)/soft);
        float d=distance<cap-soft?distance:cap-soft/(1+over+over*over);
        d=Mathf.Max(d,Mathf.Abs(u-v)+.005f);
        var plane=Vector3.ProjectOnPlane(pole,axis).normalized;
        float x=(d*d+u*u-v*v)/(2*d);
        var hinge=a+axis*x+plane*Mathf.Sqrt(Mathf.Max(0,u*u-x*x));
        var end=a+axis*d;
        if(right&&(wandKey==507||wandKey==511)){
            // While free, unbend the wrist towards the forearm. At contact
            // the cylinder normal and the palm take over again.
            var natural=Quaternion.FromToRotation(aim*Vector3.up,end-hinge);
            float slack=wandKey==507?crossRelease:1-contact;
            aim=Quaternion.Slerp(Quaternion.identity,natural,slack*(wandKey==507?.78f:.52f))*aim;
        }
        // Orient from the previous FK pose without blending a straight elbow
        // through the other side of the arm. Share pronation with the forearm.
        var startArm=arm.rotation;var startElbow=elbow.rotation;var startHand=hand.rotation;
        arm.rotation=Quaternion.FromToRotation(b-a,hinge-a)*arm.rotation;
        elbow.rotation=Quaternion.FromToRotation(hand.position-elbow.position,end-hinge)*elbow.rotation;
        hand.rotation=aim;
        var delta=Quaternion.Inverse(LibraryBind(hand))*hand.localRotation;
        float twist=Mathf.DeltaAngle(0,Mathf.Atan2(delta.y,delta.w)*2*Mathf.Rad2Deg);
        var lowerAxis=(hand.position-elbow.position).normalized;
        float distribute=Mathf.Clamp(twist*.49f,-58,58);
        elbow.rotation=Quaternion.AngleAxis(distribute,lowerAxis)*elbow.rotation;
        hand.parent.rotation=Quaternion.AngleAxis(distribute*.49f*amount,lowerAxis)*hand.parent.rotation;
        hand.rotation=aim;
        var finalElbow=elbow.rotation;
        arm.rotation=Quaternion.Slerp(startArm,arm.rotation,amount);
        elbow.rotation=Quaternion.Slerp(startElbow,finalElbow,amount);
        hand.rotation=Quaternion.Slerp(startHand,aim,amount);
    }
    void SecondGrip(Transform shaft,float reach){
        if(reach<=0)return;
        if(farDigits==null){
            farDigits=new Transform[12];int j=0;
            foreach(string part in new[]{"人指","中指","薬指","小指"})
            foreach(char n in "１２３")farDigits[j++]=Bone(part+n+".L");
        }
        float close=lifting?Swell(.839f,.985f):Swell(.864f,.997f);
        var axis=shaft.up;
        var goal=shaft.position+(-.025f+farSlide)*axis;
        // Reach around the sleeve before following the far end. Meeting the
        // rod too early would pull a fully extended elbow abruptly inward.
        var ready=HipCentre+StaffWorld(lifting?new Vector3(.316f,-.007f,-.088f):new Vector3(.322f,.021f,-.127f));
        float meet=lifting?Swell(.583f,.824f):Swell(.641f,.887f);
        goal=Vector3.Lerp(ready,goal+StaffWorld(new Vector3(.013f,.060f,.027f))*(1-(lifting?Swell(.725f,.901f):Swell(.827f,.957f))),meet);
        // As the open palm crosses back over the shaft, lift by the
        // length of the distal phalanges before lowering the elbow.
        if(!lifting)goal+=StaffWorld(Vector3.up)*(.044f*PalmArc(.564f,.789f,.955f));
        var finger=Vector3.Slerp(new Vector3(.47f,-1,-.08f),new Vector3(.796f,-.679f,.126f),meet);
        TransferArm(false,goal,-axis,StaffWorld(finger),StaffWorld(new Vector3(.67f,.18f,.55f)),reach);
        var across=(farDigits[9].position-farDigits[0].position).normalized;
        var forward=(farDigits[3].position-Bone("手首.L").position).normalized;
        var normal=-Vector3.Cross(across,forward).normalized;
        for(int i=0;i<12;i++){
            var node=farDigits[i];var prev=node.localRotation;
            float lag=.032f*(i%3)+(i<3?.085f:i>=9?.052f:0);
            float curl=Mathf.SmoothStep(0,1,(close-lag)/(.81f+lag*.2f))*reach;
            prev=Quaternion.Slerp(prev,LibraryBind(node),reach*(1-curl)*.69f);
            node.localRotation=LibraryBind(node);
            node.rotation=Quaternion.AngleAxis(-gripFlex[i],across)*node.rotation;
            node.localRotation=Quaternion.Slerp(prev,node.localRotation,curl);
        }
        void Thumb(string start,string end,Vector3 dir){
            var joint=Bone(start);
            var turn=Quaternion.FromToRotation(Bone(end).position-joint.position,dir);
            joint.rotation=Quaternion.Slerp(Quaternion.identity,turn,Mathf.SmoothStep(0,1,(close-.18f)/.81f)*reach)*joint.rotation;
        }
        Thumb("親指０.L","親指１.L",-22*across+8*forward+15*normal);
        Thumb("親指１.L","親指２.L",4*across+26*forward+10*normal);
        Thumb("親指２.L","親指先.L",11*across+24*forward+6*normal);
    }
    void CarryGrip(Transform shaft){
        bool cross=wandKey==507;
        var point=cross?crossPalm:flightGrip;
        float ease=cross?Swell(.019f,.257f):flightAim;
        float angle=lifting?Swell(.275f,.80f):Swell(.089f,.649f);
        var axis=shaft.up;
        var guide=Vector3.Slerp(new Vector3(-.19f,0,-1),new Vector3(-.1f,-1,-.035f),angle);
        var pole=Vector3.Lerp(new Vector3(-.17f,-.33f,.20f),new Vector3(-.51f,-.13f,.72f),Swell(.06f,.52f));
        pole=Vector3.Lerp(pole,cross?new Vector3(-.5f,-.24f,.61f):new Vector3(-.74f,-.21f,.48f),Swell(.38f,.86f));
        if(!cross&&lifting){
            float free=PalmArc(.188f,.492f,.81f);
            point=Vector3.Lerp(point,new Vector3(-.438f,1.25f,-.207f),free);
            // The fingertips clear the moving shaft on the palm side
            // before the wand swings underneath the knees.
            float clear=PalmArc(.172f,.354f,.535f);
            point+=new Vector3(.025f,.058f,.015f)*clear;
            point.y+=.041f*PalmArc(.19f,.364f,.568f);
            guide+=new Vector3(-.56f,0,-.23f)*free;
        }
        // Roll the palm along the shaft as the elbow rounds the hip.
        float roll=lifting?36*PalmArc(.05f,.313f,.67f):36*PalmArc(.07f,.353f,.731f);
        if(cross){
            // A complete palm frame avoids a wrist flip when the forearm
            // and the wand cross during the release.
            var open=Quaternion.LookRotation(-Vector3.up,new Vector3(-.19f,0,-1));
            var caught=Quaternion.LookRotation(-sourceBack,new Vector3(.75f,-.61f,.57f));
            float phase=lifting?Swell(.132f,.785f):Swell(.097f,.846f);
            var freeTurn=Quaternion.Slerp(open,caught,phase);
            var end=freeTurn*Vector3.back;
            var aim=freeTurn*Vector3.up;
            var align=Vector3.Slerp(axis,StaffWorld(end),crossRelease);
            TransferArm(true,StaffWorld(point),-align,StaffWorld(aim),StaffWorld(pole),ease);
        }else TransferArm(true,StaffWorld(point),-axis,Quaternion.AngleAxis(roll,axis)*StaffWorld(guide),StaffWorld(pole),ease);
        if(!cross&&beat>0){
            // Keep the raised hand airy. Share the roll with the forearm while
            // keeping the original fingertip pose and the elbow in place.
            var freeHand=Bone("手首.L");var forearm=Bone("ひじ.L");
            // The shorter retargeted shoulder chain otherwise amplifies the
            // fingertip arc. Follow the two native segment directions.
            float follow=Swell(.54f,.91f)*StaffDrapeWeight;
            var upper=Bone("腕.L");var retain=freeHand.rotation;
            if(follow>0){
                var swing=Quaternion.FromToRotation(forearm.position-upper.position,StaffWorld(upperAim));
                upper.rotation=Quaternion.Slerp(Quaternion.identity,swing,follow)*upper.rotation;
                var bend=Quaternion.FromToRotation(freeHand.position-forearm.position,StaffWorld(lowerAim));
                forearm.rotation=Quaternion.Slerp(Quaternion.identity,bend,follow)*forearm.rotation;
                freeHand.rotation=retain;
            }
            var angleAt=Quaternion.Inverse(LibraryBind(freeHand))*freeHand.localRotation;
            var saved=freeHand.rotation;
            float spin=Mathf.DeltaAngle(0,Mathf.Atan2(angleAt.y,angleAt.w)*2*Mathf.Rad2Deg);
            float gain=Swell(.13f,.74f);
            var line=freeHand.position-forearm.position;
            forearm.rotation=Quaternion.AngleAxis(gain*Mathf.Clamp(spin*.49f,-46,46),line)*forearm.rotation;
            freeHand.rotation=Quaternion.Slerp(saved,Quaternion.FromToRotation(saved*Vector3.up,line)*saved,.26f*gain);
        }
    }
    Vector3 slantCentre;
    void SideGrip(Transform shaft){
        float turn=Swell(.052f,.897f);
        var aim=Vector3.Slerp(new Vector3(-.39f,0,-1),new Vector3(-.56f,-.39f,-.798f),turn);
        var pole=Vector3.Lerp(new Vector3(-.075f,-.51f,.157f),new Vector3(.036f,-.57f,.32f),turn);
        // The elbow leads the tilt and the wrist follows the handle.
        float wing=lifting?PalmArc(.04f,.38f,.832f):PalmArc(.045f,.494f,.922f);
        var take=Vector3.Lerp(new Vector3(-.33f,1.117f,-.26f),slantCentre,Swell(.094f,.895f));
        take+=new Vector3(lifting?-.026f:-.032f,lifting?.067f:.053f,lifting?-.055f:-.041f)*wing;
        TransferArm(true,StaffWorld(take),-shaft.up,StaffWorld(aim),StaffWorld(pole),Swell(.008f,.377f));
    }
    void TeamWand(int key,float weight,float bridge,Vector3 source,Quaternion turn){
        var shaft=staff.Shaft;
        float visible=Mathf.Clamp01(weight+bridge);
        float u=teamMove=visible>.00001f?weight/visible:0;
        float size=Mathf.SmoothStep(0,1,Mathf.InverseLerp(.25f,.86f,visible));
        beat=expression.Leisure.library.StaffBeat;
        float free=key==511&&lifting?Swell(.148f,.286f)*(1-Swell(.741f,.935f)):0;
        contact=(1-free)*Mathf.SmoothStep(0,1,visible/.32f);
        along=HoldPoint;
        float mix=u;
        if(key==507){
            sourceBack=turn*Vector3.up;
            mix=lifting?Swell(.19f,.821f):Swell(.128f,.764f);
        }
        if(key==511){
            FlightPath(source,turn);
            mix=lifting?Swell(.121f,.671f):Swell(.088f,.661f);
        }
        Vector3 axis=Vector3.Slerp(Vector3.up,turn*Vector3.up,mix);
        if(key==507){
            float through=lifting?PalmArc(.201f,.598f,.811f):PalmArc(.13f,.445f,.754f);
            float bend=Mathf.Acos(Mathf.Clamp(sourceBack.y,-1,1))*mix+through*(lifting?.171f:.328f);
            float yaw=Mathf.Atan2(sourceBack.z,sourceBack.x);
            float swingBack=lifting?Swell(.324f,.833f):Swell(.306f,.803f);
            float heading=Mathf.Lerp(lifting?.65f:.485f,yaw,swingBack);
            heading+=lifting?.461f*PalmArc(.207f,.407f,.591f):.671f*PalmArc(.125f,.371f,.606f);
            axis=new Vector3(Mathf.Sin(bend)*Mathf.Cos(heading),Mathf.Cos(bend),Mathf.Sin(bend)*Mathf.Sin(heading));
            // Match the authored separation of the wrists without letting
            // either palm lose the handle. Rotation carries transverse travel.
            var delta=spanDelta*(Swell(.715f,.99f)*.86f);
            farSlide=Mathf.Clamp(Vector3.Dot(delta,axis),-.013f,.013f);
            var aligned=(axis+Vector3.ProjectOnPlane(delta,axis)/.486f).normalized;
            BehindPath(source,turn,aligned);
            axis=aligned;
            // The near lock leads the turn, leaving space at the ferrule.
            float gust=lifting?PalmArc(.461f,.735f,.944f):PalmArc(.145f,.357f,.748f);
            var farLock=Bone("hair_base_L_a__jnt3");
            if(farLock)farLock.rotation=Quaternion.AngleAxis(6.8f*Swell(.49f,.935f),root.forward)*farLock.rotation;
            var lockRoot=Bone("hair_base_R_a__jnt2");
            if(lockRoot)lockRoot.rotation=Quaternion.AngleAxis(-13*gust,root.right)*lockRoot.rotation;
            var brush=Bone("tail_base_M_a__jnt2");
            if(brush)brush.rotation=Quaternion.AngleAxis(-18*PalmArc(.254f,.59f,.917f),root.right)*brush.rotation;
            contact*=1-crossRelease;
        }
        if(key==511){
            float arc=Mathf.Sin(Mathf.PI*mix);
            if(cardigan){
                // Pivot about the load-bearing palm. Let the heavier pleated
                // lining clear the bar without placing the wrist out of reach.
                axis=(axis+Vector3.up*((.149f+(lifting?.09f:.131f)*PalmArc(.383f,.624f,.886f))*Swell(.415f,.785f))).normalized;
            }
            axis=(axis+new Vector3(.16f,0,lifting?-.93f:-.87f)*arc).normalized;
        }
        if(key==508){
            // The source grip points the finial down. Set the upright
            // orientation before interpolation, retaining its small oscillation.
            var local=turn*Vector3.up;
            var lean=new Vector3(local.x*.94f,-local.y+.105f,-local.z-.328f).normalized;
            mix=lifting?Swell(.122f,.847f):Swell(.093f,.798f);
            axis=Vector3.Slerp(Vector3.up,lean,mix);
            slantCentre=source+new Vector3(-.069f,.158f,-.187f);
        }
        if(key==510)axis=(axis+new Vector3(.10f,0,.139f)*Mathf.Sin(Mathf.PI*mix)).normalized;
        if(key==509)axis=(axis+new Vector3(-.295f,0,-.10f)*Swell(.065f,.90f)).normalized;
        Quaternion swing=Quaternion.FromToRotation(Vector3.up,axis)*teamBase;
        Quaternion full=Quaternion.FromToRotation(Vector3.up,turn*Vector3.up)*teamBase;
        float twist=key==508?Vector3.SignedAngle(teamBase*Vector3.forward,Vector3.forward,Vector3.up)
            :Vector3.SignedAngle(full*Vector3.forward,turn*Vector3.forward,turn*Vector3.up);
        teamTwist+=Mathf.DeltaAngle(teamTwist,twist);
        authored=swing*Quaternion.AngleAxis(teamTwist*mix,Vector3.up);
        shaft.localRotation=authored;
        shaft.localScale=new Vector3(.76f*size,Mathf.Lerp(.53f,1,size),.76f*size);
        shaft.gameObject.SetActive(size>.001f);
        if(key==507)shaft.position=StaffWorld(crossFlight);
        else if(key==511){
            shaft.position=StaffWorld(flightGrip)-shaft.up*along;
        }else shaft.localPosition=root.InverseTransformPoint(Bone("手首.R").position)+new Vector3(-.024f,.01f,-.065f)-authored*Vector3.up*along;
    }
    internal void RestStaff(){
        HideStaffCompanions();
        Shader.SetGlobalVector(SeatBar,Vector4.zero);
        if(wandKey!=0&&mode==0)staff.Show(false);
        if(wandKey!=0&&originalStaff)staff.Shaft.GetComponent<MeshFilter>().sharedMesh=originalStaff;
        wandKey=0;StaffDrapeWeight=0;
    }
    internal void DisplayStaff(int key,float frame,float weight,float bridge=0,bool raising=false){
        bool linked=expression.Leisure.library.Linked;
        StaffCompanions(key,frame,weight);
        StaffDrapeWeight=key==507||key==511?Mathf.SmoothStep(0,1,weight):0;
        if(StaffDrapeWeight>0)StudioDrape(key,frame,weight);
        Shader.SetGlobalVector(SeatBar,Vector4.zero);
        restBlend=bridge;
        lifting=raising;
        if(key!=wandKey){
            if(staff==null)staff=new DashStaff(root,dances[SpecialDash]);
            matchRoll=bridge>.99f&&wandKey!=0;
            outgoing=staff.Shaft.localRotation;
            rollOffset=0;
            FitHandle();wandKey=key;if(bridge<.99f){gripSign=0;trackingGrip=false;}
            var data=MotionSource.Read("Leisure/wand"+key);
            if(LeisureLibrary.IsTeamStaff(key)){
                var up=outgoing*Vector3.up;
                teamTwist=0;
                teamBase=matchRoll?Quaternion.FromToRotation(up,Vector3.up)*outgoing:Quaternion.identity;
                matchRoll=false;
            }
            int n=data.Length/40;
            wandPositions=new Vector3[n];grips=new Vector3[n];wandTurns=new Quaternion[n];
            using(var reader=new BinaryReader(new MemoryStream(data))){
                Vector3 Read()=>new Vector3(reader.ReadSingle(),reader.ReadSingle(),reader.ReadSingle());
                for(int j=0;j<n;j++){
                    wandPositions[j]=Read();var xyz=Read();
                    wandTurns[j]=new Quaternion(xyz.x,xyz.y,xyz.z,reader.ReadSingle()).normalized;
                    grips[j]=Read();
                }
            }
        }
        int i=(int)frame,b=Mathf.Min(i+1,grips.Length-1);float t=frame-i;
        var shaft=staff.Shaft;
        if(LeisureLibrary.IsTeamStaff(key)){
            TeamWand(key,weight,bridge,Vector3.Lerp(wandPositions[i],wandPositions[b],t),Quaternion.Slerp(wandTurns[i],wandTurns[b],t));
            return;
        }
        var grip=Vector3.Lerp(grips[i],grips[b],t);
        var free=Vector3.Lerp(wandPositions[i],wandPositions[b],t);
        var attached=root.InverseTransformPoint(Bone("手首.R").position)+grip;
        shaft.localPosition=Vector3.Lerp(attached,free,Mathf.InverseLerp(.13f,.36f,grip.magnitude));
        shaft.localRotation=Quaternion.Slerp(wandTurns[i],wandTurns[b],t);
        float size=Mathf.SmoothStep(0,1,Mathf.InverseLerp(.32f,.92f,weight));
        if(key!=504){
            float phase=frame/(grips.Length-1f);
            float arc=Mathf.Sin(Mathf.PI*phase)*weight;
            float angle=key==501?14*arc:key==503?9*Mathf.Sin(phase*2*Mathf.PI):-11*arc;
            shaft.localRotation=Quaternion.AngleAxis(angle*arc,Vector3.forward)*shaft.localRotation;
        }
        authored=shaft.localRotation;
        along=Vector3.Dot(-grip,authored*Vector3.up);
        contact=(1-Mathf.SmoothStep(0,1,Mathf.InverseLerp(.14f,.34f,grip.magnitude)))*Mathf.SmoothStep(0,1,weight/.38f);
        if(key==504){
            var orbitTurn=authored;
            // Keep a shallow arc in front, including the staff's rear tip.
            float arc=Mathf.SmoothStep(0,1,Mathf.InverseLerp(118,138,frame))*
                (1-Mathf.SmoothStep(0,1,Mathf.InverseLerp(138,158,frame)));
            float start=Mathf.SmoothStep(0,1,Mathf.InverseLerp(10,40,frame));
            float reach=Mathf.SmoothStep(0,1,Mathf.InverseLerp(186,205,frame));
            float close=Mathf.SmoothStep(0,1,Mathf.InverseLerp(198,206,frame));
            Vector3 display=new Vector3(.30f-.29f*arc,.99f+.14f*arc,-.49f-.09f*arc);
            display+=new Vector3(.13f*(free.x-.4f),.30f*(free.y-1),.08f*(free.z+.12f))*(1-arc);
            display.y-=.13f*(1-start);
            var baseTurn=Quaternion.Slerp(wandTurns[60],authored,start*(1-reach)*.48f);
            if(frame>=186)baseTurn=Quaternion.Slerp(wandTurns[186],Quaternion.Slerp(wandTurns[Mathf.Max(205,i)],wandTurns[Mathf.Max(205,b)],t),reach);
            authored=shaft.localRotation=baseTurn;
            var nearHand=root.InverseTransformPoint(Bone("手首.R").position);
            Vector3 ready=nearHand+new Vector3(-.085f,.035f,-.12f);
            if(linked)ready-=baseTurn*Vector3.up*(HoldPoint+.03f);
            shaft.localPosition=Vector3.Lerp(display,ready,reach)+Vector3.back*(.21f*4*reach*(1-reach));
            float orbit=Mathf.SmoothStep(0,1,(frame-105)/18f)*Mathf.SmoothStep(0,1,(177-frame)/17f);
            shaft.localPosition=Vector3.Lerp(shaft.localPosition,free,orbit);
            authored=shaft.localRotation=Quaternion.Slerp(authored,orbitTurn,orbit);
            contact=close*Mathf.SmoothStep(0,1,weight/.38f);
            along=-.03f;
        }
        if(linked)along=HoldPoint;
        if(bridge>0){
            size=Mathf.Max(size,Mathf.SmoothStep(0,1,bridge*3));
            contact=key==504&&frame<206?Mathf.Max(contact,bridge):Mathf.Max(contact,Mathf.SmoothStep(0,1,bridge*3));


        }
        // Keep the ornament outside the fingers while the handle materialises.
        float length=Mathf.Lerp(.53f,1,size);
        shaft.localScale=new Vector3(.76f*size,length,.76f*size);
        shaft.gameObject.SetActive(size>.001f);
    }
    // Studio's left weapon socket is the moving seat. It is independent of the right wrist.
    Vector3[] seatPositions;
    Quaternion[] seatRotations;
    Quaternion seatUpright;
    Vector3 seatHome;
    float catchReach,catchLower,catchAlign;
    bool catchingSeat=>wandKey==506&&catchReach>0;
    internal void EquipStaff(float frame,float lead,float weight,float bridge,bool fromHand,bool returnHand,float sustain){
        if(seatPositions==null){
            var data=Resources.Load<TextAsset>("MotionData/Leisure/seat506").bytes;
            int count=data.Length/28;
            seatPositions=new Vector3[count];seatRotations=new Quaternion[count];
            using(var reader=new BinaryReader(new MemoryStream(data))){
                for(int j=0;j<count;j++){
                    seatPositions[j]=new Vector3(reader.ReadSingle(),reader.ReadSingle(),reader.ReadSingle());
                    seatRotations[j]=new Quaternion(reader.ReadSingle(),reader.ReadSingle(),reader.ReadSingle(),reader.ReadSingle()).normalized;
                }
            }
        }
        if(wandKey!=506){
            if(staff==null)staff=new DashStaff(root,dances[SpecialDash]);
            FitHandle();
            seatUpright=fromHand?staff.Shaft.localRotation:Quaternion.identity;
            seatHome=fromHand?staff.Shaft.localPosition:new Vector3(-.405f,1.10f-HoldPoint,-.25f);
            wandKey=506;matchRoll=false;lifting=false;
        }
        var shaft=staff.Shaft;
        int i=Mathf.Min((int)frame,seatPositions.Length-2);
        float t=frame-i;
        var seat=Vector3.Lerp(seatPositions[i],seatPositions[i+1],t);
        var rotation=Quaternion.Slerp(seatRotations[i],seatRotations[i+1],t);
        float time=frame/60f;
        // The socket is already in Studio world space. Rebase once into the
        // moving character, then fit the bearing surface to this costume.
        Vector3 hip=root.InverseTransformPoint((Bone("足D.L").position+Bone("足D.R").position)*.5f);
        var axis=rotation*Vector3.up;
        var front=Vector3.Cross(axis,Vector3.up).normalized;
        var normal=Vector3.Cross(front,axis);
        float Ease(float a,float b,float v)=>Mathf.SmoothStep(0,1,Mathf.InverseLerp(a,b,v));
        float land=Ease(.43f,1.03f,time)*(1-Ease(6.09f,6.59f,time));
        var socket=seat-Quaternion.Inverse(root.localRotation)*root.localPosition;
        // Approach from behind the bent knees, leave behind the skirt before standing.
        float depth=cardigan?.062f:.028f;
        float drop=cardigan?.161f:.107f;
        float alongSeat=Mathf.Clamp(Vector3.Dot(socket-hip,axis),-.13f,.13f);
        var bearing=hip-front*depth-normal*drop+axis*alongSeat;
        var clear=hip-front*(.36f+.08f*Ease(6,6.55f,time))-normal*.165f+axis*alongSeat;
        var floated=Vector3.Lerp(clear,bearing,land);
        float follow=Ease(.29f,.65f,time)*(1-Ease(6.22f,6.74f,time));
        seat=Vector3.Lerp(new Vector3(-.12f,.79f,.415f),floated,follow);
        rotation=Quaternion.Slerp(seatRotations[16],rotation,Ease(0,.30f,time));
        // Unload the pleats vertically before the handle moves behind the hips.
        float unload=Ease(5.88f,6.19f,time)*(1-Ease(6.30f,6.77f,time));
        seat-=normal*(cardigan?.114f:.095f)*unload;
        seat+=Vector3.forward*(cardigan?.11f:.16f)*Ease(6.18f,6.8f,time);
        if(!cardigan&&time>6.12f&&time<7.96f){
            // Retract below the longer coat. Delay the rear sweep until the knees clear.
            float dip=Ease(6.15f,6.54f,time)*(1-Ease(6.82f,7.93f,time));
            float rear=Ease(6.39f,6.92f,time);
            float early=Ease(6.12f,6.3f,time)*(1-rear);
            seat.z=Mathf.Lerp(seat.z,hip.z+.163f,early);
            seat.y=Mathf.Lerp(seat.y,.153f,dip);
            float level=Ease(6.16f,6.52f,time)*(1-Ease(6.84f,7.89f,time));
            var flat=Vector3.ProjectOnPlane(axis,Vector3.up).normalized;
            rotation=Quaternion.Slerp(Quaternion.identity,Quaternion.FromToRotation(axis,flat),level)*rotation;
        }
        float clock=time-lead;
        float depart=fromHand?Ease(-.82f,.27f,clock):1;
        float recover=returnHand?Ease(7.84f,10.05f,time):0;
        float upright=1-depart+recover;
        float arc=4*upright*(1-upright);
        // Lift off the floor before turning. Keep the long tip outside the legs.
        var path=Vector3.Lerp(seat,seatHome,upright)+new Vector3(-.47f,.22f,.39f)*arc;
        float tilt=Ease(.07f,.95f,1-upright);
        authored=Quaternion.Slerp(seatUpright,rotation,tilt);
        if(!fromHand&&!returnHand)authored=rotation;
        if(recover>0){
            // Turn the shaft upright behind the silhouette, then approach the open palm.
            float swing=Ease(7.94f,9.40f,time);
            float side=Ease(7.84f,9.28f,time);
            float approach=Ease(9.04f,10.08f,time);
            var outside=new Vector3(-.675f,seatHome.y+.16f,.38f);
            var ready=seatHome+new Vector3(-.043f,.092f,-.045f);
            path=Vector3.Lerp(Vector3.Lerp(seat,outside,side),ready,approach);
            authored=Quaternion.Slerp(rotation,seatUpright,swing);
        }
        shaft.localPosition=path;shaft.localRotation=authored;
        float size=fromHand?1:Mathf.SmoothStep(0,1,time/.26f);
        if(!returnHand)size*=1-Mathf.SmoothStep(0,1,(time-8.06f)/.55f);
        size*=Mathf.SmoothStep(0,1,(weight+bridge)*4)*Ease(.45f,1,sustain);
        shaft.localScale=new Vector3(.76f,1,.76f)*size;
        shaft.gameObject.SetActive(size>.001f);
        // Use the same world-space cylinder for the coat and its outline.
        var p=shaft.position;
        var dir=shaft.up;
        float hem=Ease(5.85f,6.12f,time)*(1-Ease(6.72f,7.62f,time));
        Shader.SetGlobalVector(SeatBar,new Vector4(p.x,p.y,p.z,cardigan?0:weight*(Mathf.Max(follow,hem)+hem)));
        Shader.SetGlobalVector(SeatAxis,new Vector4(dir.x,dir.y,dir.z,alongSeat));
        // Release before the swing, catch only after the shaft returns upright.
        float release=fromHand?Ease(.65f,1.25f,lead):0;
        catchReach=returnHand?Ease(9.18f,9.98f,time):0;
        catchAlign=returnHand?Ease(9.69f,10.07f,time):0;
        catchLower=returnHand?Ease(10.19f,10.88f,time):0;
        catchReach*=sustain;
        catchAlign*=sustain;
        restBlend=Mathf.Max(release,catchReach);
        contact=Mathf.Max(release,returnHand?Ease(10.01f,10.42f,time)*sustain:0);
        if(restBlend==0)trackingGrip=false;
        along=HoldPoint;
    }
    Vector3[] ferrule;
    Vector3 planted;
    float HoldPoint=>Mathf.Clamp(1.115f+gripStaff.bounds.min.y,-.5f,.225f);
    bool lifting,matchRoll;
    Quaternion outgoing;
    float rollOffset;
    float restBlend;
    float BottomOffset(Transform shaft){
        var m=shaft.localToWorldMatrix;
        float y=float.PositiveInfinity;
        foreach(var v in ferrule)y=Mathf.Min(y,m.MultiplyVector(v).y);
        return y;
    }
    void RestArm(Transform wrist){
        var arm=Bone("腕.R");var elbow=Bone("ひじ.R");
        float time=expression.Leisure.library.StaffTime;
        planted=(Bone("足首D.L").position+Bone("足首D.R").position)*.5f+root.TransformDirection(-.432f,0,-.228f);
        planted.y=LeisureLibrary.IsTeamStaff(wandKey)?0:cuffs.SoleLevel();
        var shoulder=root.InverseTransformPoint(arm.position);
        float lag=Mathf.Sin(time*1.12f-.26f);
        var hold=root.TransformPoint(new Vector3(-.34f+.68f*(shoulder.x+.17f)+.013f*lag,
            1.103f+.008f*Mathf.Sin(time*1.65f),-.197f+.42f*shoulder.z+.011f*lag));
        var direction=(hold+root.TransformDirection(-.012f,0,-.069f)-planted).normalized;
        var tilt=Quaternion.FromToRotation(root.up,direction)*root.rotation;
        // Clear the ground first on lift. On return align the shaft before lowering it.
        float upright=Mathf.SmoothStep(0,1,Mathf.InverseLerp(.015f,.83f,restBlend));
        if(LeisureLibrary.IsTeamStaff(wandKey)){teamRestAxis=direction;upright=0;}
        var localTilt=Quaternion.Inverse(root.rotation)*tilt;
        var swing=Quaternion.FromToRotation(authored*Vector3.up,localTilt*Vector3.up);
        authored=Quaternion.Slerp(Quaternion.identity,swing,upright)*authored;
        if(LeisureLibrary.IsTeamStaff(wandKey))
            authored=Quaternion.Slerp(Quaternion.identity,localTilt,restBlend)*authored;
        // Match the radial ornament as well as the shaft direction at handoff.
        if(matchRoll){
            var align=Quaternion.FromToRotation(outgoing*Vector3.up,authored*Vector3.up);
            rollOffset=Vector3.SignedAngle(authored*Vector3.forward,align*outgoing*Vector3.forward,authored*Vector3.up);
            matchRoll=false;
        }
        if(lifting)authored*=Quaternion.AngleAxis(rollOffset*restBlend,Vector3.up);
        staff.Shaft.localRotation=authored;
        float arc=4*restBlend*(1-restBlend);
        if(wandKey==507||wandKey==511)arc*=Swell(0,.115f);
        if(catchingSeat)hold+=root.TransformDirection(-.042f,.081f,-.045f)*(1-catchLower);
        var goal=Vector3.Lerp(wrist.position,hold,restBlend);
        goal+=root.TransformDirection(-.074f*arc,(lifting?.116f:.095f)*arc,-.065f*arc);
        float sweep=arc*Mathf.SmoothStep(0,1,teamMove*5);
        if(wandKey==508)goal-=root.TransformDirection(.016f,0,.016f)*sweep;
        if(wandKey==509)goal+=root.TransformDirection(-.06f,0,-.08f)*sweep;
        if(catchingSeat)goal-=root.TransformDirection(-.046f,.05f,-.032f)*arc;
        AimElbow(wrist,goal);
    }
    void AimElbow(Transform wrist,Vector3 goal){
        var arm=Bone("腕.R");var elbow=Bone("ひじ.R");
        var old=wrist.rotation;
        float u=(elbow.position-arm.position).magnitude,v=(wrist.position-elbow.position).magnitude;
        var axis=(goal-arm.position).normalized;
        float distance=(goal-arm.position).magnitude;
        float d=Mathf.Clamp(distance,Mathf.Abs(u-v)+.001f,u+v-.0001f);
        if(LeisureLibrary.IsTeamStaff(wandKey)){
            float span=.052f*Mathf.SmoothStep(0,1,restBlend*4);
            float h=u+v+span-distance;
            if(span>1e-5f&&h<2*span)d=u+v-.0001f-Mathf.Max(0,h)*Mathf.Max(0,h)/(4*span);
        }
        var pole=Vector3.ProjectOnPlane(Vector3.Lerp(elbow.position-arm.position,root.TransformDirection(-.17f,-.33f,.2f),restBlend),axis).normalized;
        float x=(d*d+u*u-v*v)/(2*d);
        var target=axis*x+pole*Mathf.Sqrt(Mathf.Max(0,u*u-x*x));
        arm.rotation=Quaternion.FromToRotation(elbow.position-arm.position,target)*arm.rotation;
        elbow.rotation=Quaternion.FromToRotation(wrist.position-elbow.position,arm.position+axis*d-elbow.position)*elbow.rotation;
        wrist.rotation=old;
    }
    float contact,along,gripSign;Quaternion lastGrip;bool trackingGrip;
    Quaternion authored;
    Transform[] digit;

    internal float gripDelta;float gripError;
    float thumbSide=.004f;float pressAngle=.109f,extendAngle=5.25f;
    float handClearance;
    void SeparatePalms(int key){
        var left=Bone("腕.L");var right=Bone("腕.R");
        var side=(left.position-right.position).normalized;
        Vector3 origin=(left.position+right.position)*.5f;
        float contact136=key==136?expression.Leisure.IndexContact:0;
        float Edge(string suffix,float sign){
            float v=Vector3.Dot(Bone("手首"+suffix).position-origin,side)*sign-.033f;
            foreach(var name in (sign>0?leftStops:rightStops)){
                var node=Bone(name);if(!node)continue;
                float radius=name[name.Length-3]=='１'?.014f:.011f;
                v=Mathf.Min(v,Vector3.Dot(node.position-origin,side)*sign-radius);
            }
            return v;
        }
        void Move(string suffix,Vector3 delta){
            var a=Bone("腕"+suffix);var e=Bone("ひじ"+suffix);var h=Bone("手首"+suffix);
            var rot=h.rotation;
            Vector3 target=h.position+delta,axis=(target-a.position).normalized;
            float u=Vector3.Distance(e.position,a.position),v=Vector3.Distance(h.position,e.position);
            float dist=Mathf.Clamp(Vector3.Distance(target,a.position),Mathf.Abs(u-v)+.001f,u+v-.0001f);
            float x=(u*u-v*v+dist*dist)/(2*dist);
            var pole=Vector3.ProjectOnPlane(e.position-a.position,axis).normalized;
            var elbow=axis*x+pole*Mathf.Sqrt(Mathf.Max(0,u*u-x*x));
            a.rotation=Quaternion.FromToRotation(e.position-a.position,elbow)*a.rotation;
            e.rotation=Quaternion.FromToRotation(h.position-e.position,target-e.position)*e.rotation;
            h.rotation=rot;
        }
        if(key!=136){
            var playing=expression.Leisure.library;
            float contactGain=playing.Joining;
            float join=playing.SpeechPlaying?playing.PalmAlignment:key==59?playing.PalmOrientation:contactGain;
            bool press=key==59||cardigan;
            Vector3 axis=Model.right;
            void Align(string suffix){
                Transform h=Bone("手首"+suffix);
                float sign=suffix==".L"?1:-1;
                foreach(var part in sign>0?leftStops:rightStops){
                    var node=Bone(part);
                    if(node&&part[0]!='親')node.localRotation=Quaternion.Slerp(node.localRotation,LibraryBind(node),join);
                }
                var index=Bone("人指１"+suffix);var pinky=Bone("小指１"+suffix);
                var normal=Vector3.Cross(index.position-h.position,pinky.position-h.position).normalized;
                var toward=Vector3.Dot(axis,normal)>0?axis:-axis;
                var direction=(Bone("中指１"+suffix).position-h.position).normalized;
                var straight=(Model.up-Model.forward*(key==59?.12f:.28f)-axis*sign*(press?pressAngle:.068f)).normalized;
                var basis=Quaternion.LookRotation(direction,normal);
                var target=Quaternion.LookRotation(straight,toward);
                h.rotation=Quaternion.Slerp(Quaternion.identity,target*Quaternion.Inverse(basis),join)*h.rotation;
                if(press){
                    var open=Quaternion.AngleAxis(sign*extendAngle*join,Model.forward);
                    foreach(var part in sign>0?leftStops:rightStops){
                        if(part[0]=='親'||part[2]!='１')continue;
                        var finger=Bone(part);
                        if(finger)finger.rotation=Quaternion.Inverse(open)*finger.rotation;
                    }
                }
                void Fold(string a,string b){
                    var joint=Bone(a+suffix);var end=Bone(b+suffix);
                    if(!joint||!end)return;
                    Vector3 bone=end.position-joint.position;
                    Vector3 aim=Vector3.ProjectOnPlane(bone,axis);
                    float lateral=Vector3.Dot(joint.position-h.position,axis)*sign;
                    aim+=axis*sign*Mathf.Clamp((press?thumbSide:-.003f)-lateral,-.009f,.030f);
                    joint.rotation=Quaternion.Slerp(Quaternion.identity,Quaternion.FromToRotation(bone,aim),join)*joint.rotation;
                }
                if(playing.SpeechPlaying&&wandKey==0){
                    var glove=sign>0?speechLeft:speechRight;
                    glove?.Gather(join,press);
                }else{
                    Fold("親指０","親指１");Fold("親指１","親指２");Fold("親指２","親指先");
                }
            }
            Align(".L");Align(".R");
            join=contactGain;
            var l=Bone("手首.L");var r=Bone("手首.R");
            Vector3 offset=Vector3.ProjectOnPlane(r.position-l.position,axis)*(.50f*join);
            float space=ActiveHands.PalmGap(axis);
            if(float.IsInfinity(space))return;
            float push=((press?.00028f:.0009f)-space)*.5f;
            var adjust=axis*(push<0?Mathf.Max(playing.SpeechPlaying||press?-.32f:-.08f,push)*join:Mathf.Min(.10f,push))+offset;
            if(playing.SpeechPlaying||key==59&&playing.ReleasingPalms){
                // Clear the jacket before bringing the thumbs together. Release through
                // the same forward corridor before the forearms can fall onto the yoke.
                var swing=4*join*(1-join);
                var arc=Model.TransformVector(new Vector3(0,.014f,-(key==59?.034f:.042f))*swing);
                Move(".L",arc);Move(".R",arc);
            }
            Move(".L",adjust);Move(".R",-adjust);
            if(playing.SpeechPlaying&&key==59){
                // Both wrists rise together. Leave the palms on their
                // shared plane while dropping the elbows.
                var lift=Model.TransformVector(new Vector3(.006f,.034f,.009f))*playing.PalmAlignment;
                Move(".L",lift);Move(".R",lift);
                UnloadSpeechWrist(".L",playing.PalmAlignment,16,0,0);
                UnloadSpeechWrist(".R",playing.PalmAlignment,15,0,0);
            }
            handClearance=ActiveHands.PalmGap(axis);
            if(press&&join>.8f){
                var trim=axis*((.00028f-handClearance)*.5f*Mathf.SmoothStep(0,1,(join-.8f)/.2f));
                Move(".L",trim);Move(".R",-trim);
                handClearance=ActiveHands.PalmGap(axis);
            }
            if(press)ActiveHands.PressContact(axis,join);
            return;
        }
        // Correct both arms after all torso and wrist layers. The third index joint
        // is proximal to the end of the glove, so leave space for both fingertips.
        if(contact136>0){
            var a=Bone("人指３.L");var b=Bone("人指３.R");
            if(a&&b){
                var beat=expression.Leisure.IndexBeat;
                var delta=a.position-b.position;
                // Soften the approach along the shoulder axis. For an incoming hand
                // do not pull it towards the other one, only ease the stop.
                float distance=Vector3.Dot(delta,side);
                float desired=.035f+beat.x;
                float blend=contact136*Mathf.SmoothStep(0,1,Mathf.InverseLerp(.245f,.080f,delta.magnitude));
                float shortage=desired-distance;
                const float band=.044f;
                float u=Mathf.Clamp01(.5f+.5f*shortage/band);
                float push=shortage>=band?shortage:band*u*u;
                var adjust=Vector3.ClampMagnitude((side*push-Vector3.ProjectOnPlane(delta,side))*.5f,.079f)*blend;
                var lift=Model.up*(beat.y*blend);
                Move(".L",lift+adjust);Move(".R",lift-adjust);
            }
        }
        float gap=Mathf.Lerp(.014f,.008f,contact136);
        handClearance=Edge(".L",1)+Edge(".R",-1);
        if(handClearance<gap){
            Vector3 change=side*Mathf.Min(.095f,(gap-handClearance)*.5f);
            Move(".L",change);Move(".R",-change);
        }
        // Joint positions include neither the length of the fingertip
        // nor the glove thickness. Keep a real gap on both skins. The
        // approach opens freely; seat only the valleys of each tap.
        if(contact136>.15f){
            var beat=expression.Leisure.IndexBeat;
            float close=Curve((contact136-.15f)/.71f)*Curve((.013f-beat.x)/.012f);
            var tipL=Bone("人指３.L");var tipR=Bone("人指３.R");
            if(close>.0001f&&tipL&&tipR){
                var middle=(tipL.position+tipR.position)*.5f;
                float unit=Model.TransformVector(Vector3.right).magnitude;
                var hands=Gloves;
                float sep=Mathf.Max(hands.Separation(SpeechSurface.Part.Left,hands,SpeechSurface.Part.Right,middle,side),
                                    hands.Separation(SpeechSurface.Part.Right,hands,SpeechSurface.Part.Left,middle,-side));
                float adjust=Mathf.Clamp(sep+.00135f*unit,-.0085f*unit,.0035f*unit);
                float settle=close*Curve((sep/unit+.022f)/.010f)*.5f;
                Move(".L",side*(adjust*settle));Move(".R",-side*(adjust*settle));
            }
        }
        handClearance=Edge(".L",1)+Edge(".R",-1);
    }
    static readonly string[] fingerStops={"親指０","親指１","親指２","人指１","人指２","人指３","人指先","中指１","中指２","中指３","中指先","薬指１","薬指２","薬指３","薬指先","小指１","小指２","小指３","小指先"};
    static readonly string[] leftStops=System.Array.ConvertAll(fingerStops,s=>s+".L"),rightStops=System.Array.ConvertAll(fingerStops,s=>s+".R");
    // Resolve against the posed character after the sleeve pass. Keep both
    // bone lengths and wrist orientation, bending in the existing elbow plane.
    void PlaceSpeechHand(string side,Vector3 delta,float gain,bool transport=false){
        var upper=Bone("腕"+side);var elbow=Bone("ひじ"+side);var wrist=Bone("手首"+side);
        if(!upper||!elbow||!wrist||gain<=0)return;
        Vector3 a=upper.position,b=elbow.position,c=wrist.position;
        Vector3 axis=c+delta*gain-a;
        float u=(b-a).magnitude,v=(c-b).magnitude;
        if(axis.sqrMagnitude<.000001f||u<.0001f||v<.0001f)return;
        float ceiling=(u+v)*.998f;
        float d=Mathf.Clamp(axis.magnitude,Mathf.Abs(u-v)+.001f,ceiling);
        // Smoothly absorb the last few centimetres of reach. A hard cap
        // makes the elbow snap as a hand leaves the hip.
        if(nearAction==49||nearAction==24||nearAction==25||wandKey==507||wandKey==508||wandKey==509||wandKey==511){
            float width=Mathf.Min(wandKey==507?.026f:.052f,(u+v)*.118f)*Mathf.SmoothStep(0,1,gain/.55f);
            float h=ceiling+width-axis.magnitude;
            if(width>.0001f&&h<2*width)d=ceiling-Mathf.Max(0,h)*Mathf.Max(0,h)/(4*width);
        }
        axis.Normalize();
        // Transport the elbow plane when the wrist has far to travel.
        var pole=transport?Quaternion.FromToRotation(c-a,axis)*Vector3.ProjectOnPlane(b-a,c-a):
            Vector3.ProjectOnPlane(b-a,axis);
        if(pole.sqrMagnitude<1e-8f)return;
        float along=(u*u-v*v+d*d)/(2*d);
        var hinge=axis*along+pole.normalized*Mathf.Sqrt(Mathf.Max(0,u*u-along*along));
        var old=wrist.rotation;
        upper.rotation=Quaternion.FromToRotation(b-a,hinge)*upper.rotation;
        elbow.rotation=Quaternion.FromToRotation(wrist.position-elbow.position,a+axis*d-elbow.position)*elbow.rotation;
        wrist.rotation=old;
    }
    // Work in the current head frame. Approach gradually, keep the palm
    // outside the cheek, and let the original motion release the fingers.
    void FitFaceHand(int key){
        var idle=expression.Leisure;
        string side=".R";
        float w=key==0?idle.CoverGain(out side):idle.library.TouchWeight(key);
        if(w<=.001f)return;
        var h=Bone("頭");var a=Bone("ear_base_R_a_01_jnt");var b=Bone("ear_base_L_a_01_jnt");
        var pad=Bone("中指２"+side);var tip=Bone("中指先"+side);
        if(!a||!b||!pad||!tip||!h)return;
        Vector3 lateral=(b.position-a.position).normalized;
        Vector3 front=Vector3.Cross(Model.up,lateral).normalized;
        if(front.sqrMagnitude<.99f)return;
        float scale=Model.TransformVector(Vector3.right).magnitude;
        Vector3 from=Vector3.Lerp(pad.position,tip.position,key==0?.72f:.15f);
        float x=key==65?-.104f:key==124?-.096f:key==147?-.069f:0;
        float y=key==65?.070f:key==124?-.012f:key==147?-.043f:-.012f;
        float z=key==65?.087f:key==124?.105f:key==147?.154f:.164f;
        Vector3 goal=h.position+scale*(x*lateral+y*Model.up+z*front);
        Vector3 diff=goal-from;
        float limit=key==0?.090f:key==65?.073f:.036f;
        // A rigid length clamp caused a distinct kick on the frame
        // the tip reached the mouth. Blend both slopes across the
        // last part of the approach, including the return trip.
        if(key==0){
            float distance=diff.magnitude;
            float radius=scale*limit;
            float shoulder=radius*.57f;
            if(distance>radius-shoulder&&shoulder>.00001f){
                float remaining=Mathf.Max(0,radius+shoulder-distance);
                diff*=(radius-remaining*remaining/(4*shoulder))/distance;
            }
        }else diff=Vector3.ClampMagnitude(diff,scale*limit);
        PlaceSpeechHand(side,diff,w*(key==0?.84f:.72f));
        if(key==124){
            PlaceSpeechHand(side,h.TransformDirection(.019f,-.011f,-.007f),w);
            if(idle.library.SpeechPlaying){
                UnloadSpeechWrist(".R",w,27f,19f,.86f);
                // Keep the supporting palm on the cheekbone and remove the
                // index from the pupil rather than moving the eye itself.
                var wrist=Bone("手首.R");
                wrist.rotation=Quaternion.AngleAxis(3.4f*w,Model.forward)*wrist.rotation;
                speechRight?.AngleCheek(Model.forward,h.right,w,cardigan);
            }
            var support=h.TransformDirection(-.65f,-.13f,-.74f);
            SeatGlove(SpeechSurface.Part.Right,SpeechSurface.Part.Face,support,w,.003f,.016f,.014f);
        }
        if(key==65)PlaceSpeechHand(side,h.TransformDirection(-.018f,.002f,-.013f),w);
        if(key==147)PlaceSpeechHand(side,h.TransformDirection(-.005f,0,.022f),w);
    }
    // A small capsule around the wrist strap and its raised edge. Correct
    // phalanges, not the grip anchor; preserve lengths and cap joint travel.
    static void ClearWristTrim(Transform joint,Transform end,Vector3 center,Vector3 axis,float radius,float weight){
        if(!joint||!end)return;
        var offset=end.position-center;
        float axial=Vector3.Dot(axis,offset);
        var radial=offset-axis*axial;
        float r=radial.magnitude;
        if(r<.0001f||r>=radius)return;
        // The cuff rim has a rounded lip. The old planar end cap could turn
        // a fingertip by 24 degrees as soon as it entered the capsule.
        weight*=Mathf.SmoothStep(0,1,(.069f-axial)/.032f)*Mathf.SmoothStep(0,1,(axial+.089f)/.034f);
        if(weight<=0)return;
        var limb=end.position-joint.position;
        var desired=limb+radial*((radius-r)/r);
        var turn=Quaternion.RotateTowards(Quaternion.identity,Quaternion.FromToRotation(limb,desired),16);
        weight*=Mathf.SmoothStep(0,1,(radius-r)/.009f);
        joint.rotation=Quaternion.Slerp(Quaternion.identity,turn,weight)*joint.rotation;
    }
    // The crossing order is authored. Keep it through the return instead
    // of letting a nearest-finger switch flip which glove is in front.
    void SetThumbPad(string side,Vector3 drift,float weight){
        var baseJoint=Bone("親指０"+side);var end=Bone("親指先"+side);
        if(!baseJoint||!end||weight<=0)return;
        var ray=end.position-baseJoint.position;
        var turn=Quaternion.FromToRotation(ray,ray+drift);
        baseJoint.rotation=Quaternion.Slerp(Quaternion.identity,
            Quaternion.RotateTowards(Quaternion.identity,turn,16f),weight)*baseJoint.rotation;
    }
    void SeparateLinkedGloves(int key,float w){
        var l=Bone("手首.L");var r=Bone("手首.R");
        if(!l||!r)return;
        if(key==62){
            float f=expression.Leisure.library.SpokenFrame;
            // The two gloves cross before opening. Stagger them in depth on
            // approach, then let them almost meet in front of the mouth.
            float pass=1-Curve((f-26)/14)*Curve((186-f)/14);
            float crossing=expression.Leisure.library.ReleasingContact?
                Curve((1-expression.Leisure.library.SpokenGain)/(cardigan?.152f:.12f)):0;
            float cuff=cardigan?Curve((f-156)/19)*Curve((207-f)/19):0;
            // A mid-laugh interruption brings the left fingertips past the
            // thicker bracelet before the regular sleeve release starts.
            float extra=cardigan?.021f*Curve((192-f)/18):0;
            var arc=Model.forward*(.014f+.046f*pass+(.038f+extra)*crossing+.0045f*cuff);
            PlaceSpeechHand(".R",-arc*.81f,w);PlaceSpeechHand(".L",arc*.19f,w);
            // The wrist mesh includes the watch and the glove. During a
            // release use their combined silhouette and stop seeking contact.
            bool parting=cardigan&&expression.Leisure.library.ReleasingContact;
            var obstacle=parting?SpeechSurface.Part.RightCuff:SpeechSurface.Part.Right;
            SeatGlove(SpeechSurface.Part.Left,obstacle,Model.forward,w,parting?.0040f:.0016f,parting?0:.002f,.048f,1);
            return;
        }
    }
    void FitSpeechContact(int key){
        var motion=expression.Leisure.library;
        float w=key==175&&expression.Leisure.Reflected?motion.MirroredTouch:motion.TouchWeight(key);
        if(w<=0)return;
        var right=Bone("手首.R");var elbow=Bone("ひじ.R");
        if(!right||!elbow)return;
        if(key==62){
            SeparateLinkedGloves(key,w);
            return;
        }
        if(key==114){
            var h=Bone("頭");var tip=Bone("人指３.R");var baseFinger=Bone("人指２.R");
            if(!h||!tip||!baseFinger)return;
            // Stay on the near side of the nose; slide across it, never in.
            var pointOnNose=h.position+h.TransformDirection(-.015f+motion.TouchSweep,.006f+motion.TouchSlide,-.0985f)*Model.TransformVector(Vector3.right).magnitude;
            var near=Bone("人差指先.R")?.position??tip.position;
            var slide=pointOnNose-near;
            float distance=slide.magnitude;
            if(motion.ReleasingContact&&distance>.035f){
                float spare=.075f;
                slide*= (.035f+spare*(1-Mathf.Exp(-((distance-.035f)/spare))))/distance;
            }
            PlaceSpeechHand(".R",Vector3.ClampMagnitude(slide,.105f),w,motion.ReleasingContact);
            SeatGlove(SpeechSurface.Part.Index,SpeechSurface.Part.Face,h.TransformDirection(-.11f,0,-1),w,.0023f,.0185f,.012f);
            // Keep the thumb on the outside of the collar as the index
            // arrives. The contact point on the nose stays on its path.
            SetThumbPad(".R",h.TransformDirection(-.002f,-.001f,-.012f),Curve(w));
            return;
        }
        if(key==175){
            var ear=Bone("ear_base_R_a_01_jnt");var end=Bone("ear_base_R_a_02_jnt");
            var finger=Bone("人指３.R");var middle=Bone("中指先.R");
            if(!ear||!end||!finger||!middle)return;
            var lane=end.position-ear.position;
            if(lane.sqrMagnitude<1e-8f)return;
            // Scratch along the front edge, varying the tangent, never the depth.
            var ahead=Vector3.ProjectOnPlane(Bone("頭").TransformDirection(-.010f,0,-.027f),lane).normalized*(cardigan?.0468f:.0454f);
            var target=ear.position+1.05f*lane+ahead+lane.normalized*motion.TouchSlide;
            right.rotation=Quaternion.AngleAxis(-18*w,Model.forward)*right.rotation;
            var pad=Vector3.Lerp(finger.position,middle.position,.62f);
            PlaceSpeechHand(".R",target-pad,w);
            if(!physicsOn&&!expression.Leisure.Reflected)FinishEarTouch();
            return;
        }
        var baseL=Bone("中指１.L");var next=Bone("中指２.L");var left=Bone("手首.L");
        if(!baseL||!left||!next)return;
        Vector3 axis=(right.position-elbow.position).normalized;
        bool clasp=key==117;
        if(!clasp){
            var h=Bone("頭");
            PlaceSpeechHand(".R",h.TransformDirection(-.017f,-.014f,cardigan?.038f:.027f),w);
            SeatGlove(SpeechSurface.Part.Right,SpeechSurface.Part.Face,h.TransformDirection(0,-.5f,-.87f),w,.0026f,cardigan?.013f:.0225f,.020f);
            // The thumb tip points into the upright metal collar during
            // the chin turn. Move only its base, leaving the supporting
            // fingers against the jaw even on the wide variation.
            if(!cardigan)SetThumbPad(".R",Model.TransformDirection(-.003f,-.004f,-.011f),Curve(w));
            axis=(right.position-elbow.position).normalized;
        }
        var lower=Vector3.ProjectOnPlane(-Model.up,axis).normalized;
        var outwards=Vector3.ProjectOnPlane(-Model.forward,axis).normalized;
        // Normalising the two projections separately can make them cancel
        // as the forearm passes vertical. Prefer a fixed approach until it settles.
        Vector3 approach=(-Model.up-Model.forward*(clasp?1.04f:.64f)).normalized;
        var normal=(approach-axis*(Vector3.Dot(approach,axis)*.91f)).normalized;
        float radius=cardigan?(clasp?.053f:.073f):(clasp?.054f:.069f);
        // Grip on the hand side of the wrist seam, clear of the forearm plate.
        float seat=cardigan?.028f:.032f;
        var point=clasp?right.position+seat*axis:elbow.position+.054f*axis;
        var padL=clasp?Vector3.Lerp(baseL.position,next.position,.58f):Vector3.Lerp(baseL.position,next.position,.28f);
        var delta=point+normal*radius-padL;
        // Share the reach between both arms so the left shoulder stays loose.
        if(clasp){
            PlaceSpeechHand(".R",-delta*.25f,w);
            axis=(right.position-elbow.position).normalized;
            normal=(approach-axis*(Vector3.Dot(approach,axis)*.94f)).normalized;
            point=right.position+seat*axis;
            delta=point+normal*radius-padL;
        }
        if(!clasp)delta+=Model.TransformVector(cardigan?new Vector3(.009f,-.040f,-.020f):new Vector3(.004f,-.071f,-.041f));
        else{
            float glide=4*w*(1-w);
            delta+=normal*(.088f*glide+.003f+.0065f*(1-Curve((motion.SpokenFrame-51)/13)));
            if(!cardigan)delta+=.004f*(normal-Vector3.Cross(normal,axis).normalized);
            if(motion.ReleasingContact){
                // The thumb has to leave on the distal side of the cuff
                // before the forearms rotate apart. Fade the extra reach
                // back out as soon as the wrist becomes free.
                float lift=Curve(motion.ContactReleaseAge/.14f)*Curve((1-w)/.105f)*Curve((w-.38f)/.49f);
                delta+=(normal*.016f+axis*.012f)*lift;
            }
        }
        if(!clasp)delta+=Model.TransformVector(new Vector3(0,-.083f,-.091f)*(4*w*(1-w)+.38f*(1-Curve((motion.SpokenFrame-40)/10))));
        if(w<.999f){
            float cap=motion.ReleasingContact?.38f:Mathf.Lerp(.213f,.43f,Curve((w-.26f)/.69f));
            float span=delta.magnitude;
            float slim=clasp?.072f:.116f;
            float edge=Mathf.Max(0,cap+slim-span);
            float eased=span<cap-slim?span:cap-edge*edge/(4*slim);
            if(span>.0001f)delta*=Mathf.Lerp(eased/span,1,Curve((w-.43f)/.43f));
        }
        PlaceSpeechHand(".L",delta,w);
        float pass=4*w*(1-w);
        if(!cardigan){
            // Guide the thumb clear before the palm bears the load.
            // Follow the unscaled source cursor so the clearance doesn't
            // disappear early if the line length changes.
            float frame=motion.SpokenFrame;
            float contact=Curve((frame-31)/10)*(1-Curve((frame-47)/11));
            Vector3 guide=clasp?new Vector3(.011f,.009f,-.005f):new Vector3(.006f,-.009f,-.007f);
            PlaceSpeechHand(".L",Model.TransformVector(guide),contact*w,true);
        }
        if(clasp)SetThumbPad(".L",normal*.016f,Curve(w)*Mathf.Lerp(.50f,1,pass));
        else SetThumbPad(".L",Model.TransformDirection(0,-.018f,-.003f),Curve(w));
        if(!clasp){
            // The proximal palm supports the elbow. Wrap the fingertips on
            // the outside of the sleeve rather than pulling the whole hand.
            float sleeve=cardigan?.057f:.051f;
            var end=Bone("中指３.L");
            ClearWristTrim(Bone("人指２.L"),Bone("人指３.L"),elbow.position,axis,sleeve,w);
            ClearWristTrim(next,end,elbow.position,axis,sleeve,w);
            ClearWristTrim(end,Bone("中指先.L"),elbow.position,axis,sleeve,w);
            ClearWristTrim(Bone("薬指２.L"),Bone("薬指３.L"),elbow.position,axis,sleeve,w*.32f);
            if(!expression.Leisure.Reflected)SeatGlove(SpeechSurface.Part.Left,SpeechSurface.Part.RightElbow,Model.TransformDirection(.09f,-1,-.54f),w,cardigan?.003f:.0043f,.021f,.040f,1);
        }
        if(clasp){
            float clearance=cardigan?.037f:.039f;
            var distal=Bone("中指３.L");
            ClearWristTrim(Bone("人指２.L"),Bone("人指３.L"),right.position,axis,clearance,w);
            ClearWristTrim(next,distal,right.position,axis,clearance,w);
            ClearWristTrim(distal,Bone("中指先.L"),right.position,axis,clearance+.002f,w);
            ClearWristTrim(Bone("薬指２.L"),Bone("薬指３.L"),right.position,axis,clearance,w);
            if(!expression.Leisure.Reflected)SeatGlove(SpeechSurface.Part.Left,SpeechSurface.Part.RightCuff,normal+axis*.78f,w,cardigan?.0037f:.0030f,.0055f,.032f,1);
        }
    }
    void FitGrip(){
        var idle=expression?.Leisure;
        if(wandKey!=0||idle==null||!idle.Reflected){FitSourceGrip();return;}
        // Keep outfit-specific resting clearance on the actual garment.
        ProtectRestingSleeves(idle);
        // Solve authored palm pairs, face touches and hand-on-wrist constraints
        // in their original anatomical frame. Restore before spring simulation.
        idle.SwapContactPose();
        try{FitSourceGrip();}
        finally{idle.SwapContactPose();}
        SeatReflectedGlove(idle.library);
        if(!physicsOn&&idle.library.Key==175)FinishEarTouch();
    }
    void FitSourceGrip(){
        int gesture=expression?.Leisure.library.Key??0;
        ProtectSpeechPose(gesture);
        if(wandKey==0&&expression!=null)EaseSpeechDigits(gesture);
        if(wandKey==0&&gesture==616&&expression.Leisure.library.SpeechPlaying)
            UnloadSpeechWrist(".R",expression.Leisure.library.SpokenGain,25f,18f,.92f);
        if(wandKey==0&&expression!=null)FitFaceHand(gesture==65||gesture==124||gesture==147?gesture:0);
        if(wandKey==0&&(gesture==62||gesture==114||gesture==117||gesture==175||gesture==178))FitSpeechContact(gesture);
        if(gesture!=59&&!(cardigan&&gesture==105))ActiveHands.ReleaseContact();
        if(gesture==59||gesture==105||gesture==136)SeparatePalms(gesture);
        if(wandKey==0){trackingGrip=false;return;}if(contact<=0&&!catchingSeat&&wandKey!=511&&wandKey!=507){lastGrip=Bone("手首.R").rotation;trackingGrip=true;return;}
        var wrist=Bone("手首.R");var shaft=staff.Shaft;
        if(restBlend>0)RestArm(wrist);
        if(digit==null){
            digit=new Transform[12];int n=0;
            foreach(string part in new[]{"人指","中指","薬指","小指"})
                foreach(char j in "１２３")digit[n++]=Bone(part+j+".R");
        }
        var across=(digit[9].position-digit[0].position).normalized;
        var forward=(digit[3].position-wrist.position).normalized;
        var normal=Vector3.Cross(across,forward).normalized;
        var target=root.rotation*authored*Vector3.up;
        // A relaxed glove can face either side of vertical when a solo
        // preview starts. Keep the thumb toward the finial on both routes.
        if(wandKey==507||wandKey==508||wandKey==511)gripSign=-1;
        else if(gripSign==0)gripSign=Vector3.Dot(across,target)<0?-1:1;
        target*=gripSign;
        var adjust=Quaternion.RotateTowards(Quaternion.identity,Quaternion.FromToRotation(across,target),72f*contact);
        if(restBlend>0){
            var restPalm=Quaternion.LookRotation(root.TransformDirection(-.13f,0,-1),target)*Quaternion.Inverse(Quaternion.LookRotation(forward,across));
            adjust=Quaternion.Slerp(adjust,restPalm,wandKey==511?restBlend*(1-Swell(.25f,.68f)):restBlend);
        }
        if(wandKey==509){
            float path=Swell(.034f,.964f);
            var guide=root.TransformDirection(Vector3.Slerp(new Vector3(-.13f,0,-1),new Vector3(-.13f,-1,.38f),path));
            var wrap=Quaternion.LookRotation(target,guide)*Quaternion.Inverse(Quaternion.LookRotation(across,forward));
            adjust=Quaternion.Slerp(adjust,wrap,Swell(.013f,.33f));
        }
        if(trackingGrip){
            var aim=adjust*wrist.rotation;
            float limit=Mathf.Lerp(390,295,Mathf.SmoothStep(0,1,restBlend*3));
            var next=Quaternion.RotateTowards(lastGrip,aim,Mathf.Clamp(gripDelta*limit,1.5f,21f));
            adjust=next*Quaternion.Inverse(wrist.rotation);
        }
        wrist.rotation=adjust*wrist.rotation;lastGrip=wrist.rotation;trackingGrip=true;
        across=adjust*across;normal=adjust*normal;forward=Vector3.Cross(normal,across);
        var centre=(digit[3].position+digit[6].position)*.5f+normal*.0235f-forward*.002f;
        var axis=across*gripSign;
        var turn=Quaternion.FromToRotation(root.rotation*authored*Vector3.up,axis)*root.rotation*authored;
        shaft.rotation=LeisureLibrary.IsTeamStaff(wandKey)?root.rotation*authored:Quaternion.RotateTowards(root.rotation*authored,turn,contact*12*(1-restBlend));
        if(restBlend>0){
            // Keep a constant point on the handle in the palm while pivoting about the ferrule.
            float lockWeight=Mathf.SmoothStep(0,1,Mathf.InverseLerp(.47f,.985f,restBlend));

            float height=-BottomOffset(shaft);
            // When the staff disappears the visual scale shrinks. Keep
            // its handle at full length for the wrist until it is released.
            if((catchingSeat||wandKey==507||wandKey==508||wandKey==511)&&shaft.localScale.y<.9999f){
                var basis=shaft.parent.localToWorldMatrix*Matrix4x4.TRS(Vector3.zero,shaft.localRotation,new Vector3(.76f,1,.76f));
                height=float.NegativeInfinity;
                foreach(var vertex in ferrule)height=Mathf.Max(height,-basis.MultiplyVector(vertex).y);
            }
            float grip=HoldPoint;
            var seated=planted+shaft.up*(height/Mathf.Max(.8f,shaft.up.y)+grip);
            float rise=Mathf.SmoothStep(0,1,Mathf.InverseLerp(.985f,.65f,restBlend));
            if(catchingSeat)
                seated+=root.TransformDirection(-.043f,.092f,-.045f)*(1-catchLower);
            else seated+=root.up*((lifting?.11f:.085f)*rise);
            if(LeisureLibrary.IsTeamStaff(wandKey)){
                // The ground pivot stops pulling on the wrist once the staff
                // clears the floor. The moving shaft no longer defines the goal.
                lockWeight=Mathf.SmoothStep(0,1,(restBlend-.51f)/.47f);
                float h=1.115f;
                float held=height/Mathf.Max(.8f,shaft.up.y)+HoldPoint;
                seated=planted+teamRestAxis*Mathf.Lerp(held,h,Mathf.SmoothStep(0,1,(1-restBlend)*8));
                if(wandKey==507||wandKey==511){
                    float start=Mathf.SmoothStep(0,1,Mathf.InverseLerp(.33f,.99f,restBlend));
                    lockWeight=Mathf.Lerp(start,lockWeight,Swell(0,.156f));
                    seated=Vector3.Lerp(planted+teamRestAxis*held,seated,Swell(0,.12f));
                }
    var raised=planted+root.TransformDirection(.052f,h+.046f,-.058f);
                seated=Vector3.Lerp(seated,raised,Mathf.SmoothStep(0,1,(1-restBlend)*5)*((wandKey==507||wandKey==511)?Swell(0,.142f):1));
            }
            var old=wrist.position;
            var correction=Vector3.ClampMagnitude(seated-centre,.30f)*lockWeight;
            float floor=planted.y+height+shaft.up.y*grip;
            float floorGuard=LeisureLibrary.IsTeamStaff(wandKey)?Mathf.SmoothStep(0,1,(restBlend-.46f)/.41f):wandKey==506?Mathf.SmoothStep(0,1,restBlend):1;
            if(LeisureLibrary.IsTeamStaff(wandKey))floor=planted.y+height+shaft.up.y*along;
            correction.y=Mathf.Lerp(correction.y,Mathf.Max(correction.y,floor-centre.y),floorGuard);
            AimElbow(wrist,old+correction);
            centre+=wrist.position-old;
            float grounded=(centre.y-planted.y-height)/Mathf.Max(.8f,shaft.up.y);
            if(wandKey!=507&&wandKey!=508&&wandKey!=511&&shaft.up.y>.8f)along=Mathf.Lerp(along,Mathf.Min(along,grounded),floorGuard);
        }
        if(wandKey==509&&teamMove>.01f){
            // Keep the finial clear of the hem during the turn.
            float u=teamMove;
            float f=Mathf.SmoothStep(0,1,Mathf.InverseLerp(.33f,.9f,u));
            var delta=new Vector3(-.106f,.026f,-.157f)*f;
            Vector3 old=wrist.position;
            PlaceSpeechHand(".R",root.TransformDirection(delta),contact,true);
            centre+=wrist.position-old;
        }
        if(wandKey==507||wandKey==508||wandKey==511){
            if(wandKey==508)SideGrip(shaft);else CarryGrip(shaft);
            across=(digit[9].position-digit[0].position).normalized;
            forward=(digit[3].position-wrist.position).normalized;
            normal=Vector3.Cross(across,forward).normalized;
            centre=(digit[3].position+digit[6].position)*.5f+normal*.0235f-forward*.002f;
        }
        float lockGrip=wandKey==507?1-Swell(.224f,.334f)+Swell(.708f,.805f):wandKey==511?(lifting?1-Swell(.251f,.373f)+Swell(.666f,.79f):1):catchingSeat?catchAlign:contact;
        shaft.position=Vector3.Lerp(shaft.position,centre-shaft.up*(along*shaft.localScale.y),lockGrip);
        if(wandKey==511&&!cardigan){
            // Set the coat contact plane from the final shaft after IK.
            var seatCentre=shaft.position;var seatAxis=shaft.up;
            float level=Vector3.Dot(seatCentre-HipCentre,seatAxis);
            float seatWeight=2*Swell(.361f,.547f);
            Shader.SetGlobalVector(SeatBar,new Vector4(seatCentre.x,seatCentre.y,seatCentre.z,seatWeight));
            Shader.SetGlobalVector(SeatAxis,new Vector4(seatAxis.x,seatAxis.y,seatAxis.z,level));
        }
        if(wandKey==507)SecondGrip(shaft,lifting?Swell(.377f,.835f):Swell(.462f,.859f));
        if(contact>.995f)gripError=Mathf.Max(gripError,Vector3.Cross(centre-shaft.position,shaft.up).magnitude);
        // The hand rests on the horizontal bar. As the feet come down,
        // the middle and ring fingers take its weight before the thumb locks.
        float carry=wandKey!=511?1:1-(lifting?Swell(.62f,.956f):Swell(.338f,.793f));
        for(int i=0;i<12;i++){
            var node=digit[i];var prev=node.localRotation;
            node.localRotation=LibraryBind(node);
            float angle=gripFlex[i];
            node.rotation=Quaternion.AngleAxis(angle,across)*node.rotation;
            float curl=contact;
            // Let the palm bear her weight. Thumb and fingers firm up
            // separately only when the shaft must support its own weight.
            if(wandKey==511){
                float first=i<3?.34f:i<6?.48f:i<9?.43f:.37f;
                float delay=i<3?.17f:i<6?0:i<9?.038f:.102f;
                curl*=Mathf.Lerp(first,1,Mathf.InverseLerp(delay,1,carry));
            }
            if(catchingSeat||wandKey==511||wandKey==507){
                // Open on approach, wrap middle and ring first, then secure the thumb.
                float start=(i/3==0?.14f:i/3==3?.09f:0)+.045f*(i%3);
                curl=Mathf.SmoothStep(0,1,Mathf.InverseLerp(start,.83f+.65f*start,curl));
                prev=Quaternion.Slerp(prev,LibraryBind(node),(wandKey==511||wandKey==507?1:catchReach)*(1-curl)*.76f);
            }
            node.localRotation=Quaternion.Slerp(prev,node.localRotation,curl);
        }
        // Oppose the thumb from the palm side, outside the handle cylinder.
        void Oppose(Transform joint,Transform end,Vector3 direction){
            var turnTo=Quaternion.FromToRotation(end.position-joint.position,direction);
            float oppose=catchingSeat||wandKey==511||wandKey==507?Mathf.SmoothStep(0,1,Mathf.InverseLerp(.21f,1,contact)):contact;
            if(wandKey==511)oppose*=Mathf.Lerp(.54f,1,Mathf.SmoothStep(0,1,Mathf.InverseLerp(.26f,1,carry)));
            joint.rotation=Quaternion.Slerp(Quaternion.identity,turnTo,oppose)*joint.rotation;
        }
        var baseJoint=Bone("親指０.R");var thumb=Bone("親指１.R");
        var tip=Bone("親指２.R");
        Oppose(baseJoint,thumb,-22*across+8*forward+15*normal);
        Oppose(thumb,tip,4*across+26*forward+10*normal);
        Oppose(tip,Bone("親指先.R"),11*across+24*forward+6*normal);
    }
    // Shared pearl and swept vanes. One marker in the team view, three in the weapon view.
    Transform[] staffLights;
    Vector3[][] staffLightPath;
    Quaternion[] staffLightTurn;
    void MakeStaffLights(){
        using var file=new BinaryReader(new MemoryStream(MotionSource.Read("Leisure/staffCompanions")));
        int count=file.ReadInt32(),indexCount=file.ReadInt32();
        var pos=new Vector3[count];var normals=new Vector3[count];var tex=new Vector2[count];
        Vector3 ReadPoint()=>new Vector3(file.ReadSingle(),file.ReadSingle(),file.ReadSingle());
        for(int i=0;i<count;i++){
            pos[i]=ReadPoint();normals[i]=ReadPoint();
            tex[i]=new Vector2(file.ReadSingle(),file.ReadSingle());
        }
        var indices=new int[indexCount];
        for(int j=0;j<indexCount;j++)indices[j]=file.ReadUInt16();
        var mesh=new Mesh{name="Pearl courier",vertices=pos,normals=normals,uv=tex,triangles=indices};
        mesh.RecalculateBounds();
        staffLightPath=new Vector3[4][];
        staffLightTurn=new Quaternion[4];
        for(int j=0;j<4;j++){
            var path=staffLightPath[j]=new Vector3[file.ReadInt32()];
            staffLightTurn[j]=new Quaternion(file.ReadSingle(),file.ReadSingle(),file.ReadSingle(),file.ReadSingle()).normalized;
            for(int i=0;i<path.Length;i++)path[i]=ReadPoint();
        }
        Texture2D Palette(bool linear,params Color32[] samples){
            var map=new Texture2D(samples.Length,1,TextureFormat.RGBA32,false,linear){
                filterMode=FilterMode.Point,wrapMode=TextureWrapMode.Clamp
            };
            map.SetPixels32(samples);map.Apply(false,true);return map;
        }
        Color32 RGB(int color)=>new Color32((byte)(color>>16),(byte)(color>>8),(byte)color,255);
        var material=new Material(Resources.Load<Shader>("PetToon")){name="Pearl courier"};
        material.mainTexture=Palette(false,RGB(0xfafbf7),RGB(0x202431),RGB(0xc6d3de),RGB(0x536278),RGB(0xff3928),RGB(0xe7ecf1));
        material.SetTexture("_Mask",Palette(true,RGB(0x71ffc1),RGB(0xb1ff6b),RGB(0xe1ffca),RGB(0xcaff81),RGB(0x00ff00),RGB(0xe3ffdd)));
        material.SetTexture("_Accent",Palette(false,RGB(0),RGB(0),RGB(0),RGB(0),RGB(0xff1d12),RGB(0)));
        material.SetFloat("_Surface",6);material.SetFloat("_Ink",.00055f);material.SetFloat("_Cull",2);
        staffLights=new Transform[3];
        for(int i=0;i<3;i++){
            var item=new GameObject("Staff pearl "+i);
            item.SetActive(false);item.layer=root.gameObject.layer;
            staffLights[i]=item.transform;item.transform.SetParent(root,false);
            item.AddComponent<MeshFilter>().sharedMesh=mesh;
            item.AddComponent<MeshRenderer>().sharedMaterial=material;
        }
    }
    void HideStaffCompanions(){
        if(staffLights==null)return;
        foreach(var t in staffLights)if(t.gameObject.activeSelf)t.gameObject.SetActive(false);
    }
    void StaffCompanions(int key,float frame,float weight){
        if((key!=507&&key!=511)||weight<.001f){HideStaffCompanions();return;}
        if(staffLights==null)MakeStaffLights();
        for(int i=0;i<3;i++){
            var t=staffLights[i];
            float blend=Mathf.SmoothStep(0,1,Mathf.InverseLerp(.1f+.045f*i,.85f+.045f*i,weight));
            bool visible=(i==0||key==511)&&blend>.001f;
            if(t.gameObject.activeSelf!=visible)t.gameObject.SetActive(visible);
            if(!visible)continue;
            int track=key==507?0:i+1;
            var path=staffLightPath[track];
            int k=Mathf.Clamp(Mathf.FloorToInt(frame),0,path.Length-2);
            Vector3 local=Vector3.Lerp(path[k],path[k+1],frame-k);
            local.y-=.06f*(1-blend);
            t.SetPositionAndRotation(root.TransformDirection(local),root.rotation*staffLightTurn[track]);
            t.localScale=Vector3.one*blend;
        }
    }
    void CompanionBounds(ref Rect rect,Quaternion view){
        if(staffLights==null)return;
        var inverse=Quaternion.Inverse(view);
        foreach(var t in staffLights){
            if(!t.gameObject.activeSelf)continue;
            Vector3 v=inverse*t.position;
            float r=.103f*t.lossyScale.x;
            rect.xMin=Mathf.Min(rect.xMin,v.x-r);rect.xMax=Mathf.Max(rect.xMax,v.x+r);
            rect.yMin=Mathf.Min(rect.yMin,v.y-r);rect.yMax=Mathf.Max(rect.yMax,v.y+r);
        }
    }

    sealed class StaffFold {
        public Transform bone;
        public float gain;
        public Quaternion[] samples;
    }
    StaffFold[][] studioFolds;
    Vector3[] spanKeys,upperKeys,lowerKeys;
    Vector3 spanDelta,upperAim,lowerAim;
    float farSlide;
    static Vector3[] ArmPath(BinaryReader r){
        var keys=new Vector3[r.ReadInt32()];
        for(int i=0;i<keys.Length;i++)keys[i]=new Vector3(r.ReadSingle(),r.ReadSingle(),r.ReadSingle());
        return keys;
    }
    internal float StaffDrapeWeight { get; private set; }
    void StudioDrape(int key,float frame,float weight){
        if(weight<=0)return;
        if(studioFolds==null){
            using var r=new BinaryReader(new MemoryStream(MotionSource.Read("Leisure/studioDrape")));
            var clips=new StaffFold[2][];
            for(int i=0;i<clips.Length;i++){
                int n=r.ReadInt32();
                var tracks=clips[i]=new StaffFold[r.ReadInt32()];
                for(int c=0;c<tracks.Length;c++){
                    var t=tracks[c]=new StaffFold{bone=Bone(r.ReadString()),gain=r.ReadSingle(),samples=new Quaternion[n]};
                    for(int j=0;j<n;j++)t.samples[j]=new Quaternion(r.ReadSingle(),r.ReadSingle(),r.ReadSingle(),r.ReadSingle()).normalized;
                }
            }
            spanKeys=ArmPath(r);
            upperKeys=ArmPath(r);
            lowerKeys=ArmPath(r);
            studioFolds=clips;
        }
        // Parent first. Each world target already includes the parent turn.
        int sample=Mathf.FloorToInt(frame);
        float envelope=Mathf.SmoothStep(0,1,weight);
        Vector3 At(Vector3[] q)=>Vector3.Lerp(q[sample],q[Mathf.Min(sample+1,q.Length-1)],frame-sample);
        if(key==507)spanDelta=At(spanKeys)*envelope;
        else {upperAim=At(upperKeys);lowerAim=At(lowerKeys);}
        foreach(var track in studioFolds[key==507?0:1]){
            var t=track.bone;
            if(!t)continue;
            var q=track.samples;
            var target=Quaternion.Slerp(q[sample],q[Mathf.Min(sample+1,q.Length-1)],frame-sample);
            t.rotation=Quaternion.Slerp(t.rotation,root.rotation*target,envelope*track.gain);
        }
    }
    void WandBounds(ref Rect rect,Quaternion view){
        CompanionBounds(ref rect,view);
        if(wandKey==0||!staff.Shaft.gameObject.activeSelf)return;
        var m=Matrix4x4.Rotate(Quaternion.Inverse(view))*staff.Shaft.localToWorldMatrix;
        var box=staff.Shaft.GetComponent<MeshFilter>().sharedMesh.bounds;
        for(int j=0;j<8;j++){
            Vector3 v=m.MultiplyPoint3x4(box.center+Vector3.Scale(box.extents,new Vector3((j&1)==0?-1:1,(j&2)==0?-1:1,(j&4)==0?-1:1)));
            rect.xMin=Mathf.Min(rect.xMin,v.x);rect.xMax=Mathf.Max(rect.xMax,v.x);
            rect.yMin=Mathf.Min(rect.yMin,v.y);rect.yMax=Mathf.Max(rect.yMax,v.y);
        }
    }
}





