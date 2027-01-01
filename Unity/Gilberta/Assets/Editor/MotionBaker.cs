using UnityEditor;
using UnityEngine;
using UnityEngine.Animations.Rigging;
using Unity.Collections;
using System;
using System.IO;
using System.Linq;
using System.Collections.Generic;

// Offline only. Rotations are local degrees, IK targets are model-space offsets in metres.
public static class MotionBaker {
    [Serializable] class Pose {public float t=0,x=0,y=0,z=0; public Vector3 P=>new Vector3(x,y,z);}
    [Serializable] class Track {public string bone="",mid="",tip="";public Pose[] keys=null;}
    [Serializable] class Plan {public string name=""; public float seconds=0,amplitude=1,natural=1;public Track[] tracks=null;}
    static Vector3 Sample(Pose[] keys,float t,float ease){
        int i=1;
        while(i<keys.Length-1&&keys[i].t<t)i++;
        var a=keys[i-1];var b=keys[i];
        float f=Mathf.InverseLerp(a.t,b.t,t);
        return Vector3.Lerp(a.P,b.P,Mathf.Lerp(f,Mathf.SmoothStep(0,1,f),ease));
    }
    static void Solve(Transform a,Transform b,Transform c,Vector3 offset){
        if(offset.sqrMagnitude<1e-12f)return;
        var p=new NativeArray<Vector3>(new[]{a.position,b.position,c.position},Allocator.Temp);
        var len=new NativeArray<float>(new[]{(p[0]-p[1]).magnitude,(p[1]-p[2]).magnitude},Allocator.Temp);
        try{
            AnimationRuntimeUtils.SolveFABRIK(ref p,ref len,p[2]+offset,.0001f,len[0]+len[1],24);
            a.rotation=Quaternion.FromToRotation(b.position-a.position,p[1]-p[0])*a.rotation;
            b.rotation=Quaternion.FromToRotation(c.position-b.position,p[2]-p[1])*b.rotation;
        }finally{len.Dispose();p.Dispose();}
    }
    public static void Bake(){
        var args=Environment.GetCommandLineArgs();int idx=Array.IndexOf(args,"-motionSpec");
        var spec=idx<0?"../Tools/MotionDirector/SoftGreeting.json":args[idx+1];
        var plan=JsonUtility.FromJson<Plan>(File.ReadAllText(spec));
        if(!System.Text.RegularExpressions.Regex.IsMatch(plan.name,@"^[\w-]{1,60}$")||
          !(plan.seconds>=.1f&&plan.seconds<=60&&plan.natural>=0&&plan.natural<=1&&plan.amplitude>=0&&plan.amplitude<=2)
          ||plan.tracks==null||plan.tracks.Length==0)throw new InvalidDataException(spec);
        var model=UnityEngine.Object.Instantiate(AssetDatabase.LoadAssetAtPath<GameObject>("Assets/Model.glb"));
        try{
            var bones=model.GetComponentsInChildren<Transform>(true).GroupBy(b=>Gilberta.RigKey(b.name)).ToDictionary(g=>g.Key,g=>g.First());
            Transform Bone(string n)=>bones[Gilberta.RigKey(n)];
            var rest=new Dictionary<Transform,Quaternion>();
            foreach(var tr in plan.tracks){
                if(tr.keys==null||tr.keys.Length<2)throw new InvalidDataException(tr.bone);
                float prev=-1;
                foreach(var k in tr.keys){
                    if(!(k.t>=0&&k.t>prev&&k.t<=plan.seconds&&k.P.sqrMagnitude<1e7f))throw new InvalidDataException(tr.bone);
                    prev=k.t;
                }
                var a=Bone(tr.bone);rest.Add(a,a.localRotation);
                if(!string.IsNullOrEmpty(tr.tip)){
                    var b=Bone(tr.mid);
                    if(!b.IsChildOf(a)||!Bone(tr.tip).IsChildOf(b))throw new InvalidDataException(tr.tip);
                    rest.Add(b,b.localRotation);
                }
            }
            const int fps=60;int count=Mathf.CeilToInt(plan.seconds*fps);
            var data=rest.Keys.ToDictionary(b=>b,b=>new Quaternion[count+1]);
            for(int i=0;i<=count;i++){
                foreach(var pair in rest)pair.Key.localRotation=pair.Value;
                foreach(var tr in plan.tracks){
                    var v=Sample(tr.keys,plan.seconds*i/count,plan.natural)*plan.amplitude;
                    var a=Bone(tr.bone);
                    if(string.IsNullOrEmpty(tr.tip))a.localRotation*=Quaternion.Euler(v);
                    else Solve(a,Bone(tr.mid),Bone(tr.tip),model.transform.TransformDirection(v));
                }
                foreach(var pair in data)pair.Value[i]=pair.Key.localRotation;
            }
            var clip=new AnimationClip{name=plan.name,frameRate=fps};
            foreach(var pair in data){
                var path=AnimationUtility.CalculateTransformPath(pair.Key,model.transform);
                for(int j=0;j<4;j++){
                    var keys=pair.Value.Select((q,i)=>new Keyframe(plan.seconds*i/count,q[j])).ToArray();
                    AnimationUtility.SetEditorCurve(clip,EditorCurveBinding.FloatCurve(path,typeof(Transform),"m_LocalRotation."+"xyzw"[j]),new AnimationCurve(keys));
                }
            }
            clip.EnsureQuaternionContinuity();
            if(!AssetDatabase.IsValidFolder("Assets/Editor/MotionDrafts"))AssetDatabase.CreateFolder("Assets/Editor","MotionDrafts");
            var output=AssetDatabase.GenerateUniqueAssetPath("Assets/Editor/MotionDrafts/"+plan.name+".anim");
            AssetDatabase.CreateAsset(clip,output);AssetDatabase.SaveAssets();
            clip=AssetDatabase.LoadAssetAtPath<AnimationClip>(output);
            float peak=0;
            for(int i=0;i<=count;i++){
                clip.SampleAnimation(model,plan.seconds*i/count);
                foreach(var pair in data){
                    float delta=Quaternion.Angle(pair.Key.localRotation,pair.Value[i]);
                    if(!(delta<.15f))throw new InvalidDataException(pair.Key.name+" "+delta);
                    peak=Mathf.Max(peak,Quaternion.Angle(rest[pair.Key],pair.Value[i]));
                }
            }
            Debug.Log($"MOTION_OK {output} frames={count+1} bones={data.Count} peak={peak:F2}");
        }finally{UnityEngine.Object.DestroyImmediate(model);}
    }
}
