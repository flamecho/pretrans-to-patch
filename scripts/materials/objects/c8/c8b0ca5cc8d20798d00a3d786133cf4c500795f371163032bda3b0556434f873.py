"""Stage a bounded three-layer shader/font prototype, never a live install.

Glyph alpha is kept byte-for-byte. An unused part of the SAME 8MiB texture
holds a small rectangle table. UVs encode a glyph-table index and corner;
the vertex program recovers original UVs and sampling limits. This permits
larger drawing quads without neighboring glyph bleed or texture growth.
"""
from copy import deepcopy
from pathlib import Path
import hashlib
import json
import struct
import sys

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), r'INPUT_PATH']
from empty_common import DUAL, save, sha, log
from correct_effect_preview import read_font
from local_oracle import new_oracle

OUT = ROOT / 'bounded_shader_v1'
TEXTURE_W, TEXTURE_H = 2048, 4096
PAD = 3

VERTEX = r'''
uniform sampler2D _MainTex;
uniform float4x4 glstate_matrix_mvp;
uniform float4 _Color;
struct appdata {
    float4 vertex:POSITION;
    float4 color:COLOR0;
    float4 texcoord:TEXCOORD0;
};
struct VertexOut {
    float4 position:POSITION;
    float2 uv:TEXCOORD0;
    float4 bounds:TEXCOORD1;
    float4 color:COLOR0;
};
float readByte(float2 uv) {
    return floor(tex2Dlod(_MainTex,float4(uv,0,0)).a*255.0+0.5);
}
VertexOut main(appdata v) {
    VertexOut o;
    float2 grid=floor(v.texcoord.xy*128.0);
    float2 corner=v.texcoord.xy*256.0-grid*2.0;
    float index=grid.x+grid.y*128.0;
    float tableY=floor(index/256.0);
    float tableX=index-tableY*256.0;
    float2 m=float2((tableX*8.0+0.5)/2048.0,(tableY+0.5)/4096.0);
    float x=readByte(m)+256.0*readByte(m+float2(1.0/2048.0,0));
    float y=readByte(m+float2(2.0/2048.0,0))+256.0*readByte(m+float2(3.0/2048.0,0));
    float w=readByte(m+float2(4.0/2048.0,0));
    float h=readByte(m+float2(5.0/2048.0,0));
    float valid=step(1.0,w)*step(1.0,h)*step(index,14612.0);
    float fromTop=1.0-corner.y;
    o.uv=float2((x-3.0+corner.x*(w+6.0))/2048.0,
                (y+3.0-fromTop*(h+6.0))/4096.0);
    o.bounds=float4((x+0.5)/2048.0,(y-h+0.5)/4096.0,
                    (x+w-0.5)/2048.0,(y-0.5)/4096.0);
    o.position=mul(glstate_matrix_mvp,v.vertex);
    o.color=v.color*_Color;
    o.color.a*=valid;
    return o;
}
'''

FRAGMENT = r'''
uniform sampler2D _MainTex;
uniform float _EffectMode;
float coverage(float2 uv,float4 b) {
    float valid=step(b.x,uv.x)*step(b.y,uv.y)*step(uv.x,b.z)*step(uv.y,b.w);
    return valid*tex2D(_MainTex,clamp(uv,b.xy,b.zw)).a;
}
float contour(float2 uv,float4 b) {
    const float2 t=float2(1.0/2048.0,1.0/4096.0);
    const float d=0.7071067811865476;
    float a=coverage(uv,b);
    a=max(a,coverage(uv+float2(1,0)*t,b));
    a=max(a,coverage(uv+float2(-1,0)*t,b));
    a=max(a,coverage(uv+float2(0,1)*t,b));
    a=max(a,coverage(uv+float2(0,-1)*t,b));
    a=max(a,coverage(uv+float2(d,d)*t,b));
    a=max(a,coverage(uv+float2(d,-d)*t,b));
    a=max(a,coverage(uv+float2(-d,d)*t,b));
    a=max(a,coverage(uv+float2(-d,-d)*t,b));
    // Keep the old A layer's (-1,-1) screen-space dark footprint.
    a=max(a,coverage(uv+float2(1,-1)*t,b));
    return a;
}
float shadow(float2 uv,float4 b) {
    const float2 t=float2(1.0/2048.0,1.0/4096.0);
    const float a=0.6672429789;
    const float z=0.16637851055;
    float v=contour(uv,b)*a*a;
    v+=(contour(uv+float2(1,0)*t,b)+contour(uv+float2(-1,0)*t,b)
       +contour(uv+float2(0,1)*t,b)+contour(uv+float2(0,-1)*t,b))*a*z;
    v+=(contour(uv+float2(1,1)*t,b)+contour(uv+float2(1,-1)*t,b)
       +contour(uv+float2(-1,1)*t,b)+contour(uv+float2(-1,-1)*t,b))*z*z;
    return v;
}
float4 main(float2 uv:TEXCOORD0,float4 bounds:TEXCOORD1,float4 color:COLOR0):COLOR0 {
    if(_EffectMode<0.5) return float4(color.rgb,coverage(uv,bounds)*color.a);
    if(_EffectMode<1.5) return float4(color.rgb,contour(uv,bounds)*color.a);
    // This mesh retains the original (+1,+1) native position.
    float s=shadow(uv,bounds)*(96.0/255.0)*color.a;
    float f=coverage(uv,bounds)*color.a;
    float total=f+s*(1.0-f);
    return float4(color.rgb*(f/max(total,0.0000001)),total);
}
'''


