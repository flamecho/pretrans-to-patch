"""Build the approved full native atlas; retain original native lookup scope."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import _ptp_source_config_af7950bb33 as _ptp_config
import copy
import struct
import unicodedata
from collections import Counter
import numpy as np
from PIL import Image
from UnityPy.export.Texture2DConverter import image_to_texture2d
import preview_arpl_20261206 as raster
from make_preview import decode, font_image
from project import *
STAGE = WORK / 'stage/atmosphere/contents' / TITLE / 'romfs'
BASE_ROOT = WORK / 'baseline/atmosphere/contents' / TITLE / 'romfs'
UI_SUPPLEMENTS = _ptp_config.value('ui_supplements_4e06e17821')
NATIVE_SUPPLEMENTS = _ptp_config.value('native_supplements_69b0980b06')

def raw_string(obj, before, after):
    old, new = (before.encode('utf-8'), after.encode('utf-8'))
    raw = obj.get_raw_data()
    a = struct.pack('<I', len(old)) + old + b'\x00' * (-len(old) % 4)
    b = struct.pack('<I', len(new)) + new + b'\x00' * (-len(new) % 4)
    assert raw.count(a) == 1, (obj.assets_file.name, obj.path_id)
    obj.set_raw_data(raw.replace(a, b, 1))

def main():
    approval = load(REPORT / '字体预览确认记录.json')
    assert approval['build_authorized'] and approval['approved_revision'] == 'v7_arpl_bold'
    proof = load(WORK / 'preview_v7_arpl_bold/文鼎PL简报宋_预览校验.json')
    raster.PARAMETERS = proof['parameters']
    assert file_sha(raster.PRIMARY) == proof['primary_sha256']
    original = raster.framework(WORK / 'original/Data/data.unity3d')
    _, source, _, original_atlas = font_image(original)
    native_map = {g['index']: g for g in source['m_CharacterRects']}
    env = raster.framework(BASE_ROOT / 'Data/data.unity3d')
    font_obj, font_tree, texture, _ = font_image(env)
    before_objects = {(o.assets_file.name, o.path_id): digest(o.get_raw_data()) for o in env.objects}
    baseline_map = {g['index']: g for g in font_tree['m_CharacterRects']}
    required = set((WORK / 'required_preflight_characters.txt').read_text('utf-8'))
    required.update(''.join(NATIVE_SUPPLEMENTS.values()))
    required.update(''.join((v[1] for v in UI_SUPPLEMENTS.values())))
    required.update('木南瑞希')
    visible = {ord(c) for c in required if ord(c) >= 32 and c not in '\ufeff\u200b'}
    codes = sorted((set(native_map) | set(baseline_map) | set(raster.CMAP) | visible) - {65279})
    needed_unmapped = visible - set(raster.CMAP) - set(raster.FALLBACK_CMAP)
    assert not needed_unmapped, needed_unmapped
    atlas = Image.new('L', (4096, 4096))
    records, glyph_audit = ([], [])
    x, y, row_height = (2, 2, 0)
    counts = Counter()
    for number, code in enumerate(codes):
        char = chr(code)
        advance = native_map.get(code, baseline_map.get(code, {})).get('advance')
        if advance is None:
            advance = 28.0 if unicodedata.east_asian_width(char) in ('F', 'W', 'A') else 14.0
        if char.isspace() or code < 32 or code == 8203:
            tile = Image.new('L', (1, 1))
            vert = dict(x=0.0, y=0.0, width=0.0, height=0.0)
            if code == 8203:
                advance = 0.0
            kind = 'transparent whitespace/control'
        elif code in raster.CMAP or code in raster.FALLBACK_CMAP:
            try:
                tile, vert, fallback = raster.rasterize(char, advance)
                kind = '思源宋体 missing-glyph supplement' if fallback else '文鼎PL简报宋'
            except AssertionError as error:
                assert error.args == ((char, None),) and code not in visible, (char, error)
                if code in native_map:
                    old, tile = decode(source, original_atlas, char)
                    vert = copy.deepcopy(old['vert'])
                    kind = 'unused original blank-cmap special symbol retained'
                else:
                    tile = Image.new('L', (1, 1))
                    vert = dict(x=0.0, y=0.0, width=0.0, height=0.0)
                    kind = 'unused empty cmap slot'
        else:
            assert code in native_map and code not in visible
            old, tile = decode(source, original_atlas, char)
            vert = copy.deepcopy(old['vert'])
            kind = 'unused original special symbol retained'
        if x + tile.width + 2 > atlas.width:
            x, y, row_height = (2, y + row_height + 3, 0)
        assert y + tile.height + 2 < atlas.height, (hex(code), y)
        assert tile.width < 64 and tile.height < 72
        atlas.paste(tile.transpose(Image.Transpose.FLIP_TOP_BOTTOM), (x, y))
        glyph = {'index': code, 'uv': {'x': x / atlas.width, 'y': 1 - y / atlas.height, 'width': tile.width / atlas.width, 'height': -tile.height / atlas.height}, 'vert': vert, 'advance': advance, 'flipped': False}
        records.append(glyph)
        pixels = digest(tile.tobytes())
        if char in proof['sample_pixels']:
            assert pixels == proof['sample_pixels'][char], (char, 'approved pixel mismatch')
            assert vert == proof['glyph_metrics'][char]['vert']
            assert advance == proof['glyph_metrics'][char]['advance']
        glyph_audit.append({'codepoint': code, 'character': char, 'source': kind, 'pixels_sha256': pixels, 'bitmap_size': list(tile.size), 'vert': vert, 'advance': advance, 'required_visible': code in visible})
        counts[kind] += 1
        x += tile.width + 3
        row_height = max(row_height, tile.height)
        if number and number % 2000 == 0:
            progress(f'完整字库栅格化进度{number:,}/{len(codes):,}，已确认样本像素保持一致。')
    font_tree.update(m_Name='Kannagi_ARPL_CN_Bold_20261206; rasterized/merged AR PL SungtiL GB v2.11; fill stroke 0.25px; missing glyphs from 思源宋体 SC Regular', m_FontNames=['Kannagi_ARPL_CN_Bold_20261206'], m_CharacterRects=records, m_KerningValues=[])
    font_obj.save_typetree(font_tree)
    td = texture.read_typetree()
    rgba = Image.new('RGBA', atlas.size, (255, 255, 255, 255))
    rgba.putalpha(atlas)
    encoded, fmt = image_to_texture2d(rgba, 1, texture.platform, td.get('m_PlatformBlob'))
    td.update(m_Width=atlas.width, m_Height=atlas.height, m_CompleteImageSize=len(encoded), m_TextureFormat=int(fmt), m_MipCount=1, **{'image data': encoded}, m_StreamData={'offset': 0, 'size': 0, 'path': ''})
    texture.save_typetree(td)
    changed_ui = []
    for obj in env.objects:
        key = (obj.assets_file.name, obj.path_id)
        if key in UI_SUPPLEMENTS:
            before, after = UI_SUPPLEMENTS[key]
            assert obj.read_typetree()['m_Text'] == before
            raw_string(obj, before, after)
            changed_ui.append({'file': key[0], 'id': key[1], 'source': before, 'target': after, 'origin': 'direct supplement; reusable fallback UI/template text'})
    blob = next(iter(env.files.values())).save(packer='original')
    target = STAGE / 'Data/data.unity3d'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(blob)
    check = raster.framework(target)
    _, actual, _, actual_atlas = font_image(check)
    assert actual_atlas.tobytes() == atlas.tobytes()
    for row in glyph_audit:
        _, tile = decode(actual, actual_atlas, row['character'])
        assert digest(tile.tobytes()) == row['pixels_sha256']
    modified = []
    for obj in check.objects:
        key = (obj.assets_file.name, obj.path_id)
        if digest(obj.get_raw_data()) != before_objects[key]:
            assert key in UI_SUPPLEMENTS or obj.type.name in ('Font', 'Texture2D'), key
            modified.append([key[0], key[1], obj.type.name])
    report = {'glyph_count': len(records), 'counts': dict(counts), 'atlas': list(atlas.size), 'used_height': y + row_height, 'required_visible': len(visible), 'missing_required': [], 'approved_sample_count': len(proof['sample_pixels']), 'approved_sample_pixels_identical': True, 'parameters': proof['parameters'], 'resource_sha256': digest(blob), 'modified_objects': modified, 'glyphs': glyph_audit, 'supplement_ui': changed_ui, 'custom_name_coverage': 'Complete native mapping and GB repertoire; arbitrary Unicode outside these sets is not guaranteed', 'runtime_tested': False}
    save(WORK / 'full_font_audit.json', report)
    save(REPORT / '完整字库校验.json', report)
    atlas.save(WORK / 'full_atlas_inspection.png')
    progress(f'完整字库已制作并回读：{len(records):,}字形，所需可见字符缺字0，66个确认样本像素/字距/位置一致；保持205处原有字体绑定。')
if __name__ == '__main__':
    main()
