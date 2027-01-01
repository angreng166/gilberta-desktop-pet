using System.Collections.Generic;
using UnityEngine;

// The shuffle is private to this character and independent of the dialogue,
// facial expressions, idle bag and stroke variation seeds.
sealed class GestureSides {
    internal static bool Available(int key){
        switch(key){
            case 2: case 3: case 4: case 5: case 7: case 8: case 9:
            case 38: case 40: case 41: case 59: case 65: case 68: case 72:
            case 82: case 94: case 99: case 102: case 114: case 117: case 124:
            case 139: case 144: case 147: case 175: case 178: case 201: case 208:
            case 222: case 223: case 224: case 286: case 287: case 289: case 605:
            case 619: case 622: case 627: return true;
            default: return false;
        }
    }
    readonly System.Random rng=new System.Random();
    readonly Dictionary<int,int> runs=new Dictionary<int,int>();
    // Front view: 102 points screen-left with her right hand in the
    // source. Explicit directions override the shuffle for this shot only.
    internal static int PointSide(string line){
        if(string.IsNullOrEmpty(line))return 0;
        int side=0;
        foreach(string clause in line.Split('，',',','。','！','？','；','、','!','?',';')){
            if(System.Text.RegularExpressions.Regex.IsMatch(clause,@"左右为难|左右两|左右都|(?:别|不要|不是|不能|不用|别往|不该|不向).{0,5}[左右]"))continue;
            var hit=System.Text.RegularExpressions.Regex.Match(clause,
                @"(?:往|向|朝|在|看|靠|从|去|转|拐|指|走|^)(?:屏幕|你的|我的|我身边的|这边的)?(?<dir>[左右])(?![右左])(?!撇子|右为难|顾右盼|键|耳|手拿|手写|脚|眼)|(?<dir>[左右])(?:手边|边|侧|面|转|拐)");
            if(!hit.Success)continue;
            int next=hit.Groups["dir"].Value=="左"?1:-1;
            if(clause.Contains("我的左")||clause.Contains("我的右"))next=-next;
            // Prefer the first unambiguous instruction on a multi-turn route.
            side=next;break;
        }
        return side;
    }
    // Speech has a separate two-take shuffle per gesture. A named
    // direction wins and leaves its opposite for the next neutral cue.
    readonly Dictionary<int,bool> nextSpeechSide=new Dictionary<int,bool>();
    internal bool ChooseForSpeech(int key,int pointSide){
        if(!Available(key))return false;
        if(key==102&&pointSide!=0){
            nextSpeechSide[key]=pointSide>0;
            return pointSide<0;
        }
        if(nextSpeechSide.TryGetValue(key,out bool side)){
            nextSpeechSide.Remove(key);
            return side;
        }
        side=rng.Next(2)==0;
        nextSpeechSide[key]=!side;
        return side;
    }
    internal bool Choose(int key,int pointSide=0){
        if(!Available(key))return false;
        runs.TryGetValue(key,out int run);
        // Prefer the other variant and allow at most two consecutive uses.
        int sign=run==0?(rng.Next(2)==0?1:-1):System.Math.Sign(run);
        if(run!=0&&(System.Math.Abs(run)>=2||rng.Next(4)!=0))sign=-sign;
        if(key==102&&pointSide!=0)sign=System.Math.Sign(pointSide);
        runs[key]=sign*run>0?sign*System.Math.Min(2,System.Math.Abs(run)+1):sign;
        return sign<0;
    }
}