def font_plan():
    path = DUAL / 'alpha8/full_native8_A_verified/sealed_readback/main/Media/resources.assets'
    atlas, glyphs = read_font(path, 4384)
    stream = path.with_name('resources.assets.resS').read_bytes()
    assert len(stream) == 8388608 and len(glyphs) == 14613
    table_bytes = len(glyphs) * 8
    assert not any(stream[:table_bytes]), 'Table overlaps original nontransparent pixels'
    altered = bytearray(stream)
    plans = []
    for i, cp in enumerate(sorted(glyphs)):
        old = glyphs[cp]
        assert not old['flipped']
        uv = old['uv']
        x, y = round(uv['x'] * TEXTURE_W), round(uv['y'] * TEXTURE_H)
        w, h = round(uv['width'] * TEXTURE_W), -round(uv['height'] * TEXTURE_H)
        assert 0 <= x < x + w <= TEXTURE_W and 0 <= y - h < y <= TEXTURE_H
        assert 0 < w < 256 and 0 < h < 256
        new = deepcopy(old)
        col, row = i % 128, i // 128
        new['uv'] = dict(x=(2 * col) / 256, y=(2 * row + 1) / 256,
                         width=1 / 256, height=-1 / 256)
        new['vert'] = dict(x=old['vert']['x'] - PAD, y=old['vert']['y'] + PAD,
            width=old['vert']['width'] + 2 * PAD, height=old['vert']['height'] - 2 * PAD)
        altered[i * 8:(i + 1) * 8] = struct.pack('<HH4B', x, y, w, h, 0xa8, 1)
        for cx in (0, 1):
            for cy in (0, 1):
                u = new['uv']['x'] + cx * new['uv']['width']
                v = new['uv']['y'] + cy * new['uv']['height']
                # Test actual IEEE binary16 as well as float32 engine texcoords.
                for fmt in ('e', 'f'):
                    uu = struct.unpack('<' + fmt, struct.pack('<' + fmt, u))[0]
                    vv = struct.unpack('<' + fmt, struct.pack('<' + fmt, v))[0]
                    gx, gy = int(uu * 128), int(vv * 128)
                    assert gx + gy * 128 == i
                    assert uu * 256 - gx * 2 == cx
                    assert 1 - (vv * 256 - gy * 2) == cy
        # Shader expansion exactly cancels expanded quad bearings and extent.
        assert new['advance'] == old['advance']
        assert new['vert']['x'] + PAD == old['vert']['x']
        assert new['vert']['y'] - PAD == old['vert']['y']
        plans.append(dict(cp=cp, index=i, old=old, new=new,
                          original_rect=[x, y, w, h]))
    # No original glyph, including its transparent border, may be touched.
    for p in plans:
        x, y, w, h = p['original_rect']
        for yy in range(y - h, y):
            left, right = yy * TEXTURE_W + x, yy * TEXTURE_W + x + w
            assert altered[left:right] == stream[left:right]
    target = OUT / 'prototype.resources.assets.resS'
    if target.exists():
        assert target.read_bytes() == altered
    else:
        target.write_bytes(altered)
    save(OUT / 'font-plan.json', dict(source=str(path), source_sha256=sha(path),
        texture_format=1, width=2048, height=4096, stream_bytes=len(altered),
        metadata_bytes=table_bytes, metadata_rows=(table_bytes + 2047) // 2048,
        original_glyph_pixels_and_advances_preserved=True,
        binary16_and_float32_indices_verified=True, expanded_quad_padding=PAD,
        glyphs=plans, runtime_tested=False, prototype_not_installable=True))
    print('Full font/table plan verified: 14613 glyphs, 8MiB, half/float UVs exact', flush=True)


def compile_stage(name, stage, source):
    path = OUT / (name + '.cg')
    gxp_path = OUT / (name + '.gxp')
    report = OUT / (name + '.json')
    if gxp_path.exists():
        assert path.read_text('utf8') == source
        old = json.loads(report.read_text('utf8'))
        assert old['sha256'] == sha(gxp_path)
        print('Preserved compiled prototype:', name, flush=True)
        return
    path.write_text(source, 'utf8')
    log('开始编译有界Alpha8三层原型 ' + name + '；纹理仍2048×4096/8MiB，未写入游戏包。')
    oracle = new_oracle()
    _, code, diags = oracle.compile_source(source, stage)
    row = dict(stage=stage, bytes=len(code), sha256=sha(code) if code else None,
        source_sha256=sha(path), diagnostics=diags, compiler=oracle.get_version(),
        runtime_tested=False, prototype_not_installable=True)
    if hasattr(oracle.heap, 'peak_live'):
        row['synthetic_heap'] = dict(peak_live=oracle.heap.peak_live,
            live_bytes=oracle.heap.live_bytes, failed_allocations=oracle.heap.failed_allocations,
            allocations=oracle.heap.total_allocations, bound=oracle.heap.end-oracle.heap.start)
    save(report, row)
    print(name, len(code), diags, flush=True)
    assert code and not any(d.get('level', 0) >= 2 for d in diags)
    gxp_path.write_bytes(code)
    log(name + f' 编译完成：{len(code)}字节GXP；仍需绑定、原生模块配对和独立回读，尚未发布。')


def main():
    OUT.mkdir(exist_ok=True)
    font_plan()
    compile_stage('bounded_vertex_v3', 'vertex', VERTEX)
    compile_stage('bounded_fragment_v1', 'fragment', FRAGMENT)


if __name__ == '__main__':
    main()
