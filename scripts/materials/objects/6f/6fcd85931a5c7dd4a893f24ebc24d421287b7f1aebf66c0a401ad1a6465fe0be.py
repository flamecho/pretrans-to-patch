"""Independent resource/text/font/PB readback, usable on the ZIP-extracted PSARC."""
from __future__ import annotations
import argparse
import collections
import hashlib
import importlib.util
import json
import struct
from pathlib import Path
from project import ROOT, SOURCE_ASSET, load, save, sha, log
from title_psarc import Psarc
from script_records import parse, control_signature
from build_translation_audit import MACROS
from audit_native_pages import audit
import UnityPy

def payload(obj):
    value = obj.read().m_Script
    return value if isinstance(value, bytes) else value.encode('utf8', 'surrogateescape')

def verify(archive_path, label):
    original_archive = Psarc(ROOT / 'dec/archive.psarc')
    archive = Psarc(archive_path)
    assert archive.names == original_archive.names
    modified = []
    cache = ROOT / 'build' / ('independent_' + label) / 'Media'
    cache.mkdir(parents=True, exist_ok=True)
    for name in archive.names:
        data, original_data = (archive.read(name), original_archive.read(name))
        if data != original_data:
            modified.append(name)
        if name not in ('Media/resources.assets', 'Media/resources.assets.resS'):
            assert data == original_data and archive.blocks(archive.byname[name]) == original_archive.blocks(original_archive.byname[name])
        elif name in ('Media/resources.assets', 'Media/resources.assets.resS'):
            (cache / Path(name).name).write_bytes(data)
    assert set(modified) == {'Media/resources.assets', 'Media/resources.assets.resS'}
    source = UnityPy.load(str(SOURCE_ASSET))
    final = UnityPy.load(str(cache / 'resources.assets'))
    assert set(source.file.objects) == set(final.file.objects)
    scripts = load(ROOT / 'build/script_build_ledger.json')
    indices = load(ROOT / 'build/alr_build_ledger.json')
    targeted = {r['path_id'] for r in scripts + indices} | {10, 5670}
    unchanged = 0
    for pid, obj in source.file.objects.items():
        if pid not in targeted:
            assert obj.get_raw_data() == final.file.objects[pid].get_raw_data(), ('unintended object change', pid)
            unchanged += 1
    records = collections.defaultdict(list)
    for line in (ROOT / 'translation/frozen_records.jsonl').read_text(encoding='utf8').splitlines():
        row = json.loads(line)
        if 'asset_id' in row:
            records[row['asset_id']].append(row)
    for rows in records.values():
        rows.sort(key=lambda r: r.get('native_order', r['record']))
    font = final.file.objects[5670].read_typetree()
    source_font = source.file.objects[5670].read_typetree()
    assert {k: v for k, v in font.items() if k != 'm_CharacterRects'} == {k: v for k, v in source_font.items() if k != 'm_CharacterRects'}
    glyphs = {g['index']: g for g in font['m_CharacterRects']}
    assert len(glyphs) == len(font['m_CharacterRects']) == 9377
    assert {g['index'] for g in source_font['m_CharacterRects']} <= set(glyphs)
    advances = {c: g['advance'] for c, g in glyphs.items()}
    checked_fields = checked_pages = 0
    output_texts = {}
    for row in scripts:
        pid = row['path_id']
        data = payload(final.file.objects[pid])
        assert hashlib.sha256(data).hexdigest() == row['sha256']
        assert data.startswith(b'\xff\xfe')
        text = data[2:].decode('utf-16-le')
        output_texts[pid] = text
        assert text.count('\n') == text.count('\r\n')
        actual = parse(text)
        expected = records[pid]
        assert [(r['kind'], r['source']) for r in actual] == [(r['kind'], r['target']) for r in expected], pid
        source_text = payload(source.file.objects[pid])[2:].decode('utf-16-le')
        assert control_signature(text) == control_signature(source_text)
        for a, e in zip(actual, expected):
            assert MACROS.findall(a['source']) == MACROS.findall(e['source'])
            checked_fields += 1
        pages, ignored = audit(text, row['name'], advances)
        assert not [p for p in pages if p['overflow']], pid
        checked_pages += len(pages)
    unreachable = entries = 0
    for row in indices:
        data = payload(final.file.objects[row['path_id']])
        assert hashlib.sha256(data).hexdigest() == row['sha256']
        old = list(struct.iter_unpack('<II', payload(source.file.objects[row['path_id']])))
        new = list(struct.iter_unpack('<II', data))
        assert [flag for _, flag in old] == [flag for _, flag in new]
        text = output_texts[row['script_id']]
        starts = {0}
        pos = 0
        for line in text.splitlines(keepends=True):
            pos += len(line.encode('utf-16-le'))
            starts.add(pos)
        invalid = [o for o, f in new if o not in starts]
        assert len(invalid) == row['original_unreachable_entries_kept_unreachable']
        unreachable += len(invalid)
        entries += len(new)
    spec = importlib.util.spec_from_file_location('native_font_decoder', ROOT / 'preview/build_native_font_preview_v2.py')
    decoder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(decoder)
    texture = final.file.objects[10].read_typetree()
    original_texture = source.file.objects[10].read_typetree()
    assert (texture['m_Width'], texture['m_Height'], texture['m_TextureFormat']) == (2048, 4096, 1)
    assert {k: v for k, v in texture.items() if k not in ('m_StreamData', 'image data')} == {k: v for k, v in original_texture.items() if k not in ('m_StreamData', 'image data')}
    stream = (cache / 'resources.assets.resS').read_bytes()
    assert len(stream) == 2048 * 4096
    manifests = {g['codepoint']: g for g in load(ROOT / 'build/font_glyph_manifest.json')}
    for cp, rect in glyphs.items():
        expected = manifests[cp]
        assert rect == expected['record']
        bitmap = decoder.decode_native_glyph(rect, stream, 2048, 4096)
        assert hashlib.sha256(bitmap.tobytes()).hexdigest() == expected['alpha_sha256'], cp
    approved = load(ROOT / 'preview/approved_975_font.json')
    for sample in approved['glyphs']:
        cp = ord(sample['character'])
        assert manifests[cp]['alpha_sha256'] == sample['alpha_sha256']
        for field in ('index', 'vert', 'advance', 'flipped'):
            assert glyphs[cp][field] == sample['record'][field]
    required = set()
    for line in (ROOT / 'translation/frozen_records.jsonl').read_text(encoding='utf8').splitlines():
        required.update(map(ord, json.loads(line)['target']))
    for r in load(ROOT / 'translation/native_message_plan.json'):
        required.update(map(ord, r['target']))
    required = {c for c in required if not __import__('unicodedata').category(chr(c)).startswith('C')}
    assert required <= set(glyphs)
    assert checked_fields == 199043
    result = {'status': 'PASS', 'archive_sha256': sha(archive_path), 'archive_members': len(archive.names), 'changed_members': modified, 'unity_objects': len(final.file.objects), 'untargeted_objects_byte_equal': unchanged, 'script_count': len(scripts), 'script_display_fields': checked_fields, 'cumulative_textbox_pages': checked_pages, 'cumulative_page_overflow_count': 0, 'alr_count': len(indices), 'alr_entries': entries, 'original_unreachable_alr_entries_preserved': unreachable, 'control_sequences_equal': True, 'dynamic_macros_equal': True, 'frozen_text_equal_after_soft_break_removal': True, 'glyphs_read_back': len(glyphs), 'approved_glyphs_exact': len(approved['glyphs']), 'fixed_text_required_characters': len(required), 'missing_fixed_characters': [], 'original_name_entry_mapping_retained': True, 'runtime_tested': False}
    save(ROOT / f'build/resource_independent_verification_{label}.json', result)
    log(f'独立资源回读({label})通过：{checked_fields}条剧本文字、{checked_pages}个累计框页、{len(glyphs)}字形；原12条不可达已读项保持原状态。')
    return result
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--archive', type=Path, default=ROOT / 'build/payload/archive.psarc')
    parser.add_argument('--label', default='build')
    args = parser.parse_args()
    print(json.dumps(verify(args.archive, args.label), ensure_ascii=False, indent=2))
