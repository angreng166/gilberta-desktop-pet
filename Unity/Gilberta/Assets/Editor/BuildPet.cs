using UnityEngine;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using System.IO;
public static class BuildPet {
    // Validate before importing or writing player data. Source distributions
    // intentionally exclude local models and private recordings.
    [MenuItem("Gilberta/Check local resources")]
    public static void ValidateLocalResources(){
        var missing=new System.Collections.Generic.List<string>();
        foreach(var asset in new[]{
            "Model.glb", "Resources/Gilberta.bytes", "Resources/DetailRig.bytes",
            "Resources/MotionData/cat.bytes", "Resources/MotionData/icw.bytes",
            "Resources/MotionData/dance920.bytes", "Resources/SpeechCurves.bytes",
            "Resources/StudioFaces.txt", "StreamingAssets/MotionData/Leisure/627.bytes",
            "StreamingAssets/MotionData/Leisure/loop627.bytes"
        }){
            var file=new FileInfo(Path.Combine(Application.dataPath,asset));
            if(!file.Exists||file.Length==0)missing.Add(asset);
        }
        if(missing.Count!=0)throw new InvalidDataException("Missing or empty files under Assets. Restore your local resources before building:\n"+string.Join("\n",missing));
        Debug.Log("Pet resource preflight passed");
    }
    [MenuItem("Gilberta/Build desktop")]
    public static void Run(){
        ValidateLocalResources();
        GilbertaAnimationTools.Import(); const string path="Assets/Desktop.unity";
        if(!File.Exists(path)){
            var scene=EditorSceneManager.NewScene(NewSceneSetup.EmptyScene,NewSceneMode.Single);
            new GameObject("Gilberta").AddComponent<Gilberta>();
            EditorSceneManager.SaveScene(scene,path);
        }
        EditorBuildSettings.scenes=new[]{new EditorBuildSettingsScene(path,true)};
        PlayerSettings.companyName="GilbertaLocal";
        PlayerSettings.productName="Gilberta Unity";
        PlayerSettings.defaultScreenWidth=600;PlayerSettings.defaultScreenHeight=800;
        PlayerSettings.fullScreenMode=FullScreenMode.Windowed;
        PlayerSettings.resizableWindow=false;
        PlayerSettings.useFlipModelSwapchain=false;
        PlayerSettings.runInBackground=true;
        PlayerSettings.SetScriptingBackend(BuildTargetGroup.Standalone,ScriptingImplementation.Mono2x);
        var args=System.Environment.GetCommandLineArgs();
        var folder=System.Array.IndexOf(args,"-petCandidate")>=0?"DesktopCandidate":
            System.Array.IndexOf(args,"-petStage")>=0?"ContactTest":"Desktop";
        var exe=Path.GetFullPath("../"+folder+"/GilbertaUnity.exe");
        var report=BuildPipeline.BuildPlayer(new[]{path},exe,BuildTarget.StandaloneWindows64,BuildOptions.None);
        if(report.summary.result!=BuildResult.Succeeded)throw new System.Exception("Build failed "+report.summary.totalErrors);
        // Keep optional outfit and preview files outside Assets and the source archive.
        foreach(var file in new[]{"Cardigan.bytes","cat.png","idle.png","icw.png"}){
            var local=Path.GetFullPath("../LocalAssets/"+file);
            if(!File.Exists(local))local=Path.GetFullPath("../Desktop/"+file);
            var target=Path.Combine(Path.GetDirectoryName(exe),file);
            if(File.Exists(local)&&!string.Equals(local,target,System.StringComparison.OrdinalIgnoreCase))File.Copy(local,target,true);
        }
        Debug.Log("Build succeeded "+exe);
    }
}


