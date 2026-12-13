"""Bounded effect prototype with explicit sample reuse and native role tags."""
import _ptp_source_config_c2377310ae as _ptp_config
import json
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), _ptp_config.value('input_856e242d2a')]
from build_alpha8_shader_prototype import VERTEX, compile_stage, font_plan, OUT
VERTEX2 = VERTEX.replace('uniform float4 _Color;', 'uniform float4 _Color;\nuniform float4x4 unity_ObjectToWorld;')
VERTEX2 = VERTEX2.replace('float4 color:COLOR0;\n};\nfloat readByte', 'float4 color:COLOR0;\n    float role:TEXCOORD2;\n};\nfloat readByte')
VERTEX2 = VERTEX2.replace('o.position=mul(glstate_matrix_mvp,v.vertex);', '\n    float worldZ=unity_ObjectToWorld[2][3]+v.vertex.z;\n    float marker=(worldZ-0.0009765625)*8589934592.0;\n    float marked=step(-0.25,marker)*step(marker,2.25);\n    o.role=marked*floor(marker+0.5);\n    v.vertex.z-=marked*worldZ;\n    o.position=mul(glstate_matrix_mvp,v.vertex);')
PREFIX = '\nuniform sampler2D _MainTex;\nfloat coverage(float2 uv,float4 b) {\n    float valid=step(b.x,uv.x)*step(b.y,uv.y)*step(uv.x,b.z)*step(uv.y,b.w);\n    return valid*tex2D(_MainTex,clamp(uv,b.xy,b.zw)).a;\n}\nfloat contour(float2 uv,float4 b) {\n    const float2 t=float2(1.0/2048.0,1.0/4096.0);\n    const float d=0.7071067811865476;\n    float a=coverage(uv,b);\n    a=max(a,coverage(uv+float2(1,0)*t,b));\n    a=max(a,coverage(uv+float2(-1,0)*t,b));\n    a=max(a,coverage(uv+float2(0,1)*t,b));\n    a=max(a,coverage(uv+float2(0,-1)*t,b));\n    a=max(a,coverage(uv+float2(d,d)*t,b));\n    a=max(a,coverage(uv+float2(d,-d)*t,b));\n    a=max(a,coverage(uv+float2(-d,d)*t,b));\n    a=max(a,coverage(uv+float2(-d,-d)*t,b));\n    a=max(a,coverage(uv+float2(1,-1)*t,b));\n    return a;\n}\nfloat shadow(float2 uv,float4 b) {\n    const float2 t=float2(1.0/2048.0,1.0/4096.0);\n'

def var(x, y):
    return f'p{x + 2}{y + 2}'

def fragment_source():
    lines = [PREFIX]
    for y in range(-2, 3):
        for x in range(-2, 3):
            lines.append(f'    float {var(x, y)}=coverage(uv+float2({x},{y})*t,b);')
    for y in range(-1, 2):
        for x in range(-1, 2):
            label = f'c{x + 1}{y + 1}'
            lines.append(f'    float {label}={var(x, y)};')
            for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1), (1, -1)]:
                lines.append(f'    {label}=max({label},{var(x + dx, y + dy)});')
            for dx, dy in [(1, 1), (1, -1), (-1, 1), (-1, -1)]:
                diagonal = f'{var(x, y)}*0.0857864376+({var(x + dx, y)}+{var(x, y + dy)})*0.2071067812+{var(x + dx, y + dy)}*0.5'
                lines.append(f'    {label}=max({label},{diagonal});')
    lines.append('\n    return c11*0.4452132+(c01+c21+c10+c12)*0.1110122\n        +(c00+c02+c20+c22)*0.02768;\n}\nfloat4 main(float2 uv:TEXCOORD0,float4 bounds:TEXCOORD1,\n    float role:TEXCOORD2,float4 color:COLOR0):COLOR0 {\n    if(role<0.5) return float4(color.rgb,coverage(uv,bounds)*color.a);\n    if(role>1.5) return float4(color.rgb,contour(uv,bounds)*color.a);\n    float s=shadow(uv,bounds)*(96.0/255.0)*color.a;\n    float f=coverage(uv,bounds)*color.a;\n    float total=f+s*(1.0-f);\n    return float4(color.rgb*(f/max(total,0.0000001)),total);\n}\n')
    return '\n'.join(lines)

def main():
    OUT.mkdir(exist_ok=True)
    font_plan()
    compile_stage('bounded_vertex_tag_v2', 'vertex', VERTEX2)
    compile_stage('bounded_fragment_25tap_v1', 'fragment', fragment_source())
if __name__ == '__main__':
    main()
