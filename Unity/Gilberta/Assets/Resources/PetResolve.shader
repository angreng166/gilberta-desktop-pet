Shader "Gilberta/Resolve" {
Properties { _PortraitTex ("Portrait",2D)="black"{} } SubShader { Pass { ZWrite Off ZTest Always Cull Off
CGPROGRAM
#pragma vertex vert_img
#pragma fragment frag
#include "UnityCG.cginc"
sampler2D _PortraitTex;
float4 _Background;
float _Keyed;
float4 frag(v2f_img i):SV_Target{
    float4 p=tex2D(_PortraitTex,i.uv);
    if(_Keyed>.5) return p.a<.45?_Background:float4(p.rgb/max(p.a,.25),1);
    return float4(p.rgb+_Background.rgb*(1-p.a),1);
}
ENDCG
}}
}

