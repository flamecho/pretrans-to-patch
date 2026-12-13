"""Inspect the user's missing glossary and actual native font decoration."""
import _ptp_source_config_c2377310ae as _ptp_config
from pathlib import Path
import json
import struct
import sys
from project import WORK, DURABLE, DEPS, log, save, sha
from title_psarc import Psarc
sys.path[:0] = [str(DEPS), str(WORK / 'diagnostic_deps')]
import UnityPy
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM
OUT = WORK / 'revision_ui_outline_20261205'
REPORT = DURABLE / '辞典与描边修订_20261205'

def main():
    OUT.mkdir(exist_ok=True)
    REPORT.mkdir(exist_ok=True)
    source = WORK / 'diagnostic_native_source_20261205/MonoAssembliesPSP2.elf'
    native = source.read_bytes()
    assert sha(source) == '6970953225a9554f1549df0516dd80df437b473b13db67ea0788c7adfbd93715'
    assembly = json.loads((WORK / 'managed_full/Assembly-CSharp.dll.json').read_text('utf-8-sig'))
    types = {t['type']: t for t in assembly}
    selected = {'Objects.TextLetter': {'Initialize', 'Draw_OneChar'}, 'Objects.Text': {'Draw_mvUnityTextDeco', 'AddString', 'CreateLetter'}, 'mv_Unity.mvUnityTextDeco': {'CreateText', 'AddText', 'AddChar', 'SetText', 'Get_mvUnityText', 'SetActive', 'SetEnable', 'SetChar', 'UpDateScale', 'SetSortingOrder'}, 'Scenes.WordScene': {'CreateTips', 'CreateWord', 'SetTips', 'Initialize', 'LoadTips'}}
    rows = []
    disassembler = Cs(CS_ARCH_ARM, CS_MODE_ARM)
    for typename, names in selected.items():
        for m in types.get(typename, {}).get('methods', []):
            if m['name'] not in names:
                continue
            rid = (m['token'] & 16777215) - 1
            start_delta, end_delta = struct.unpack_from('<II', native, 8415632 + rid * 4)
            start, end = (358192 + start_delta, 358192 + end_delta)
            va = 2164260864 + start - 224
            rows.append({'method': m['signature'], 'token': m['token'], 'file_offset': start, 'va': va, 'bytes': end - start, 'il': m['instructions'], 'native': [{'va': i.address, 'file_offset': start + i.address - va, 'bytes': i.bytes.hex(), 'mnemonic': i.mnemonic, 'operands': i.op_str} for i in disassembler.disasm(native[start:end], va)]})
    save(OUT / 'decoration_native_methods.json', rows)
    listing = []
    for row in rows:
        listing.append(f"\n{row['method']} token={row['token']:08x} file={row['file_offset']:x} va={row['va']:x}")
        listing.extend((f"{i['va']:08x} {i['bytes']:10s} {i['mnemonic']} {i['operands']}" for i in row['native']))
    (OUT / 'decoration_native_disassembly.txt').write_text('\n'.join(listing) + '\n', encoding='utf-8')
    plan = json.loads((WORK / 'managed_layout_plan.json').read_text('utf-8'))
    hits = [r for r in plan if '地区予選をくぐりぬけ' in r['source'] or 'ヤマノテＢＯＹＳ' in r['source'] or 'ヤマノテBOYS' in r['source']]
    save(OUT / 'screenshot_glossary_matches.json', hits)
    asset = WORK / 'repair_crlf_resources_20261205/Media/resources.assets'
    env = UnityPy.load(str(asset))
    objects = {o.path_id: o for o in env.objects}
    material = objects[9].read_typetree()
    save(OUT / 'font_material.json', material)
    shaderref = material['m_Shader']
    shader = None
    if shaderref['m_FileID'] == 0 and shaderref['m_PathID'] in objects:
        obj = objects[shaderref['m_PathID']]
        shader = obj.read_typetree()
        save(OUT / 'font_shader.json', shader)
    font = objects[4384].read_typetree()
    texture = objects[10].read_typetree()
    summary = {'baseline_resource_sha256': sha(asset), 'screenshot_glossary_matches': hits, 'font_material': material, 'shader_local': shader is not None, 'font_texture_settings': {k: v for k, v in texture.items() if k not in ['image data', 'm_ImageData']}, 'font_metrics': {k: v for k, v in font.items() if k not in ['m_CharacterRects', 'm_FontData']}, 'native_methods': [{'method': r['method'], 'token': r['token'], 'file_offset': r['file_offset'], 'va': r['va'], 'bytes': r['bytes']} for r in rows], 'original_color_constants': {'fore': 'FFFFFFFF', 'shadow': '40C8C8C8', 'line': 'C0808080'}, 'runtime_tested_by_agent': False}
    save(REPORT / '实际载体与描边取证.json', summary)
    print(json.dumps({'glossary_matches': [{k: r.get(k) for k in ['table', 'column', 'row', 'source', 'target', 'id']} for r in hits], 'font_material': material, 'texture_format': texture.get('m_TextureFormat'), 'texture_settings': texture.get('m_TextureSettings'), 'shader_local': shader is not None, 'shader_keys': list(shader or {}), 'method_count': len(rows)}, ensure_ascii=False, indent=2))
    log(_ptp_config.value('text_data_c77cc35036'))
if __name__ == '__main__':
    main()
