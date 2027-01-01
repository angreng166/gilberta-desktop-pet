Shader "Gilberta/PortraitDepth" {
 Properties {
 _MainTex ("Base",2D)="white"{}
 _Drape ("Drape",2D)="black"{}
 _Cut ("Cut",Float)=0
 }
 SubShader {Pass {
 Cull Off
 CGPROGRAM
 #pragma target 3.5
 #pragma vertex vert
 #pragma fragment frag
 #include "UnityCG.cginc"
 sampler2D _MainTex,_Drape;float4 _MainTex_ST;float _Cut;
 struct vtx {float4 p:POSITION;float2 uv:TEXCOORD0;float3 sim:TEXCOORD2;};
 struct pix {float4 p:SV_POSITION;float2 uv:TEXCOORD0;float depth:TEXCOORD1;};
 pix vert(vtx v){
    pix o;
    float3 w=mul(unity_ObjectToWorld,v.p).xyz;
    if(abs(v.sim.z)>.5)w+=tex2Dlod(_Drape,float4(v.sim.xy,0,0)).xyz;
    o.p=mul(UNITY_MATRIX_VP,float4(w,1));
    o.depth=-mul(UNITY_MATRIX_V,float4(w,1)).z/6;
    o.uv=TRANSFORM_TEX(v.uv,_MainTex);
    return o;
 }
 float4 frag(pix i):SV_Target{clip(tex2D(_MainTex,i.uv).a-_Cut);return i.depth;}
 ENDCG
 }}
}