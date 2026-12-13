"""PCSG01049 atlas built from the exact approved glyph cache, no re-raster."""
from __future__ import annotations
import _ptp_source_config_c2377310ae as _ptp_config
import copy
import hashlib
import importlib.util
import json
import sqlite3
import unicodedata
from project import ROOT, SOURCE_ASSET, load, save, log, sha
import UnityPy
from PIL import Image

def main():
    spec = importlib.util.spec_from_file_location('native_preview', ROOT / 'preview/build_native_font_preview_v2.py')
    preview = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(preview)
    approved = load(ROOT / 'preview/approved_975_font.json')
    assert sha(approved['source_font']) == approved['source_font_sha256']
    env = UnityPy.load(str(SOURCE_ASSET))
    font_object, texture_object = (env.file.objects[5670], env.file.objects[10])
    font, texture = (font_object.read_typetree(), texture_object.read_typetree())
    width, height = (texture['m_Width'], texture['m_Height'])
    assert (width, height, texture['m_TextureFormat']) == (2048, 4096, 1)
    assert not font['m_KerningValues']
    original = {x['index']: x for x in font['m_CharacterRects']}
    original_stream = SOURCE_ASSET.with_name(texture['m_StreamData']['path']).read_bytes()
    offset, size = (texture['m_StreamData']['offset'], texture['m_StreamData']['size'])
    original_stream = original_stream[offset:offset + size]
    required = set()
    for line in (ROOT / 'translation/frozen_records.jsonl').read_text(encoding='utf-8').splitlines():
        required.update(map(ord, json.loads(line)['target']))
    for row in load(ROOT / 'translation/native_message_plan.json'):
        required.update(map(ord, row['target']))
    required = {c for c in required if not unicodedata.category(chr(c)).startswith('C')}
    cache = sqlite3.connect(ROOT / 'preview/approved_975_glyph_cache_v2.sqlite')
    cached = {row[0]: (json.loads(row[1]), Image.frombytes('L', (row[2], row[3]), row[4])) for row in cache.execute('select codepoint,rect_json,width,height,alpha from glyphs')}
    cache.close()
    assert required <= set(cached), sorted(required - set(cached))
    selected, exceptions = ({}, [])
    for codepoint in sorted(required | set(original)):
        if codepoint in cached:
            selected[codepoint] = cached[codepoint]
            continue
        normalized = unicodedata.normalize('NFKC', chr(codepoint))
        if len(normalized) == 1 and ord(normalized) in cached:
            rect, bitmap = cached[ord(normalized)]
            rect = copy.deepcopy(rect)
            rect['index'] = codepoint
            selected[codepoint] = (rect, bitmap)
            exceptions.append({'codepoint': codepoint, 'character': chr(codepoint), 'strategy': 'same_975_font_unicode_compatibility_alias', 'alias': normalized})
            continue
        assert codepoint not in required
        rect = copy.deepcopy(original[codepoint])
        if rect['vert']['width'] > 0 and rect['vert']['height'] < 0:
            bitmap = preview.decode_native_glyph(rect, original_stream, width, height)
        else:
            bitmap = Image.new('L', (1, 1), 0)
            rect['vert'].update(width=1.0, height=-1.0)
        selected[codepoint] = (rect, bitmap)
        exceptions.append({'codepoint': codepoint, 'character': chr(codepoint), 'strategy': 'preserved_original_special_symbol_only', 'not_in_fixed_translated_text': True})
    atlas = Image.new('L', (width, height), 0)
    x = y = row_height = 0
    records = {}
    for codepoint, (rect, bitmap) in sorted(selected.items(), key=lambda pair: (-pair[1][1].height, -pair[1][1].width, pair[0])):
        if x + bitmap.width + 2 > width:
            y += row_height
            x = row_height = 0
        assert y + bitmap.height + 2 <= height, (codepoint, y)
        atlas.paste(bitmap, (x, y))
        value = copy.deepcopy(rect)
        value['uv'] = {'x': x / width, 'y': (y + bitmap.height) / height, 'width': bitmap.width / width, 'height': -bitmap.height / height}
        value['flipped'] = False
        records[codepoint] = value
        x += bitmap.width + 2
        row_height = max(row_height, bitmap.height + 2)
    font['m_CharacterRects'] = [records[c] for c in sorted(records)]
    font_object.save_typetree(font)
    texture['image data'] = b''
    texture['m_StreamData'] = {'offset': 0, 'size': width * height, 'path': 'resources.assets.resS'}
    texture_object.save_typetree(texture)
    out = ROOT / 'build/font_native/Media'
    out.mkdir(parents=True, exist_ok=True)
    asset_path, stream_path = (out / 'resources.assets', out / 'resources.assets.resS')
    asset_path.write_bytes(env.file.save())
    stream_path.write_bytes(atlas.tobytes())
    check = UnityPy.load(str(asset_path))
    actual_font = check.file.objects[5670].read_typetree()
    actual_texture = check.file.objects[10].read_typetree()
    assert (actual_texture['m_Width'], actual_texture['m_Height']) == (width, height)
    stream = stream_path.read_bytes()
    glyph_manifest = []
    for rect in actual_font['m_CharacterRects']:
        codepoint = rect['index']
        bitmap = preview.decode_native_glyph(rect, stream, width, height)
        expected_rect, expected_bitmap = selected[codepoint]
        assert bitmap.tobytes() == expected_bitmap.tobytes(), codepoint
        assert rect['vert'] == expected_rect['vert'] and rect['advance'] == expected_rect['advance']
        digest = hashlib.sha256(bitmap.tobytes()).hexdigest()
        glyph_manifest.append({'codepoint': codepoint, 'alpha_sha256': digest, 'record': rect})
    manifest_map = {x['codepoint']: x for x in glyph_manifest}
    for sample in approved['glyphs']:
        result = manifest_map[ord(sample['character'])]
        assert result['alpha_sha256'] == sample['alpha_sha256']
        for field in ('index', 'vert', 'advance', 'flipped'):
            assert result['record'][field] == sample['record'][field]
    save(ROOT / 'build/font_glyph_manifest.json', glyph_manifest)
    save(ROOT / 'build/font_advance_map.json', {str(c): records[c]['advance'] for c in sorted(records)})
    save(ROOT / 'build/font_special_mapping_exceptions.json', exceptions)
    save(ROOT / 'build/font_report.json', {'font': 'LXGW 975 Yuan SC 500W', 'font_sha256': approved['source_font_sha256'], 'atlas': [width, height], 'used_height': y + row_height, 'alpha_bytes': len(stream), 'glyph_count': len(records), 'original_mapping_count': len(original), 'required_fixed_text_characters': len(required), 'fixed_text_missing': [], 'all_original_name_entry_mapping_retained': True, 'arbitrary_user_supplied_unicode_coverage_promised': False, 'special_mapping_exceptions': exceptions, 'approved_28_glyphs_exact': True, 'all_glyphs_independent_alpha8_readback_equal': True, 'asset_sha256': sha(asset_path), 'stream_sha256': sha(stream_path)})
    log(f"正式975字库生成{len(records)}{_ptp_config.value('text_data_c47abf8570')}")
if __name__ == '__main__':
    main()
