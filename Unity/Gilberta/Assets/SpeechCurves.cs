using System;
using System.IO;
using UnityEngine;

// LumenAct upper-face performance curves mapped to this rig's MMD morphs.
// Source data: Tools/Director/LumenAct (CC BY 4.0 performance curves) converted
// by Tools/Director/build_face_curves.py into Resources/SpeechCurves.bytes.
internal sealed class SpeechCurves {
    internal static readonly string[] Tones={"calm","happy","excited","proud","shy","nervous","thinking","confused","surprised","sad","sad_soft","angry","jealous","dizzy","sleepy","neutral"};
    internal const int Neutral=15;
    int[] ids=Array.Empty<int>();
    int[] frames=Array.Empty<int>();
    int[] offsets=Array.Empty<int>();
    int[] morphs=Array.Empty<int>();
    byte[] values=Array.Empty<byte>();
    byte[] means=Array.Empty<byte>();
    float fps=30;
    internal readonly float[] Delta=new float[32];
    internal bool Ready{get;private set;}

    internal static SpeechCurves Load(){
        var asset=Resources.Load<TextAsset>("SpeechCurves");
        if(asset==null){Debug.LogWarning("SpeechCurves asset missing");return new SpeechCurves();}
        return new SpeechCurves(asset.bytes);
    }
    SpeechCurves(){}
    SpeechCurves(byte[] data){
        try{
            using var stream=new MemoryStream(data);
            using var reader=new BinaryReader(stream);
            if(new string(reader.ReadChars(4))!="LUMF")throw new InvalidDataException("magic");
            int version=reader.ReadByte();
            int morphCount=reader.ReadByte();
            reader.ReadByte();
            int styleCount=reader.ReadUInt16();
            fps=reader.ReadUInt16();
            if(version!=1||styleCount!=Tones.Length||morphCount<1)throw new InvalidDataException("header");
            morphs=new int[morphCount];
            for(int i=0;i<morphCount;i++)morphs[i]=reader.ReadByte();
            ids=new int[styleCount];
            frames=new int[styleCount];
            offsets=new int[styleCount];
            int total=0;
            for(int i=0;i<styleCount;i++){
                ids[i]=reader.ReadUInt16();
                frames[i]=(int)reader.ReadUInt32();
                reader.ReadByte();
                offsets[i]=total;
                total+=frames[i]*morphCount;
            }
            values=reader.ReadBytes(total);
            if(values.Length!=total)throw new InvalidDataException("curve data");
            means=reader.ReadBytes(styleCount*morphCount);
            if(means.Length!=styleCount*morphCount)throw new InvalidDataException("means");
            Ready=true;
        }catch(Exception e){
            Debug.LogWarning("SpeechCurves "+e.Message);
            Ready=false;
        }
    }
    internal int StyleFor(string tone){
        if(!Ready)return 0;
        int at=Array.IndexOf(Tones,tone??"");
        return ids[at>=0?at:Neutral];
    }
    internal void Sample(int style,float seconds){
        Array.Clear(Delta,0,Delta.Length);
        if(!Ready)return;
        int at=Array.IndexOf(ids,style);
        if(at<0||frames[at]<2)return;
        float duration=frames[at]/Mathf.Max(1f,fps);
        float t=seconds%duration;
        if(t<0)t+=duration;
        float pos=t*fps;
        int frame=(int)pos;
        if(frame>=frames[at]-1)frame=frames[at]-2;
        float frac=pos-frame;
        int n=morphs.Length;
        int base0=offsets[at]+frame*n;
        int base1=base0+n;
        int meanBase=at*n;
        for(int m=0;m<n;m++){
            float v=Mathf.Lerp(values[base0+m],values[base1+m],frac)-means[meanBase+m];
            Delta[morphs[m]]=v;
        }
    }
}
