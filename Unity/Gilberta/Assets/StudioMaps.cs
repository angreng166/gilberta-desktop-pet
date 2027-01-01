using UnityEngine;
using System.Collections.Generic;

// Public material images converted to PNG without changing channel order.
// Bind once, retaining the desktop rig, custom expression atlas and UV transforms.
internal sealed class StudioMaps {
    readonly Dictionary<string,Texture2D> textures=new Dictionary<string,Texture2D>();
    public int Count=>textures.Count;
    Texture2D Map(string id){
        if(textures.TryGetValue(id,out var cached))return cached;
        var bytes=Resources.Load<TextAsset>("StudioMaps/T_actor_"+id);
        if(!bytes)throw new System.IO.FileNotFoundException(id);
        bool ramp=id.EndsWith("_RD")||id.EndsWith("_RS");
        var t=new Texture2D(2,2,TextureFormat.RGBA32,!ramp,!id.EndsWith("_D")){
            name=id,wrapMode=ramp?TextureWrapMode.Clamp:TextureWrapMode.Repeat,
            mipMapBias=ramp?0:id.EndsWith("_D")?-.32f:-.12f,anisoLevel=ramp?1:8,filterMode=ramp?FilterMode.Bilinear:FilterMode.Trilinear};
        if(!t.LoadImage(bytes.bytes,true))throw new System.IO.InvalidDataException(id);
        Resources.UnloadAsset(bytes);
        textures.Add(id,t);return t;
    }
    public void Apply(string slot,Material m){
        switch(slot){
        case "发":case "尾巴":
            if(slot=="发")m.mainTexture=Map("aglina_hair_01_D");
            m.SetTexture("_Detail",Map("aglina_hair_01_HN"));
            m.SetTexture("_Mask",Map("aglina_hair_01_P"));
            m.SetTexture("_Ramp",Map("common_hair_01_RD"));
            m.SetTexture("_Accent",Map("aglina_hair_01_RS"));
            break;
        case "面":
            m.mainTexture=Map("aglina_face_01_D");
            m.SetTexture("_Mask",Map("common_female_face_01_SDF"));
            m.SetTexture("_Ramp",Map("common_face_01_RD"));
            break;
        case "目":m.mainTexture=Map("aglina_iris_01_D");break;
        case "Cloth":
            m.mainTexture=Map("aglina_cloth_01_D");
            m.SetTexture("_Detail",Map("aglina_cloth_01_N"));
            m.SetTexture("_Mask",Map("aglina_cloth_01_M"));
            m.SetTexture("_Ramp",Map("common_cloth_04_RD"));
            m.SetTexture("_Accent",Map("aglina_cloth_01_E"));
            break;
        }
    }
}
