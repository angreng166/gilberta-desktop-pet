Shader "Gilberta/Toon" {
 Properties {
 _ArmPull ("Armhole",2D)="black"{}
 _Drape ("Cloth shift",2D)="black"{}
 _MainTex ("Color",2D)="white"{}
 _Detail ("Detail",2D)="gray"{}
 _Mask ("Parameters",2D)="white"{}
 _Ramp ("Diffuse ramp",2D)="white"{}
 _Accent ("Accent",2D)="black"{}
 _Surface ("Surface",Float)=0
 _Ink ("Edge",Float)=0
 _Light ("Gain",Float)=1
 _Flat ("Face",Float)=0
 _Cut ("Cut",Float)=0
 _Cull ("Cull",Float)=0
 }
 SubShader {
 CGINCLUDE
 float4 _PetSeatBar,_PetSeatAxis;
 float3 SeatFold(float3 w,float material){
    if(_PetSeatBar.w<=0 || material!=3) return w;
    float3 axis=_PetSeatAxis.xyz;
    float3 delta=w-_PetSeatBar.xyz;
    float u=dot(delta,axis);
    float lateral=abs(u+_PetSeatAxis.w);
    float3 radial=delta-u*axis;
    float mask=(1-smoothstep(.065,.12,length(radial)))*(1-smoothstep(.29,.36,lateral));
    // Tuck the coat behind the handle at the sides. The sitting panel rests above it.
    float3 rear=cross(float3(0,1,0),axis);
    rear*=rsqrt(max(.001,dot(rear,rear)));
    float3 up=cross(axis,rear);
    float3 fold=normalize(lerp(up,rear,smoothstep(.045,.106,lateral)));
    // Let the descending handle slide under the moving hem instead of
    // dragging the side panels behind it during the dismount.
    float exitWeight=saturate(_PetSeatBar.w-1);
    fold=normalize(lerp(fold,up,exitWeight));
    mask=lerp(mask,(1-smoothstep(.09,.16,length(radial)))*(1-smoothstep(.35,.46,lateral)),exitWeight);
    float gap=.016+.007*exitWeight-dot(radial,fold);
    float push=.5*(gap+sqrt(gap*gap+.000016));
    return w+fold*min(.044+.035*exitWeight,push)*mask*saturate(_PetSeatBar.w);
 }
 ENDCG
 Pass {
 Cull [_Cull]
 CGPROGRAM
 #pragma vertex vert
 #pragma fragment frag
 #pragma target 3.5
 #include "UnityCG.cginc"
 sampler2D _ArmPull;
 struct inputData {float4 vertex:POSITION;float3 normal:NORMAL;float2 texcoord:TEXCOORD0;float3 sim:TEXCOORD2;float2 pull:TEXCOORD3;};
 struct fragIn {float4 pos:SV_POSITION;float2 uv:TEXCOORD0;float3 n:TEXCOORD1;float2 cloth:TEXCOORD2;float3 world:TEXCOORD3;};
 #include "PortraitLight.cginc"
 float _Surface;
 float3 _StudioSun,_PortraitUp;
 sampler2D _Detail,_Mask,_Ramp,_Accent;
 // Derive the tangent frame from the displaced surface, including sleeve motion.
 float3 detailNormal(float3 n,float3 w,float2 uv,float strength){
    float3 dx=ddx(w),dy=ddy(w);
    float2 tx=ddx(uv),ty=ddy(uv);
    float3 a=cross(dy,n),b=cross(n,dx);
    float3 T=a*tx.x+b*ty.x,B=a*tx.y+b*ty.y;
    float k=rsqrt(max(1e-18,max(dot(T,T),dot(B,B))));
    float2 xy=tex2D(_Detail,uv).rg*2-1;
    return normalize(n+(T*xy.x+B*xy.y)*k*strength);
 }
 float _CheekHeat;float3 _EyeCenter,_EyeSide,_EyeUp;
 sampler2D _MainTex,_Drape;float4 _MainTex_ST;float _Light,_Flat,_Cut;
 fragIn vert(inputData v){
    fragIn o;
    float4 offset=abs(v.sim.z)>.5?tex2Dlod(_Drape,float4(v.sim.xy,0,0)):float4(0,0,0,0);
    float3 world=mul(unity_ObjectToWorld,v.vertex).xyz+offset.xyz;
    if(v.pull.y>0)world+=tex2Dlod(_ArmPull,float4(v.pull,0,0)).xyz;
    world=SeatFold(world,_Surface);
    o.world=world;
    o.pos=mul(UNITY_MATRIX_VP,float4(world,1));
    o.uv=TRANSFORM_TEX(v.texcoord,_MainTex);
    o.n=UnityObjectToWorldNormal(v.normal);
    o.cloth=float2(v.sim.z,offset.w);
    return o;
 }
 fixed4 frag(fragIn i, fixed facing:VFACE):SV_Target{
    float4 t=tex2D(_MainTex,i.uv);clip(t.a-_Cut);
    if(i.cloth.x<-.5 && facing<0)discard;
    float3 n=normalize(i.n);
    float3 geom=normalize(cross(ddy(i.world),ddx(i.world)));
    if(dot(geom,n)<0)geom=-geom;
    n=normalize(lerp(n,geom,i.cloth.y*.38));
    float3 L=studioKey();
    float3 V=normalize(UNITY_MATRIX_V[2].xyz);
    float3 H=normalize(L+V);
    if(_Surface==6)n=detailNormal(n,i.world,i.uv,.66);
    if(_Surface==1||_Surface==3)n=detailNormal(n,i.world,i.uv,_Surface==3?.62:.28);
    float nl=dot(n,L),nv=saturate(abs(dot(n,V)));
    float shade=portraitShade(i.world,n);
    float sky=saturate(.48+.52*n.y);
    float3 bounce=lerp(float3(.044,.018,.016),float3(.021,.029,.048),sky);
    float reverseKey=pow(saturate(dot(n,normalize(float3(.76,.44,.59)))),4)*(1-.55*shade);
    float key=(.65*smoothstep(-.12,.19,nl)+.35*saturate(nl))*(1-.86*shade);
    float side=pow(saturate(dot(n,normalize(float3(.83,.52,.24)))),3);
    float rim=pow(1-nv,3)*saturate(n.y+.56);
    float3 col=t.rgb*_Light;
    if(_Surface==1){
       float4 passMap=tex2D(_Mask,i.uv);
       float3 ramp=tex2D(_Ramp,float2(nl*.49+.5,.5)).rgb;
       float3 gold=tex2D(_Accent,float2(.62+.36*passMap.g,.5)).rgb;
       float3 tangent=cross(n,_PortraitUp);
       float3 flow=normalize(cross(tangent,n)+.0001);
       float along=dot(flow,H);
       float strand=pow(saturate(dot(n,H)),10)*(.4+.6*exp2(-26*(along-.12)*(along-.12)));
       float lobe=smoothstep(.04,.38,passMap.g)*(.32+.68*strand);
       col=pow(max(t.rgb,.001),1.21)*lerp(float3(.78,.68,.63),float3(1.29,1.25,1.20),key);
       col*=lerp(.82,1.025,ramp)*lerp(.86,1.03,passMap.b);
       float h=dot(i.world-_PortraitHead,_PortraitUp);
       float crest=exp2(-pow(abs(h-.068-.021*dot(V,_PortraitUp))*88,2));
       float fibre=pow(saturate(1-abs(dot(n,H)-.82)),6);
       col*=float3(.904,.907,.927);
       col+=gold*(.17*lobe+.066*strand+.14*crest*(.22+.78*passMap.b)*fibre)*key;
       col+=float3(.154,.124,.111)*(rim*.67+side*.36)*(1-.61*shade);
       col+=float3(.122,.125,.158)*reverseKey*(.27+.73*rim)+bounce*t.rgb*(1-key);
       col*=lerp(float3(.94,.92,.955),1,smoothstep(-.6,.45,nl));
    }else if(_Surface==2){
       float soft=lerp(key,.82+.18*key,_Flat);
       col*=lerp(float3(.83,.67,.69),float3(1.04,1.015,.99),soft);
       if(_Flat>.5){
           float facingLight=saturate(.5-.5*_StudioSun.z);
           float2 uv=i.uv;
           if(_StudioSun.x>0)uv.x=1-uv.x;
           float sdf=tex2D(_Mask,uv).b;
           float lit=smoothstep(.46,.82,facingLight+.62*(sdf-.42));
           float3 tone=tex2D(_Ramp,float2(.42+.53*lit,.5)).rgb;
           col*=lerp(.79+.21*tone,1,.18);
           shade*=.51; col*=lerp(float3(.947,.949,.929),float3(.977,1.013,1.018),smoothstep(-.48,.35,nl));
       }
       col*=1-shade*float3(.095,.163,.175);
       col+=float3(.048,.021,.012)*saturate(1-abs(nl)*3)*rim+float3(.062,.044,.046)*reverseKey;
       col+=float3(.085,.038,.026)*rim;
    }else if(_Surface==3){
       float4 mask=tex2D(_Mask,i.uv);
       float metal=mask.r;
       float nh=saturate(dot(n,H));
       float spec=pow(nh,lerp(14,72,mask.b));
       float fresnel=pow(1-nv,4);
       float weave=(1-metal)*(.25+.75*mask.g)*pow(1-nv,2.5);
       float stripe=pow(saturate(dot(n,normalize(V+float3(.88,.27,.25)))),34);
       float3 ramp=tex2D(_Ramp,float2(.50+.48*nl,.5)).rgb;
       col=pow(max(t.rgb,.001),1.12)*lerp(float3(.61,.61,.70),float3(1.2,1.18,1.17),key);
       col*=lerp(.82,1.035,ramp)*(.49+.51*mask.g);
       col+=float3(.80,.89,1)*((.041+.49*metal)*spec+.25*metal*stripe)*(.24+.76*key);
       col+=float3(.125,.145,.19)*(rim+side*.5)*(.43+.67*metal)*(1-.52*shade);
       col+=float3(.074,.079,.106)*weave*(.3+.7*key);
       col+=float3(.21,.235,.28)*metal*(reverseKey+.65*fresnel)*mask.g;
       col+=bounce*(.4+.6*t.rgb)*(1-key)*mask.g;
       col*=1-.22*i.cloth.y;
       col+=tex2D(_Accent,i.uv).rgb*.40;
    }
    if(_Surface==6){
        float4 pack=tex2D(_Mask,i.uv);
        float metal=smoothstep(.18,.83,pack.r);
        float smoothness=saturate(.58*pack.b+.42*pack.a);
        float nh=saturate(dot(n,H));
        float3 refl=reflect(-V,n);
        float3 steel=lerp(float3(.10,.13,.18),float3(.51,.62,.72),smoothstep(-.18,.34,refl.y));
        float band=exp2(-abs(refl.y-.19)*11);
        float shine=pow(nh,lerp(18,104,smoothness));
        float3 glow=tex2D(_Accent,i.uv).rgb;
        float fres=pow(1-nv,3);
        col=t.rgb*lerp(float3(.57,.58,.68),float3(1.13,1.11,1.065),key);
        col=lerp(col,col*.81+steel*t.rgb*.45,metal)*lerp(.65,1,pack.g);
        col+=float3(.76,.91,1)*(.054+.52*metal)*(shine+.32*band+.29*fres)*(.38+.62*key);
        col+=float3(.125,.166,.23)*reverseKey+glow*.65;
    }
    if(_Surface==4){
        // The iris has its own full UV island. Keep the glints on the moving eye.
        // The detached gold highlight uses a separate corner of the atlas.
        // Suppress that patch only. The highlight below follows the light.
        clip(i.uv.x+i.uv.y-.292);
        float eyeSign=dot(i.world-_PortraitHead,_PortraitRight)<0?-1:1;
        float2 p=(i.uv-float2(.46,.49))*float2(eyeSign,1);
        float2 incidence=float2(dot(H-_GazeDelta*.46,_PortraitRight),dot(H-_GazeDelta*.46,_PortraitUp));
        float2 drift=clamp(incidence-float2(-.19,.32),-.65,.65)*.125;
        float2 glint=(p-float2(-.080,.129)-drift)*float2(1.23,.87);
        float2 spark=(p-float2(.272,-.205)-drift*.48)*float2(1,1.2);
        float r=length(p);
        float aa=clamp(fwidth(p.y)*.55,.003,.045);
        float lid=smoothstep(-.06,.34,p.y);
        float ring=smoothstep(.09,.26,r)*(1-smoothstep(.37,.49,r));
        float caustic=ring*smoothstep(.03,.29,-p.y);
        col=t.rgb*lerp(float3(1.04,.976,.92),float3(.52,.44,.62),lid);
        col*=1-.25*smoothstep(.37,.50,r);
        col+=float3(.085,.135,.107)*caustic;
        // Broad sky reflection beneath the two sharp corneal highlights.
        float2 skyUV=(p-float2(-.125,.253)-drift*.65)*float2(.84,1.13);
        float cap=(1-smoothstep(.29-aa,.30+aa,length(skyUV)))*(1-smoothstep(.36,.47,r));
        col=lerp(col,float3(.526,.54,.983),cap*.51);
        col+=float3(.093,.095,.164)*exp2(-23*dot(glint,glint));
        float mainSpot=1-smoothstep(.033-aa,.047+aa,length(glint));
        float goldSpot=1-smoothstep(.024-aa,.037+aa,length(spark));
        col=lerp(col,float3(.18,.43,.76),.72*(1-smoothstep(.051-aa,.071+aa,length(glint))));
        col=lerp(col,float3(.83,.97,1),mainSpot*.97);
        col+=float3(.24,.18,.015)*exp2(-95*dot(spark,spark));
        col=lerp(col,float3(1,.965,.65),goldSpot);
        col*=1-.074*shade;
    }else if(_Surface==5){
        col=lerp(t.rgb,float3(.987,.943,.913),.25)*lerp(float3(1,.985,.97),float3(.78,.712,.75),saturate(.30*shade+.19*(1-key)));
    }
    if(_CheekHeat>0){
        float3 local=i.world-_EyeCenter;
        float2 uv=float2(abs(dot(local,_EyeSide))-.044,dot(local,_EyeUp)+.029);
        uv/=float2(.025,.014);
        col=lerp(col,float3(1,.30,.34),.39*_CheekHeat*exp2(-dot(uv,uv)));
    }
    return float4(saturate(col),1);
 }
 ENDCG
 }
 Pass {
 Cull Front
 CGPROGRAM
 #pragma vertex edge
 #pragma fragment ink
 #pragma target 3.5
 #include "UnityCG.cginc"
 sampler2D _ArmPull;
 float _Surface;float _Ink,_Cut;sampler2D _Drape,_MainTex;float4 _MainTex_ST;
 struct vtx {float4 p:POSITION;float3 n:NORMAL;float2 uv:TEXCOORD0;float3 sim:TEXCOORD2;float2 pull:TEXCOORD3;};
 struct pix {float4 p:SV_POSITION;float2 uv:TEXCOORD0;};
 pix edge(vtx v){
    pix o;
    float3 w=mul(unity_ObjectToWorld,v.p).xyz;
    if(abs(v.sim.z)>.5)w+=tex2Dlod(_Drape,float4(v.sim.xy,0,0)).xyz;
    if(v.pull.y>0)w+=tex2Dlod(_ArmPull,float4(v.pull,0,0)).xyz;
    w=SeatFold(w,_Surface);
    w+=UnityObjectToWorldNormal(v.n)*_Ink-UNITY_MATRIX_V[2].xyz*.002;
    o.p=mul(UNITY_MATRIX_VP,float4(w,1));o.uv=TRANSFORM_TEX(v.uv,_MainTex);
    return o;
 }
 float4 ink(pix i):SV_Target{
    clip(_Ink-.0001);
    float4 c=tex2D(_MainTex,i.uv);clip(c.a-_Cut);
    return float4(c.rgb*.29+float3(.051,.036,.044),1);
 }
 ENDCG
 }
 }
}
