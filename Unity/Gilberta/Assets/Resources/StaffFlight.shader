Shader "Gilberta/StaffFlight" {
 Properties { _MainTex ("Trail",2D)="white"{} }
 SubShader {
 Tags { "Queue"="Transparent+12" "RenderType"="Transparent" }
 Pass {
 Cull Off ZWrite Off
 Blend SrcAlpha OneMinusSrcAlpha, One OneMinusSrcAlpha
 CGPROGRAM
 #pragma vertex vert
 #pragma fragment frag
 #include "UnityCG.cginc"
 sampler2D _trail_gfx_05,_trail_gfx_16,_trail_01_D,_star_1612_D,_flow_01_M;
 sampler2D _smoke_111_Sub,_flow_216_M,_flow_107_M,_flow_zr006_M;
 #pragma target 3.0
 struct V {float4 vertex:POSITION;float4 uv:TEXCOORD0;fixed4 color:COLOR;};
 struct P {float4 pos:SV_POSITION;float4 uv:TEXCOORD0;fixed4 color:COLOR;};
 P vert(V v){P o;o.pos=UnityObjectToClipPos(v.vertex);o.uv=v.uv;o.color=v.color;return o;}
 float4 frag(P i):SV_Target {
    float2 uv=i.uv.xy;
    if(i.uv.z>1.5){
        float2 warp=tex2D(_flow_216_M,uv).rg-.78;
        float smoke=tex2D(_smoke_111_Sub,uv+warp*.12).a;
        float noise=tex2D(_flow_107_M,uv).r+tex2D(_flow_zr006_M,uv).r;
        return float4(i.color.rgb,i.color.a*smoke*noise);
    }
    if(i.uv.z>.5){
        float3 star=tex2D(_star_1612_D,uv).rgb;
        return float4(i.color.rgb,saturate(i.color.a*max(star.r,star.b)*3.4));
    }
    float phase=i.uv.w;
    float flow=tex2D(_flow_01_M,uv-float2(phase*.82,phase*.11)).r-.5;
    float2 st=float2(uv.x,uv.y+flow*.035);
    st.y+=.07*sin(uv.x*7-phase*11)*uv.x;
    float strand=tex2D(_trail_gfx_05,st).r;
    float2 drift=float2(st.x,st.y+.13*sin(uv.x*4-phase*8));
    strand+=.46*tex2D(_trail_gfx_05,drift).r;
    strand*=.8+.2*cos(uv.x*10-phase*14);
    float rim=tex2D(_trail_gfx_16,st).a;
    float mask=tex2D(_trail_01_D,uv).a;
    float a=saturate((strand*18+rim*1.1)*i.color.a*lerp(.42,1,mask));
    return float4(lerp(i.color.rgb,1,strand),a);
 }
 ENDCG
 }
 }
}

