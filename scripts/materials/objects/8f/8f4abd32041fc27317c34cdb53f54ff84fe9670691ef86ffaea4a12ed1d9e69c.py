"""Read written Unity resources independently and compare every allowed delta."""
raise RuntimeError('Historical source only: import-time actions, project setup or unverified local dependencies require manual adaptation. Read SOURCE_NOTES.md; no game/build/deployment has been executed.')
import argparse
import collections
import gc
import hashlib
import json
import re
import struct
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from source_inventory import ROOT
from build_story import read_rows, speaker_translations, verify_story
from native_ui.chapter_contract import parse as parse_chapter
from scan_text import metadata_literals
from font_preview import aligned_string
import UnityPy
TITLE = '0100BB80260C2000'
DATA = ROOT / 'romfs_v102/Data'

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def objects(env):
    return {o.path_id: o for o in env.objects}

def normalize_pointers(o):
    """Serialized metadata refs survive save; object IDs are the key."""
    return [(p.fileID, p.pathID) for p in o.assets_file.script_types]

def native_table_rows(text):
    return [line.split('\t') for line in re.split('\\r\\n|\\r|\\n', text) if line]

def verify_ui(envs, ledger):
    selected = collections.defaultdict(list)
    for row in ledger:
        selected[row['surface']].append(row)
    shared = objects(envs['sharedassets1.assets'])
    parsed = parse_chapter(shared[2955].get_raw_data())
    chapter_count = 0
    for surface in ('Character.csv', 'Sound.csv', 'SceneGallery.csv', 'Param.csv'):
        for r in selected[surface]:
            grid = parsed['grids'][r['grid']]
            head = grid['rows'][grid['header_row']]['cells']
            c = head.index(r['column'])
            assert grid['rows'][r['row']]['cells'][c] == r['target'], r
            chapter_count += 1
    localization_count = 0
    for r in selected['localization']:
        tree = shared[r['pid']].read_typetree()
        rows = re.split('\\r\\n|\\r|\\n', tree['m_Script'])
        cells = rows[r['row']].split('\t')
        assert cells[0] == r['key'] and cells[1] == r['target'], r
        localization_count += 1
    static_count = 0
    for r in selected['static_ui']:
        obj = objects(envs[r['file']])[r['pid']]
        raw = obj.get_raw_data()
        baseline = next((x for x in read_rows(ROOT / 'ui.jsonl') if (x['file'], x['pid'], x['source']) == (r['file'], r['pid'], r['source'])))
        n, = struct.unpack_from('<I', raw, baseline['offset'])
        s = raw[baseline['offset'] + 4:baseline['offset'] + 4 + n].decode('utf8')
        assert s == r['target'], r
        static_count += 1
    custom_count = 0
    for r in selected['serialized_ui_field']:
        obj = objects(envs[r['file']])[r['pid']]
        raw = obj.get_raw_data()
        offset = r['offset']
        n, = struct.unpack_from('<I', raw, offset)
        s = raw[offset + 4:offset + 4 + n].decode('utf8')
        assert s == r['target'], r
        custom_count += 1
    return dict(chapter_fields=chapter_count, localization_fields=localization_count, static_fields=static_count, serialized_fields=custom_count, chapter_parsed=True)

