using System.IO;
using UnityEngine;
public sealed partial class Gilberta {
    const int SpecialDash=5;
    DashStaff staff;
    sealed class DashStaff {
        readonly Transform holder;
        readonly StaffFlight flight;
        public Transform Shaft=>holder;
        public void Draw(float frame,Camera camera)=>flight.Draw(frame,camera);
        readonly Vector3[] position;
        readonly Quaternion[] rotation;
        readonly Bounds bounds;
        readonly Vector3[] sweep;
        Quaternion lastView;
        Rect framing;
        Vector3 fromPosition;
        Quaternion fromRotation;
        bool wrap;
        readonly Material material;
        readonly Mesh mesh;
        static Texture2D Map(string name,bool linear){
            var tex=new Texture2D(2,2,TextureFormat.RGBA32,true,linear){mipMapBias=linear?-.18f:-.38f,anisoLevel=12,filterMode=FilterMode.Trilinear};
            if(!tex.LoadImage(Resources.Load<TextAsset>(name).bytes,true))throw new InvalidDataException(name);
            return tex;
        }
        static Vector3 Vec(BinaryReader r)=>new Vector3(r.ReadSingle(),r.ReadSingle(),r.ReadSingle());
        public DashStaff(Transform root,PetDance clip){
            int frames=clip.count;
            holder=new GameObject("wpn_misc_0013").transform;
            holder.SetParent(root,false);
            using(var r=new BinaryReader(new MemoryStream(Resources.Load<TextAsset>("MotionData/dashStaff").bytes))){
                int n=r.ReadInt32(),indices=r.ReadInt32();
                if(r.ReadInt32()!=frames)throw new InvalidDataException("dash staff frames");
                var v=new Vector3[n];var normals=new Vector3[n];var uv=new Vector2[n];var triangles=new int[indices];
                for(int i=0;i<n;i++){v[i]=Vec(r);normals[i]=Vec(r);uv[i]=new Vector2(r.ReadSingle(),r.ReadSingle());}
                for(int i=0;i<indices;i++)triangles[i]=r.ReadInt32();
                mesh=new Mesh{name="wpn_misc_0013 LOD0",vertices=v,normals=normals,uv=uv,triangles=triangles};
                mesh.RecalculateBounds();bounds=mesh.bounds;
                position=new Vector3[frames];rotation=new Quaternion[frames];
                for(int i=0;i<frames;i++){
                    position[i]=Vec(r);rotation[i]=new Quaternion(r.ReadSingle(),r.ReadSingle(),r.ReadSingle(),r.ReadSingle()).normalized;
                }
            }
            // Reserve space for the whole sweep, so zoom stays stable when the pole turns.
            sweep=new Vector3[frames*8];
            for(int i=0;i<frames;i++)for(int j=0;j<8;j++){
                var dir=new Vector3((j&1)==0?-1:1,(j&2)==0?-1:1,(j&4)==0?-1:1);
                var corner=bounds.center+Vector3.Scale(dir,bounds.extents);
                sweep[i*8+j]=clip.root[i]+position[i]+rotation[i]*corner;
            }
            material=new Material(Resources.Load<Shader>("PetToon")){name="Staff",mainTexture=Map("MotionData/staffD",false)};
            material.SetTexture("_Detail",Map("MotionData/staffN",true));
            material.SetTexture("_Mask",Map("MotionData/staffP",true));
            material.SetTexture("_Accent",Map("MotionData/staffE",true));
            material.SetTexture("_Ramp",Map("StudioMaps/T_actor_common_cloth_04_RD",true));
            flight=new StaffFlight(root);material.SetFloat("_Surface",6);material.SetFloat("_Ink",.0011f);material.SetFloat("_Cull",2);
            holder.gameObject.AddComponent<MeshFilter>().sharedMesh=mesh;
            holder.gameObject.AddComponent<MeshRenderer>().sharedMaterial=material;
        }
        public void Show(bool on){
            holder.localScale=Vector3.one;wrap=on&&holder.gameObject.activeSelf;
            fromPosition=holder.localPosition;fromRotation=holder.localRotation;
            holder.gameObject.SetActive(on);if(!on)flight.Hide();
        }
        public void Pose(int a,int b,float f){
            var pos=Vector3.Lerp(position[a],position[b],f);
            float t=wrap?Mathf.SmoothStep(0,1,(a+f)/8f):1;
            holder.localPosition=Vector3.Lerp(fromPosition,pos,t);
            holder.localRotation=Quaternion.Slerp(fromRotation,Quaternion.Slerp(rotation[a],rotation[b],f),t);
        }
        public void Include(ref Rect rect,Quaternion view){
            var inv=Quaternion.Inverse(view);flight.Include(ref rect,inv);
            var q=inv*holder.parent.rotation;
            if(framing.width==0||Quaternion.Angle(lastView,q)>.25f){
                lastView=q;
                Vector2 lo=new Vector2(-.48f,-.06f),hi=new Vector2(.48f,1.92f);
                foreach(var corner in sweep){
                    Vector2 v=q*corner;
                    lo=Vector2.Min(lo,v);hi=Vector2.Max(hi,v);
                }
                framing=Rect.MinMaxRect(lo.x-.07f,lo.y-.03f,hi.x+.07f,hi.y+.03f);
            }
            rect=Rect.MinMaxRect(Mathf.Min(rect.xMin,framing.xMin),Mathf.Min(rect.yMin,framing.yMin),
                Mathf.Max(rect.xMax,framing.xMax),Mathf.Max(rect.yMax,framing.yMax));
            for(int k=0;k<8;k++){
                var dir=new Vector3((k&1)==0?-1:1,(k&2)==0?-1:1,(k&4)==0?-1:1);
                Vector3 p=inv*holder.TransformPoint(bounds.center+Vector3.Scale(dir,bounds.extents));
                if(p.x<rect.xMin)rect.xMin=p.x;if(p.x>rect.xMax)rect.xMax=p.x;
                if(p.y<rect.yMin)rect.yMin=p.y;if(p.y>rect.yMax)rect.yMax=p.y;
            }
        }
    }
}

