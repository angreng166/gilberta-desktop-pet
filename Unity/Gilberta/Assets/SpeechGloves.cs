using UnityEngine;

public sealed partial class Gilberta {
    // Shift part of a pronounced wrist bend onto the shoulder and elbow.
    // Swivelling along the shoulder-to-wrist line preserves the wrist centre.
    // A second, smaller rotation is about the pad, not the base of the hand.
    void UnloadSpeechWrist(string side,float gain,float swivel,float pivot,float pad){
        if(gain<=.001f)return;
        var upper=Bone("腕"+side);var elbow=Bone("ひじ"+side);
        var wrist=Bone("手首"+side);var finger=Bone("中指１"+side);
        if(!upper||!elbow||!wrist||!finger)return;
        Vector3 axis=(wrist.position-upper.position).normalized;
        Vector3 fore=(wrist.position-elbow.position).normalized;
        Vector3 hand=(finger.position-wrist.position).normalized;
        float bend=Vector3.Angle(fore,hand);
        if(bend<48)return;
        float amount=Curve((bend-48)/36)*gain;
        float twist=Vector3.Dot(axis,Vector3.Cross(fore,hand));
        float turn=swivel*amount*twist/Mathf.Sqrt(.046f+twist*twist);
        Quaternion keep=wrist.rotation;
        upper.rotation=Quaternion.AngleAxis(turn,axis)*upper.rotation;
        wrist.rotation=keep;
        if(pivot<=0)return;
        fore=(wrist.position-elbow.position).normalized;
        var normal=Vector3.Cross(hand,fore);
        var roll=Quaternion.AngleAxis(pivot*amount,normal);
        Vector3 radius=(finger.position-wrist.position)*pad;
        wrist.rotation=roll*wrist.rotation;
        PlaceSpeechHand(side,radius-roll*radius,1,true);
    }
    sealed class SpeechDigits {
        readonly Transform[] chain=new Transform[16];
        readonly Quaternion[] straight=new Quaternion[16];
        readonly Transform[] thumb=new Transform[4];
        readonly Quaternion[] restThumb=new Quaternion[3];
        readonly Transform baseHand;
        readonly Vector3[] p=new Vector3[16];
        readonly float[] offset=new float[4];
        readonly bool left,valid;
        public SpeechDigits(Gilberta pet,string side){
            left=side==".L";
            baseHand=pet.Bone("手首"+side);
            if(!baseHand)return;
            int k=0;
            foreach(var name in new[]{"人指","中指","薬指","小指"}){
                foreach(char j in "１２３先"){
                    var a=pet.Bone(name+j+side);
                    if(!a&&j=='先'&&name=="人指")a=pet.Bone("人差指先"+side);
                    if(!a)return;
                    chain[k]=a;straight[k++]=pet.LibraryBind(a);
                }
            }
            k=0;
            foreach(char j in "０１２先"){
                var a=pet.Bone("親指"+j+side);
                if(!a)return;
                thumb[k]=a;
                if(k<3)restThumb[k]=pet.LibraryBind(a);
                k++;
            }
            valid=true;
        }
        public void AngleCheek(Vector3 side,Vector3 lateral,float weight,bool knit){
            if(!valid)return;
            var q=Quaternion.AngleAxis(6.4f*weight,side);
            // Let the index relax toward the camera rather than bringing
            // the whole glove down onto the shoulder clasp.
            for(int k=0;k<16;k+=4){
                float tilt=k==0?(knit?-6.65f:-5.5f):k==4?-3.2f:k==8?-1.65f:-.7f;
                chain[k].rotation=Quaternion.AngleAxis(tilt*weight,lateral)*q*chain[k].rotation;
            }
        }
        public void Gather(float gain,bool press){
            if(!valid||gain<=0)return;
            // The thumb follows the index edge of the palm. Projecting
            // individual joints onto the final meeting plane during approach
            // bent the tip back through the first two fingers.
            var forward=(chain[4].position-baseHand.position).normalized;
            var across=Vector3.ProjectOnPlane(chain[0].position-chain[12].position,forward).normalized;
            var outside=Vector3.Cross(forward,across).normalized;
            if(Vector3.Dot(outside,baseHand.position-thumb[0].position)<0)outside=-outside;
            for(int i=0;i<3;i++){
                float depth=i==0?(press?.35f:.34f):i==1?.19f:.08f;
                var aim=(forward*(i==0?.68f:1)+across*(i==0?1.08f:i==1?.26f:.01f)+outside*depth);
                var from=thumb[i+1].position-thumb[i].position;
                var tilt=Quaternion.FromToRotation(from,aim);
                thumb[i].rotation=Quaternion.Slerp(Quaternion.identity,tilt,gain)*thumb[i].rotation;
            }
        }
        static float Yield(float x,float r){
            if(x<=-r)return 0;
            if(x>=r)return x;
            return (x+r)*(x+r)/(4*r);
        }
        public void EaseGrip(int gesture,float w,float frame){
            if(!valid||w<=.001f)return;
            float relax=0,releaseThumb=0,fan=0;
            switch(gesture){
                case 37:fan=.96f;releaseThumb=.30f;break;
                case 49:relax=left?.174f:.14f;fan=1;releaseThumb=.39f;break;
                case 62:fan=1;releaseThumb=.42f;break;
                case 65:if(left)fan=.82f;break;
                case 68:fan=.97f;releaseThumb=left?.38f:.56f;break;
                case 102:if(!left)fan=.92f;break;
                case 117:
                    if(left)releaseThumb=.11f+.32f*Curve((frame-337)/18);
                    else{fan=.97f;releaseThumb=.14f;}
                    break;
                case 147:fan=1;if(left){relax=.155f;releaseThumb=.22f;}break;
                case 152:if(left){fan=.99f;releaseThumb=.14f;}break;
                case 175:if(!left)releaseThumb=.25f;else{fan=.89f;releaseThumb=.095f;}break;
                case 178:if(left)releaseThumb=.84f;break;
                case 208:if(!left)fan=.94f;break;
                case 287:if(left)fan=.93f;break;
                case 616:if(!left){fan=1;releaseThumb=.25f;}break;
            }
            if(releaseThumb>0){
                for(int j=0;j<3;j++)thumb[j].localRotation=Quaternion.Slerp(thumb[j].localRotation,restThumb[j],w*releaseThumb);
            }
            if(fan==0)return;
            for(int j=0;j<16;j++){
                var t=chain[j];
                if(relax>0&&j%4<3)t.localRotation=Quaternion.Slerp(t.localRotation,straight[j],relax*w*(gesture==49?(j%4==0?1f:j%4==1?(left?.48f:.31f):.095f):j%4==0?.76f:1));
                p[j]=t.position;
            }
            // Solve the three neighbouring spacing constraints as a chain.
            // A closed fist needs the largest correction at the middle joint,
            // an open palm needs the tip. Leave separated digits unchanged.
            Vector3 axis=Vector3.ProjectOnPlane(p[0]-p[12],p[4]-baseHand.position).normalized;
            float scale=Vector3.Distance(p[4],p[8])/.015f;
            float mean=0;
            offset[0]=0;
            for(int i=0;i<3;i++){
                float gap=0;
                for(int j=1;j<=3;j++){
                    int k=4*i+j;
                    float step=j==1?.0149f:j==2?.0136f:.0123f;
                    if(i==2)step-=.001f;
                    if(gesture==37&&!left&&i==0)step+=.0013f;
                    if(gesture==117&&!left&&i==2)step+=.0024f;
                    if(gesture==152&&left&&i==1)step+=.0009f;
                    Vector3 delta=p[k]-p[k+4];
                    float lateral=Vector3.Dot(axis,delta);
                    float stacked=Vector3.ProjectOnPlane(delta,axis).magnitude/scale;
                    float breach=(step-lateral/scale)*(1-Curve((stacked-.008f)/.013f));
                    // The same knuckle number is not necessarily nearest on the
                    // other digit. Test its actual segment, including bent fists.
                    for(int h=0;h<3;h++){
                        var u=p[4*(i+1)+h];var shaft=p[4*(i+1)+h+1]-u;
                        float a=Mathf.Clamp01(Vector3.Dot(p[k]-u,shaft)/Mathf.Max(1e-8f,shaft.sqrMagnitude));
                        var d=(p[k]-u-shaft*a)/scale;
                        float n=Vector3.Dot(d,axis);
                        float distance=Mathf.Sqrt(Mathf.Max(.000001f,d.sqrMagnitude));
                        float push=(step-n)*(1-Curve((distance-step+.001f)/.004f));
                        breach+=Yield(push-breach,.0003f);
                    }
                    float slope=breach/(j==1?.028f:j==2?.048f:.058f);
                    if(gesture==37&&!left&&i==0){
                        // On the high reach the middle finger is further
                        // folded than the index, so compare unequal links.
                        slope+=.082f*Curve((frame-12)/10)*Curve((40-frame)/11);
                    }
                    gap+=Yield(slope-gap,.013f);
                }
                offset[i+1]=offset[i]-Mathf.Min(.193f,gap);
                mean+=offset[i+1]*.25f;
            }
            for(int i=0;i<4;i++){
                int k=i*4;
                float amount=Mathf.Clamp(offset[i]-mean,-.215f,.215f)*w*fan;
                if(gesture==37&&!left&&i==0)amount+=.088f*w*Curve((frame-12)/9)*Curve((41-frame)/10);
                if(gesture==117&&!left&&i==3)amount-=.057f*w*(1-Curve((frame-52)/19)*Curve((350-frame)/22));
                if(Mathf.Abs(amount)<.0001f)continue;
                var ray=p[k+1]-p[k];
                var normal=Vector3.Cross(ray,axis);
                chain[k].rotation=Quaternion.AngleAxis(Mathf.Rad2Deg*amount,normal)*chain[k].rotation;
                if(gesture==37||gesture==117||gesture==147||gesture==49||gesture==616||gesture==287){
                    var hinge=chain[k+1];
                    var curlNormal=Vector3.Cross(chain[k+2].position-hinge.position,axis);
                    hinge.rotation=Quaternion.AngleAxis(Mathf.Rad2Deg*amount*.44f,curlNormal)*hinge.rotation;
                }
            }
        }
    }
    SpeechDigits speechLeft,speechRight;
    void EaseSpeechDigits(int key){
        var lib=expression.Leisure.library;
        if(!lib.SpeechPlaying||lib.SpokenGain<=.001f)return;
        if(!cardigan)SetWristBands(key,lib.SpokenGain);
        if(speechLeft==null){
            speechLeft=new SpeechDigits(this,".L");
            speechRight=new SpeechDigits(this,".R");
        }
        speechLeft.EaseGrip(key,lib.SpokenGain,lib.SpokenFrame);
        speechRight.EaseGrip(key,lib.SpokenGain,lib.SpokenFrame);
    }
    // The two metal bands are separate children of the forearm. Slide
    // them toward the elbow, with no change to the hand or its skin.
    Transform[] speechBand;
    Vector3[] bandBind;
    bool bandsShifted;
    void ResetWristBands(){
        if(!bandsShifted)return;
        for(int i=0;i<3;i++)if(speechBand[i])speechBand[i].localPosition=bandBind[i];
        bandsShifted=false;
    }
    void SetWristBands(int key,float w){
        float slide=key==59?.014f:key==105?.009f:key==49?.015f:
            key==608?.014f:key==28||key==602?.012f:key==175?.004f:0;
        if(slide==0)return;
        if(speechBand==null){
            speechBand=new[]{Bone("hand_base_L_a_01_jnt"),Bone("hand_base_R_a_01_jnt"),Bone("watch_base_L_a_01_jnt")};
            bandBind=new Vector3[3];
            for(int i=0;i<3;i++)if(speechBand[i])bandBind[i]=speechBand[i].localPosition;
        }
        for(int i=0;i<3;i++){
            var band=speechBand[i];if(!band)continue;
            var suffix=i==1?".R":".L";
            var axis=(Bone("ひじ"+suffix).position-Bone("手首"+suffix).position).normalized;
            float amount=slide*Curve(w);
            band.localPosition=bandBind[i]+band.parent.InverseTransformVector(axis*amount);
        }
        bandsShifted=true;
    }
}
