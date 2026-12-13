"""Write isolated native Unity font/material/shader resources with full readback."""
import _ptp_source_config_c2377310ae as _ptp_config
from copy import deepcopy, copy
from pathlib import Path
import json
import struct
import sys
ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT), _ptp_config.value('input_ceb916dcd8'), _ptp_config.value('input_aae653b44d'), str(ROOT / 'shader_tools/open-shacccg/tools')]
from empty_common import *
from dual_common import Psarc
import UnityPy
from UnityPy.helpers import CompressionHelper
from UnityPy.export.ShaderConverter import ShaderProgram
from UnityPy.streams import EndianBinaryReader
import gxp_info
SHADER = ROOT / 'bounded_shader_v1'
OUT = ROOT / 'bounded_font_resources_v2'

def aligned_string(text):
    value = text.encode('utf8')
    data = struct.pack('<I', len(value)) + value
    return data + b'\x00' * (-len(data) % 4)

def read_string(data, at):
    size, = struct.unpack_from('<I', data, at)
    at += 4
    value = data[at:at + size].decode('utf8')
    return (value, at + size + 3 & ~3)

def parse_bindings(data):
    at = 0

    def integer():
        nonlocal at
        value, = struct.unpack_from('<I', data, at)
        at += 4
        return value
    mask, count = (integer(), integer())
    assert count < 20
    channels = [(integer(), integer()) for _ in range(count)]
    assert [integer(), integer(), integer()] == [1, 0, 0]
    uniforms = []
    count = integer()
    for _ in range(count):
        name, at = read_string(data, at)
        fields = [integer() for _ in range(6)]
        assert fields[0] == 0 and 0 <= fields[4] <= 8 and (fields[1] in [1, 4]) and (1 <= fields[2] <= 4)
        assert fields[3] in [0, 1] and fields[5] == len(uniforms)
        uniforms.append(dict(name=name, fields=fields))
    count = integer()
    textures = []
    for _ in range(count):
        name, at = read_string(data, at)
        fields = [integer(), integer(), integer()]
        assert fields[1:] == [0, 2]
        textures.append(dict(name=name, fields=fields))
    assert at == len(data), (at, len(data))
    return dict(mask=mask, channels=channels, uniforms=uniforms, textures=textures)

def read_subprograms(tree):
    blob = CompressionHelper.decompress_lz4(bytes(tree['m_SubProgramBlob']), tree['decompressedSize'])
    count, = struct.unpack_from('<I', blob)
    assert count == 4
    rows = []
    for i in range(count):
        start, size = struct.unpack_from('<II', blob, 4 + i * 8)
        data = blob[start:start + size]
        version, kind = struct.unpack_from('<II', data)
        assert version == 201510240 and kind == (25 if i < 2 else 26)
        at = 20
        count, = struct.unpack_from('<I', data, at)
        at += 4
        keywords = []
        for _ in range(count):
            word, at = read_string(data, at)
            keywords.append(word)
        length_at = at
        length, = struct.unpack_from('<I', data, at)
        at += 4
        code = data[at:at + length]
        at = at + length + 3 & ~3
        bindings = parse_bindings(data[at:])
        rows.append(dict(prefix=data[:length_at], code=code, bindings=bindings, keywords=keywords, kind=kind))
    return rows

def make_code(gxp, vertex):
    info = gxp_info.parse(gxp)
    assert info['stage'] == ('vertex' if vertex else 'fragment')
    assert info['buffers']['scratch'] == info['buffers']['thread'] == 0, 'No GPU spilling accepted'
    params = list(reversed([p for p in info['parameters'] if p['category'] == 1]))
    textures = [p for p in info['parameters'] if p['category'] == 2]
    assert len(textures) == 1 and textures[0]['name'] == '_MainTex' and (textures[0]['resource_index'] == 0)
    meta = b''
    if vertex:
        for param in params:
            name = param['name'].encode() + b'\x00'
            meta += struct.pack('<II', 0, len(name)) + name
    gxp = gxp + b'\x00' * (-len(gxp) % 4)
    code = struct.pack('<III', 13 if vertex else 0, len(gxp), len(meta)) + gxp + meta
    bindings = bytearray(struct.pack('<II', 13 if vertex else 0, 3 if vertex else 0))
    if vertex:
        bindings += struct.pack('<6I', 0, 0, 2, 1, 3, 4)
    bindings += struct.pack('<4I', 1, 0, 0, len(params))
    for i, p in enumerate(params):
        name = p['name']
        matrix = name in ['glstate_matrix_mvp', 'unity_ObjectToWorld', 'unity_StereoMatrixVP']
        if matrix:
            rows, columns = (4, 4)
            array = 2 if name == 'unity_StereoMatrixVP' else 0
            assert p['array_size'] == (8 if array else 4) and p['component_count'] == 4
        else:
            rows, columns, array = (1, p['component_count'], 0)
            assert p['array_size'] == 1 and name in ['_Color', 'unity_StereoEyeIndex']
        bindings += aligned_string(name) + struct.pack('<6I', 0, rows, columns, int(matrix), array, i)
    bindings += struct.pack('<I', len(textures))
    for p in textures:
        bindings += aligned_string(p['name']) + struct.pack('<III', p['resource_index'], 0, 2)
    parsed = parse_bindings(bytes(bindings))
    assert [p['name'] for p in parsed['uniforms']] == [p['name'] for p in params]
    return (code, bytes(bindings), info)

