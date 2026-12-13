"""Independently read the exact saved sideA overlay and check allowed deltas."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
import collections
import json
import re
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from source_inventory import ROOT, sha
from build_story import verify_story, speaker_translations
from text_contract import read_rows, utf16_length
from native_ui.initial_inventory import chapter as parse_chapter
from native_ui.build_ui import verify_ui
import UnityPy
TITLE = '01005CF02300A000'
SOURCE = ROOT / 'romfs_v101/Data'
FILES = ('resources.assets', 'globalgamemanagers.assets', 'level0', 'level1', 'sharedassets1.assets')

def literals(blob):
    header = struct.unpack_from('<64I', blob)
    assert header[:2] == (4205910959, 31)
    offset, size, start, length = header[2:6]
    assert size % 8 == 0 and offset == 256
    values = []
    for i in range(size // 8):
        n, p = struct.unpack_from('<II', blob, offset + i * 8)
        assert p + n <= length
        values.append(blob[start + p:start + p + n].decode('utf8'))
    return values

def encoded(text):
    data = text.encode('utf8')
    return struct.pack('<I', len(data)) + data + bytes(-len(data) % 4)

def table_rows(text):
    return [row.split('\t') for row in re.split('\\r\\n|\\r|\\n', text) if row]

def verify(stage):
    stage = Path(stage)
    target = stage / f'atmosphere/contents/{TITLE}/romfs/Data'
    report = json.loads((stage / 'candidate_report.json').read_text('utf8'))
    for relative, digest in report['input_sha256'].items():
        assert sha((ROOT / relative).read_bytes()) == digest, ('input drift', relative)
    source_inventory = json.loads((ROOT / 'source_inventory.json').read_text('utf8'))
    supported_originals = {}
    required_originals = {f'Data/{name}' for name in FILES} | set(report['files'])
    for relative in sorted(required_originals):
        expected = source_inventory['exported'][relative]
        raw = (SOURCE.parent / relative).read_bytes()
        assert len(raw) == expected['bytes'] and sha(raw) == expected['sha256'], ('source revision drift', relative)
        supported_originals[relative] = expected
    files = {}
    for relative, expected in report['files'].items():
        raw = (target.parent / relative).read_bytes()
        assert len(raw) == expected['bytes'] and sha(raw) == expected['sha256'], relative
        files[relative] = expected
    originals = {name: UnityPy.load(str(SOURCE / name)) for name in FILES}
    envs = {name: UnityPy.load(str((target if (target / name).exists() else SOURCE) / name)) for name in FILES}
    untouched = {}
    actual_counts = {}
    for name in FILES:
        a, b = (originals[name].file, envs[name].file)
        assert a.objects.keys() == b.objects.keys(), name
        assert len(a.types) == len(b.types), name
        assert [(x.path, x.guid, x.type) for x in a.externals] == [(x.path, x.guid, x.type) for x in b.externals], name
        actual = {pid for pid in a.objects if a.objects[pid].get_raw_data() != b.objects[pid].get_raw_data()}
        permitted = set(report['changed_objects'].get(name, []))
        assert actual <= permitted and permitted <= set(a.objects), (name, actual - permitted)
        actual_counts[name] = len(actual)
        untouched[name] = len(a.objects) - len(actual)
    ledger = read_rows(ROOT / 'native_ui/ui_ledger.jsonl')
    rows = read_rows(ROOT / 'story_final.jsonl')
    story = verify_story(envs['sharedassets1.assets'], originals['sharedassets1.assets'], rows, speaker_translations())
    metadata_path = target / 'Managed/Metadata/global-metadata.dat'
    ui = verify_ui(envs, metadata_path)
    old = parse_chapter(originals['sharedassets1.assets'].file.objects[2768].get_raw_data())
    new = parse_chapter(envs['sharedassets1.assets'].file.objects[2768].get_raw_data())
    for key in ('name', 'chapter_name', 'header', 'refs'):
        assert old[key] == new[key], key
    assert old['tail_bytes'] == new['tail_bytes'] == 0
    assert len(old['grids']) == len(new['grids']) == 13
    chapter_changes = {(r['grid'], r['row'], r['column']): r for r in ledger if r['surface'] in ('Character.csv', 'Param.csv', 'SceneGallery.csv', 'Sound.csv')}
    for gi, (a, b) in enumerate(zip(old['grids'], new['grids'])):
        for key in ('name', 'kind', 'header_row'):
            assert a[key] == b[key], (gi, key)
        for grid in (a, b):
            assert grid['text_length'] == sum((utf16_length(c) for row in grid['rows'] for c in row['cells']))
        assert len(a['rows']) == len(b['rows'])
        head = a['rows'][a['header_row']]['cells']
        for ri, (x, y) in enumerate(zip(a['rows'], b['rows'])):
            assert all((x[k] == y[k] for k in ('index', 'empty', 'comment')))
            assert len(x['cells']) == len(y['cells'])
            for ci, (src, dst) in enumerate(zip(x['cells'], y['cells'])):
                key = (gi, ri, head[ci] if ci < len(head) else None)
                expected = chapter_changes.get(key)
                assert dst == (expected['target'] if expected else src), (gi, ri, ci)
    table_counts = {}
    for pid in range(182, 187):
        a = originals['sharedassets1.assets'].file.objects[pid].read_typetree()
        b = envs['sharedassets1.assets'].file.objects[pid].read_typetree()
        assert a['m_Name'] == b['m_Name']
        before, after = (table_rows(a['m_Script']), table_rows(b['m_Script']))
        additions = [r for r in ledger if r['surface'] == 'localization' and r['pid'] == pid and r.get('added')]
        assert len(after) == len(before) + len(additions) and before[0] == after[0]
        for src, dst in zip(before[1:], after[1:len(before)]):
            assert len(src) == len(dst) and src[0] == dst[0] and (src[2:] == dst[2:]), pid
        assert {r['key'] for r in additions} == {r[0] for r in after[len(before):]}
        for cells in after[len(before):]:
            item = next((r for r in additions if r['key'] == cells[0]))
            assert all((t == item['target'] for t in cells[1:]))
        table_counts[pid] = len(after) - 1
    spans = collections.defaultdict(list)
    for row in ledger:
        if row['surface'] in ('static_ui', 'serialized_ui_field') and row['source'] != row['target']:
            spans[row['file'], row['pid']].append((row['source_offset'], encoded(row['source']), encoded(row['target'])))
    legacy = report['legacy_fonts']
    assert len(legacy) == 14
    for row in legacy:
        spans[row['file'], row['pid']].append((88, struct.pack('<iq', *row['font_before']), struct.pack('<iq', *row['font_after'])))
    for (name, pid), edits in spans.items():
        raw = originals[name].file.objects[pid].get_raw_data()
        parts = []
        cursor = 0
        for position, expected, replacement in sorted(edits):
            assert position >= cursor and raw[position:position + len(expected)] == expected, (name, pid, position)
            parts.extend((raw[cursor:position], replacement))
            cursor = position + len(expected)
        parts.append(raw[cursor:])
        assert b''.join(parts) == envs[name].file.objects[pid].get_raw_data(), (name, pid, 'unapproved component delta')
    oldmeta = (SOURCE / 'Managed/Metadata/global-metadata.dat').read_bytes()
    newmeta = metadata_path.read_bytes()
    a, b = (literals(oldmeta), literals(newmeta))
    changes = {r['literal']: r for r in ledger if r['surface'] == 'native_metadata'}
    assert len(a) == len(b) == 8961
    for i, (src, dst) in enumerate(zip(a, b)):
        assert dst == (changes[i]['target'] if i in changes else src), i
    ha, hb = (struct.unpack_from('<64I', oldmeta), struct.unpack_from('<64I', newmeta))
    for i in range(6, 64, 2):
        assert ha[i + 1] == hb[i + 1]
        assert oldmeta[ha[i]:ha[i] + ha[i + 1]] == newmeta[hb[i]:hb[i] + hb[i + 1]], i
    tmp = 0
    from font_layout.inventory import string
    for name in ('level1', 'sharedassets1.assets'):
        for obj in originals[name].objects:
            if obj.type.name != 'MonoBehaviour':
                continue
            head = obj.parse_monobehaviour_head()
            if not head.m_Script or head.m_Script.deref_parse_as_object().m_ClassName != 'TextMeshProUGUI':
                continue
            src = obj.get_raw_data()
            dst = envs[name].file.objects[obj.path_id].get_raw_data()
            _, a = string(src, 88)
            _, b = string(dst, 88)
            assert src[:88] == dst[:88] and src[a:] == dst[b:], (name, obj.path_id)
            tmp += 1
    assert tmp == 168
    assert struct.unpack_from('<iq', envs['resources.assets'].file.objects[74].get_raw_data(), 80) == (0, 72)
    from font_layout.verify_fonts import verify as verify_fonts
    font = verify_fonts(target, stage / 'font_payload_acceptance.json')
    result = dict(status='PASS_candidate_static', runtime_tested=False, files=files, non_target_object_counts=untouched, changed_object_counts=actual_counts, story=story, ui=ui, chapter_exact_eof=True, chapter_nontarget_cells_unchanged=True, localization_table_rows=table_counts, legacy_fonts=legacy, tmp_components_original_layout_preserved=tmp, tmp_default_font_resolves_to_72=True, metadata=dict(literal_count=8961, changed_literals=sorted(changes), nonliteral_tables_byte_identical=True), font_payload=font)
    result['supported_original_files_rehashed'] = supported_originals
    (stage / 'candidate_acceptance.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print('PASS_candidate_static', len(rows), 'story;', len(ledger), 'UI;', tmp, 'original TMP layouts', flush=True)
    return result
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('stage', type=Path)
    verify(parser.parse_args().stage)
