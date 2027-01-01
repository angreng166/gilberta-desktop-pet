using UnityEngine;

// Render from the key light after skinning and cloth, before the portrait camera.
public sealed class PortraitKey : MonoBehaviour {
    Camera key;
    Transform chest,head,leftEye,rightEye;
    RenderTexture map;
    Shader depth;
    static readonly Vector3 keyDirection=new Vector3(-.36f,.62f,-.76f).normalized;
    public void Init(Transform torso,Transform skull,Transform left,Transform right){
        chest=torso;head=skull;leftEye=left;rightEye=right;
        depth=Resources.Load<Shader>("PortraitDepth");
        if(!depth||!depth.isSupported||!SystemInfo.SupportsRenderTextureFormat(RenderTextureFormat.RFloat))return;
        key=new GameObject("Portrait soft shadows").AddComponent<Camera>();
        key.cullingMask&=~(1<<2);key.enabled=false;key.orthographic=true;key.orthographicSize=1.23f;key.aspect=1;
        key.nearClipPlane=.1f;key.farClipPlane=6;key.allowMSAA=false;key.allowHDR=false;
        key.clearFlags=CameraClearFlags.SolidColor;key.backgroundColor=Color.white;key.useOcclusionCulling=false;
        key.transform.rotation=Quaternion.LookRotation(-keyDirection);
        map=new RenderTexture(1536,1536,24,RenderTextureFormat.RFloat,RenderTextureReadWrite.Linear);
        map.filterMode=FilterMode.Point;map.wrapMode=TextureWrapMode.Clamp;key.targetTexture=map;
        Debug.Log("PORTRAIT key ready");
    }
    void OnPreCull(){
        Shader.SetGlobalVector("_StudioKey",keyDirection);
        if(head){
            var eyes=leftEye&&rightEye?(leftEye.position+rightEye.position)*.5f:head.position;
            Shader.SetGlobalVector("_PortraitHead",eyes);
            Shader.SetGlobalVector("_PortraitUp",head.up);
            Shader.SetGlobalVector("_PortraitRight",leftEye&&rightEye?(leftEye.position-rightEye.position).normalized:head.right);
            var gaze=leftEye&&rightEye?(leftEye.forward+rightEye.forward)*.5f:head.forward;
            Shader.SetGlobalVector("_GazeDelta",gaze-head.forward);
            Shader.SetGlobalVector("_StudioSun",head.InverseTransformDirection(keyDirection));
        }
        if(!key||!chest)return;
        var tr=key.transform;
        var c=chest.position-Vector3.up*.21f;
        float step=2*key.orthographicSize/map.width;
        var q=Quaternion.Inverse(tr.rotation)*c;
        q.x=Mathf.Round(q.x/step)*step;q.y=Mathf.Round(q.y/step)*step;
        tr.position=tr.rotation*q+keyDirection*3;
        key.RenderWithShader(depth,"");
        Shader.SetGlobalMatrix("_PortraitView",key.worldToCameraMatrix);
        Shader.SetGlobalTexture("_PortraitMap",map);
        Shader.SetGlobalFloat("_PortraitTexel",1f/map.width);
        Shader.SetGlobalFloat("_PortraitReady",1);
    }
    void OnDestroy(){
        Shader.SetGlobalFloat("_PortraitReady",0);
        if(key){key.targetTexture=null;Destroy(key.gameObject);}
        if(map){map.Release();Destroy(map);}
    }
}
