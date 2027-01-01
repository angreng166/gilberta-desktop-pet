using System;
using UnityEngine;

// Milliseconds of visible rest between a fully released gesture and the next
// onset. A keyword may deliberately leave more listening time than this.
internal static class SpeechTransitions {
    internal enum Route { Settle, Breath, Hands, Balance, Rephrase }
    internal readonly struct Spacing {
        internal readonly int Min,Typical,Max;
        internal readonly Route Path;
        internal Spacing(int min,int typical,int max,Route path){
            Min=min;Typical=typical;Max=max;Path=path;
        }
        internal int Select(bool shortPhrase,bool soft,bool reversal){
            // Leave one 30 Hz tick inside the bounds. A late update must
            // not turn an intentional pause into a visible extra beat.
            if(reversal)return Max-34;
            if(soft)return (Typical+Max)/2;
            return shortPhrase?Mathf.Min(Min+34,Typical):Typical;
        }
    }
    // The bits are occupied channels, not joint masks. Reserve both hands
    // together for a clasp. Reserve support through the landing of a hop.
    const int L=1,R=2,Head=4,Contact=8,Rear=16,Load=32,Occlude=64;
    static int Channels(int k){
        switch(k){
            case 3:return R|L|Head|Contact;
            case 4:return L|R|Load;
            case 5:return R|L|Head|Contact|Occlude;
            case 6:return 0;
            case 7:return R|L|Head|Contact|Occlude;
            case 11:return L|R|Head|Contact|Occlude|Load;
            case 12:return L|R|Head|Contact|Load;
            case 13:return L|R|Load;
            case 627:case 24:return L|R;
            case 25:return L|R;
            case 28:return L|R|Contact|Rear;
            case 29:return L;
            case 31:return R;
            case 35:return L|R|Head;
            case 37:return L|R|Load;
            case 38:return R|L;
            case 40:return R;
            case 41:return R;
            case 49:return L|R|Contact;
            case 59:return L|R|Contact;
            case 62:return L|R|Head|Contact|Occlude;
            case 65:return R|Head|Contact;
            case 68:return L|R;
            case 72:return L|R;
            case 82:return R|Contact;
            case 99:return R;
            case 102:return R;
            case 105:return L|R|Contact|Occlude;
            case 114:return R|Head|Contact|Occlude;
            case 117:return L|R|Contact;
            case 124:return R|Head|Contact;
            case 136:return L|R|Contact;
            case 139:return Load;
            case 142:return L|R|Head|Rear|Load|Contact;
            case 144:return R;
            case 147:return R|Head|Rear;
            case 148:return Head;
            case 149:return Head;
            case 150:return L|R;
            case 152:return L;
            case 154:return R;
            case 175:return R|Head|Contact;
            case 178:return L|R|Head|Contact;
            case 208:return R;
            case 222:return L|Load;
            case 223:return R|Head;
            case 287:return L|Load;
            case 289:return L;
            case 602:return L|R|Contact|Rear;
            case 605:return L|R|Head;
            case 608:return L|R|Head|Contact|Rear|Load;
            case 616:return Head|Occlude;
            default:return 0;
        }
    }
    internal static bool FreeForHead(int k)=>k>0&&(Channels(k)&(Head|Contact|Rear|Load|Occlude))==0;
    internal static bool HeadOnly(int k)=>k==148||k==149;
    internal static bool Opposed(int a,int b){
        if(a==148&&(b==149||b==35)||a==149&&b==148||a==35&&b==148)return true;
        if(a==40&&b==41||a==41&&b==40)return true;
        bool Cheer(int k)=>k==13||k==99||k==222;
        bool Hush(int k)=>k==7||k==65||k==105||k==147||k==287;
        return Cheer(a)&&Hush(b)||Hush(a)&&Cheer(b);
    }
    internal static Spacing Between(int from,int to){
        // A brief nod finishes well before the three-second same-cue
        // cooldown. Two distinct replies need a longer listening beat.
        if(from==148&&to==148)return new Spacing(740,1340,1700,Route.Rephrase);
        if(from==to)return new Spacing(420,640,920,Route.Rephrase);
        int a=Channels(from),b=Channels(to);
        bool opposed=Opposed(from,to);
        bool heavy=((a|b)&Load)!=0;
        bool hands=(a&b&3)!=0;
        bool touch=hands&&((a|b)&Contact)!=0;
        bool cross=hands&&((a^b)&Rear)!=0;
        bool clear=((a|b)&Occlude)!=0;
        int settle=(to==117||to==178||to==142||to==608?32:0)+(from==4||from==37||from==13?46:0);
        if(opposed)return new Spacing(240,370,550,Route.Breath);
        if(heavy)return new Spacing(135+settle,225+settle,360+settle,Route.Balance);
        if(cross||touch||clear){
            int delay=(cross?58:0)+(clear?24:0)+settle;
            return new Spacing(115+delay,183+delay,296+delay,Route.Hands);
        }
        if(HeadOnly(from)||HeadOnly(to)){
            if((a&b&Head)!=0)return new Spacing(92,138,220,Route.Breath);
            return new Spacing(52,83,158,Route.Settle);
        }
        if(hands)return new Spacing(92,142,238,Route.Breath);
        return new Spacing(66,109,185,Route.Settle);
    }
    internal static float Recovery(int key,float weight,float duration,float time){
        if(weight<.018f||HeadOnly(key))return .18f;
        int c=Channels(key);
        float want=(c&Rear)!=0?1.04f:(c&Contact)!=0?.94f:(c&Load)!=0?.89f:(c&3)!=0?.73f:.42f;
        switch(key){
        case 3:want=1.26f;break;
        case 4:want=1.10f;break;
        case 5:want=.98f;break;
        case 7:want=.96f;break;
        case 11:want=1.12f;break;
        case 12:want=.79f;break;
        case 13:want=.86f;break;
        case 37:want=1.22f;break;
        case 40:want=.92f;break;
        case 41:want=.78f;break;
        case 49:want=.92f;break;
        case 59:want=.97f;break;
        case 62:want=1.01f;break;
        case 99:want=.73f;break;
        case 105:want=1.03f;break;
        case 114:want=1.07f;break;
        case 117:want=1.18f;break;
        case 142:want=1.16f;break;
        case 175:want=1.26f;break;
        case 178:want=1.12f;break;
        case 139:want=.81f;break;
            case 222:want=1.04f;break;
        case 602:want=1.14f;break;
            case 608:want=1.19f;break;
        case 616:want=.98f;break;
        }
        if(key==13&&time>.14f*duration&&time<.78f*duration){
            // Keep the entire airborne portion and dissipate the impulse on impact.
            return Mathf.Clamp(duration-time,.68f,1.76f);
        }
        return Mathf.Min(Mathf.Lerp(.19f,want,Mathf.Sqrt(Mathf.Clamp01(weight))),Mathf.Max(.19f,duration-time));
    }
    internal static int SilentRoom(int key,int normal,bool sustain){
        switch(key){
            case 3:return 5180;
            case 4:return 5770;
            case 5:return 3110;
            case 7:return 4030;
            case 11:return 4100;
            case 12:return 2500;
            case 13:return 2380;
            case 37:return 5940;
            case 62:return 4410;
            case 65:return 5190;
            case 105:return 5450;
            case 114:return sustain?6360:4880;
            case 124:return 4710;
            case 142:return 6230;
            case 178:return 5160;
            case 222:return 2880;
            case 608:return 3280;
            case 616:return 2840;
            default:return normal;
        }
    }
}