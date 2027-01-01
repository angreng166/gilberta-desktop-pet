Shader "Gilberta/Courier" {
 Properties { _Kind("Surface",Float)=0 }
 SubShader {
 Pass {
 Cull Off
 CGPROGRAM
 #pragma vertex vert
 #pragma fragment frag
 #pragma target 3.5
 #include "UnityCG.cginc"
 struct V {float4 pos:SV_POSITION; float3 n:TEXCOORD0; float2 uv:TEXCOORD1;};
 float _Kind;
 V vert(appdata_base v){
    V o;o.pos=UnityObjectToClipPos(v.vertex);
    o.n=mul((float3x3)UNITY_MATRIX_V,UnityObjectToWorldNormal(v.normal));
    o.uv=v.texcoord;return o;
 }
 float ink(float d,float w){
    float a=max(.0001,fwidth(d)*.55);
    return 1-smoothstep(w-a,w+a,abs(d));
 }
 float4 frag(V i):SV_Target{
    float3 n=normalize(i.n);
    float2 p=i.uv;
    float3 ruby=float3(.68,.085,.19),gold=float3(1,.72,.28),cream=float3(1,.961,.835);
    float3 c;
    if(_Kind<.5){
        float2 q=n.xy;
        float edge=pow(saturate(1-abs(n.z)),1.7);
        float shine=pow(saturate(dot(n,normalize(float3(-.5,.6,.65)))),32);
        c=lerp(float3(.12,.44,.84),float3(.43,.95,1),smoothstep(-.47,.51,-q.y));
        c+=float3(.3,.19,.02)*exp(-55*pow(abs(q.y+.48-.36*q.x*q.x),2));
        c=lerp(c,float3(.02,.44,.74),edge);
        c+=shine+.66*ink(length((q-float2(-.33,.47))*float2(.7,1)),.122);
        c+=.83*ink(length(q-float2(.42,-.42)),.068);
        c+=.5*ink(length(q)-.89,.026);
    }else if(_Kind<1.5){
        // Local coordinates measured in half-heights.
        float x=abs(p.x),y=p.y;
        float border=min(1.53-x,1-abs(y));
        float flap=y+.24-.79*x;
        float seam=y-.22+.65*x;
        c=lerp(float3(.89,.72,.55),cream,.62+.22*y);
        c=lerp(c,float3(.98,.88,.71),ink(seam,.042));
        c=lerp(c,cream,smoothstep(-.12,0,flap));
        c=lerp(c,ruby,ink(flap,.036));
        c=lerp(c,gold,ink(flap-.11,.019));
        c=lerp(c,gold,ink(border-.15,.018));
        c=lerp(c,ruby,ink(border,.074));
        c=lerp(c,gold,ink(abs(x-1.25)+abs(y+.69),.094));
        c*=.86+.14*abs(n.z);
    }else if(_Kind<2.5){
        float r=length(p);
        c=ruby*(.84+.2*n.y+.1*cos(21*r));
        c=lerp(c,gold,ink(r-.73,.07));
        c=lerp(c,cream,ink(abs(p.x)*1.4+abs(p.y),.53));
    }else if(_Kind<3.5){
        c=lerp(float3(.94,.47,.10),float3(1,.9,.58),saturate(1-abs(p.y)));
        c=lerp(c,float3(1,1,.95),ink(p.y,.26));
    }else{
        // Opaque gold edge and pearl core avoid a colour-key fringe on Windows.
        float core=ink(p.y,.31);
        float band=.5+.5*cos(15*p.x+2*p.y);
        c=lerp(float3(.87,.27,.14),float3(1,.75,.28),saturate(1-abs(p.y)+.34*band));
        c=lerp(c,lerp(float3(1,.85,.46),float3(1,1,.96),band),core);
    }
    return float4(saturate(c),1);
 }
 ENDCG
 }
 }
}
