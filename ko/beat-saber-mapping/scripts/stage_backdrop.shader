Shader "Hidden/BackdropFlat" {Properties{_Color("Colour",Color)=(1,1,1,1)} SubShader{Pass{Cull Off ZWrite On ZTest LEqual
CGPROGRAM
#pragma vertex v
#pragma fragment f
#include "UnityCG.cginc"
fixed4 _Color;float4 v(float4 p:POSITION):SV_POSITION{return UnityObjectToClipPos(p);} fixed4 f():SV_Target{return _Color;}
ENDCG
}}}