def new_shader_tree(original):
    rows = read_subprograms(original)
    programs = [SHADER / 'bounded_vertex_tag_v2.gxp', SHADER / 'bounded_vertex_stereo_v2.gxp', SHADER / 'bounded_fragment_compact_v2.gxp', SHADER / 'bounded_fragment_compact_v2.gxp']
    compiled = []
    blobs = []
    for i, (row, path) in enumerate(zip(rows, programs)):
        gxp = path.read_bytes()
        code, bindings, proof = make_code(gxp, i < 2)
        record = row['prefix'] + struct.pack('<I', len(code)) + code
        record += b'\x00' * (-len(record) % 4)
        record += bindings
        blobs.append(record)
        compiled.append(dict(index=i, path=str(path), sha256=sha(gxp), keywords=row['keywords'], native=proof, bindings=parse_bindings(bindings)))
    header = bytearray(struct.pack('<I', 4) + b'\x00' * 32)
    body = bytearray()
    for i, record in enumerate(blobs):
        struct.pack_into('<II', header, 4 + i * 8, len(header) + len(body), len(record))
        body += record
    data = bytes(header + body)
    tree = deepcopy(original)
    tree['m_Name'] = 'TYB Alpha8 Bounded Text'
    tree['m_Script'] = tree['m_Script'].replace('GUI/Text Shader', 'TYB/Alpha8BoundedText').replace('40357', '641370008')
    tree['decompressedSize'] = len(data)
    tree['m_SubProgramBlob'] = list(CompressionHelper.compress_lz4(data))
    check = read_subprograms(tree)
    for old, new in zip(rows, check):
        assert old['keywords'] == new['keywords']
    return (tree, compiled)

def main():
    OUT.mkdir(exist_ok=True)
    font_plan = json.loads((SHADER / 'font-plan.json').read_text('utf8'))
    replacements = {r['cp']: r['new'] for r in font_plan['glyphs']}
    next_index = {r['cp']: r['index'] for r in font_plan['glyphs']}
    stream = (SHADER / 'prototype.resources.assets.resS').read_bytes()
    assert len(stream) == 8388608
    materials = json.loads((DUAL / 'alpha8/source-materials.json').read_text('utf8'))
    for label, font_id in [('main', 4384), ('fan', 5670)]:
        source = DUAL / f'alpha8/full_native8_A_verified/sealed_readback/{label}/Media/resources.assets'
        env = UnityPy.load(str(source))
        objects = {o.path_id: o for o in env.objects}
        before = {pid: sha(obj.get_raw_data()) for pid, obj in objects.items()}
        own_archive = Psarc(TITLES[label]['source'] / 'archive.psarc')
        member = materials[label + '_original']['shader_member']
        original_shader = next((o for o in UnityPy.load(own_archive.read(member)).objects if o.path_id == 10101))
        tree, compiled = new_shader_tree(original_shader.read_typetree())
        template = next((o for o in objects.values() if o.type.name == 'Shader'))
        new_id = max(objects) + 1
        shader = copy(template)
        shader.path_id = new_id
        shader.data = None
        shader.save_typetree(tree)
        shader.assets_file.objects[new_id] = shader
        font = objects[font_id].read_typetree()
        old_font = deepcopy(font)
        assert len(font['m_CharacterRects']) == 14613
        font['m_CharacterRects'] = [deepcopy(replacements[g['index']]) for g in font['m_CharacterRects']]
        objects[font_id].save_typetree(font)
        material = objects[9].read_typetree()
        old_material = deepcopy(material)
        material['m_Shader'] = dict(m_FileID=0, m_PathID=new_id)
        objects[9].save_typetree(material)
        media = OUT / label / 'Media'
        media.mkdir(parents=True, exist_ok=True)
        (media / 'resources.assets.resS').write_bytes(stream)
        (media / 'resources.assets').write_bytes(objects[font_id].assets_file.save())
        readback = UnityPy.load(str(media / 'resources.assets'))
        actual = {o.path_id: o for o in readback.objects}
        assert set(actual) == set(objects) | {new_id}
        assert actual[10].get_raw_data() == objects[10].get_raw_data()
        changed = [pid for pid in before if sha(actual[pid].get_raw_data()) != before[pid]]
        assert sorted(changed) == [9, font_id]
        assert actual[new_id].read_typetree() == tree
        assert actual[font_id].read_typetree() == font
        assert actual[9].read_typetree() == material
        assert {k: v for k, v in font.items() if k != 'm_CharacterRects'} == {k: v for k, v in old_font.items() if k != 'm_CharacterRects'}
        mat_check = deepcopy(material)
        mat_check['m_Shader'] = old_material['m_Shader']
        assert mat_check == old_material
        tex = actual[10].read_typetree()
        assert (tex['m_TextureFormat'], tex['m_Width'], tex['m_Height'], tex['m_MipCount']) == (1, 2048, 4096, 1)
        assert tex['m_StreamData'] == dict(offset=0, size=8388608, path='resources.assets.resS')
        for r in font['m_CharacterRects']:
            idx = round(r['uv']['x'] * 128) + int(r['uv']['y'] * 128) * 128
            assert idx == next_index[r['index']]
        save(OUT / label / 'resource-readback.json', dict(status='PASS_ISOLATED_UNITY_RESOURCE_READBACK', resources_sha256=sha(media / 'resources.assets'), stream_sha256=sha(stream), new_shader_id=new_id, changed_existing_objects=changed, glyphs=14613, format=1, dimensions=[2048, 4096], external_bytes=8388608, texture_object_raw_identical_to_original=True, all_non_mapping_font_fields_original=True, all_other_objects_raw_identical=True, original_external_shader_untouched=True, materials_added=0, texture_objects_added=0, shaders_added=1, native_programs=compiled, runtime_tested=False, prototype_not_installable=True, patch_published=False))
        log(label.upper() + ' 有界Alpha8字库/专用Shader资源已写入隔离副本并回读；原纹理对象字节不变，其他字体与共享Shader不动。未封包/安装。')
if __name__ == '__main__':
    main()
