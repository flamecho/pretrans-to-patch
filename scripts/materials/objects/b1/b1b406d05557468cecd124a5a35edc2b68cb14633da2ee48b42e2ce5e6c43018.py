"""Retain the original stereo keyword's separate matrix route in the prototype."""
import _ptp_source_config_c2377310ae as _ptp_config
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), _ptp_config.value('input_f3682070c1')]
from compile_bounded_effect_v2 import VERTEX2
from build_alpha8_shader_prototype import compile_stage
source = VERTEX2.replace('uniform float4x4 glstate_matrix_mvp;', 'uniform float4x4 unity_StereoMatrixVP[2];\nuniform float unity_StereoEyeIndex;')
source = source.replace('o.position=mul(glstate_matrix_mvp,v.vertex);', 'o.position=mul(unity_StereoMatrixVP[(int)unity_StereoEyeIndex],mul(unity_ObjectToWorld,v.vertex));')
if __name__ == '__main__':
    compile_stage('bounded_vertex_stereo_v1', 'vertex', source)
