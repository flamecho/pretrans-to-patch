"""Independent FD PSARC readback using frozen text and actual MAIN font pixels."""
from collections import defaultdict
from pathlib import Path
import argparse
import hashlib
import json
import re
import struct
import sys
import unicodedata
from fd_common import ROOT, OLD, MAIN, DURABLE, load, save, sha, log
sys.path.insert(0, str(OLD))
from title_psarc import Psarc
from script_records import parse, control_signature
from build_translation_audit import MACROS
import audit_native_pages
from build_matching_font import glyph
import UnityPy

def payload(obj):
    value = obj.read().m_Script
    return value if isinstance(value, bytes) else value.encode('utf8', 'surrogateescape')

def verify(archive_path, label='build'):
    source_archive = Psarc(OLD / 'dec/archive.psarc')
    archive = Psarc(archive_path)
    assert archive.names == source_archive.names and len(archive.names) == 6
    cache = ROOT / 'readback' / label / 'Media'
    cache.mkdir(parents=True, exist_ok=True)
    modified = []
    for name in archive.names:
        data = archive.read(name)
        original = source_archive.read(name)
        if data != original:
            modified.append(name)
        if name != 'Media/resources.assets':
            assert data == original
            assert archive.blocks(archive.byname[name]) == source_archive.blocks(source_archive.byname[name])
        if name.startswith('Media/') and '/' not in name[6:]:
            (cache / Path(name).name).write_bytes(data)
    assert modified == ['Media/resources.assets']
    original = UnityPy.load(str(OLD / 'extract/cache/psarc/Media/resources.assets'))
    final = UnityPy.load(str(cache / 'resources.assets'))
    assert set(original.file.objects) == set(final.file.objects)
    scripts = load(ROOT / 'layout_work/build/script_build_ledger.json')
    indices = load(ROOT / 'layout_work/build/alr_build_ledger.json')
    targeted = {r['path_id'] for r in scripts + indices} | {9, 10, 5670}
    unchanged = 0
    for pid, obj in original.file.objects.items():
        if pid not in targeted:
            assert obj.get_raw_data() == final.file.objects[pid].get_raw_data(), (pid, obj.type.name)
            unchanged += 1
    font = final.file.objects[5670].read_typetree()
    original_font = original.file.objects[5670].read_typetree()
    reference = UnityPy.load(str(Path(load(ROOT / 'input_lock.json')['main_accepted_resources']['path'])))
    assert sha(load(ROOT / 'input_lock.json')['main_accepted_resources']['path']) == load(ROOT / 'input_lock.json')['main_accepted_resources']['sha256']
    assert font == reference.file.objects[4384].read_typetree()
    assert {k: v for k, v in font.items() if k != 'm_CharacterRects'} == {k: v for k, v in original_font.items() if k != 'm_CharacterRects'}
    glyphs = {g['index']: g for g in font['m_CharacterRects']}
    assert len(glyphs) == len(font['m_CharacterRects']) == 14613
    assert {g['index'] for g in original_font['m_CharacterRects']} <= glyphs.keys()
    texture = final.file.objects[10].read_typetree()
    assert (texture['m_Width'], texture['m_Height'], texture['m_TextureFormat']) == (4096, 4096, 4)
    assert not texture.get('m_StreamData', {}).get('size', 0)
    assert final.file.objects[10].get_raw_data() == reference.file.objects[10].get_raw_data()
    material = final.file.objects[9].read_typetree()
    assert material['m_Shader'] == {'m_FileID': 0, 'm_PathID': 25}
    assert final.file.objects[25].get_raw_data() == original.file.objects[25].get_raw_data()
    original_material = original.file.objects[9].read_typetree()
    assert {k: v for k, v in material.items() if k != 'm_Shader'} == {k: v for k, v in original_material.items() if k != 'm_Shader'}
    atlas = final.file.objects[10].read().image
    expected_hashes = load(ROOT / 'font/glyph_rgba_hashes.json')
    for cp, rect in glyphs.items():
        bitmap = glyph(atlas, rect)
        assert hashlib.sha256(bitmap.tobytes()).hexdigest() == expected_hashes[str(cp)], cp
    advances = {cp: g['advance'] for cp, g in glyphs.items()}
    frozen = ROOT / 'layout_work/translation/frozen_records.jsonl'
    assert sha(frozen) == load(ROOT / 'layout_report.json')['frozen_translation_sha256']
    records, required, all_records = (defaultdict(list), set(), [])
    for line in frozen.read_text('utf8').splitlines():
        row = json.loads(line)
        all_records.append(row)
        required.update(map(ord, row['target']))
        if 'asset_id' in row:
            records[row['asset_id']].append(row)
    for rows in records.values():
        rows.sort(key=lambda r: r.get('native_order', r['record']))
    for row in load(ROOT / 'managed_plan.json'):
        required.update(map(ord, row['target']))
    required = {cp for cp in required if not unicodedata.category(chr(cp)).startswith('C')}
    assert required <= glyphs.keys(), sorted(required - glyphs.keys())
    audit_native_pages.CONFIGS['memory_dialogue'] = audit_native_pages.CONFIGS['dialogue']
    fields = pages_checked = 0
    output = {}
    for index, row in enumerate(scripts, 1):
        pid = row['path_id']
        data = payload(final.file.objects[pid])
        assert hashlib.sha256(data).hexdigest() == row['sha256']
        assert data.startswith(b'\xff\xfe')
        text = data[2:].decode('utf-16-le')
        assert text.count('\n') == text.count('\r\n')
        actual, expected = (parse(text), records[pid])
        assert [(r['kind'], r['source']) for r in actual] == [(r['kind'], r['target']) for r in expected], pid
        source_text = payload(original.file.objects[pid])[2:].decode('utf-16-le')
        assert control_signature(text) == control_signature(source_text)
        for a, e in zip(actual, expected):
            assert MACROS.findall(a['source']) == MACROS.findall(e['source'])
            fields += 1
        pages, _ = audit_native_pages.audit(text, row['name'], advances)
        assert not any((p['overflow'] for p in pages)), pid
        pages_checked += len(pages)
        output[pid] = text
        if index % 350 == 0:
            log(f'独立资源回读({label})已核验{index}/1085剧本，冻结文字、控制顺序、累计页高一致。')
    unreachable = entries = 0
    for row in indices:
        data = payload(final.file.objects[row['path_id']])
        assert hashlib.sha256(data).hexdigest() == row['sha256']
        before = list(struct.iter_unpack('<II', payload(original.file.objects[row['path_id']])))
        after = list(struct.iter_unpack('<II', data))
        assert [flag for _, flag in before] == [flag for _, flag in after]
        starts, position = ({0}, 0)
        for line in output[row['script_id']].splitlines(keepends=True):
            position += len(line.encode('utf-16-le'))
            starts.add(position)
        invalid = [offset for offset, _ in after if offset not in starts]
        assert len(invalid) == row['original_unreachable_entries_kept_unreachable']
        unreachable += len(invalid)
        entries += len(after)
    surfaces = load(OLD / 'build/single_line_label_audit.json')['surfaces']
    overflows, maxima, checked_labels = ([], defaultdict(float), 0)
    for row in all_records:
        if row['kind'] not in surfaces:
            continue
        size, limit = surfaces[row['kind']]
        text = row['target'].replace('%family%', '千' * 5).replace('%name%', '千' * 5)
        width = sum((advances[ord(c)] for c in text)) * size * 16 / 220
        checked_labels += 1
        maxima[row['kind']] = max(maxima[row['kind']], width)
        if width > limit + 0.001:
            overflows.append({'record': row['record'], 'kind': row['kind'], 'target': row['target'], 'width': width, 'limit': limit})
    save(ROOT / f'single_line_labels_{label}.json', {'surfaces': surfaces, 'checked': checked_labels, 'maxima': dict(maxima), 'overflows': overflows})
    assert not overflows, overflows[:8]
    assert fields == 199043 and len(scripts) == len(indices) == 1085 and (unreachable == 12)
    assert pages_checked == 98082
    result = {'status': 'PASS_INDEPENDENT_FD_RESOURCES_FONT_TEXT_PAGES', 'label': label, 'archive_sha256': sha(archive_path), 'changed_members': modified, 'archive_members': len(archive.names), 'unity_objects': len(final.file.objects), 'untargeted_objects_raw_bytes_unchanged': unchanged, 'script_count': len(scripts), 'script_display_fields': fields, 'cumulative_textbox_pages': pages_checked, 'cumulative_page_overflows': 0, 'alr_count': len(indices), 'alr_entries': entries, 'original_unreachable_alr_entries_preserved': unreachable, 'all_flattened_frozen_targets_controls_names_and_pages_preserved': True, 'glyphs_read_back': len(glyphs), 'all_MAIN_accepted_glyph_pixels_and_metrics_exact': True, 'original_FD_shader_bytes_unchanged': True, 'rgba32_texture_bytes': 67108864, 'required_codepoints_including_new_managed_fields': len(required), 'missing_codepoints': [], 'original_8206_input_mappings_preserved': True, 'single_line_labels_checked': checked_labels, 'single_line_label_overflows': 0, 'runtime_tested': False}
    save(ROOT / f'resources/independent_verification_{label}.json', result)
    save(DURABLE / f'FD资源字体全文_独立回读_{label}.json', result)
    log(f'FD独立资源回读({label})通过：199043条剧本显示字段、98082累计页、14613个MAIN同款字形及{checked_labels}个单行标签；缺字/超界0，原12条不可达已读项保留。')
    return result
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--archive', type=Path, default=ROOT / 'resources/archive.psarc')
    parser.add_argument('--label', default='build')
    args = parser.parse_args()
    print(json.dumps(verify(args.archive, args.label), ensure_ascii=False, indent=2))
