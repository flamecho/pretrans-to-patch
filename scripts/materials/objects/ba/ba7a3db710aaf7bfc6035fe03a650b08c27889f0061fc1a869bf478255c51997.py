"""Compile the bounded effect with streaming taps, avoiding the failed grid IR."""
import _ptp_source_config_c2377310ae as _ptp_config
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), _ptp_config.value('input_7e33af8622')]
from build_alpha8_shader_prototype import compile_stage, OUT
from compile_bounded_effect_v2 import PREFIX

def source():
    text = PREFIX[:PREFIX.index('float shadow(')]
    text += '\nfloat shadow(float2 uv,float4 b) {\n    const float2 t=float2(1.0/2048.0,1.0/4096.0);\n    float a=coverage(uv,b);\n'
    directions = [(1, 0), (-1, 0), (0, 1), (0, -1), (0.7071067812, 0.7071067812), (0.7071067812, -0.7071067812), (-0.7071067812, 0.7071067812), (-0.7071067812, -0.7071067812), (1, -1)]
    for radius, weight in [(1, 0.83362148945), (2, 0.16637851055)]:
        for x, y in directions:
            text += f'    a=max(a,coverage(uv+float2({x * radius:.12g},{y * radius:.12g})*t,b)*{weight:.12g});\n'
    text += '\n    return a;\n}\nfloat4 main(float2 uv:TEXCOORD0,float4 bounds:TEXCOORD1,\n    float role:TEXCOORD2,float4 color:COLOR0):COLOR0 {\n    if(role<0.5) return float4(color.rgb,coverage(uv,bounds)*color.a);\n    if(role>1.5) return float4(color.rgb,contour(uv,bounds)*color.a);\n    float s=shadow(uv,bounds)*(96.0/255.0)*color.a;\n    float f=coverage(uv,bounds)*color.a;\n    float total=f+s*(1.0-f);\n    return float4(color.rgb*(f/max(total,0.0000001)),total);\n}\n'
    return text
if __name__ == '__main__':
    compile_stage('bounded_fragment_compact_v2', 'fragment', source())
