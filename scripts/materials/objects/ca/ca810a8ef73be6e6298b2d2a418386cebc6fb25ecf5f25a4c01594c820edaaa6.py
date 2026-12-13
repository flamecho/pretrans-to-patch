"""Preserve the retail stereo-eye uniform's integer type."""
from compile_stereo_vertex import source
from build_alpha8_shader_prototype import compile_stage
if __name__ == '__main__':
    compile_stage('bounded_vertex_stereo_v2', 'vertex', source.replace('uniform float unity_StereoEyeIndex;', 'uniform int unity_StereoEyeIndex;'))