def verify(stage):
    stage = Path(stage)
    target = stage / f'atmosphere/contents/{TITLE}/romfs/Data'
    report = json.loads((stage / 'candidate_report.json').read_text('utf8'))
    for relative, expected in report.get('input_sha256', {}).items():
        assert sha((ROOT / relative).read_bytes()) == expected, ('input changed after build', relative)
    changed = report['changed_objects']
    hashes = {}
    for rel, entry in report['files'].items():
        path = target.parent / rel
        raw = path.read_bytes()
        assert len(raw) == entry['bytes'] and sha(raw) == entry['sha256'], rel
        hashes[rel] = entry
    names = ('resources.assets', 'globalgamemanagers.assets', 'level0', 'level1', 'sharedassets1.assets')
    envs = {}
    for n in names:
        envs[n] = UnityPy.load(str((target if (target / n).exists() else DATA) / n))
    originals = {}
    untouched = {}
    changed_counts = {}
    source_type_manifest = {}
    for n in names:
        a = UnityPy.load(str(DATA / n))
        originals[n] = a
        before, after = (objects(a), objects(envs[n]))
        assert before.keys() == after.keys(), n
        allowed = set(changed.get(n, []))
        actual = set()
        for pid in before:
            if before[pid].get_raw_data() != after[pid].get_raw_data():
                actual.add(pid)
        assert actual <= allowed, (n, actual - allowed)
        assert set(allowed) <= set(before), (n, allowed - set(before))
        untouched[n] = len(before) - len(actual)
        changed_counts[n] = len(actual)
        assert [(x.path, x.guid, x.type) for x in a.file.externals] == [(x.path, x.guid, x.type) for x in envs[n].file.externals], n
        assert len(a.file.types) == len(envs[n].file.types), n
        source_type_manifest[n] = dict(objects=len(before), types=len(a.file.types), external_files=[x.path for x in a.file.externals])
    rows = read_rows(ROOT / 'story_final.jsonl')
    speakers = speaker_translations()
    story = verify_story(envs['sharedassets1.assets'], originals['sharedassets1.assets'], rows, speakers)
    ledger = read_rows(ROOT / 'native_ui/ui_ledger.jsonl')
    ui = verify_ui(envs, ledger)
    assert ui['serialized_fields'] == sum((r['surface'] == 'serialized_ui_field' for r in ledger)) == 8
    from native_ui.build_ui import verify_ui as verify_ui_ledger
    ui['ledger_readback'] = verify_ui_ledger(envs, target / 'Managed/Metadata/global-metadata.dat')
    ca = parse_chapter(objects(originals['sharedassets1.assets'])[2955].get_raw_data())
    cb = parse_chapter(objects(envs['sharedassets1.assets'])[2955].get_raw_data())
    changes = {(r['grid'], r['row'], r['column']): r for r in ledger if r['surface'] in ('Character.csv', 'Sound.csv', 'SceneGallery.csv', 'Param.csv')}
    for gi, (ga, gb) in enumerate(zip(ca['grids'], cb['grids'])):
        assert ga['name'] == gb['name'] and ga['type'] == gb['type']
        assert ga['header_row'] == gb['header_row']
        assert ga['text_length'] == sum((len(c.encode('utf-16-le')) // 2 for r in ga['rows'] for c in r['cells']))
        assert gb['text_length'] == sum((len(c.encode('utf-16-le')) // 2 for r in gb['rows'] for c in r['cells']))
        h = ga['rows'][ga['header_row']]['cells']
        assert len(ga['rows']) == len(gb['rows'])
        for ri, (ra, rb) in enumerate(zip(ga['rows'], gb['rows'])):
            assert all((ra[f] == rb[f] for f in ('index', 'empty', 'comment')))
            assert len(ra['cells']) == len(rb['cells'])
            for ci, (a, b) in enumerate(zip(ra['cells'], rb['cells'])):
                r = changes.get((gi, ri, h[ci] if ci < len(h) else None))
                assert b == (r['target'] if r else a), (gi, ri, ci)
    old_meta = (DATA / 'Managed/Metadata/global-metadata.dat').read_bytes()
    new_meta = (target / 'Managed/Metadata/global-metadata.dat').read_bytes()
    ma = metadata_literals(old_meta)
    mb = metadata_literals(new_meta)
    mchanges = {r['literal']: r for r in ledger if r['surface'] == 'native_metadata'}
    assert len(ma) == len(mb)
    for i, (a, b) in enumerate(zip(ma, mb)):
        assert b == (mchanges[i]['target'] if i in mchanges else a), i
    h1 = struct.unpack_from('<95I', old_meta)
    h2 = struct.unpack_from('<95I', new_meta)
    for i in range(8, 95, 3):
        assert h1[i + 1:i + 3] == h2[i + 1:i + 3]
        assert old_meta[h1[i]:h1[i] + h1[i + 1]] == new_meta[h2[i]:h2[i] + h2[i + 1]], i
    meta = dict(literal_count=len(ma), changed_literals=sorted(mchanges), nonliteral_tables_byte_identical=True)
    table_counts = {}
    for pid in range(197, 202):
        a = objects(originals['sharedassets1.assets'])[pid].read_typetree()
        b = objects(envs['sharedassets1.assets'])[pid].read_typetree()
        assert a['m_Name'] == b['m_Name']
        aa = native_table_rows(a['m_Script'])
        bb = native_table_rows(b['m_Script'])
        additions = [r for r in ledger if r['surface'] == 'localization' and r['pid'] == pid and r.get('added')]
        assert len(bb) == len(aa) + len(additions) and aa[0] == bb[0]
        for ra, rb in zip(aa[1:], bb[1:len(aa)]):
            assert len(ra) == len(rb) and ra[0] == rb[0] and (ra[2:] == rb[2:]), pid
        assert {r['key'] for r in additions} == {r[0] for r in bb[len(aa):]}, pid
        for row in bb[len(aa):]:
            r = next((x for x in additions if x['key'] == row[0]))
            assert row[1] == row[2] == r['target']
        table_counts[pid] = len(bb) - 1
    legacy = []
    for change in report.get('legacy_fonts', []):
        n, pid = (change['file'], change['pid'])
        old = objects(originals[n])[pid].get_raw_data()
        new = objects(envs[n])[pid].get_raw_data()
        assert list(struct.unpack_from('<iq', new, 88)) == change['font_after'], (n, pid)
        assert old[:88] == new[:88] and old[100:144] == new[100:144], (n, pid)
        legacy.append((n, pid))
    assert len(legacy) == 19
    tmp_count = 0
    for name in ('level1', 'sharedassets1.assets'):
        for o in originals[name].objects:
            if o.type.name != 'MonoBehaviour':
                continue
            head = o.parse_monobehaviour_head()
            if not head.m_Script or head.m_Script.deref_parse_as_object().m_ClassName != 'TextMeshProUGUI':
                continue
            before = o.get_raw_data()
            after = objects(envs[name])[o.path_id].get_raw_data()
            _, q1 = aligned_string(before, 88)
            _, q2 = aligned_string(after, 88)
            assert before[:88] == after[:88] and before[q1:] == after[q2:], (name, o.path_id)
            tmp_count += 1
    assert struct.unpack_from('<iq', objects(envs['resources.assets'])[77].get_raw_data(), 100) == (0, 75)
    from font_layout.verify_fonts import verify as verify_font_payload
    font_payload = verify_font_payload(target, stage / 'font_payload_acceptance.json')
    result = dict(status='PASS_candidate_static', runtime_tested=False, files=hashes, source_type_manifest=source_type_manifest, non_target_object_counts=untouched, changed_object_counts=changed_counts, story=story, ui=ui, metadata=meta, localization_table_rows=table_counts, font_payload=font_payload, legacy_font_components=legacy, tmp_components_original_layout_preserved=tmp_count, tmp_default_font_resolves_to_75=True)
    (stage / 'candidate_acceptance.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    print(json.dumps(result, ensure_ascii=False))
    return result
if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('stage', type=Path)
    verify(ap.parse_args().stage)