// Reflect rotations relative to each bone's own rest frame. This avoids
// assuming that the left and right finger or twist axes are parallel.
// Only skeletal drivers participate. Clothing, hair and accessories keep
// their own attachment, handedness and ongoing simulation state.
sealed class GestureReflection {
    static Quaternion Reflect(Quaternion q)=>new Quaternion(q.x,-q.y,-q.z,q.w);
    struct Joint {
        internal Transform from,to;
        internal Quaternion pre,post;
        internal Joint(Transform src,Transform dst,Quaternion srcBind,Quaternion dstBind,
                       Quaternion srcAxis,Quaternion dstAxis){
            from=src;to=dst;
            var axes=Quaternion.Inverse(dstAxis)*Reflect(srcAxis);
            pre=dstBind*axes*Reflect(Quaternion.Inverse(srcBind));
            post=Quaternion.Inverse(axes);
        }
    }
    readonly Joint[] joints;
    readonly Quaternion[] pose;
    internal GestureReflection(Gilberta pet){
        var all=new List<Joint>(80);
        Quaternion Axis(Transform bone){
            Quaternion q=Quaternion.identity;
            for(var p=bone;p&&p!=pet.Model;p=p.parent)q=pet.LibraryBind(p)*q;
            return q;
        }
        void Add(string a,string b){
            Transform src=pet.Bone(a),dst=pet.Bone(b);
            if(!src||!dst)return;
            all.Add(new Joint(src,dst,pet.LibraryBind(src),pet.LibraryBind(dst),Axis(src),Axis(dst)));
        }
        foreach(string name in "センター センター2 グルーブ グルーブ2 腰 下半身 上半身 上半身1 上半身2 首 頭 両目".Split(' '))Add(name,name);
        foreach(string name in ("足 ひざ 足首 つま先 足D ひざD 足首D 足先EX 足IK親 足ＩＫ つま先ＩＫ 目 "+
            "肩P 肩 肩C 腕 腕捩 腕捩1 ひじ 手捩 手捩1 手首 手先 親指０ 親指１ 親指２ "+
            "人指１ 人指２ 人指３ 中指１ 中指２ 中指３ 薬指１ 薬指２ 薬指３ 小指１ 小指２ 小指３").Split(' ')){
            Add(name+".L",name+".R");Add(name+".R",name+".L");
        }
        joints=all.ToArray();pose=new Quaternion[joints.Length];
    }
    internal void Swap(){
        for(int i=0;i<joints.Length;i++){
            var j=joints[i];
            pose[i]=j.pre*Reflect(j.from.localRotation)*j.post;
        }
        for(int i=0;i<joints.Length;i++)joints[i].to.localRotation=pose[i];
    }
}

sealed partial class LeisureLibrary {
    internal readonly GestureSides directions=new GestureSides();
    internal bool mirrorIdle,DirectedMirror;
    internal float MirroredTouch {
        get{
            if(!Playing)return 0;
            if(SpeechPlaying)return TouchWeight(id);
            if(!mirrorIdle)return 0;
            float a,b,c,d;
            switch(id){
                case 124:a=16;b=34;c=177;d=199;break;
                case 175:a=17;b=41;c=115;d=136;break;
                case 117:a=25;b=46;c=337;d=362;break;
                case 178:a=26;b=50;c=183;d=208;break;
                default:return 0;
            }
            float frame=age*sampleRate;
            return PoseWeight*Mathf.SmoothStep(0,1,(frame-a)/(b-a))*Mathf.SmoothStep(0,1,(d-frame)/(d-c));
        }
    }
}

public sealed partial class PetIdle {
    bool mirrorSpeech;
    GestureReflection reflection;
    internal bool Reflected {get;private set;}
    internal void ApplyLibraryPose(){
        // Wrap only the animated layer. Reflecting the input too makes the
        // zero-weight result identical to the live hanging-arm pose.
        Reflected=library.Playing&&(library.SpeechPlaying?mirrorSpeech:library.mirrorIdle);
        bool document=library.Key==627&&!library.SpeechPlaying;
        if(document)foreach(var foot in legs)foot.Anchor();
        if(!Reflected){library.Pose(this);SpeechPose();if(document)SetDocumentFeet(false);return;}
        if(reflection==null)reflection=new GestureReflection(owner);
        Vector3 start=root.position;
        float prior=Look.x;
        reflection.Swap();
        library.Pose(this);
        SpeechPose();
        reflection.Swap();
        root.position=start+Vector3.Reflect(root.position-start,root.right);
        Look.x=2*prior-Look.x;
        if(document)SetDocumentFeet(true);
    }
    // The source support ankle stays planted. Retargeting the pelvis without
    // the ankle pin moves both boots with the root. Preserve the other toe's
    // small outward pivot during 075 and release it across the transfer.
    void SetDocumentFeet(bool reflected){
        float t=library.SourceTime;
        float w=library.DocumentWeight;
        if(w<=0)return;
        float pivot=w*Mathf.SmoothStep(0,1,(t-.54f)/1.18f)*Mathf.SmoothStep(0,1,(5f-t)/1.90f);
        for(int k=0;k<legs.Length;k++)legs[k].DocumentFoot(root,((k&1)==(reflected?0:1))?pivot:0);
    }
    internal void ClearReflection(){Reflected=false;}
    internal void SwapContactPose(){reflection.Swap();}
}