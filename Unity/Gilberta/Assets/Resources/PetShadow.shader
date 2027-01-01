Shader "Gilberta/Shadow" { SubShader {Tags {"Queue"="Background"} Pass {
ZWrite Off Cull Off
CGPROGRAM
#pragma vertex vert_img
#pragma fragment frag
#include "UnityCG.cginc"
fixed4 frag(v2f_img i):SV_Target{
float r=length(i.uv-.5)*2;
clip(.96-r);
return fixed4(lerp(float3(.25,.23,.27),float3(.45,.43,.47),r),1);
}
ENDCG
}}}
