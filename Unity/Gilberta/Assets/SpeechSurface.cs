using System;
using System.Collections.Generic;
using UnityEngine;

// Only the active glove and its intended contact patch are skinned here.
// Cast along the approach normal: a fold on the far side of the sleeve
// must not pull the hand through it. No BakeMesh or allocations per tick.
internal sealed class SpeechSurface {
    internal enum Part { Left, Right, Face, Ear, RightCuff, RightElbow, Index, LeftWaist, RightWaist, LeftEar, LeftIndex, LeftCuff, LeftElbow }
    sealed class Patch {
        internal int[] tri;
        internal int[] points;
        internal Vector3[] pos;
    }
    readonly Transform[] bones;
    readonly Matrix4x4[] bind,mat;
    readonly Vector3[] rest;
    readonly BoneWeight[] weights;
    readonly int[] category;
    readonly Patch[] parts=new Patch[13];
    readonly int[] shell;
    readonly int[] skin,ear;
    readonly int[] table=new int[49*49];
    readonly int[] next;
    readonly bool knit;
    internal SpeechSurface(SkinnedMeshRenderer obj,bool knit){
        this.knit=knit;
        var mesh=obj.sharedMesh;
        bones=obj.bones;bind=mesh.bindposes;mat=new Matrix4x4[bind.Length];
        rest=mesh.vertices;weights=mesh.boneWeights;
        category=new int[rest.Length];
        shell=mesh.GetTriangles(knit?0:10);
        if(!knit){skin=mesh.GetTriangles(0);var tufts=new List<int>(mesh.GetTriangles(8));
            // The outer shell of the ear shares the fur material with the tail.
            // The inner ear uses the hair material.
            tufts.AddRange(mesh.GetTriangles(12));
            ear=tufts.ToArray();}
        var flags=new int[bones.Length];
        for(int i=0;i<flags.Length;i++){
            string n=bones[i]?bones[i].name:"";
            if(n.Contains("指")||n.StartsWith("手首",StringComparison.Ordinal)){
                flags[i]=n.EndsWith(".L",StringComparison.Ordinal)?1:2;
                if(n.StartsWith("人",StringComparison.Ordinal)||n.StartsWith("中指",StringComparison.Ordinal))flags[i]|=flags[i]==1?1024:64;
            }else if(n.StartsWith("ear_base_L",StringComparison.Ordinal))flags[i]=512;
            else if(n.StartsWith("ear_base_R",StringComparison.Ordinal))flags[i]=8;
            else if(n.StartsWith("hand_base_L",StringComparison.Ordinal)||n.StartsWith("watch_base_L",StringComparison.Ordinal)||n.Contains("KnitEnd0")||n=="手捩.L")flags[i]=2048;
            else if(n.StartsWith("xiuzi_base_L",StringComparison.Ordinal)||n=="ひじ.L"||n=="腕.L"||n=="Knit0"||n=="手捩1.L")flags[i]=4096;
            else if(n.StartsWith("hand_base_R",StringComparison.Ordinal)||n.StartsWith("watch_base_R",StringComparison.Ordinal)||n.Contains("KnitEnd1")||n=="手捩.R")flags[i]=16;
            else if(n.StartsWith("xiuzi_base_R",StringComparison.Ordinal)||n=="ひじ.R"||n=="腕.R"||n=="Knit1"||n=="手捩1.R")flags[i]=32;
        }
        for(int i=0;i<category.Length;i++){
            var v=rest[i];
            int f=flags[weights[i].boneIndex0];
            if(v.x>0||v.y<.60f)f&=~(64|32|16|8|2);
            if(v.x<.453f)f&=~(1|1024);
            if(v.x<0||v.y<.60f)f&=~(512|2048|4096);
            if(v.x>-.453f)f&=~(2|64);
            // Keep the upper sleeves and sleeves' binding rings out of
            // the waist contact patches, even when the arm crosses the belt.
            if(knit&&Mathf.Abs(v.x)>.055f&&Mathf.Abs(v.x)<.287f&&v.y>.754f&&v.y<1.129f){
                string name=bones[weights[i].boneIndex0]?.name??"";
                if(!name.StartsWith("腕",StringComparison.Ordinal)&&!name.StartsWith("ひじ",StringComparison.Ordinal)&&
                   !name.StartsWith("Knit",StringComparison.Ordinal)&&!name.StartsWith("xiuzi",StringComparison.Ordinal)&&
                   !name.StartsWith("corrective_Elbow",StringComparison.Ordinal)&&!name.StartsWith("手捩",StringComparison.Ordinal))
                    f|=v.x>0?128:256;
            }
            category[i]=f;
        }
        foreach(Part p in Enum.GetValues(typeof(Part))){
            if(!knit||(p!=Part.Face&&p!=Part.Ear&&p!=Part.LeftEar))parts[(int)p]=Make(p);
        }
        next=new int[Math.Max(parts[0].points.Length,parts[1].points.Length)+1];
    }
    Patch Make(Part part){
        int mask=1<<(int)part;
        if(part==Part.LeftCuff)mask|=1;
        if(part==Part.LeftElbow)mask|=2048;
        if(part==Part.RightCuff)mask|=2;
        if(part==Part.RightElbow)mask|=16;
        int[] t=part==Part.Face?skin:(part==Part.Ear||part==Part.LeftEar)?ear:shell;
        var idx=new Dictionary<int,int>();
        var triangles=new List<int>();
        for(int j=0;j<t.Length;j+=3){
            if(part!=Part.Face&&((category[t[j]]|category[t[j+1]]|category[t[j+2]])&mask)==0)continue;
            for(int h=0;h<3;h++){
                int p=t[j+h];
                if(!idx.TryGetValue(p,out int k)){k=idx.Count;idx.Add(p,k);}
                triangles.Add(k);
            }
        }
        int[] ids=new int[idx.Count];foreach(var e in idx)ids[e.Value]=e.Key;
        return new Patch{points=ids,pos=new Vector3[ids.Length],tri=triangles.ToArray()};
    }
    void Prepare(Patch area,Vector3 x,Vector3 y,Vector3 normal,Vector3 center){
        for(int i=0;i<area.points.Length;i++){
            int k=area.points[i];var w=weights[k];var v=rest[k];
            var p=mat[w.boneIndex0].MultiplyPoint3x4(v)*w.weight0;
            if(w.weight1>0)p+=mat[w.boneIndex1].MultiplyPoint3x4(v)*w.weight1;
            if(w.weight2>0)p+=mat[w.boneIndex2].MultiplyPoint3x4(v)*w.weight2;
            if(w.weight3>0)p+=mat[w.boneIndex3].MultiplyPoint3x4(v)*w.weight3;
            p-=center;
            area.pos[i]=new Vector3(24+Vector3.Dot(x,p)*100,24+Vector3.Dot(y,p)*100,Vector3.Dot(normal,p));
        }
    }
    internal float Separation(Part hand,SpeechSurface other,Part against,Vector3 center,Vector3 normal){
        var glove=parts[(int)hand];var surface=other.parts[(int)against];
        if(glove==null||surface==null||normal.sqrMagnitude<.1f)return 0;
        normal.Normalize();
        var x=Vector3.Cross(normal,Mathf.Abs(normal.y)<.88f?Vector3.up:Vector3.right).normalized;
        var y=Vector3.Cross(normal,x);
        for(int i=0;i<bones.Length;i++)mat[i]=bones[i].localToWorldMatrix*bind[i];
        if(other!=this)for(int i=0;i<other.bones.Length;i++)other.mat[i]=other.bones[i].localToWorldMatrix*other.bind[i];
        Prepare(glove,x,y,normal,center);other.Prepare(surface,x,y,normal,center);
        Array.Clear(table,0,table.Length);
        for(int j=0;j<glove.pos.Length;j++){
            var v=glove.pos[j];
            int col=(int)v.x,row=(int)v.y;
            if(col<0||row<0||col>=49||row>=49)continue;
            int cell=row*49+col;next[j]=table[cell];table[cell]=j+1;
        }
        float best=-.060f;
        var t=surface.tri;
        for(int j=0;j<t.Length;j+=3){
            var a=surface.pos[t[j]];var b=surface.pos[t[j+1]];var c=surface.pos[t[j+2]];
            float det=(b.x-a.x)*(c.y-a.y)-(c.x-a.x)*(b.y-a.y);
            if(Mathf.Abs(det)<.00001f)continue;
            int x0=Math.Max(0,(int)Math.Min(a.x,Math.Min(b.x,c.x)));
            int x1=Math.Min(48,(int)Math.Max(a.x,Math.Max(b.x,c.x)));
            int y0=Math.Max(0,(int)Math.Min(a.y,Math.Min(b.y,c.y)));
            int y1=Math.Min(48,(int)Math.Max(a.y,Math.Max(b.y,c.y)));
            for(int row=y0;row<=y1;row++)for(int col=x0;col<=x1;col++){
                for(int k=table[row*49+col]-1;k>=0;k=next[k]-1){
                    var p=glove.pos[k];
                    float u=((p.x-a.x)*(c.y-a.y)-(p.y-a.y)*(c.x-a.x))/det;
                    float v=((p.y-a.y)*(b.x-a.x)-(p.x-a.x)*(b.y-a.y))/det;
                    if(u<0||v<0||u+v>1)continue;
                    best=Mathf.Max(best,a.z+u*(b.z-a.z)+v*(c.z-a.z)-p.z);
                }
            }
        }
        return best;
    }
}
