using UnityEngine;
using System;
using System.IO;
using System.Text;
using System.Collections.Generic;
using System.Linq;

// Tracks are imported once, in local Unity coordinates. No parsing in Update.
// The desktop update and Unity player builds use the same external track.
// Existing baked clips stay in Resources and keep their original lookup.
internal static class MotionSource {
    const string Document="Leisure/627";
    static bool External(string key){
        if(key==Document||key=="Leisure/loop627"||key=="Leisure/staffCompanions"||key=="Leisure/studioDrape")return true;
        if(key==null||key.Length<11)return false;
        string suffix=key.Substring(key.Length-3);
        if(!int.TryParse(suffix,out int id)||!LeisureLibrary.IsTeamStaff(id))return false;
        return key=="Leisure/"+suffix||key=="Leisure/wand"+suffix||key=="Leisure/face"+suffix;
    }
    static string SourcePath(string key)=>Path.Combine(Application.streamingAssetsPath,"MotionData",key+".bytes");
    internal static bool Has(string key)=>External(key)?File.Exists(SourcePath(key)):Resources.Load<TextAsset>("MotionData/"+key)!=null;
    internal static byte[] Read(string key){
        if(External(key))return File.ReadAllBytes(SourcePath(key));
        var asset=Resources.Load<TextAsset>("MotionData/"+key);
        if(!asset)throw new FileNotFoundException("MotionData/"+key+".bytes");
        return asset.bytes;
    }
}
public sealed class PetDance {
    public readonly int count;
    public readonly float rate;
    public readonly Vector3[] root;
    public readonly Dictionary<string,Quaternion[]> tracks=new Dictionary<string,Quaternion[]>();
    public readonly Dictionary<string,float[]> face=new Dictionary<string,float[]>();
    static string Name(BinaryReader r)=>Encoding.UTF8.GetString(r.ReadBytes(r.ReadUInt16()));
    public PetDance(string key) {
        using(var r=new BinaryReader(new MemoryStream(MotionSource.Read(key)))) {
            count=r.ReadInt32(); rate=r.ReadSingle();
            root=new Vector3[count];
            for(int i=0;i<count;i++) root[i]=new Vector3(r.ReadSingle(),r.ReadSingle(),r.ReadSingle());
            for(int j=r.ReadInt32();j>0;j--){
                var q=tracks[Name(r)]=new Quaternion[count];
                for(int i=0;i<count;i++) q[i]=new Quaternion(r.ReadSingle(),r.ReadSingle(),r.ReadSingle(),r.ReadSingle()).normalized;
            }
            for(int j=r.ReadInt32();j>0;j--){
                var values=face[Name(r)]=new float[count];
                for(int i=0;i<count;i++)values[i]=r.ReadSingle();
            }
            if(r.BaseStream.Position!=r.BaseStream.Length)throw new InvalidDataException(key);
        }
    }
}
public sealed partial class Gilberta : MonoBehaviour {
    Camera cam;
    Transform root;
    readonly Dictionary<string,Transform> bones=new Dictionary<string,Transform>();
    readonly Dictionary<Transform,Quaternion> rest=new Dictionary<Transform,Quaternion>(), start=new Dictionary<Transform,Quaternion>();
    readonly List<Action<int,int,float>> pose=new List<Action<int,int,float>>();
    readonly List<Action> clear=new List<Action>();
    PetDance[] dances;
    AnimationClip[] clips;
    PetPhysics spring;
    readonly List<(Transform joint,Vector3 socket,Quaternion bind)> backMount=new List<(Transform,Vector3,Quaternion)>();
    void SeatBackMount(){
        foreach(var part in backMount){
            var t=part.joint;
            t.localPosition=part.socket;
            // Bound authored swing in parent space so the clasp follows the spine.
            t.localRotation=Quaternion.RotateTowards(part.bind,t.localRotation,t.name=="tp_base_Back_a_01_jnt"?2f:3f);
        }
    }
    CuffSolver cuffs;
    void OnDestroy(){cuffs?.Dispose();knitTension?.Dispose();}
    bool physicsOn=true;
    int mode;
    float clock,blend,yaw;
    bool paused;
    Vector3 origin;
    public static string RigKey(string n){
        // Keep numeric field boundaries. In particular, rows 1_10 and 11_0 differ.
        if(n.StartsWith("スカート_")||n.Contains("QB_")||n.StartsWith("QJ_"))return n;
        return n.Replace(".","").Replace(" ","").Replace("_","").ToLowerInvariant();
    }
    const int RelaxAlpha=4;
    float TakeDuration=>(dances[mode].count-1)/dances[mode].rate;
    bool IsTake=>mode==RelaxAlpha||mode==SpecialDash;
    internal float DashSeconds=>mode==SpecialDash?clock:-1;
    float RelaxFrame=>IsTake?Mathf.Min(clock*dances[mode].rate,dances[mode].count-1):-1;
    float RelaxPhase=>mode==RelaxAlpha?Mathf.Clamp01(clock/TakeDuration):-1;
    RelaxAlphaFace relaxFace,dashFace;
    internal void SampleRelaxFace(float speech,bool automatic){
        if(mode==RelaxAlpha&&relaxFace==null)relaxFace=new RelaxAlphaFace(this,dances[mode].count);
        if(mode==SpecialDash&&dashFace==null)dashFace=new RelaxAlphaFace(this,FlightEnd+1,"specialDashFace");
        var active=mode==SpecialDash?dashFace:relaxFace;
        float facialFrame=RelaxFrame;
        if(mode==SpecialDash){
            speech=Mathf.Max(speech,Mathf.InverseLerp(251,262,facialFrame));
            facialFrame=Mathf.Min(facialFrame,FlightEnd);
            automatic&=RelaxFrame<=FlightEnd;
        }
        active?.Apply(facialFrame,automatic?Mathf.SmoothStep(0,1,blend):0,speech);
    }
    int previousPreset=-1;
    static readonly string[] names={"idle","cat","icw","dance920","relaxAlpha","specialDash"};
    internal Quaternion LibraryBind(Transform t)=>rest.TryGetValue(t,out var q)?q:t.localRotation;
    public Transform Model=>root;
    internal float ViewYaw=>yaw;
    internal void TurnToViewer(float angle){
        yaw=angle;
        root.localRotation=Quaternion.Euler(0,yaw,0);
    }
    internal bool BackView=>Mathf.Abs(Mathf.DeltaAngle(yaw,180))<=45;
    internal PetDance Original610=>dances[RelaxAlpha];
    internal Quaternion PetView=>recording?cam.transform.rotation:Quaternion.Euler(pitch,0,0);
    public Transform Bone(string name){bones.TryGetValue(RigKey(name),out var b);return b;}
    string startupFailure;
    async void Start(){
        Application.targetFrameRate=60;
        QualitySettings.vSyncCount=0;
        Application.runInBackground=true;
        cam=new GameObject("Portrait").AddComponent<Camera>();
        cam.transform.position=new Vector3(0,.86f,-4);
        cam.clearFlags=CameraClearFlags.SolidColor;
        cam.backgroundColor=DesktopPet.Key;
        cam.orthographic=true;cam.orthographicSize=1.10f;
        cam.allowHDR=false;cam.allowMSAA=false;
        window=gameObject.AddComponent<DesktopPet>();
        try{
            var model=Resources.Load<TextAsset>("Gilberta");
            if(!model)throw new FileNotFoundException("Assets/Resources/Gilberta.bytes");
            var glb=await UniGLTF.GltfUtility.LoadBytesAsync("Gilberta.glb",model.bytes,new VRMShaders.ImmediateCaller());
            glb.ShowMeshes();
            root=glb.transform;
            if(!root.GetComponent<Animator>())root.gameObject.AddComponent<Animator>();
            foreach(var t in glb.Nodes)if(t!=null && !bones.ContainsKey(RigKey(t.name)))bones.Add(RigKey(t.name),t);
            foreach(var t in bones.Values){
                rest[t]=t.localRotation;
                if(ArmholeTension.Mounted(t.name))backMount.Add((t,t.localPosition,t.localRotation));
            }
            Debug.Log("Back mount joints="+backMount.Count);
            var shader=Resources.Load<Shader>("PetToon");
            var maps=new StudioMaps();
            foreach(var rend in root.GetComponentsInChildren<Renderer>(true)){
                var list=rend.sharedMaterials;
                for(int i=0;i<list.Length;i++){
                    var src=list[i];string n=src.name;
                    var m=new Material(shader){name=n,mainTexture=src.mainTexture};
                    m.mainTextureScale=src.mainTextureScale;m.mainTextureOffset=src.mainTextureOffset;
                    bool face=n=="面"||n.Contains("目")||n=="睫眉"||n=="表情";
                    m.SetFloat("_Flat",face?1:0);
                    float surface=n=="发"||n=="尾巴"?1:n=="肌"||n=="面"?2:n=="Cloth"?3:n=="目"?4:n=="目白"?5:0;
                    m.SetFloat("_Surface",surface);
                    m.SetFloat("_Ink",surface==1?.00122f:surface==3?.00105f:n=="肌"?.00072f:0);
                    m.SetFloat("_Cut",n=="目影"||n=="发影"||n=="目HL"?2:n=="表情"||n=="睫眉"||n=="发"?.42f:0f);
                    m.SetFloat("_Light",n=="发"?1.30f:1.13f);
                    m.SetFloat("_Cull",n=="发"?2:0);
                    maps.Apply(n,m);
                    list[i]=m;
                    Debug.Log("Surface "+n+" "+src.mainTexture?.width);
                }
                rend.sharedMaterials=list;
                if(rend is SkinnedMeshRenderer s)s.updateWhenOffscreen=true;
            }
            Debug.Log("STUDIO maps="+maps.Count);
            cam.gameObject.AddComponent<PortraitKey>().Init(Bone("上半身2"),Bone("頭"),Bone("目.L"),Bone("目.R"));
            dances=new[]{null,new PetDance("cat"),new PetDance("icw"),new PetDance("dance920"),new PetDance("relaxAlpha"),new PetDance("specialDash")};
            clips=new[]{null,Resources.Load<AnimationClip>("cat"),Resources.Load<AnimationClip>("icw"),Resources.Load<AnimationClip>("dance920"),null,null};
            spring=new PetPhysics(this,bones.Values);
            cuffs=new CuffSolver(this,root.GetComponentInChildren<SkinnedMeshRenderer>());
            Wear(Array.IndexOf(Environment.GetCommandLineArgs(),"-cardigan")>=0||(!DesktopPet.Check&&LoadInt("cardigan",0)==1));
            InitPet();
            bool ensemblePreview=!testing&&Array.IndexOf(Environment.GetCommandLineArgs(),"-ensemblePreview")>=0;
            bool equipPreview=!testing&&Array.IndexOf(Environment.GetCommandLineArgs(),"-equip506")>=0;
            bool wandPreview=!testing&&Array.IndexOf(Environment.GetCommandLineArgs(),"-wandPreview")>=0;
            bool previewStretch=!testing && Array.IndexOf(Environment.GetCommandLineArgs(),"-stretchPreview")>=0;
            bool previewFloat=!testing && Array.IndexOf(Environment.GetCommandLineArgs(),"-floatPreview")>=0;
            bool relaxPreview=!testing&&Array.IndexOf(Environment.GetCommandLineArgs(),"-relaxAlpha")>=0;
            bool dashPreview=!testing&&Array.IndexOf(Environment.GetCommandLineArgs(),"-specialDash")>=0;
            if(dashPreview)yaw=42;
            if(relaxPreview||dashPreview){loop=true;speed=1;}
            Switch(dashPreview?SpecialDash:relaxPreview?RelaxAlpha:equipPreview||ensemblePreview||wandPreview||previewStretch||previewFloat?0:testing?1:LoadInt("motion",1)==RelaxAlpha?0:Mathf.Clamp(LoadInt("motion",1),0,SpecialDash));
            if(ensemblePreview)expression.Leisure.library.Start(618);
            if(wandPreview)expression.Leisure.Request(14);
            if(equipPreview)expression.Leisure.Request(PetIdle.Titles.Length+Array.IndexOf(LeisureLibrary.MenuIds,506));
            if(!testing&&Array.IndexOf(Environment.GetCommandLineArgs(),"-variantMenu")>=0)Tab(6);
            if(previewStretch||previewFloat)expression.Leisure.Request(previewFloat?9:3);
            if(!testing&&Array.IndexOf(Environment.GetCommandLineArgs(),"-refIdle")>=0){Switch(0);expression.Leisure.Request(10);StartCoroutine(PreviewTakes());}
            Debug.Log("PET_READY bones="+bones.Count+" meshes="+glb.SkinnedMeshRenderers.Count);
            if(DesktopPet.Sandbox && Array.IndexOf(Environment.GetCommandLineArgs(),"-petFit")>=0)StartCoroutine(FitCheck());
            if(DesktopPet.Check){
                var args=Environment.GetCommandLineArgs();
                if(Array.IndexOf(args,"-speechReview")>=0)StartCoroutine(SpeechReview());else if(Array.IndexOf(args,"-curveReview")>=0)StartCoroutine(CurveReview());else if(Array.IndexOf(args,"-libraryReview")>=0)StartCoroutine(LibraryReview());else if(Array.IndexOf(args,"-dashReview")>=0)StartCoroutine(ReviewDash());else if(Array.IndexOf(args,"-relaxReview")>=0)StartCoroutine(ReviewRelaxAlpha());else if(Array.IndexOf(args,"-faceReview")>=0)StartCoroutine(FaceReview());else if(Array.IndexOf(args,"-idleReview")>=0)StartCoroutine(IdleReview(Array.IndexOf(args,"-filmIdle")>=0));
                else if(panelTest&&DesktopPet.Sandbox&&Array.IndexOf(args,"-speechLive")>=0)StartCoroutine(SpeechLive());
                else if(panelTest)StartCoroutine(CheckUI());
                else if(Array.IndexOf(args,"-naturalFilm")>=0)StartCoroutine(RecordDemo(true));
                else if(Array.IndexOf(args,"-naturalProbe")>=0){MotionProbe(true);Application.Quit();}
                else if(Array.IndexOf(args,"-trailProbe")>=0){MotionProbe();Application.Quit();}
                else if(Array.IndexOf(args,"-petFilm")>=0)StartCoroutine(RecordDemo());
                else StartCoroutine(Checks());
            }
            if(!DesktopPet.Check&&Array.IndexOf(Environment.GetCommandLineArgs(),"-speechDemo")>=0)
                StartCoroutine(SpeechDemo());
        }catch(Exception e){
            Debug.LogException(e);
            if(DesktopPet.Check){Application.Quit(1);return;}
            // A partial asset install must not leave an invisible, non-interactive window.
            startupFailure=!Resources.Load<TextAsset>("Gilberta")
                ?"缺少角色模型。请将兼容的模型放入 Assets/Resources/Gilberta.bytes 后重新构建。"
                :"角色加载失败，请检查模型、动作与材质资源。详细信息见 Unity 日志。";
            if(root)root.gameObject.SetActive(false);
            if(voice)voice.enabled=false;
        }
    }
    System.Collections.IEnumerator PreviewTakes(){
        foreach(int id in new[]{10,11}){
            if(id==11)expression.Leisure.Request(id);
            float start=Time.realtimeSinceStartup;
            while(expression.Leisure.Current!=id){
                if(Time.realtimeSinceStartup-start>2)yield break;
                yield return null;
            }
            var times=new List<float>(1800);
            while(expression.Leisure.Current==id){
                times.Add(Time.unscaledDeltaTime*1000);
                yield return null;
            }
            times.Sort();
            if(times.Count>0)Debug.Log($"PREVIEW {id} frames={times.Count} median={times[times.Count/2]:F2}ms p95={times[(int)(times.Count*.95f)]:F2}ms");
            if(paused||mode!=0||expression.Leisure.Current>=0||Time.realtimeSinceStartup-start<1)yield break;
        }
    }
    PetDance stopL,stopR;
    const int FlightEnd=262;
    float DashFollowPhase=>mode==SpecialDash&&RelaxFrame<=FlightEnd?RelaxFrame/FlightEnd:-1;
    Transform ActiveShaft=>DashFollowPhase>=0||mode==0&&wandKey!=0&&staff.Shaft.localScale.y>.96f?staff.Shaft:null;
    void Switch(int next){
        if(mode!=next){
            relaxFace?.Apply(-1,0,0);dashFace?.Apply(-1,0,0);
        }
        if(next==SpecialDash&&staff==null)staff=new DashStaff(root,dances[next]);
        if(next==SpecialDash){
            stopL??=new PetDance("dashStopL");
            stopR??=new PetDance("dashStopR");
            bool left=UnityEngine.Random.value<.5f;
            if(recording&&testing){
                var args=System.Environment.GetCommandLineArgs();
                if(System.Array.IndexOf(args,"-stopL")>=0)left=true;
                if(System.Array.IndexOf(args,"-stopR")>=0)left=false;
            }
            dances[next]=left?stopL:stopR;
            Debug.Log("Sprint stop "+(left?"L":"R"));
        }
        staff?.Show(next==SpecialDash);
        if(expression!=null&&mode!=next){
            var presets=expression.Presets;
            // Use the authored face unless the user explicitly selects another preset.
            if(next==RelaxAlpha||next==SpecialDash){
                if(!IsTake)previousPreset=presets.Selected;
                presets.Select(-1);
            }else if(IsTake&&presets.Selected<0){
                presets.Select(previousPreset);
            }
        }
        expression?.Reset();
        ended=false;
        foreach(var a in clear)a();
        clear.Clear();pose.Clear();start.Clear();
        spring.StripMotion();
        origin=root.localPosition;
        foreach(var t in rest.Keys)start[t]=t.localRotation;
        mode=next;clock=0;blend=0;paused=false;
        var d=dances[mode];if(d==null)return;
        int hits=0;
        foreach(var pair in d.tracks){
            var t=Bone(pair.Key);if(!t){Debug.LogWarning("No bone "+pair.Key);continue;}
            hits++; var q=pair.Value;var bind=rest[t];
            if(!clips[mode])pose.Add((a,b,f)=>t.localRotation=bind*Quaternion.Slerp(q[a],q[b],f));
        }
        foreach(var s in root.GetComponentsInChildren<SkinnedMeshRenderer>()){
            var mesh=s.sharedMesh;
            for(int j=0;j<mesh.blendShapeCount;j++){
                int id=j;
                if(!d.face.TryGetValue(mesh.GetBlendShapeName(id),out var values))continue;
                pose.Add((a,b,f)=>s.SetBlendShapeWeight(id,Mathf.Lerp(values[a],values[b],f)*90));
                clear.Add(()=>s.SetBlendShapeWeight(id,0));
            }
        }
        Debug.Log("DANCE "+names[mode]+" "+hits+"/"+d.tracks.Count+" frames="+d.count);
    }
    void Update(){
        if(startupFailure!=null){
            if(Input.GetKeyDown(KeyCode.Escape))Application.Quit(1);
            return;
        }
        if(dances==null||recording)return;
        if(testing&&!panelTest){if(!paused)SamplePose(Time.deltaTime);return;}
        Control();
        if(!paused)SamplePose(Mathf.Min(Time.deltaTime,.085f)*speed);
        else if(expression!=null)SamplePose(0);
        Act();
    }
    void SamplePose(float dt){
        ResetWristBands();
        expression?.BeginFrame();
        if(IsTake){
            // Keep the start and end poses of each imported take.
            if(clock+dt>=TakeDuration){
                if(loop){
                    float carry=Mathf.Repeat(clock+dt,TakeDuration);
                    if(mode==SpecialDash)Switch(SpecialDash);
                    clock=carry-dt;
                }
                else{paused=ended=true;clock=TakeDuration;dt=0;}
            }
        }else if(mode!=0 && clock+dt>=dances[mode].count/dances[mode].rate){
            // Crossfade the wrap, including any discontinuity in root translation.
            if(!loop){paused=ended=true;dt=0;clock=(dances[mode].count-1)/dances[mode].rate;}else{
            float carry=clock+dt-dances[mode].count/dances[mode].rate;
            Switch(mode);
            clock=carry-dt;}
        }
        clock+=dt;
        blend=Mathf.Min(1,blend+dt*(mode==SpecialDash?7.5f:3.2f));
        foreach(var pair in rest)pair.Key.localRotation=pair.Value;
        var d=dances[mode];
        if(d==null){
            root.localPosition=Vector3.zero;
            float h=Mathf.Sin(clock*1.4f);
            if(expression==null){
            var spine=Bone("上半身2");if(spine)spine.Rotate(h*1.2f,0,Mathf.Sin(clock*.7f)*1.6f);
            var head=Bone("頭");if(head)head.Rotate(-h*.8f,4*Mathf.Sin(clock*.65f),0);}
            foreach(string side in new[]{"L","R"}){
                var arm=Bone("腕."+side);var elbow=Bone("ひじ."+side);
                if(arm&&elbow)arm.rotation=Quaternion.FromToRotation(elbow.position-arm.position,root.TransformDirection(new Vector3(side=="L"?.52f:-.52f,-1,-.1f)))*arm.rotation;
            }
        }else{
            float frame=clock*d.rate%d.count;
            int a=(int)frame,b=Mathf.Min(a+1,d.count-1);
            foreach(var fn in pose)fn(a,b,frame-a);
            if(mode==SpecialDash){
                if(a<=FlightEnd)staff.Pose(a,Mathf.Min(b,FlightEnd),frame-a);
                else if(staff.Shaft.gameObject.activeSelf)staff.Show(false);
            }
            if(clips[mode])clips[mode].SampleAnimation(root.gameObject,frame/d.rate);
            root.localPosition=Vector3.Lerp(d.root[a],d.root[b],frame-a);
        }
        if(blend<1){
            float weight=Mathf.SmoothStep(0,1,blend);
            root.localPosition=Vector3.Lerp(origin,root.localPosition,weight);
            foreach(var pair in start)pair.Key.localRotation=Quaternion.Slerp(pair.Value,pair.Key.localRotation,weight);
        }
    }
    void LateUpdate(){
        if(startupFailure!=null||cuffs==null || (paused && expression==null) || recording)return;
        SeatBackMount();
        if(physicsOn){
            cuffs.FitArms();
            FitGrip();
            spring.Step(Time.deltaTime,expression?.Leisure,RelaxPhase,ActiveShaft,DashFollowPhase);
            if(!cardigan)cuffs.Simulate(Time.deltaTime);
        }
        if(!physicsOn)FitGrip();
        SkirtStep(Time.deltaTime);
        if(mode==SpecialDash)staff.Draw(RelaxFrame,cam);
        if(expression!=null){expression.Leisure.Present();FrameBody();}
    }
    // Hidden test windows can have a black swap chain. Read a real camera
    // render so the pose checks also work while the desktop is in use.
    Texture2D CapturePose(){
        var old=RenderTexture.active;
        var original=cam.targetTexture;
        var rt=RenderTexture.GetTemporary(900,1080,24);
        var pic=new Texture2D(rt.width,rt.height,TextureFormat.RGB24,false);
        try{
            cam.targetTexture=rt;cam.Render();RenderTexture.active=rt;
            pic.ReadPixels(new Rect(0,0,rt.width,rt.height),0,0);
        }finally{
            cam.targetTexture=original;RenderTexture.active=old;
            RenderTexture.ReleaseTemporary(rt);
        }
        return pic;
    }
    System.Collections.IEnumerator Checks(){
        // The packaged .anim tracks must match sampled source keys at the stock pose.
        foreach(int m in new[]{1,2,3}){
            var d=dances[m];
            int samples=0;float error=0;
            foreach(int i in new[]{0,20,d.count/3,d.count/2,d.count-1}){
                clips[m].SampleAnimation(root.gameObject,i/d.rate);
                foreach(var pair in d.tracks){
                    var t=Bone(pair.Key);
                    float delta=Quaternion.Angle(rest[t]*pair.Value[i],t.localRotation);
                    if(delta>error)error=delta;
                    samples++;
                }
            }
            Debug.Log("CLIP "+names[m]+(error<.25f?" OK":" MISMATCH")+" samples="+samples+" maxDegrees="+error);
        }
        foreach(int m in new[]{1,2,0}){
            Switch(m);yield return new WaitForSeconds(.7f);
            yield return new WaitForEndOfFrame();
            var pic=CapturePose();
            File.WriteAllBytes(Path.Combine(Application.dataPath,"..",names[m]+".png"),pic.EncodeToPNG());
            Destroy(pic);
            Debug.Log("contact="+spring.contact);
            Debug.Log("SHOT "+names[m]+" head="+Bone("頭").position);
        }
        foreach(var skin in root.GetComponentsInChildren<SkinnedMeshRenderer>()){
            var mesh=skin.sharedMesh;
            Debug.Log($"SURF {mesh.vertexCount} nodes={skin.bones.Length} readable={mesh.isReadable} submesh={mesh.subMeshCount} uv2={mesh.uv2.Length} scale={skin.transform.lossyScale}");
            for(int i=0;i<mesh.subMeshCount;i++)Debug.Log("SURF "+skin.sharedMaterials[i].name+" "+mesh.GetIndexCount(i));
        }
        foreach(int f in new[]{0,210,410,125,320,555,720}){
            int m=f==0?0:f==210||f==125?1:2;
            Switch(m);
            paused=true;spring.Reset();cuffs.Reset();
            for(int j=0;j<14;j++){
                foreach(var pair in rest)pair.Key.localRotation=pair.Value;
                if(m==0){
                    root.localPosition=Vector3.zero;
                    foreach(string side in new[]{"L","R"}){
                        var arm=Bone("腕."+side);var elbow=Bone("ひじ."+side);
                        arm.rotation=Quaternion.FromToRotation(elbow.position-arm.position,root.TransformDirection(new Vector3(side=="L"?.52f:-.52f,-1,-.1f)))*arm.rotation;
                    }
                }else{
                    clips[m].SampleAnimation(root.gameObject,(f-1)/dances[m].rate);
                    root.localPosition=dances[m].root[f-1];
                }
                cuffs.FitArms();
                spring.Step(1f/45);
                cuffs.Simulate(1f/45);
            }
            cuffs.Dump(f);
            Vector3 center=Bone("上半身2").position;
            cam.transform.position=new Vector3(center.x,center.y+.04f,-4);
            cam.orthographicSize=.60f;
            yield return new WaitForEndOfFrame();
            var pic=CapturePose();
            File.WriteAllBytes(Path.Combine(Application.dataPath,"..","frame"+f+".png"),pic.EncodeToPNG());
            Destroy(pic);
            var el=Bone("ひじ.L");var wr=Bone("手首.L");
            Debug.Log($"SAMPLE {f} elbow={el.position} wrist={wr.position}");
        }
        MotionProbe();
        Application.Quit();
    }
    void MotionProbe(bool extended=false){
        var nodes=bones.Values.Where(t=>t.childCount>0 && (t.name.StartsWith("hair_base_")||t.name.StartsWith("スカート")||t.name.Contains("QB_")||t.name.StartsWith("QJ_")||extended&&(t.name.StartsWith("ear_base_")||t.name.StartsWith("tail_base_")||t.name.StartsWith("xiuzi_base_")))).ToArray();
        var body=new[]{"足D.L","ひざD.L","足首D.L","足D.R","ひざD.R","足首D.R","上半身","上半身2","首","頭","腕.L","ひじ.L","手首.L","腕.R","ひじ.R","手首.R","足.L","ひざ.L","足.R","ひざ.R"}.Select(Bone).ToArray();
        File.WriteAllLines(Path.Combine(Application.dataPath,"..","bones.txt"),nodes.Concat(body).Select(n=>n.name));
        bool checkCloth=extended && Array.IndexOf(Environment.GetCommandLineArgs(),"-sampleCloth")>=0;
        var timer=new System.Diagnostics.Stopwatch();
        var fabricTime=new System.Diagnostics.Stopwatch();
        var before=new Vector3[nodes.Length];
        var rot=new Quaternion[nodes.Length];
        using(var trace=new BinaryWriter(File.Create(Path.Combine(Application.dataPath,"..","chains.bin"))))
        using(var bw=new BinaryWriter(File.Create(Path.Combine(Application.dataPath,"..","motion.bin")))){
            bw.Write(nodes.Length);
            foreach(var t in nodes)bw.Write(t.name.StartsWith("hair_base_")?0:1);
            foreach(int m in extended?new[]{0,1,2,3,0}:new[]{0,1,2,0}){
                Switch(m);
                int frames=m==0?180:Mathf.CeilToInt(45f*dances[m].count/dances[m].rate)+15;
                Debug.Log("TRACK "+m+" steps="+frames);
                for(int i=0;i<frames+(extended?90:0);i++){
                    const float dt=1f/45f;
                    SamplePose(i>=frames?0:dt);
                    cuffs.FitArms();
                    for(int j=0;j<nodes.Length;j++){
                        before[j]=nodes[j].GetChild(0).position;
                        rot[j]=nodes[j].localRotation;
                    }
                    timer.Start();spring.Step(dt);timer.Stop();
                    if(checkCloth){
                        fabricTime.Start();cuffs.Simulate(dt);fabricTime.Stop();
                        if(m!=0 && i<frames && (i%45==18 || m==1&&(i==324||i==358||i==378||i==467||i==665||i==867||i==883)))
                            cuffs.Dump(m*10000+i,"ClothSamples");
                    }

                    foreach(var node in nodes){
                        var v=node.GetChild(0).position;
                        trace.Write(v.x);trace.Write(v.y);trace.Write(v.z);
                    }
                    foreach(var node in body){
                        var v=node.position;
                        trace.Write(v.x);trace.Write(v.y);trace.Write(v.z);
                    }
                    bw.Write(m);bw.Write(i);
                    for(int j=0;j<nodes.Length;j++){
                        var t=nodes[j];var q=Quaternion.Inverse(rot[j])*t.localRotation;
                        float k=q.w<0?-114.59156f:114.59156f;
                        bw.Write(q.x*k);bw.Write(q.y*k);bw.Write(q.z*k);
                        var v=(t.GetChild(0).position-before[j])*1000f;
                        bw.Write(v.x);bw.Write(v.y);bw.Write(v.z);
                    }
                }
            }
        }
        if(checkCloth)Debug.Log("BENCH cloth total ms="+fabricTime.Elapsed.TotalMilliseconds);
        Debug.Log("BENCH solver total ms="+timer.Elapsed.TotalMilliseconds);
    }
    // Deterministic preview using the same animation, constraints and shader as the desktop.
    bool recording;
    System.Collections.IEnumerator RecordDemo(bool contactView=false){
        recording=true;
        cam.enabled=false;
        Application.targetFrameRate=-1;
        const int w=960,h=900;
        const float dt=1f/45;
        var full=new RenderTexture(w*2,h*2,24);
        var scaled=new RenderTexture(w,h,0);
        var frame=new Texture2D(w,h,TextureFormat.RGB24,false);
        var folder=Path.Combine(Application.dataPath,"..",contactView?"PhysicsReview":"Review");
        Directory.CreateDirectory(folder);
        var old=RenderTexture.active;
        cam.targetTexture=full;
        cam.orthographicSize=1.10f;
        cam.transform.position=new Vector3(0,.86f,-4);
        int index=0;
        foreach(int m in contactView?new[]{1,2,3}:new[]{1,2}){
            Switch(m);spring.Reset();cuffs.Reset();
            clock=(contactView?(m==1?248:m==2?55:0):m==1?187:55)*dt;
            for(int k=0;k<(contactView?270:315);k++){
                SamplePose(dt);cuffs.FitArms();spring.Step(dt);cuffs.Simulate(dt);
                if(k<45)continue;
                yield return null;
                if(contactView){
                    float angle=m==1?90f:m==2?-16:155;
                    cam.transform.rotation=Quaternion.Euler(0,angle,0);
                    var center=Bone("上半身").position;
                    center.y=.86f;
                    cam.transform.position=center-cam.transform.forward*4;
                    cam.orthographicSize=1.05f;
                }
                cam.Render();Graphics.Blit(full,scaled);
                RenderTexture.active=scaled;
                frame.ReadPixels(new Rect(0,0,w,h),0,0,false);
                File.WriteAllBytes(Path.Combine(folder,index.ToString("D4")+".jpg"),frame.EncodeToJPG(96));
                index++;
            }
        }
        RenderTexture.active=old;
        cam.targetTexture=null;
        Destroy(frame);full.Release();scaled.Release();
        Debug.Log($"FILM frames={index}");
        Application.Quit();
    }
}











