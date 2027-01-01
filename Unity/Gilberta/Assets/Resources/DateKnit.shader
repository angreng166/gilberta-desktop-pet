Shader "Gilberta/DateKnit" {
 Properties {
 _ArmPull ("Armhole",2D)="black"{}
  _MainTex ("Albedo",2D)="white"{}
  _Relief ("Leather normal XY",2D)="gray"{}
  _Leather ("Leather",Float)=0
  _HosieryNormal ("Hosiery normal XY",2D)="gray"{}
  _Hosiery ("Hosiery",Float)=0
  _Skin ("Skin",Float)=0
 }
 SubShader {
 Pass {
 Cull Off
 CGPROGRAM
 #pragma vertex vert
 #pragma fragment frag
 #pragma target 3.5
 #include "UnityCG.cginc"
 sampler2D _ArmPull;
 #include "PortraitLight.cginc"
 struct Input {float4 vertex:POSITION;float4 hos:TEXCOORD2;float2 pull:TEXCOORD3;float4 tangent:TANGENT;float2 shoe:TEXCOORD1;float3 normal:NORMAL;float2 uv:TEXCOORD0;float4 fabric:COLOR;};
 struct Surface {float4 position:SV_POSITION;float2 uv:TEXCOORD0;float3 normal:TEXCOORD1;float4 fabric:COLOR;float3 world:TEXCOORD2;float4 tangent:TEXCOORD3;float2 shoe:TEXCOORD4;float3 hos:TEXCOORD5;};
 float3 _HeadCenter,_SleeveLeft,_SleeveRight;
 sampler2D _MainTex;
 float _Hosiery; sampler2D _HosieryNormal; float4 _HemPlane;
 // Filter individual threads away at desktop size.
 float threadWave(float cycles){
    return cos(cycles*6.2831853)*(1-smoothstep(.19,.49,fwidth(cycles)));
 }
 float _Skin,_Leather; sampler2D _Relief;
 Surface vert(Input v){
    Surface s;

    s.world=mul(unity_ObjectToWorld,v.vertex).xyz;
    if(v.pull.y>0)s.world+=tex2Dlod(_ArmPull,float4(v.pull,0,0)).xyz;
    s.position=mul(UNITY_MATRIX_VP,float4(s.world,1));
    s.normal=UnityObjectToWorldNormal(v.normal);
    s.tangent=float4(mul((float3x3)unity_ObjectToWorld,v.tangent.xyz),v.tangent.w*unity_WorldTransformParams.w);
    s.shoe=v.shoe;s.hos=v.hos.xyz;
    s.uv=v.uv;s.fabric=v.fabric;
    return s;
 }
 // A soft penumbra widens with distance from the casting bone.
 float softShadow(float3 p,float3 light,float radius) {
    float dist=dot(p,light);
    float width=radius+.28*saturate(dist);
    float3 offset=p-light*dist;
    return (1-smoothstep(.02*radius*radius,width*width,dot(offset,offset)))
       *smoothstep(.018,.095,dist)*(1-smoothstep(.16,.44,dist));
 }
 float4 frag(Surface i):SV_Target {
    float3 base=tex2D(_MainTex,i.uv).rgb;
    float3 n=normalize(i.normal);
    float3 light=studioKey();
    float nl=dot(n,light),view=saturate(abs(dot(n,UNITY_MATRIX_V[2].xyz)));
    float key=.57*smoothstep(-.34,.28,nl)+.43*saturate(nl);
    float head=softShadow(_HeadCenter-i.world,light,.112);
    float shade=max(softShadow(_SleeveLeft-i.world,light,.073),softShadow(_SleeveRight-i.world,light,.073));
    float shadow=.145*head+.14*shade*(1-i.fabric.g);
    float castShade=portraitShade(i.world,n);
    shadow=max(shadow,.24*castShade)+.045*castShade;
    float ao=i.fabric.r*(1-shadow);
    key*=1-.42*shadow;
    float bounce=saturate(-n.y*.69+.1)*ao;
    if(_Skin>.5){
       float3 rose=lerp(float3(.975,.883,.887),float3(1.13,1.095,1.07),key);
       return float4(base*rose*lerp(.46+.54*ao,1,.24)+float3(.026,.012,.012)+bounce*float3(.024,.009,.012),1);
    }
    if(i.shoe.x*_Leather>.5){
       // Two non-overlapping strips from the 4096 BC5 atlas, sampled in linear space.
       float2 st=(i.uv*4096-float2(i.uv.x<.5?1024:2304,0))/float2(1344,960);
       float2 xy=tex2Dbias(_Relief,float4(st,0,-.32)).rg*2-1;
       float3 t=normalize(i.tangent.xyz-n*dot(n,i.tangent.xyz));
       float3 b=cross(n,t)*i.tangent.w;
       float3 N=normalize(n+.59*(xy.x*t+xy.y*b));
       float3 V=normalize(UNITY_MATRIX_V[2].xyz);
       float upper=smoothstep(.009,.024,i.shoe.y);
       float diffuse=saturate(.49+.51*dot(N,light));
       float3 dye=tex2Dbias(_MainTex,float4(i.uv,0,-.38)).rgb;
       dye=dye*float3(.98,1.22,1.23)+float3(.015,.022,.026);
       float3 leather=dye*lerp(float3(.58,.56,.67),float3(1.13,1.06,1.04),diffuse);
       float edge=pow(1-saturate(dot(N,V)),3);
       float h=saturate(dot(N,normalize(light+V)));
       float strip=pow(saturate(dot(N,normalize(V+float3(.95,.34,.18)))),28);
       float sheen=.102*pow(h,12)+.123*pow(h,52)+.084*strip;
       leather+=sheen*float3(1,.92,.88)+edge*float3(.088,.081,.098)*saturate(.58+N.y);
       float3 sole=dye*float3(.47,.61,.66)*(.68+.38*diffuse)+.19*sheen;
       return float4(saturate(lerp(sole,leather,upper)*ao),1);
    }
    if(i.hos.x*_Hosiery>.5){
       float y=i.hos.y;
       float3 V=normalize(UNITY_MATRIX_V[2].xyz);
       float3 H=normalize(light+V);
       float under=dot(_HemPlane,float4(i.world,1));
       float cover=.58*smoothstep(.52,.75,y)+.42*(1-smoothstep(.17,.37,under));
       float ambient=(.56+.44*ao)*(1-.27*cover);
       if(i.hos.x<1.5){
          float2 st=(i.uv*4096-float2(1856,2688))/float2(704,1408);
          float2 xy=tex2D(_HosieryNormal,st).rg*2-1;
          float3 t=normalize(i.tangent.xyz-n*dot(n,i.tangent.xyz));
          float3 b=cross(n,t)*i.tangent.w;
          float3 N=normalize(n+.84*(xy.x*t+xy.y*b));
          float facing=saturate(dot(N,V));
          float lit=saturate(.48+.52*dot(N,light));
          float falloff=smoothstep(.12,.84,facing);
          float knee=exp2(-pow(abs(y-.428)*15,2));
          float silk=pow(saturate(dot(N,H)),10)*(.84+.16*knee);
          float rim=pow(saturate(dot(N,normalize(V+float3(.99,.36,.35)))),9);
          float grain=threadWave(st.x*204+st.y*16)*.013+threadWave(st.y*331-st.x*12)*.010;
          float3 dye=base*float3(1,.979,1.046)*(.64+.32*lit+.12*falloff+grain);
          dye+=float3(.048,.023,.018)*falloff*(.44+.56*lit+.25*knee);
          dye+=float3(.094,.082,.081)*silk+float3(.043,.047,.066)*rim;
          float seam=1-smoothstep(.002,.016,abs(y-.652));
          return float4(dye*ambient*(1-.27*seam),1);
       }
       float highlight=pow(saturate(dot(n,H)),15);
       float glint=pow(saturate(dot(n,normalize(V+float3(.83,.3,.12)))),24);
       if(i.hos.x>2.5){
          float3 gold=base*(.75+.53*key)+float3(.54,.45,.30)*(highlight+glint);
          return float4(saturate(gold*(.68+.32*ambient)),1);
       }
       float seamDist=min(abs(y-.656),abs(y-.682));
       float trim=1-smoothstep(.00048,.0017+fwidth(y),seamDist);
       float rib=threadWave(i.hos.z*84);
       float stitch=trim*(.65+.35*threadWave(i.hos.z*56));
       float3 band=base*float3(1.21,1.08,1.22)*(.91+.39*key+.053*rib);
       band+=float3(.13,.092,.082)*stitch+float3(.123,.093,.09)*(highlight+.55*glint);
       return float4(band*(.33+.67*ambient),1);
    }
    float knit=i.fabric.g, plaid=i.fabric.b, metal=i.fabric.a;
    float lum=dot(base,float3(.30,.57,.13));
    float white=smoothstep(.54,.82,lum);
    // Preserve the weave, soften the paper-white highlights and warm the tartan.
    base=lerp(base,base*float3(.977,.948,.918),white);
    base=lerp(base,base*float3(.96,1.046,1.068)+float3(.018,.014,.03),knit);
    base=lerp(base,base*float3(1.055,1.046,1.03)+float3(.014,.014,.023),plaid);
    float3 lightTint=lerp(float3(.67,.645,.72),float3(1.073,1.038,1.006),key);
    float3 col=base*lightTint*lerp(.18+.82*ao,ao,white);
    float edge=pow(1-view,3)*saturate(.5+.62*n.y-.28*n.x);
    float soft=pow(saturate(dot(n,normalize(light+float3(0,0,-1)))),10);
    col+=(float3(.108,.091,.103)*edge+float3(.055,.032,.031)*soft)*(.33+.67*knit)*ao;
    // Cool edge from the right and warm bounce from the skirt. Use the
    // original knit texture gradient for a restrained grazing response.
    float side=pow(saturate(dot(n,normalize(float3(.78,.48,.32)))),3);
    float yarn=clamp((ddx(lum)-ddy(lum))*.28,-.023,.023);
    col+=ao*(side*float3(.074,.082,.11)*(1-.6*white)+knit*yarn*(.35+.65*key));
    col+=bounce*float3(.035,.014,.017)*(.45+white);
    col+=metal*float3(.36,.265,.148)*(.26+soft*soft+edge*.43)*(.55+.45*key);
    return float4(saturate(col),1);
 }
 ENDCG
 }
 }
}
