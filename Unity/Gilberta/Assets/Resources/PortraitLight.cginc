sampler2D _PortraitMap;
float4x4 _PortraitView;
float _PortraitReady;
float3 _PortraitHead,_PortraitRight,_StudioKey,_GazeDelta;
float _PortraitTexel;
float3 studioKey(){return _StudioKey.z<-.01?_StudioKey:normalize(float3(-.36,.62,-.76));}
float portraitShade(float3 p,float3 n){
    if(_PortraitReady<.5)return 0;
    float3 q=mul(_PortraitView,float4(p+n*.0017,1)).xyz;
    float2 uv=q.xy/2.46+.5;
    // Tent filter centered on the projected point to avoid stepping during motion.
    float2 px=uv/_PortraitTexel-.5;
    float2 cell=floor(px);
    float2 f=px-cell;
    float occ=0;
    float bias=.0014+.002*(1-saturate(dot(n,studioKey())));
    [unroll]for(int x=-1;x<=2;x++)
    [unroll]for(int y=-1;y<=2;y++){
        float2 tap=float2(x,y);
        float2 weight=2-abs(tap-f);
        float z=tex2Dlod(_PortraitMap,float4((cell+tap+.5)*_PortraitTexel,0,0)).r*6;
        occ+=weight.x*weight.y*smoothstep(bias,bias+.006,-q.z-z);
    }
    return occ/16;
}
