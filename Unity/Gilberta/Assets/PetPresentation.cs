using UnityEngine;
// Resolve 2x supersampling before drawing the IMGUI desktop controls.
public sealed class PetPresentation:MonoBehaviour{
    Camera source;Material mat;RenderTexture tex;
    public static void Attach(Camera cam){
        var shader=Resources.Load<Shader>("PetResolve");
        if(!shader||!shader.isSupported)return;
        var output=new GameObject("Pet display").AddComponent<Camera>();
        output.depth=cam.depth+1;output.cullingMask=0;output.allowMSAA=false;output.allowHDR=false;
        output.clearFlags=CameraClearFlags.SolidColor;output.backgroundColor=DesktopPet.Key;
        var display=output.gameObject.AddComponent<PetPresentation>();
        display.mat=new Material(shader);display.source=cam;
        display.mat.SetColor("_Background",DesktopPet.Key);
        display.mat.SetFloat("_Keyed",DesktopPet.Check?0:1);
        cam.backgroundColor=Color.clear;
        display.Update();
    }
    void Update(){
        if(!source)return;
        float factor=Mathf.Min(2,Mathf.Sqrt(4800000f/Mathf.Max(1,Screen.width*Screen.height)));
        int w=Mathf.RoundToInt(Screen.width*factor),h=Mathf.RoundToInt(Screen.height*factor);
        if(w<=0||h<=0||(tex&&tex.width==w&&tex.height==h))return;
        if(tex){source.targetTexture=null;tex.Release();Destroy(tex);}
        tex=new RenderTexture(w,h,24,RenderTextureFormat.ARGB32){filterMode=FilterMode.Bilinear};
        source.targetTexture=tex;mat.SetTexture("_PortraitTex",tex);
    }
    void OnRenderImage(RenderTexture src,RenderTexture dst){
        if(tex)Graphics.Blit(src,dst,mat);else Graphics.Blit(src,dst);
    }
    void OnDestroy(){if(tex){tex.Release();Destroy(tex);}if(mat)Destroy(mat);}
}

