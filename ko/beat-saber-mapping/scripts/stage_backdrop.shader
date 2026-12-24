Shader "Hidden/BackdropFlat" {Properties{_Color("Colour",Color)=(1,1,1,1) _Own("Vertex colours",Float)=0 _Shade("Shading",Float)=0 _Haze("Haze",Float)=0 _From("Source",Float)=1 _To("Target",Float)=0 _Depth("Depth",Float)=1} SubShader{Pass{Cull Off ZWrite [_Depth] ZTest LEqual Blend [_From] [_To]
CGPROGRAM
#pragma vertex v
#pragma fragment f
#pragma multi_compile _ PAINT
#include "UnityCG.cginc"
fixed4 _Color;
#ifdef PAINT
float _Own,_Shade,_Haze;struct a{float4 p:POSITION;float4 c:COLOR;float2 u:TEXCOORD0;};struct o{float4 p:SV_POSITION;float4 c:TEXCOORD0;float4 w:TEXCOORD1;};
o v(a i){o r;r.p=UnityObjectToClipPos(i.p);r.c=_Color*(_Own>0?i.c:float4(1,1,1,1));r.w=float4(mul(unity_ObjectToWorld,i.p).xyz,_Own>0?i.u.x:_Shade);return r;}
float4 f(o i):SV_Target{float3 n=normalize(cross(ddx(i.w.xyz),ddy(i.w.xyz)));return float4(i.c.rgb*lerp(1,.35+.65*abs(dot(n,normalize(float3(.3,.8,-.5)))),i.w.w)*exp(-_Haze*distance(i.w.xyz,_WorldSpaceCameraPos)),i.c.a);}
#else
float4 v(float4 p:POSITION):SV_POSITION{return UnityObjectToClipPos(p);} fixed4 f():SV_Target{return _Color;}
#endif
ENDCG
}}}
