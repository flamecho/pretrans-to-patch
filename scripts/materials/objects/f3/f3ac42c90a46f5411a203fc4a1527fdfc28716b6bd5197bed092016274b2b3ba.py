"""Bake the approved outline into every existing native glyph; no text edits."""
from copy import deepcopy
from pathlib import Path
import hashlib
import json
import sys
import time
from project import DEPS, DURABLE, WORK, log, save, sha
sys.path.insert(0, str(DEPS))
import UnityPy
from PIL import Image
from build_font_preview import glyph_mask
from preview_continuous_outline_20261205 import outline_rgba, encode_rgba4444, glyph_rgba, render, SAMPLE, SENTENCE
from title_psarc import Psarc

def main():
    output = WORK / 'revision_ui_outline_20261205/complete_outline'
    assert not output.exists(), 'Never overwrite a completed/partial bake.'
    output.mkdir()
    (output / 'Media').mkdir()
    source = WORK / 'repair_crlf_resources_20261205/Media/resources.assets'
    assert sha(source) == 'a2e0769050a96a4bf361afc792fa4a428145a217c128d2a4200509b98163d262'
    env = UnityPy.load(str(source))
    objects = {o.path_id: o for o in env.objects}
    before = {pid: hashlib.sha256(o.get_raw_data()).hexdigest() for pid, o in objects.items()}
    font = objects[4384].read_typetree()
    original_font = deepcopy(font)
    atlas = objects[10].read().image.getchannel('A')
    result = Image.new('RGBA', (4096, 4096))
    records, proof = ([], {})
    x, y, row_h = (2, 2, 0)
    last_log = time.monotonic()
    log('开始完整连续描边字库：沿用已确认寒蝉全圆体及14613个字形的实际填充像素，只补RGB34/1px八方向轮廓，保留字号、基线与advance；不改CRLF脚本。')
    for index, old in enumerate(font['m_CharacterRects']):
        cp = old['index']
        mask = glyph_mask(atlas, old)
        image, fill = outline_rgba(mask)
        if x + image.width + 2 > result.width:
            x, y, row_h = (2, y + row_h + 4, 0)
        assert y + image.height + 2 <= result.height, (cp, y, image.height)
        result.paste(image.transpose(Image.Transpose.FLIP_TOP_BOTTOM), (x, y))
        vert = deepcopy(old['vert'])
        vert.update(x=vert['x'] - 1, y=vert['y'] + 1, width=vert['width'] + 2, height=vert['height'] - 2)
        record = {'index': cp, 'uv': {'x': x / 4096, 'y': 1 - y / 4096, 'width': image.width / 4096, 'height': -image.height / 4096}, 'vert': vert, 'advance': old['advance'], 'flipped': False}
        records.append(record)
        quantized = image.point(lambda v: min(15, (v + 8) // 17) * 17)
        proof[str(cp)] = {'old_fill_alpha_sha256': hashlib.sha256(mask.tobytes()).hexdigest(), 'rgba4444_decoded_sha256': hashlib.sha256(quantized.tobytes()).hexdigest(), 'advance': old['advance'], 'vert': vert, 'width': image.width, 'height': image.height}
        x += image.width + 4
        row_h = max(row_h, image.height)
        if index and index % 2000 == 0:
            print(f"Outlined glyphs {index}/{len(font['m_CharacterRects'])}; atlas y={y}", flush=True)
        if time.monotonic() - last_log >= 150:
            log(f"完整描边字库继续生成：已处理{index + 1}/{len(font['m_CharacterRects'])}字形，布局与源advance保持；未写安装目录。")
            last_log = time.monotonic()
    font['m_CharacterRects'] = records
    objects[4384].save_typetree(font)
    tex = objects[10].read()
    tex.m_Width, tex.m_Height = result.size
    tex.m_TextureFormat = 13
    tex.image_data = encode_rgba4444(result)
    tex.m_CompleteImageSize = len(tex.image_data)
    assert len(tex.image_data) == 33554432
    tex.m_MipCount = 1
    tex.m_StreamData.path = ''
    tex.m_StreamData.offset = tex.m_StreamData.size = 0
    tex.save()
    material = objects[9].read_typetree()
    material['m_Shader'] = {'m_FileID': 0, 'm_PathID': 25}
    objects[9].save_typetree(material)
    target = output / 'Media/resources.assets'
    target.write_bytes(objects[4384].assets_file.save())
    checkenv = UnityPy.load(str(target))
    check = {o.path_id: o for o in checkenv.objects}
    written_font = check[4384].read_typetree()
    written_atlas = check[10].read().image
    assert set(check) == set(objects)
    changed = sorted((pid for pid in check if hashlib.sha256(check[pid].get_raw_data()).hexdigest() != before[pid]))
    assert changed == [9, 10, 4384]
    assert {k: v for k, v in written_font.items() if k != 'm_CharacterRects'} == {k: v for k, v in original_font.items() if k != 'm_CharacterRects'}
    assert {g['index'] for g in written_font['m_CharacterRects']} == {g['index'] for g in original_font['m_CharacterRects']}
    for g in written_font['m_CharacterRects']:
        entry = proof[str(g['index'])]
        image = glyph_rgba(written_atlas, g)
        assert hashlib.sha256(image.tobytes()).hexdigest() == entry['rgba4444_decoded_sha256'], g['index']
        assert g['advance'] == entry['advance'] and g['vert'] == entry['vert']
    sample = json.loads((DURABLE / '辞典与描边修订_20261205/描边小样_v2_独立回读.json').read_text('utf-8'))
    for c, entry in sample['glyphs'].items():
        assert proof[str(ord(c))]['rgba4444_decoded_sha256'] == entry['rgba_sha256'], c
    corpus = json.loads((WORK / 'script_translation_frozen.json').read_text('utf-8')) + json.loads((WORK / 'managed_layout_plan.json').read_text('utf-8'))
    required = {ord(c) for row in corpus for c in row['target'].replace('%name%', '千寻') if c not in '\r\n\t\x00'}
    missing = sorted(required - set((int(cp) for cp in proof)))
    assert not missing, missing
    preview = render(written_atlas, written_font['m_CharacterRects'], SAMPLE, True)
    preview.save(output / 'ten_character_final_readback.png')
    psarc = output / 'archive.psarc'
    members = Psarc(WORK / 'dec/archive.psarc').rebuild(psarc, {'Media/resources.assets': target.read_bytes()})
    assert Psarc(psarc).read('Media/resources.assets') == target.read_bytes()
    report = {'status': 'PASS_COMPLETE_OUTLINE_NATIVE_READBACK', 'resources': str(target), 'resources_sha256': sha(target), 'archive': str(psarc), 'archive_sha256': sha(psarc), 'archive_bytes': psarc.stat().st_size, 'glyphs': len(proof), 'atlas_dimensions': [4096, 4096], 'atlas_used_height': y + row_h, 'texture_format': 13, 'texture_bytes': 33554432, 'font_family_raster_size_and_native_metrics_preserved': True, 'all_original_fill_alpha_preserved_before_rgba_composition': True, 'changed_objects': changed, 'all_non_font_objects_including_1046_crlf_scripts_byte_identical': True, 'all_written_glyphs_reopened_and_pixel_hashed': True, 'all_v2_preview_glyphs_reproduced_exactly': True, 'required_corpus_codepoints': len(required), 'missing_glyphs': missing, 'psarc_members': members, 'runtime_tested': False, 'game_installed': False, 'limitation': 'Native GPU/material appearance and peak texture memory still require user testing.'}
    save(output / 'glyph_readback_proof.json', proof)
    save(output / 'build_report.json', report)
    save(DURABLE / '辞典与描边修订_20261205/完整描边字库_独立回读.json', report)
    log(f'完整连续描边字库独立回读通过：{len(proof)}字形、预览样本RGBA像素完全一致；全文{len(required)}字符缺字0。只有Font/Texture/Material三个对象改动，1046份CRLF剧情脚本逐字节不变；PSARC重开通过，尚未安装/运行。')
    print(json.dumps({k: v for k, v in report.items() if k != 'psarc_members'}, ensure_ascii=False, indent=2))
if __name__ == '__main__':
    main()
