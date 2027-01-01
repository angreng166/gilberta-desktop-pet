using UnityEngine;
using UnityEditor;
using System.IO;
using System.Linq;
using System.Collections.Generic;

public static class GilbertaAnimationTools {
    static string Key(string n)=>Gilberta.RigKey(n);

    [MenuItem("Gilberta/Generate missing motion clips")]
    public static void Import(){
        var model=AssetDatabase.LoadAssetAtPath<GameObject>("Assets/Model.glb");
        if(!model)throw new InvalidDataException("Model.glb has not imported");
        var bones=model.GetComponentsInChildren<Transform>(true).GroupBy(x=>Key(x.name)).ToDictionary(x=>x.Key,x=>x.First());
        foreach(string name in new[]{"cat","icw","dance920"}){
            var path="Assets/Resources/"+name+".anim";
            if(File.Exists(path))continue; // 不覆盖手工编辑过的动作
            var d=new PetDance(name);
            var clip=new AnimationClip{name=name,frameRate=d.rate};
            var bindings=new List<EditorCurveBinding>();
            var curves=new List<AnimationCurve>();
            foreach(var track in d.tracks){
                var t=bones[Key(track.Key)];
                string bonePath=AnimationUtility.CalculateTransformPath(t,model.transform);
                var samples=track.Value.Select(q=>t.localRotation*q).ToArray();
                for(int i=1;i<samples.Length;i++){
                    var q=samples[i];
                    if(Quaternion.Dot(samples[i-1],q)<0)samples[i]=new Quaternion(-q.x,-q.y,-q.z,-q.w);
                }
                for(int axis=0;axis<4;axis++){
                    var frames=new Keyframe[d.count];
                    for(int i=0;i<d.count;i++)frames[i]=new Keyframe(i/d.rate,samples[i][axis]);
                    bindings.Add(EditorCurveBinding.FloatCurve(bonePath,typeof(Transform),"m_LocalRotation."+"xyzw"[axis]));
                    curves.Add(new AnimationCurve(frames));
                }
            }
            AnimationUtility.SetEditorCurves(clip,bindings.ToArray(),curves.ToArray());
            clip.EnsureQuaternionContinuity();
            AssetDatabase.CreateAsset(clip,path);
            Debug.Log("Exported "+name+" "+clip.length+" s, curves="+curves.Count);
        }
        AssetDatabase.SaveAssets();
        var controller=AssetDatabase.LoadAssetAtPath<UnityEditor.Animations.AnimatorController>("Assets/Motions.controller");
        if(!controller)controller=UnityEditor.Animations.AnimatorController.CreateAnimatorControllerAtPath("Assets/Motions.controller");
        if(controller.layers.Length==0)controller.AddLayer("Base Layer");
        foreach(var name in new[]{"cat","icw","dance920"}){
            var clip=Resources.Load<AnimationClip>(name);
            if(clip && !controller.animationClips.Contains(clip)){
                controller.AddMotion(clip);EditorUtility.SetDirty(controller);
            }
        }
        AssetDatabase.SaveAssets();
        if(!File.Exists("Assets/MotionStudio.prefab")){
            var instance=Object.Instantiate(model);
            instance.name="MotionStudio";
            var a=instance.GetComponent<Animator>();if(!a)a=instance.AddComponent<Animator>();
            a.runtimeAnimatorController=controller;
            PrefabUtility.SaveAsPrefabAsset(instance,"Assets/MotionStudio.prefab");
            Object.DestroyImmediate(instance);
        }
    }
}


